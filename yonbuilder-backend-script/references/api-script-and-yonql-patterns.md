# YonBuilder 后端 `api脚本` 与跨领域 YonQL 参考手册

本文档提供用友 YonSuite / BIP（YS / U8C3.0）扩展应用中 **后端 `api脚本`（`AbstractAPIHandler`）** 与 **跨领域 `cb.rest.invokeFunction` 联调** 的生产级模板、YonQL 正误对照与实测排坑清单。

---

## 1. 标准 `AbstractAPIHandler` 模板（严格首尾 3 行）

> **模板红线（`010-503-130500`）**：前三行与后三行禁止改动，**也禁止在首尾三行之间插入空行**，否则 `保存并启用` 会被平台直接拒绝。

以「跨领域查询最新已审核生效单据价格与税率」为例（字段名按实际目标实体调整）：

```javascript
let AbstractAPIHandler = require('AbstractAPIHandler');
class MyAPIHandler extends AbstractAPIHandler {
  execute(request) {
    function cleanId(val) {
      if (val === null || val === undefined) return '';
      return String(val).trim().replace(/[^A-Za-z0-9_-]/g, '');
    }

    let req = request || {};
    let agentId = cleanId(req.agentId);
    let productId = cleanId(req.productId);
    let salesOrgId = cleanId(req.salesOrgId);
    let currency = cleanId(req.currency);
    let skuId = cleanId(req.skuId);

    if (!agentId || !productId || !salesOrgId || !currency) {
      return { found: false, reason: 'missing_params' };
    }

    let sql =
      'select ' +
      'id as quoteId, ' +
      'code as quoteCode, ' +
      'vouchdate as vouchdate, ' +
      'auditTime as auditTime, ' +
      'createTime as createTime, ' +
      'currency as currency, ' +
      'b.productId as productId, ' +
      'b.skuId as skuId, ' +
      'b.oriTaxUnitPrice as oriTaxUnitPrice, ' +
      'b.oriUnitPrice as oriUnitPrice, ' +
      'b.taxRate as taxRate, ' +
      'b.taxcCodeId as taxcCodeId ' +
      'from quote.quotation.SalesQuotation ' +
      'inner join quote.quotation.SalesQuotationDetail b on id = b.quotationId ' +
      "where agentId = '" + agentId + "' " +
      "and b.productId = '" + productId + "' " +
      "and salesOrgId = '" + salesOrgId + "' " +
      "and currency = '" + currency + "' " +
      'and verifystate = 2 ' +
      "and quoteStatus = '5' " +
      'order by vouchdate desc, auditTime desc, createTime desc, id desc ' +
      'limit 20';

    let rows = ObjectStore.queryByYonQL(sql, 'quote');
    if (!rows || rows.length === 0) {
      return { found: false };
    }

    let latestQuoteId = String(rows[0].quoteId);
    let sameQuoteRows = [];
    for (let i = 0; i < rows.length; i++) {
      if (String(rows[i].quoteId) === latestQuoteId) {
        sameQuoteRows.push(rows[i]);
      }
    }

    let best = sameQuoteRows[0];
    if (skuId) {
      for (let j = 0; j < sameQuoteRows.length; j++) {
        if (sameQuoteRows[j].skuId && String(sameQuoteRows[j].skuId) === skuId) {
          best = sameQuoteRows[j];
          break;
        }
      }
    }

    let rawPrice = best.oriTaxUnitPrice;
    if (rawPrice === null || rawPrice === undefined || rawPrice === '' || isNaN(Number(rawPrice))) {
      return { found: false, reason: 'empty_price', quoteCode: best.quoteCode };
    }

    let taxIdVal = best.taxcCodeId !== undefined && best.taxcCodeId !== null ? String(best.taxcCodeId) : '';
    return {
      found: true,
      oriTaxUnitPrice: Number(rawPrice),
      oriUnitPrice: best.oriUnitPrice !== undefined ? best.oriUnitPrice : null,
      taxRate: best.taxRate !== undefined ? best.taxRate : null,
      taxId: taxIdVal,
      quoteCode: best.quoteCode || '',
      quoteId: latestQuoteId,
      vouchdate: best.vouchdate || ''
    };
  }
}
exports({ entryPoint: MyAPIHandler });
```

