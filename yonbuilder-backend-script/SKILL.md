---
name: yonbuilder-backend-script
description: >-
  Use this skill when writing, debugging, enabling, or verifying YonBuilder
  backend API scripts (`api脚本` / `AbstractAPIHandler`) in Yonyou BIP / YonSuite
  (YS / U8C3.0) — including the strict 3-line template guard (`010-503-130500`),
  cross-domain `ObjectStore.queryByYonQL` queries (no main-table alias, inner
  join, `limit` pagination, ID sanitization), `智能诊断` 6-rule checks,
  cross-domain frontend `cb.rest.invokeFunction` calling (`<appCode>.<folderCode>.<scriptName>`,
  e.g. `SCMSA.backDesignerFunction.*`), server-side log debugging, and safe
  live-menu verification without touching existing production scripts.
---

# YonBuilder（YS / U8C3.0）后端 `api脚本` 开发与跨领域联调规范

本技能用于规范用友 YonSuite / BIP（YonBuilder）扩展应用与自建应用中的 **后端 `api脚本`（`AbstractAPIHandler`）** 开发、跨领域 `YonQL` 查询、前端 `cb.rest.invokeFunction` 联调、日志排错与安全上线流程。

> **详细参考（按需读取）**：
> - 完整生产级 `AbstractAPIHandler` 模板、YonQL 正误对照表、常用 `domainKey`/实体 URI 速查、前端防抖联动与税率空值同步模板、`智能诊断` 与高频排坑表：[api-script-and-yonql-patterns.md](./references/api-script-and-yonql-patterns.md)
> - 单据前端 MDF `viewModel` 脚本规范与诊断探针：参见同级技能 `yonbuilder-frontend-script`
> - 应用建模、语义模型 `openLinker` 取数与导入导出：参见同级技能 `yonbuilder-app-builder`
> - 工作流 `脚本环节`（`AbstractTrigger`）：参见同级技能 `yonsuite-workflow-script`
> - **前置检查（必做）**：开始任何 YS 相关实操前，先确认专用 Chrome（`9222` 端口）与 `yonsuite-cdp-capture` 抓包进程已就绪；否则先拉起并提示用户完成登录后再继续（详见 `yonsuite-cdp-capture`）。

---

## 阶段一：入口定位、脚本选型与隔离策略

1. **脚本创建路径**：
   - `应用构建 -> 目标扩展应用（如 销售管理 · 扩 / SCMSA）-> 脚本 -> 后端自定义函数 -> 设计器函数`。
   - 新建时选择 **`api脚本`**（`type: "api"`），命名遵循小驼峰（如 `getLatestQuotePrice`），填写清晰备注说明用途。
2. **确认完整调用标识（供前端 `cb.rest.invokeFunction`）**：
   - 标准格式为 **`<appCode>.<folderCode>.<scriptName>`**，例如在 `SCMSA` 的 `后端自定义函数 -> 设计器函数`（目录编码 `backDesignerFunction`）下创建的脚本，调用标识为：
     **`SCMSA.backDesignerFunction.<scriptName>`**
   - 实际请求会被平台自动路由到对应微服务（如 `/yonbip-scm-scmsa/web/function/invoke/SCMSA.backDesignerFunction.<scriptName>`）。
   - 前端同域/扩展域单据调用时建议传入 `diworkCode: viewModel.getDiworkCode()` 与 `async: true`。
3. **既有生产脚本隔离红线**：
   - 标准单据（如 `voucher_order`）往往已有历史积累上百版本的生产脚本（如 `176828...`）。
   - 新增独立能力时，优先在设计器「脚本编辑」新建或复用**独立的空设计器前端脚本**（如 `voucher_order_invokeFeScript_xxxx`），**切勿直接修改无关的历史生产脚本**；上线前确认历史脚本版本号与更新时间未被改动。

---

## 阶段二：编写 `AbstractAPIHandler`（模板三行红线）

完整模板见 [api-script-and-yonql-patterns.md](./references/api-script-and-yonql-patterns.md) 第 1 节。

1. **⚠️ 模板前后三行严禁改动（报错码 `010-503-130500`）**：
   - 平台校验脚本编辑器**前三行与后三行必须严格保持原始模板**，连**多插入空行**都会触发：
     `禁止修改脚本模板前后三行，请复原脚本模板后重试！`
   - 正确首尾 3 行：
     - **开头 3 行**：
       ```javascript
       let AbstractAPIHandler = require('AbstractAPIHandler');
       class MyAPIHandler extends AbstractAPIHandler {
         execute(request) {
       ```
     - **结尾 3 行**：
       ```javascript
         }
       }
       exports({ entryPoint: MyAPIHandler });
       ```
2. **入参清洗防注入**：
   - 凡要拼入 YonQL 的主键/编码参数，统一做白名单清洗：`String(val).trim().replace(/[^A-Za-z0-9_-]/g, '')`；必填维度任一为空或清洗后为空时直接早返回 `{ found: false, reason: 'missing_params' }`。
3. **返回值结构约定**：
   - 查询类接口统一返回稳定对象（如 `{ found: false }` 或 `{ found: true, ...fields }`），显式处理数值 `0`（避免把 `0` 误判为空）与 `null`/`undefined`。

---

## 阶段三：跨领域 `ObjectStore.queryByYonQL` 查询规范

