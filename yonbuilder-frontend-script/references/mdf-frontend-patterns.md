# YonBuilder 前端脚本（MDF）模板与避坑参考

本文档沉淀用友 YonSuite / BIP（YS / U8C3.0）单据前端脚本（`funcScript`）的实测 MDF API 速查、安全诊断脚本模板、正式校验脚本模板及常见踩坑点。

---

## 1. MDF 前端常用 API 与事件速查

| 类别 | API / 事件 | 说明与注意事项 |
| :--- | :--- | :--- |
| 生命周期 | `viewModel.on('afterLoadMeta', fn)` | UI 元数据返回后（异步，仅返回 `Promise` 时阻塞） |
| 生命周期 | `viewModel.on('afterMount', fn)` | 页面容器渲染完成 |
| 生命周期 | `viewModel.on('afterLoadData', fn)` | 业务数据返回并渲染完成（同步） |
| 生命周期 | `viewModel.on('modeChange', fn)` | 页面模式切换（`add` / `edit` / `browse`）时触发；参数可能为字符串或 `{ mode }` |
| 字段读写态 | `model.setReadOnly(bool)` / `setDisabled(bool)` / `setState(...)` | 控制字段只读/禁用；标准参照常需同时调 `setReadOnly(false)`、`setDisabled(false)` 及 `setState('readOnly'/'disabled'/'bCanModify', ...)` |
| 校验/保存 | `viewModel.on('beforeValidate', fn)` | 页面内置校验前触发，`return false` 阻止校验 |
| 校验/保存 | `viewModel.on('beforeSave', fn)` | 保存前触发，`return false` 阻止保存；入参 `args.data.data` 常为 JSON 字符串 |
| 获取子表 | `viewModel.getGridModel('childrenField')` | **多子表单据必须显式传 `childrenField`**（如 `'MemoapplyBVO'`），不要传设计器容器编码 |
| 遍历子表 | `viewModel.getGridModels()` | 返回页面全部表格模型数组（诊断时用于枚举所有子表） |
| 表格取数 | `gridModel.getRows()` | 深拷贝，不含已删行（排序后、筛选前）；校验时优先使用它并额外跳过 `row._status === 'Delete'` |
| 表格取数 | `gridModel.getData()` | 含已删行（带 `_status` 字段，如 `'Insert'` / `'Delete'`） |
| 单元格事件 | `gridModel.on('afterCellValueChange', fn)` | 单元格值变化后触发（`args.rowIndex`、`args.cellName`、`args.value`、`args.oldValue`） |
| 提示弹窗 | `cb.utils.alert(msg, type)` | `type` 支持 `'error'` / `'warning'` / `'info'` / `'success'` |
| 按钮动作 | `btnSave` / `btnSavedDraft` / `btnSaveAndAdd` / `btnSaveAndSubmit` | 对应命令常见为默认保存 / `cmdSaveDraft` / `cmdSaveAndAdd` / `cmdSaveAndSubmit` |

---

## 2. 无干扰运行态诊断探针模板（ES5）

适用场景：需要确认多子表 `GridModel` 键名、参照字段实际属性、特征字段/多选参照空值与选中值形态、以及 `beforeSave` 是否被内置校验提前拦截。

> **安全机制**：
> - 日志同时写入 `console.log` 与屏外隐藏 `<textarea id="__yb_diag_log">`，普通用户无感知，自动化工具可用 `locator('#__yb_diag_log').inputValue()` 完整读取。
> - `beforeSave` 仅在指定文本字段（按实际单据替换 `vreason`/`vmemo`）包含 `__YB_DIAG_BLOCK__` 时返回 `false` 阻断保存，绝不误伤正常用户。
> - **取数完毕后务必整段替换为正式脚本并重新「保存并启用」。**