---

## 2. 跨领域 `YonQL` 正误对照与常用 `domainKey` 速查

### 2.1 主表别名正误对照

| 写法 | 示例 | 运行结果 |
| :--- | :--- | :--- |
| **错误（主表带别名 `a`）** | `select a.id from quote.quotation.SalesQuotation a inner join quote.quotation.SalesQuotationDetail b on a.id = b.quotationId where a.agentId = '...'` | 报错 `000-019-000008`：`Property [a] was not found on entity [quote.quotation.SalesQuotation]` |
| **正确（主表无别名，子表带 `b`）** | `select id as quoteId, b.oriTaxUnitPrice as oriTaxUnitPrice from quote.quotation.SalesQuotation inner join quote.quotation.SalesQuotationDetail b on id = b.quotationId where agentId = '...' limit 20` | 正常解析为 `joins: [{"name":"b","join":"id = b.quotationId",...}]`、`pager: {"pageIndex":0,"pageSize":20}` |

### 2.2 常用跨领域 `domainKey` 与实体 URI 速查

| 业务对象 | `domainKey` | 主 / 子实体 URI | 实测关键字段与避坑 |
| :--- | :--- | :--- | :--- |
| **销售报价单** | `'quote'` | `quote.quotation.SalesQuotation`<br>`quote.quotation.SalesQuotationDetail` | 关联键 `id = b.quotationId`；审核已生效：`verifystate = 2` 且 `quoteStatus = '5'`；币种 `currency` 为档案 ID；**税率档案 ID 字段为 `taxcCodeId`（双 `c`）**，无 `taxId`；税率数值 `taxRate` |
| **销售订单** | `'udinghuo'` | `voucher.order.Order`<br>`voucher.order.OrderDetail` | 明细网格 `orderDetails`；表头币种 `orderPrices!currency`（档案 ID）；选物料实际触发列常见为 `realProductCode`（`skuId` 异步回填）；可见 `* 税率` 列编码 `taxRate`（`refer`），关联字段 `taxId`（参照 `yonbip-fi-taxpubdoc.RefTable_839443ba26`，回显 `ntaxrate`） |
| **行政组织 / 部门** | `'ucf-org-center'` | `bd.adminOrg.AdminOrgVO` | 常用列 `id, level, parent, path, principal, branchleader`（加 `enable = 1`） |
| **员工档案** | `'ucf-staff-center'` | `bd.staff.Staff` / `bd.staff.StaffNew` | 常用列 `id, user_id, dept_id` |
| **计划订单（MRP/MPS/LRP）** | `'requirementsplanning'` | `mr.planworkbench.PlanOrder` | 三类计划共用同一实体（按 `planType` 区分）；溯源销售订单字段：`firstsource = 'SCMSA.voucher_order'`、`firstSourceDocId`（主表ID）、`firstsourceautoid`（行ID）、`firstupcode`（订单号）、`firstSourceDocLineNo`（行号） |
| **生产订单** | `'productionorder'` | `po.order.Order`<br>`po.order.OrderProduct` | 关联键 `id = b.orderId`；表头 `status >= 5`（实测 `5=已开工`，`6/7=已完工/已关闭`）；子表溯源销售订单字段：`b.firstsource = 'SCMSA.voucher_order'`、`b.firstsourceid`、`b.firstsourceautoid`、`b.firstupcode`、`b.firstlineno` |
| **产品入库** | `'ustock'` | `st.storeprorecord.StoreProRecord`<br>`st.storeprorecord.StoreProRecords` | 关联键 `id = b.mainid`；主数量 `b.qty`；溯源销售订单字段：`b.firstsource = 'SCMSA.voucher_order'`、`b.firstsourceautoid`、`b.firstupcode`、`b.firstuplineno`（⚠️ 子表不按 `firstsourceid` 聚合，若后端同时返回 `orderMap[orderId]` 与 `orderMap[orderCode]`，需先从计划/生产单记录 `oid -> ocode` 映射再合并） |