1. **⚠️ YonQL 主表禁止使用别名（报错码 `000-019-000008`）**：
   - `ObjectStore.queryByYonQL` 中，**主表字段必须裸写**，**仅 `inner join` / `left join` 的子表使用别名**（如 `b`）。
   - 若给主表加 `a` 并写 `a.id` / `a.agentId`，会报错：
     `Requested property was not found. Property [a] was not found on entity [...], original field [a].`
   - 关联条件写法：`from quote.quotation.SalesQuotation inner join quote.quotation.SalesQuotationDetail b on id = b.quotationId`。
2. **跨领域 `domainKey` 显式传入**：
   - 即使后端脚本位于 `SCMSA`，只要传入目标领域 `domainKey` 即可直接查询对应实体，例如查销售报价单传 **`'quote'`**：`ObjectStore.queryByYonQL(sql, 'quote')`。
   - **先核查真实 `/bill/detail` 字段名再写 SQL**：不同单据字段命名存在隐蔽差异（例如销售报价单明细上的税率档案 ID 叫 **`taxcCodeId`**（双 `c`），而销售订单明细上叫 **`taxId`**，两者取值一致）。
3. **禁用 `select *` 与正确使用 `limit`**：
   - 显式列出全部字段并用 `as` 声明输出别名，满足平台 `智能诊断` 规则 1。
   - 句末 `limit N` 会被 YonQL 引擎自动转为 `pager: { pageIndex: 0, pageSize: N }`，按业务排序字段倒序（如 `order by vouchdate desc, auditTime desc, createTime desc, id desc limit 20`）再在内存中按可选子维度（如 `skuId`）精选目标行。
4. **跨表维度对齐检查**：
   - 涉及 `currency`、`taxId`、`salesOrgId`、`agentId` 等档案字段时，实测核对两端是否同为档案 ID 或编码，避免拿编码去匹配 ID 导致恒为空。

---

## 阶段四：前端 `cb.rest.invokeFunction` 联调与回填联动

1. **绑定与防竞态护栏**：
   - 选物料等参照操作在运行态可能触发自定义列名（如销售订单触发的是 `realProductCode`，且 `skuId` 异步回填），建议用 **按行防抖（如 `350ms`）+ 行键（`_id`/`id` 回退 `idx`）+ 请求序号 `seq`**，并在回调中二次校验表头维度、物料与 SKU 未变，防止异步串行覆盖。
   - 仅监听输入/参照触发列，**绝不监听待回填的价格/税率列**，防止递归死循环；同时跳过 `rowIndex < 0` 与浏览态（`mode === 'browse'`）。
2. **先补空税率、再回填单价触发价税联动**：
   - 若业务要求「行税率为空时顺带同步来源单据税率，已有税率（含 `0`）不覆盖」：
     - 判空仅针对 `null` / `undefined` / `''`（**数值 `0` 或 `'0'` 视为有效税率，不得覆盖**）；
     - 写入参照绑定键（如 `taxId`）及回显字段（如 `taxRate`）后，短暂顺延（如 `120ms`）并重新校验 `seq` 与行状态，再调用 `gridModel.setCellValue(liveIdx, 'oriTaxUnitPrice', price, true)`；
     - 若刚刚补齐了税率，即使原单价数值已等于目标价也需执行 `setCellValue` 以触发税额/无税价重算。
3. **查无结果或异常静默保底**：
   - 查无记录（`!res || !res.found`）或请求异常时，不弹窗打断用户，静默保留系统默认价/税率。

---

## 阶段五：`智能诊断`、日志排错与上线验收清单

1. **保存前必过 `智能诊断`**：
   - 后端 `api脚本` 编辑器无内置「调试/运行」按钮，工具栏仅含 `日志` / `智能诊断` / `版本` / `保存` / `保存并启用`。
   - 点击 **`保存并启用`**（仅保存草稿不会生效），确认 `智能诊断` 6 条规则全部为「未触发 / 通过」。
2. **调试方式（预览抓包 + 服务端 `日志`）**：
   - 通过前端页面触发真实调用，在网络面板抓 `/web/function/invoke/<appCode>.<folderCode>.<scriptName>` 的 HTTP 状态与返回 JSON；
   - 若返回业务错误码 `999`，立即打开后端脚本编辑器右上角 **`日志`** 抽屉，查看完整异常堆栈与 `querySchema`（直接定位别名、字段名、条件类型与分页解析结果）。
3. **上线收尾与零脏数据验收**：
   - [ ] 后端脚本已 **`保存并启用`**，无调试冗余代码，已记录脚本 ID 与启用版本。
   - [ ] 前端脚本已 **`保存并启用`**，无 `#__yb_diag_log` / 临时按钮 / `console.log` 残留。
   - [ ] 若单据设计器因新建/绑定脚本出现 **`未保存`** 提示，先确认撤销/重做均置灰（无误删误改字段），再点击设计器 **`保存`** 落盘。
   - [ ] 在**正式业务菜单（非 `designPreview=true` 预览 URL）**完成正例（含空税率自动补齐与价税重算）、税率非空不覆盖、查无记录不覆盖、未填前置条件无报错等用例验证。
   - [ ] 既有生产脚本版本未受影响；全程 **0 次**测试单据 `save`/`submit`/`draft` 请求。