```javascript
(function () {
  var DIAG_LOGS = [];
  var BLOCK_MARKER = '__YB_DIAG_BLOCK__';
  var BLOCK_CHECK_FIELDS = ['vreason', 'vmemo']; // 按目标单据表头文本字段调整
  var FIELD_KEYWORDS = ['memoapply', 'busimemo', 'FK00']; // 按待排查字段关键字调整

  function safeStringify(obj) {
    try {
      var seen = [];
      return JSON.stringify(obj, function (key, value) {
        if (typeof value === 'function') return '[Function]';
        if (value && typeof value === 'object') {
          if (seen.indexOf(value) >= 0) return '[Circular]';
          seen.push(value);
        }
        return value;
      });
    } catch (e) {
      return '"[StringifyErr:' + String(e) + ']"';
    }
  }

  function writeLog(tag, data) {
    var line = '[DIAG] ' + tag + ': ' + safeStringify(data);
    DIAG_LOGS.push(line);
    try { console.log(line); } catch (e) {}
    try {
      var el = document.getElementById('__yb_diag_log');
      if (!el && document.body) {
        el = document.createElement('textarea');
        el.id = '__yb_diag_log';
        el.readOnly = true;
        el.setAttribute(
          'style',
          'position:fixed;left:-9999px;top:0;width:10px;height:10px;opacity:0;pointer-events:none;'
        );
        document.body.appendChild(el);
      }
      if (el) el.value = DIAG_LOGS.join('\n---DIAG_SEP---\n');
    } catch (e) {}
  }

  function matchesKeyword(name) {
    var s = String(name || '');
    for (var i = 0; i < FIELD_KEYWORDS.length; i++) {
      if (s.indexOf(FIELD_KEYWORDS[i]) >= 0) return true;
    }
    return false;
  }

  function hasDiagBlock(args) {
    for (var i = 0; i < BLOCK_CHECK_FIELDS.length; i++) {
      try {
        var f = viewModel.get && viewModel.get(BLOCK_CHECK_FIELDS[i]);
        var v = f && f.getValue && f.getValue();
        if (v && String(v).indexOf(BLOCK_MARKER) >= 0) return true;
      } catch (e) {}
    }
    try {
      if (args && args.data) {
        var raw = typeof args.data.data === 'string' ? args.data.data : safeStringify(args.data);
        if (raw && raw.indexOf(BLOCK_MARKER) >= 0) return true;
      }
    } catch (e) {}
    return false;
  }

  function dumpVM(tag) {
    try {
      var info = { tag: tag, href: window.location.href };
      try {
        var params = viewModel.getParams && viewModel.getParams();
        info.params = params
          ? { billNo: params.billNo, mode: params.mode, domainKey: params.domainKey }
          : null;
      } catch (e) {}

      var allData = null;
      try {
        allData = viewModel.getAllData && viewModel.getAllData();
        info.allDataKeys = allData ? Object.keys(allData) : [];
        info.arrayFields = {};
        if (allData) {
          Object.keys(allData).forEach(function (k) {
            if (Array.isArray(allData[k])) {
              info.arrayFields[k] = { len: allData[k].length, first: allData[k][0] || null };
            }
          });
        }
      } catch (e) {
        info.allDataErr = String(e);
      }

      if (typeof viewModel.getGridModels === 'function') {
        var gms = viewModel.getGridModels() || [];
        info.gridModels = gms.map(function (gm) {
          var colKeys = [];
          var data = [];
          var rows = [];
          try {
            var cols = gm.getColumns && gm.getColumns();
            if (cols && typeof cols === 'object') colKeys = Object.keys(cols);
          } catch (e) {}
          try { data = (gm.getData && gm.getData()) || []; } catch (e) {}
          try { rows = (gm.getRows && gm.getRows()) || []; } catch (e) {}
          return {
            name: gm.getName ? gm.getName() : null,
            childrenField: gm.getState ? gm.getState('childrenField') : null,
            cItemName: gm.getState ? gm.getState('cItemName') : null,
            matchedCols: colKeys.filter(matchesKeyword),
            colCount: colKeys.length,
            dataLen: data.length,
            rowsLen: rows.length,
            sampleRow: rows[0] || null
          };
        });
      }

      try {
        var defGm = viewModel.getGridModel && viewModel.getGridModel();
        if (defGm) {
          info.defaultGridModel = {
            name: defGm.getName ? defGm.getName() : null,
            childrenField: defGm.getState ? defGm.getState('childrenField') : null
          };
        }
      } catch (e) {}

      writeLog(tag, info);
    } catch (err) {
      writeLog(tag + '_ERR', String(err));
    }
  }

  var cellHooked = false;
  function tryHookCellChange() {
    if (cellHooked) return;
    try {
      var gms = viewModel.getGridModels && viewModel.getGridModels();
      if (!gms || !gms.length) return;
      cellHooked = true;
      gms.forEach(function (gm, idx) {
        if (!gm || !gm.on) return;
        gm.on('afterCellValueChange', function (args) {
          var cellName = args && args.cellName ? String(args.cellName) : '';
          if (!matchesKeyword(cellName)) return;
          var row = null;
          try { row = gm.getRow(args.rowIndex); } catch (e) {}
          writeLog('cellChange_gm' + idx + '_' + cellName, {
            gmName: gm.getName ? gm.getName() : null,
            rowIndex: args.rowIndex,
            cellName: cellName,
            value: args.value,
            oldValue: args.oldValue,
            row: row
          });
        });
      });
    } catch (e) {}
  }

  writeLog('loaded', { hasViewModel: typeof viewModel !== 'undefined', href: window.location.href });
  viewModel.on('afterLoadMeta', function () { dumpVM('afterLoadMeta'); tryHookCellChange(); });
  viewModel.on('afterMount', function () { dumpVM('afterMount'); tryHookCellChange(); });
  viewModel.on('afterLoadData', function () { dumpVM('afterLoadData'); tryHookCellChange(); });
  viewModel.on('beforeValidate', function () { writeLog('beforeValidate', { hasBlock: hasDiagBlock(null) }); });
  viewModel.on('beforeSave', function (args) {
    dumpVM('beforeSave');
    try {
      var p = {
        argsKeys: args ? Object.keys(args) : [],
        dataKeys: args && args.data && typeof args.data === 'object' ? Object.keys(args.data) : [],
        parsedData: null
      };
      if (args && args.data && typeof args.data.data === 'string') {
        try { p.parsedData = JSON.parse(args.data.data); } catch (e) { p.raw = args.data.data.slice(0, 2000); }
      } else if (args && args.data) {
        p.parsedData = args.data.data || args.data;
      }
      writeLog('beforeSaveArgs', p);
    } catch (e) {
      writeLog('beforeSaveArgs_ERR', String(e));
    }
    if (hasDiagBlock(args)) {
      writeLog('beforeSave_BLOCKED', true);
      cb.utils.alert('诊断拦截：已阻止本次保存', 'info');
      return false;
    }
  });
})();
```