### 2.3 `cb.rest.invokeFunction` 跨领域调用路径约定

- 调用标识格式：`<appCode>.<folderCode>.<scriptName>`
  - 示例：`SCMSA`（销售管理 · 扩）下 `后端自定义函数` → `设计器函数`（`backDesignerFunction`）→ `getLatestQuotePrice`：
    **`SCMSA.backDesignerFunction.getLatestQuotePrice`**
- 实际路由地址：`POST /yonbip-scm-scmsa/web/function/invoke/SCMSA.backDesignerFunction.getLatestQuotePrice?terminalType=1...`
- 推荐 `options`：`{ async: true, diworkCode: viewModel.getDiworkCode() }`（从 `viewModel.getDiworkCode()` 动态取数，不硬编码）。

---

## 3. 前端防抖 + 空税率同步 + 联动回填模板（ES5）

适用场景：标准单据明细行选物料后异步调用后端 `api脚本`，**仅当行税率为空（不含 `0`）时同步税率**，再回填含税成交价并触发平台标准价税联动重算。

```javascript
(function () {
  var GRID_KEY = 'orderDetails';
  var API_CODE = 'SCMSA.backDesignerFunction.getLatestQuotePrice';
  var TRIGGER_CELLS = {
    realProductCode: true,
    productId: true,
    productCode: true,
    productName: true,
    skuId: true,
    skuCode: true,
    skuName: true
  };
  var DEBOUNCE_MS = 350;
  var TAX_SETTLE_MS = 120;

  var hooked = false;
  var timers = {};
  var seqMap = {};
  var seqCounter = 0;

  function toStr(val) {
    if (val === null || val === undefined) return '';
    if (typeof val === 'object') {
      if (val.id !== undefined && val.id !== null) return String(val.id).trim();
      if (val.value !== undefined && val.value !== null) return String(val.value).trim();
      return '';
    }
    return String(val).trim();
  }

  function isEmptyTax(val) {
    if (val === null || val === undefined) return true;
    if (typeof val === 'object') return isEmptyTax(val.id) && isEmptyTax(val.value);
    return String(val).trim() === ''; // 0 / '0' 视为已有税率，不覆盖
  }

  function getHeaderValue(fieldKey) {
    try {
      var model = viewModel.get && viewModel.get(fieldKey);
      return model && model.getValue ? toStr(model.getValue()) : '';
    } catch (e) {
      return '';
    }
  }

  function getRowKey(row, fallbackIdx) {
    if (row && row._id !== undefined && row._id !== null && String(row._id) !== '') return 'rid:' + String(row._id);
    if (row && row.id !== undefined && row.id !== null && String(row.id) !== '') return 'id:' + String(row.id);
    return 'idx:' + String(fallbackIdx);
  }

  function resolveRowIndex(gridModel, rowKey, fallbackIdx) {
    if (rowKey && rowKey.indexOf('idx:') !== 0) {
      var rows = (gridModel.getRows && gridModel.getRows()) || [];
      for (var i = 0; i < rows.length; i++) {
        if (getRowKey(rows[i], i) === rowKey) return i;
      }
      return -1;
    }
    return fallbackIdx;
  }

  function isEditableMode() {
    try {
      var params = viewModel.getParams && viewModel.getParams();
      if (params && params.mode === 'browse') return false;
    } catch (e) {}
    return true;
  }

  function getInvokeOptions() {
    var opts = { async: true };
    try {
      if (typeof viewModel.getDiworkCode === 'function') {
        var dc = viewModel.getDiworkCode();
        if (dc) opts.diworkCode = dc;
      }
    } catch (e) {}
    return opts;
  }

  function applyPrice(gridModel, rowKey, fallbackIdx, mySeq, agentId, salesOrgId, currency, productId, skuId, price, wroteTax) {
    if (seqMap[rowKey] !== mySeq || !isEditableMode()) return;
    if (
      getHeaderValue('agentId') !== agentId ||
      getHeaderValue('salesOrgId') !== salesOrgId ||
      getHeaderValue('orderPrices!currency') !== currency
    ) return;

    var liveIdx = resolveRowIndex(gridModel, rowKey, fallbackIdx);
    if (liveIdx < 0) return;

    var liveRow = null;
    try { liveRow = gridModel.getRow(liveIdx); } catch (e) {}
    if (!liveRow || liveRow._status === 'Delete') return;
    if (toStr(liveRow.productId) !== productId) return;
    if (skuId && toStr(liveRow.skuId) && toStr(liveRow.skuId) !== skuId) return;

    var curPrice = liveRow.oriTaxUnitPrice;
    if (!wroteTax && curPrice !== null && curPrice !== undefined && curPrice !== '' && Number(curPrice) === price) return;

    try { gridModel.setCellValue(liveIdx, 'oriTaxUnitPrice', price, true); } catch (e) {}
  }

  function scheduleQuoteLookup(gridModel, rowIndex) {
    if (!isEditableMode() || typeof rowIndex !== 'number' || rowIndex < 0) return;

    var initialRow = null;
    try { initialRow = gridModel.getRow(rowIndex); } catch (e) {}
    var rowKey = getRowKey(initialRow, rowIndex);

    if (timers[rowKey]) { clearTimeout(timers[rowKey]); timers[rowKey] = null; }
    var mySeq = ++seqCounter;
    seqMap[rowKey] = mySeq;

    timers[rowKey] = setTimeout(function () {
      timers[rowKey] = null;
      if (seqMap[rowKey] !== mySeq || !isEditableMode()) return;

      var targetIdx = resolveRowIndex(gridModel, rowKey, rowIndex);
      if (targetIdx < 0) return;

      var row = null;
      try { row = gridModel.getRow(targetIdx); } catch (e) {}
      if (!row || row._status === 'Delete') return;

      var agentId = getHeaderValue('agentId');
      var salesOrgId = getHeaderValue('salesOrgId');
      var currency = getHeaderValue('orderPrices!currency');
      var productId = toStr(row.productId);
      var skuId = toStr(row.skuId);
      if (!agentId || !salesOrgId || !currency || !productId) return;

      try {
        cb.rest.invokeFunction(
          API_CODE,
          { agentId: agentId, productId: productId, salesOrgId: salesOrgId, currency: currency, skuId: skuId },
          function (err, res) {
            if (err || !res || !res.found || seqMap[rowKey] !== mySeq || !isEditableMode()) return;

            var price = Number(res.oriTaxUnitPrice);
            if (isNaN(price) || !isFinite(price)) return;
            if (
              getHeaderValue('agentId') !== agentId ||
              getHeaderValue('salesOrgId') !== salesOrgId ||
              getHeaderValue('orderPrices!currency') !== currency
            ) return;

            var liveIdx = resolveRowIndex(gridModel, rowKey, targetIdx);
            if (liveIdx < 0) return;

            var liveRow = null;
            try { liveRow = gridModel.getRow(liveIdx); } catch (e) {}
            if (!liveRow || liveRow._status === 'Delete') return;
            if (toStr(liveRow.productId) !== productId) return;
            if (skuId && toStr(liveRow.skuId) && toStr(liveRow.skuId) !== skuId) return;

            var wroteTax = false;
            if (isEmptyTax(liveRow.taxId) && isEmptyTax(liveRow.taxRate)) {
              var taxId = toStr(res.taxId);
              var hasTaxRate = res.taxRate !== null && res.taxRate !== undefined && res.taxRate !== '' && !isNaN(Number(res.taxRate)) && isFinite(Number(res.taxRate));
              if (taxId) {
                try { gridModel.setCellValue(liveIdx, 'taxId', taxId, true); wroteTax = true; } catch (e) {}
              }
              if (hasTaxRate) {
                try { gridModel.setCellValue(liveIdx, 'taxRate', Number(res.taxRate), true); wroteTax = true; } catch (e) {}
              }
            }

            if (wroteTax) {
              setTimeout(function () {
                applyPrice(gridModel, rowKey, liveIdx, mySeq, agentId, salesOrgId, currency, productId, skuId, price, true);
              }, TAX_SETTLE_MS);
            } else {
              applyPrice(gridModel, rowKey, liveIdx, mySeq, agentId, salesOrgId, currency, productId, skuId, price, false);
            }
          },
          viewModel,
          getInvokeOptions()
        );
      } catch (e) {}
    }, DEBOUNCE_MS);
  }

  function hookGrid() {
    if (hooked) return;
    var gridModel = null;
    try { gridModel = viewModel.getGridModel(GRID_KEY); } catch (e) {}
    if (!gridModel || typeof gridModel.on !== 'function') return;
    hooked = true;

    gridModel.on('afterCellValueChange', function (args) {
      if (!args || typeof args.rowIndex !== 'number' || args.rowIndex < 0) return;
      var cellName = args.cellName ? String(args.cellName) : '';
      if (!TRIGGER_CELLS[cellName]) return;
      scheduleQuoteLookup(gridModel, args.rowIndex);
    });
    gridModel.on('afterInsertRow', function (args) {
      if (!args || typeof args.index !== 'number' || args.index < 0) return;
      if (args.row && toStr(args.row.productId)) scheduleQuoteLookup(gridModel, args.index);
    });
  }

  viewModel.on('afterLoadMeta', hookGrid);
  viewModel.on('afterMount', hookGrid);
  viewModel.on('afterLoadData', hookGrid);
})();
```

