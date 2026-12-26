# YonBuilder 前后端脚本与语义模型取数参考

本文档沉淀用友 YonSuite / BIP（YS / U8C3.0）YonBuilder 自定义单据的前后端脚本模式、语义模型取数接口及实测避坑点。

---

## 1. 语义模型（Intelliv）SQL 规范

- **参数语法**：使用 `${param('sdate')}`、`${param('edate')}`，日期区间采用**左闭右闭**（`>=` 且 `<=`）。
- **组织与清单过滤**：按目标会计主体/组织编码明确过滤；涉及特定产品清单（如粉剂产品自定义档案）时，用 `INNER JOIN` 或 `EXISTS` 直接关联自定义对象物理表，避免硬编码清单。
- **单据口径防重/防漏**：
  - 区分普通出库单（如 `st_storeout`）与材料出库单（如 `st_materialout`）适用车间/仓库范围，避免跨车间重复统计。
  - 验证时优先使用**已人工核对的历史月度台账**（至少覆盖 2 个不同月份）逐项比对汇总数与明细差异。

---

## 2. 后端 API 脚本（AbstractAPIHandler）调语义模型

### 2.1 实测鉴权避坑（关键）

- 在 YonBuilder 自建应用（如 `AT...`）中通过 `ObjectStore.openLinker` 查询语义模型时：
  - **推荐/已授权地址**：`env.url + '/iuap-api-gateway/yonbip/CPC/semantic/v1/query'`
  - **常见报错地址**：`/iuap-api-gateway/yonbip/sjzt/semantic/v1/query` 常返回 `API未被授权：APPKEY[...]未获得要调用的API[/yonbip/sjzt/semantic/v1/query]的授权`；遇到此错误时优先改用 `CPC` 网关路径或在集成/API授权中确认已授权网关。

### 2.2 标准后端 API 脚本模板

```javascript
let AbstractAPIHandler = require('AbstractAPIHandler');

class MyAPIHandler extends AbstractAPIHandler {
  execute(request) {
    let sdate = request.sdate;
    let edate = request.edate;
    if (!sdate || !edate) {
      throw new Error('缺少查询日期参数 sdate / edate');
    }

    let env = ObjectStore.env();
    let body = {
      pager: {
        pageIndex: 1,
        pageSize: 5000
      },
      entity: 'YOUR_SEMANTIC_ENTITY_CODE', // 语义模型编码，如 'CJCL'
      fields: [
        { name: '字段1显示名或编码' },
        { name: '字段2显示名或编码' }
      ],
      modelParams: [
        { code: 'sdate', value: sdate },
        { code: 'edate', value: edate }
      ]
    };

    let url = env.url + '/iuap-api-gateway/yonbip/CPC/semantic/v1/query';
    let appCode = 'ATxxxxxxxxxxxxxx'; // 当前 YonBuilder 应用编码
    let infoString = ObjectStore.openLinker('POST', url, appCode, body);
    let infoObject = JSON.parse(infoString);

    if (!infoObject || String(infoObject.code) !== '200') {
      throw new Error('语义模型查询失败: ' + infoString);
    }

    let rows = (infoObject.data && infoObject.data.data && infoObject.data.data.result) || [];

    // 标准四舍五入（避免浮点误差，按需调整小数位）
    const roundHalfUp = (val, scale) => {
      if (val === null || val === undefined || val === '') return 0;
      let n = Number(val);
      if (isNaN(n)) return 0;
      let factor = Math.pow(10, scale);
      return Math.round((n + Number.EPSILON) * factor) / factor;
    };

    const results = rows.map((row) => ({
      targetField1: roundHalfUp(row[0], 3),
      targetField2: roundHalfUp(row[1], 3)
    }));

    return { results };
  }
}

exports({ entryPoint: MyAPIHandler });
```

### 2.3 后端脚本发布要点

1. 在「脚本管理」中新建/编辑后端 API 脚本后，必须点击 **保存并启用**（仅保存不启用会导致前端调用报脚本未启用/找不到或仍跑旧版本）。
2. 记录该后端 API 脚本的 **19 位数字脚本 ID**（如 `2698897208983945222`），供前端 `cb.rest.invokeFunction` 调用。

---

## 3. 前端脚本（单据事件与远程调用）

### 3.1 按钮取数并覆写子表模板

```javascript
viewModel.get('buttonCode').on('click', function () {
  var gridModel = viewModel.getGridModel(); // 多子表时传入子表编码 viewModel.getGridModel('childListCode')
  var tabledata = gridModel.getRows() || [];

  const doQuery = () => {
    var year = viewModel.get('year').getValue();
    var month = viewModel.get('month').getValue();
    if (!year || !month) {
      cb.utils.alert('请先选择年和月后再取数！', 'warning');
      return;
    }

    // 计算自然月首尾日期（左闭右闭 YYYY-MM-DD）
    var y = parseInt(year, 10);
    var m = parseInt(month, 10);
    var lastDay = new Date(y, m, 0).getDate();
    var mm = m < 10 ? '0' + m : '' + m;
    var dd = lastDay < 10 ? '0' + lastDay : '' + lastDay;
    var sdate = y + '-' + mm + '-01';
    var edate = y + '-' + mm + '-' + dd;

    var diworkCode = viewModel.getDiworkCode();
    cb.rest.invokeFunction(
      '19_DIGIT_BACKEND_SCRIPT_ID',
      { sdate, edate },
      function (err, res) {
        if (err) {
          console.error('invokeFunction error:', err);
          cb.utils.alert('查询失败：' + (err.message || JSON.stringify(err)), 'error');
          return;
        }
        // 仅在接口成功后清空旧行，避免接口报错导致原数据丢失
        var currentRows = gridModel.getRows() || [];
        if (currentRows.length > 0) {
          var delIdx = [];
          for (var i = 0; i < currentRows.length; i++) delIdx.push(i);
          gridModel.deleteRows(delIdx);
        }
        var list = (res && res.results) || [];
        if (list.length > 0) {
          gridModel.insertRows(0, list);
          cb.utils.alert('取数成功', 'success');
        } else {
          cb.utils.alert('当前期间无数据', 'warning');
        }
      },
      viewModel,
      {
        async: true,
        diworkCode: diworkCode
      }
    );
  };

  if (tabledata.length > 0) {
    cb.utils.confirm('子表已有数据，是否确认清空并重新取数？', doQuery, function () {});
  } else {
    doQuery();
  }
});
```

### 3.2 行按钮穿透打开标准单据详情页

```javascript
viewModel.get('rowBtnCode').on('click', function (args) {
  var row = viewModel.getGridModel().getRow(args.index);
  var targetId = row && row.targetBillId;
  if (!targetId) {
    cb.utils.alert('目标单据 ID 为空，无法联查！', 'warning');
    return;
  }
  cb.loader.runCommandLine(
    'bill',
    {
      billtype: 'voucher',      // 详情页 voucher，列表页 voucherList
      billno: 'st_purinrecord', // 目标单据 UI 模板编码
      domainKey: 'ustock',      // 目标单据所属领域 domainKey
      newOpenTabs: true,
      params: {
        id: targetId,
        mode: 'browse'          // browse | edit | add
      }
    },
    viewModel
  );
});
```

### 3.3 调试与验证红线

- 前端脚本修改后同样必须 **保存并启用**，再刷新预览页签验证。
- 多子表单据务必显式传子表编码：`viewModel.getGridModel('o85182_XXXChild1List')`，避免默认 `getGridModel()` 命中错误子表。
- 预览联调时只验证取数/回填/交互效果，**不要点击单据「保存」**，避免在正式环境产生脏测试单据。