---

## 3. 子表保存前条件必填（特征字段 / 多选参照）标准模板

以「当某行费用项目为业务招待费指定项时，特征组 `memoapplyBDcs` 下 `FK001`（客户多选参照）/ `FK002`（供应商多选参照）/ `FK003`（其他客商文本）至少填一项」为例：

```javascript
(function () {
  var GRID_KEY = 'MemoapplyBVO';          // 诊断确认的 childrenField
  var FEATURE_GROUP = 'memoapplyBDcs';    // 特征组对象字段名
  var TARGET_NAMES = [
    '业务招待费/餐饮费',
    '业务招待费/礼品费',
    '业务招待费/其他类'
  ];

  function hasValue(val) {
    if (val === null || val === undefined) return false;
    if (Array.isArray(val)) {
      for (var i = 0; i < val.length; i++) {
        if (hasValue(val[i])) return true;
      }
      return false;
    }
    if (typeof val === 'object') {
      return hasValue(val.id) || hasValue(val.value) || hasValue(val.name);
    }
    return String(val).trim() !== '';
  }

  function getFeatureValue(row, fieldCode) {
    var groupObj = row && row[FEATURE_GROUP];
    if (
      groupObj &&
      typeof groupObj === 'object' &&
      Object.prototype.hasOwnProperty.call(groupObj, fieldCode) &&
      groupObj[fieldCode] !== undefined
    ) {
      return groupObj[fieldCode];
    }
    return row ? row[FEATURE_GROUP + '__' + fieldCode] : undefined;
  }

  function isTargetRow(row) {
    var name = row && row.pk_busimemo_name;
    return typeof name === 'string' && TARGET_NAMES.indexOf(name.trim()) >= 0;
  }

  viewModel.on('beforeSave', function () {
    var gridModel = viewModel.getGridModel(GRID_KEY);
    if (!gridModel) return;

    var rows = gridModel.getRows() || [];
    var invalidRows = [];

    for (var i = 0; i < rows.length; i++) {
      var row = rows[i];
      if (!row || row._status === 'Delete') continue;
      if (!isTargetRow(row)) continue;

      var ok =
        hasValue(getFeatureValue(row, 'FK001')) ||
        hasValue(getFeatureValue(row, 'FK002')) ||
        hasValue(getFeatureValue(row, 'FK003'));

      if (!ok) invalidRows.push(i + 1);
    }

    if (invalidRows.length > 0) {
      cb.utils.alert(
        '第 ' +
          invalidRows.join('、') +
          ' 行费用项目为业务招待费，【客户（可多选）】【供应商（可多选）】【其他客商】至少填写一项！',
        'error'
      );
      return false;
    }
  });
})();
```