---

## 4. `智能诊断` 6 条规则与高频排坑清单

### 4.1 后端脚本 `智能诊断` 必查 6 规则
1. 规则 1：YonQL 禁止 `select *`
2. 规则 2：禁止使用 `param.requestData`
3. 规则 3：禁止循环内远程调用
4. 规则 4：禁止循环内执行写操作
5. 规则 5：禁止循环内执行后端脚本
6. 规则 6：禁止循环内查询

### 4.2 高频实测排坑表

| 现象 / 报错 | 根因 | 标准解法 |
| :--- | :--- | :--- |
| `010-503-130500`：`禁止修改脚本模板前后三行` | 在前 3 行（`require`/`class`/`execute`）或后 3 行（`}`/`}`/`exports`）之间插入了空行或改写了签名 | 严格恢复模板原始首尾 3 行，无多余空行 |
| `000-019-000008`：`Property [a] was not found on entity [...]` | YonQL 主表加了别名 `a` 并写 `a.xxx` | 删除主表别名，主表字段裸写，仅 `join` 子表使用别名（如 `b`） |
| 编辑器里找不到「运行 / 调试」按钮 | `api脚本` 设计器不提供内置调试面板 | **`保存并启用`** 后从页面预览或正式页触发，结合浏览器 Network 与脚本编辑器 **`日志`** 抽屉（含完整 `querySchema`）排查 |
| 仅 `保存` 后前端调用无反应或跑旧版本 | 未启用版本 | 必须点击 **`保存并启用`**，确认版本列表状态更新 |
| 销售报价单与销售订单税率档案对不上 | 报价单字段拼写为 **`taxcCodeId`**（双 `c`），订单为 **`taxId`** | 先调 `/bill/detail` 核对真实字段名，查报价单用 `b.taxcCodeId`，回填订单用 `taxId` + `taxRate` |
| 回填含税价后无税价/税额未重算或 `0%` 被覆盖 | 误用 `updateRow` 跳过规则，或用 `!row.taxRate` 误判 `0` 为空 | 用 `setCellValue(..., true)` 触发联动；税率判空仅认 `null`/`undefined`/`''`；补齐税率后顺延 `120ms` 再写入 `oriTaxUnitPrice` |
| 设计器预览正常，需确保正式菜单生效 | 绑定新脚本后单据设计器可能处于 `未保存` 状态 | 核实撤销/重做按钮均置灰后点击设计器 **`保存`**，并在**正式业务菜单（非 `designPreview=true`）**复测 |