### 3.2 标准单据只读/禁用字段解锁（隐藏控制字段 + 浏览态守卫 + 防覆盖）

**“字段不可编辑”四层只读排查顺序**（由浅入深，避免盲写脚本）：
1. **已有扩展脚本 / 设计器动作**：核查 `funcScript` 与字段「动作」页签，排除既有自定义控制。
2. **模板属性 `bCanModify`**：在单据设计器确认目标字段的「允许修改」是否开启。
3. **同表隐藏控制字段 + 单据转换规则映射**：若模板本身 `bCanModify=true`，检查周边是否存在隐藏控制复选框（如销售发票 `*发票类型` `bdInvoiceTypeName` 左侧隐藏的 `modifyInvoiceType` `发票类型可改`，默认 `false`、`visible=false`），并在「单据转换规则」核查上游源单是否带入了 `0`/`false`。
4. **系统预置规则是否可外层覆盖**：若对应转换规则为 `isSys: true`（如 `salesout_saleinvoicelist`），确认 `modifyInvoiceType` 是否仅出现在只读「查看全部」视图而不在外层可编辑下拉中；**不可直接改时切勿擅自复制规则改动生产业务流**，改在目标单据 `funcScript` 解锁。

**标准 ES5 + IIFE 解锁模板**（以销售发票 `voucher_saleinvoice` 解除 `*发票类型` `bdInvoiceTypeName` 只读为例）：

```javascript
(function () {
  function isEditableMode(explicitMode) {
    var mode = explicitMode;
    if (!mode) {
      try {
        var params = viewModel.getParams && viewModel.getParams();
        mode = params && params.mode;
      } catch (e) {}
    }
    if (mode === 'browse') return false;
    return mode === 'add' || mode === 'edit';
  }

  function applyUnlock(explicitMode) {
    if (!isEditableMode(explicitMode)) return;

    try {
      var modifyModel = viewModel.get && viewModel.get('modifyInvoiceType');
      if (modifyModel && typeof modifyModel.setValue === 'function') {
        var curVal = modifyModel.getValue && modifyModel.getValue();
        if (!curVal) {
          modifyModel.setValue(true);
        }
      }
    } catch (e) {}

    try {
      var invTypeModel = viewModel.get && viewModel.get('bdInvoiceTypeName');
      if (!invTypeModel) return;
      if (typeof invTypeModel.setReadOnly === 'function') {
        invTypeModel.setReadOnly(false);
      }
      if (typeof invTypeModel.setDisabled === 'function') {
        invTypeModel.setDisabled(false);
      }
      if (typeof invTypeModel.setState === 'function') {
        invTypeModel.setState('readOnly', false);
        invTypeModel.setState('disabled', false);
        invTypeModel.setState('bCanModify', true);
      }
    } catch (e) {}
  }

  function scheduleUnlock(explicitMode) {
    applyUnlock(explicitMode);
    setTimeout(function () { applyUnlock(explicitMode); }, 0);
    setTimeout(function () { applyUnlock(explicitMode); }, 200);
    setTimeout(function () { applyUnlock(explicitMode); }, 600);
  }

  viewModel.on('afterLoadData', function () {
    scheduleUnlock();
  });

  viewModel.on('afterMount', function () {
    scheduleUnlock();
  });

  viewModel.on('modeChange', function (mode) {
    var m = typeof mode === 'string' ? mode : (mode && mode.mode);
    if (m === 'add' || m === 'edit') {
      scheduleUnlock(m);
    }
  });
})();
```

> **双场景零脏数据验收要求**：
> 1. **受限源单下推不落库验证**：用控制字段为 `0`/`false` 的真实上游单据下推，确认目标字段去掉 `readonly`/`refer-real-readonly`、参照弹窗可正常打开且改选无报错/无自动还原/无再次置灰，最后取消放弃（0 次保存 POST）。
> 2. **已审单据浏览态防误解锁验证**：打开已保存/已审核单据进入 `browse` 态，确认目标字段仍保持静态只读文本。

---

## 4. 实测高频避坑清单

1. **容器编码 ≠ `getGridModel` 入参**：设计器属性面板里的表格容器编码（如 `znbzbx_memoapply_body_page_base_data`）不可直接传给 `viewModel.getGridModel(...)`，应使用 `实体清单` 中的关联子表名 / 诊断输出的 `childrenField`（如 `MemoapplyBVO`）。
2. **多选参照在事件与行对象中形态不同**：`afterCellValueChange` 的 `args.value` 是完整参照对象数组、清空时为 `[]`；而 `gridModel.getRows()` / `beforeSaveArgs` 中是 ID 字符串数组、清空时为 `null`。判空务必统一处理 `null` / `undefined` / `[]` / 对象 / 空白字符串。
3. **特征字段同时有嵌套键和扁平键**：设计器 `编码` 显示 `memoapplyBDcs__FK001`、`关联字段名称` 显示 `memoapplyBDcs.FK001`。运行态**优先读 `row.memoapplyBDcs.FK001`**（只要属性存在且非 `undefined`），以免清空为 `null` 后误回退到陈旧扁平键；未触碰过的行可能只有 `memoapplyBDcs: {}`，此时回退扁平键兼容编辑态异常加载结构。
4. **参照字段不一定带 `*_code`**：如通用申请单子表的费用项目行对象仅带 `pk_busimemo`（ID）与 `pk_busimemo_name`（显示名），若未核实直接写 `row.pk_busimemo_code` 会永远判断为空。
5. **编辑态不要依赖 `args.data.data` 做全表校验**：`beforeSave` 参数 `args.data.data` 在编辑已有单据时可能仅包含脏数据行；校验所有明细行请用 `gridModel.getRows()` 并跳过 `_status === 'Delete'`。
6. **`[Circular]` 只是序列化假象**：诊断时若同一 JSON 中同时打印 `allData.MemoapplyBVO` 与 `gridModel.getRows()`，共享引用的 `memoapplyBDcs` 对象和数组在第二次出现时会被 `safeStringify` 标为 `[Circular]`，并不表示运行态字段缺失。
7. **设计器输入焦点误删字段**：在单据设计器中打开 `参照配置` 弹窗或选中画布字段时，直接向左侧 `层级` 搜索框填文本/回车可能误删选中列。每次操作完设计器都应核查 `保存` 按钮是否保持置灰，必要时立即撤销还原。
8. **保存并启用**：`funcScript` 中仅点击 `保存` 不会在预览页/运行态生效，必须点击 **`保存并启用`** 并刷新预览页签再验证。
9. **文档页只读抓取提示**：若用友开发者社区文档页（`community.yonyou.com/kb/detail/...`）因微前端/封闭容器导致 DOM `innerText` 为空，可直接查阅同域名下的 MDF 文档页（`docs-mdf`）或通过截图核对示例代码。
10. **标准参照只读需组合 `setReadOnly` + `setDisabled` + `setState` 并防回调覆盖**：标准产品前端将参照字段锁为只读时，运行态 DOM 常表现为 `readonly=""` + `refer-real-readonly`（而 `disabled` 为 `null`），单调 `setDisabled(false)` 可能无效；需组合调用 `setReadOnly(false)`、`setDisabled(false)` 及 `setState('readOnly'/'disabled'/'bCanModify', ...)`，并通过多拍 `setTimeout`（`0 / 200 / 600ms`）防止标准 `afterLoadData` 回调晚于扩展脚本再次置灰。
11. **解锁脚本必须做 `browse` 浏览态守卫**：必须显式排除 `mode === 'browse'`，仅对 `add` / `edit` 生效，且验收时需实测已审核单据浏览态未被误解锁。
12. **系统预置单据转换规则（`isSys: true`）锁定行无法在外层强行覆盖**：如销售出库转销售发票规则 `salesout_saleinvoicelist` 的 `modifyInvoiceType` 仅在纯只读「查看全部」视图中可见，外层「新建」目标字段下拉仅开放允许自定义的字段白名单（搜索显示 `暂无内容`）；切勿擅自复制规则改动生产业务流，优先改用目标单据前端脚本解锁。
13. **移动端列表（`YSListView` / `GridModel`）虚拟字段赋值避坑**：
    - 移动端列表在设计器新增的未绑定 `文本框`（`virtualField: true`）同时存在 `cItemName`（如 `dctl...`）与 `cFieldName`（如 `item...`），运行态 DOM 按 `data-itemname="dctl..."` 取值；
    - `gm.setDataSource(nextRows)` 会静默剥离未映射的虚拟属性（导致卡片始终显示 `--`），**正确做法**是使用原生 `gm.updateRow(idx, patch)` + `gm.setCellValue(idx, field, val, false)`（同时写入 `dctl*` 与 `item*`，数值 `0` 转字符串 `'0'`），循环后调用 `gm.triggerBatchRender()` 刷新卡片；
    - PC 与移动端 `voucher_orderlist` 共享同一前端脚本（如 `voucher_orderlist_invokeFeScript_*`），可通过 `terminalType === '3'` 或 `gm.getColumns()` 是否含移动端 `dctl*` 列精准分流。
14. **交易类型专属移动端详情模板位置与脚本防中断**：
    - YonBuilder `页面建模` 仅展示基础扩展模板；交易类型专属的移动端详情模板（如 `移动_内外贸销售（使用）`）托管在 **`UI模板`**（`listTenantTemplates`），点击列表卡片时按 `billmeta/getTplId` 动态路由；
    - 若目标页面存在既有 `afterLoadData` 异常脚本（如 `getHpaExtCodeRegister` 报 `ReferenceError`），前端取数逻辑应同时挂载 `afterLoadData` 与 `afterMount` 延时触发并按单据键去重，确保不被前序异常中断；
    - 多模板共用同一前端脚本（如 `voucher_order_invokeFeScript_*`）时，在隔离 IIFE 中枚举各移动端模板表头 `item*`/`dctl*` 编码，找不到控件立即 `return`，避免影响 PC 详情页。
15. **设计器「预览」(`designPreview=true`) 不执行扩展前端脚本**：部分标准单据（如生产订单 `po_production_order`）在设计器点击「预览」打开的 `designPreview=true` 页面中不会加载并执行 `funcScript`（诊断元素 `#__yb_diag_log` 不存在）；实测验证时需直接打开**去掉 `designPreview=true` 的运行态路由**（如 `/mdf-node/meta/Voucher/<billNo>/add?domainKey=...&busiObj=...&tplid=...&serviceCode=...&locale=zh_CN`）。
16. **特征字段「手动编辑」与「公式重算」触发的 `cellName` 不同**：在 `afterCellValueChange` 中，手动编辑子表特征字段（如 `orderProduct` 的 `productDefineDts__DCZL` / `productDefineDts__SCTS`）会依次触发 `cellName: "productDefineDts"` 和叶子事件（`cellName: "DCZL"` / `"SCTS"`）；但当 **YonBuilder 公式重算** 更新该特征字段时（例如由材料子表 `orderMaterial` 汇总重算产品 `DCZL`），**只会触发对象级事件 `cellName: "productDefineDts"`**（通过比对 `args.value.<CODE>` 与 `args.oldValue.<CODE>` 识别变更），不会触发叶子字段事件；且 `afterUpdateRow` 不会触发。
17. **双向数值联动防回漂与防异步回写**：将「正算/反算」公式（如 `SCTS = quantity / DCZL`、`quantity = SCTS * DCZL`）迁至前端脚本时，需同时做好三层防护：① **清空原特征公式并停用冲突交互规则**（改动前先本地备份）；② **同步锁 `isUpdating`** + **按行预期值防回声 `suppressMap[rowIndex]`**（写入正算结果 `2.381` 后屏蔽同值 `SCTS` 回声，防止 `2.381 × 42 = 100.002` 回漂；写入反算结果 `105` 后短窗口屏蔽同值 `quantity` 回声，防止异步 BOM 重算覆盖，同时允许用户手动输入其他值立即解除抑制）；③ **数值相等判断（`Math.abs(a - b) < 1e-6`）与除零防护（`dczl > 0`）**，并实测 `gridModel.setCellValue(rowIndex, '<group>__<CODE>', val, true)` 即可同步更新可见 UI 并级联下游公式。
18. **UI模板表体 `sum(childs, ...)` 跨行分摊局限与前端脚本接管**：在 UI模板高级设计器中，若表体字段公式直接调用 `sum(childs, "childs.qty")` 做按比例分摊，当仅修改某一行 `qty` 时，MDF 前端仅把当前脏行发给 `/bill/executeFormulaCalculate`，导致服务端 `sum` 只汇总该单行且其余行不重算；此类跨行比例分摊（如运费/保费按数量分摊）应改为扩展单据**前端脚本**实现，并彻底清空原 UI模板公式防止覆盖。
19. **表体数量/单价变更的 `/bill/check` 异步回写竞争**：编辑标准表体 `qty`/`subQty`/`oriTaxUnitPrice` 时，前端脚本若仅在 `afterCellValueChange` 后短延迟（如 `80ms`）写入特征字段，标准异步 `/bill/check`（约 `150~400ms` 返回）可能用触发前的行快照将**当前编辑行**的特征值覆写回旧值（而其他行保持新值）；需同时监听 `viewModel.on('afterCheck', ...)` 并配合幂等判等（`sameNum`）的二段延时兜底（如 `450ms`、`1000ms`），并在 `beforeSave` 中做最终同步校验与 `args.data.data` 兜底对齐。
20. **审批流字段权限漏项导致嵌套子视图复选框锁死（`pc_productapply` `detail!businessAttribute` 典型案）**：
    - `物料申请单`（`pc_productapply`）内嵌 `物料档案`（`pc_product`）作为 `subViewModel`，审批流字段权限接口（`activity/authority`）返回 `activityContentJson.mainTable` 后，原厂 `handleFileds` 将 `applyProductId.productDetail.<X>` 映射为 `detail!<X>` 并交由 `cb.utils.processWorkflow(subVM, ...)`（`parseViewModelNew`）执行；
    - 但原厂业务对象仅暴露了 4 个拆分布尔字段（`businessAttributePurchase`/`Sale`/`SelfCreate`/`OutSourcing`），**遗漏了组合 `CheckboxEnum` 字段 `applyProductId.productDetail.businessAttribute`**（对比 `saleChannel` 同时暴露了组合与拆分字段），导致 `parseViewModelNew` 将 `detail!businessAttribute` 置为 `bCanModify=false`、`disabled=true`；
    - **核心坑点**：`BaseModel.prototype.setDisabled(false)` 内部执行 `!1 === this._get_data("bCanModify") && (e = !0)`，若不先执行 `model.setState('bCanModify', true)`，即使进入编辑态调用 `subVM.setDisabled(false)` 也会被强制锁回 `disabled=true`；
    - **合规修复模式**：在 `pc_productapply` 前端脚本监听 `afterWorkflowCallback`（及 `afterLoadSubViewModel`/`afterBusinessWorkflow`/`afterEdit`、`subVM` 的 `afterProcessWorkflow`/`afterEdit`/`modeChange`），按 4 个官方拆分权限汇总并补写 `detail!businessAttribute` 权限回 `mainTable`，同步恢复 `bCanModify=true` + `setDisabled(false)`（浏览态保持 `readOnly=true`），并对未授权的单项通过 `dataSource[i].disabled = true` 逐项置灰，严格遵循节点权限。
