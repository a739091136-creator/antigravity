---
name: yonsuite-metadata-reference
description: >-
  Cross-tenant Yonyou YonSuite / BIP (YS / U8C3.0) standard metadata & fast
  discovery reference. Use before any YonBuilder modeling, semantic model SQL,
  report, dashboard, or script work across ANY YonSuite tenant to reuse standard
  physical tables (sales outbound, sales order, AR collection, customer/principal
  anti-duplication, org/staff, CRM visits), cross-warehouse architecture rules,
  and fast read-only API discovery (avoiding redundant full-system crawling or
  iframe blind-clicking). Also hosts lightweight per-tenant diff profiles under
  references/tenants/.
---

# YonSuite（YS / U8C3.0）通用标准元数据与极速摸底手册

本技能适用于**所有用友 YonSuite / BIP（U8C3.0）租户**。YS 标准业务对象的底层物理表与关联机制在不同租户间高度一致，**严禁每换一个任务就从零全量重扫标准表**。

> **详细参考（按需读取）**：
> - 标准表完整列清单、跨租户 SQL 模板与只读 API 速查：[standard-schema-and-sql.md](./references/standard-schema-and-sql.md)
> - 已建档租户差异档案（自建应用、特征槽位、角色编码、审批流拓扑）：查看 `references/tenants/` 目录（例如 [xinyaxuan-zeh0xa3u.md](./references/tenants/xinyaxuan-zeh0xa3u.md)、[daohong-f50j076x.md](./references/tenants/daohong-f50j076x.md)）

---

## 零、YS 任务前置就绪检查（强制执行）

> **开始任何 YS 相关实操工作前，先确认专用 Chrome（`9222` 端口）与 `yonsuite-cdp-capture` 抓包进程是否就绪**：
> - 未就绪时由 Agent 自动调用 `capture_ys.py` 拉起专用 Chrome（打开目标租户 URL）及抓包进程；
> - 若未登录或登录已过期，暂停并提示用户在弹出的专用 Chrome 窗口完成登录，**确认登录后再继续**（详见 [yonsuite-cdp-capture](../yonsuite-cdp-capture/SKILL.md) 的「前置就绪检查」；严禁代填凭据或搬运日常浏览器 Cookie）。

---

## 一、跨租户通用标准物理表速查（0 秒复用）

| 业务域 | 所属查询仓 | 标准物理表与核心列（所有 YS 租户通用） |
| :--- | :--- | :--- |
| **销售出库单** | `TP查询仓-供应链` | `${context('mdd_schema.ustock')}.st_salesout T0` + `st_salesouts T1 (T0.id = T1.imainid)`<br>含税 `T1.natSum` / 无税 `T1.natMoney`；有效口径 `T0.status=1 AND T0.verifystate=2 AND T0.write_off_status=0`；日期 `T0.vouchdate`；客户 `T0.iCustID`；销售组织 `T0.isalesorg`；部门 `T0.department`；销售员 `T0.iOperatorId` |
| **销售订单** | `TP查询仓-供应链` / `公共` | `uorders.orders o` + `uorders.orderdetail od (od.iorderId = o.id)`<br>表头实付/含税 `o.fRealMoney`；客户 `o.iAgentId`；日期 `o.vouchdate`；有效口径 `o.iDeleted=0 AND o.verifystate=2 AND o.status IN (1,2)`；行自定义特征 `uorders.orderdetail_character_define_1` |
| **销售回款/应收台账** | `TP查询仓-供应链` | `${context('mdd_schema.fiearapbill')}.arap_ledger_h h`<br>本币金额 `h.acc_amount`；客户 `h.customer_id`；日期 `DATE(h.acc_date)`；收款口径 `h.dr=0 AND h.object_type='1' AND h.arap_event_type IN ('126','127') AND h.status='1' AND h.bln_effect='1' AND h.bln_write_off=0` |
| **客户档案 & 特征表** | 公共/供应链通用 | `iuap_apdoc_coredoc.merchant m`（⚠️ 编码/名称列为 **`cCode`/`cName`**，非 `code`/`name`）<br>自定义特征：`iuap_apdoc_coredoc.merchant_character_1 mc (mc.id = m.merchant_character)`，通用槽位 `vcol1..55`/`lcol1..50`/`ncol1..50`，单选自定义档案关联 `iuap_apdoc_basedoc.bd_cust_doc` |
| **客户默认负责人** | 公共/供应链通用 | `${context('mdd_schema.productcenter')}.merchantapplyrange mar` -> `iuap_apdoc_coredoc.principal p (p.bdefaultprincipal=1)` 取 **`p.cprofesssalesman`**（⚠️ 警惕同名空表 `merchant_principal`；跨多组织必须用 `ROW_NUMBER()` 防 1:N 翻倍） |
| **组织部门 & 员工** | 公共/供应链通用 | `iuap_apdoc_basedoc.org_orgs`（`id, code, name, parentid, principal, path, enable`）；`iuap_apdoc_basedoc.bd_staff`（`id, code, name, dept_id, user_id`）；员工标准参照 URI `bd.staff.StaffNew`（优先配含离职参照 `ucf-staff-center.bd_staff_leave_ref`） |
| **CRM 拜访与外勤** | **`TP查询仓-营销云`** | `${context('mdd_schema.yycrm')}.act_action` + `act_actiontypesetting (associationBusinessObject='0')`；`${context('mdd_schema.yycrm')}.act_task` + `act_task_executor`；外勤明细 `yycrm.act_signcompute` |

> **关键架构铁律（跨查询仓限制）**：供应链/自建对象（`TP查询仓-供应链`/`公共`）与 CRM 拜访/商机（`TP查询仓-营销云`）分属不同查询仓，单条语义模型 SQL 不能跨仓 `JOIN`；需要合并展示或单据取数时，在 **YonBuilder 后端 API 脚本（`AbstractAPIHandler`）** 中分别调用 `/iuap-api-gateway/yonbip/CPC/semantic/v1/query` 后在内存按业务主键合并。

---

## 二、切换任意新租户时的「仅查 4 项差异」极速摸底规范

不同租户只需核实以下 **4 项差异**，无需重查标准单据：
1. **租户与自建应用**：租户 `ytenant_id`、YonBuilder 自动前缀（如 `o85182_`）、目标自建应用编码（`AT...`）及已有自建实体；
2. **特征槽位映射**：目标租户在 `merchant_character_1` / `*_character_define_1` 中各业务字段落在了哪个 `vcolN`/`lcolN`（优先从既有语义模型 SQL 10 秒查出）；
3. **租户特定业务口径**：有效拜访判定字段、既有语义模型特殊过滤（如特定交易类型/组织过滤）；
4. **权限与白名单角色**：若涉及 RLS，核实目标租户全量查看角色编码（如 `GLY`、`YWGLY1`）。

### 浏览器只读补查 4 条提效铁律
1. **先查本地档案**：先核对 `references/tenants/` 是否已有该租户差异档案；有则直接复用，仅补查缺失点。
2. **多模块必并行 + 步数红线**：需同时查语义模型与 YonBuilder 时，拆成 **2~3 个窄范围并行子智能体**，每个仅盯 1~2 个对象并设上限 **≤15 步**，超限立即回报不发散。
3. **同源只读 API 优先（提速 5~10 倍）**：在登录态浏览器会话中直接通过页面同源只读接口拿完整 JSON/SQL，替代人工翻页与翻编辑器：
   - 语义模型定义与 SQL：`/semantic/model/get/<modelId>`
   - 应用下业务对象清单：`/iuap-metadata-base/metadata-designer/businessobject/getLitByAppCode?appCode=<APP>`
   - 业务对象下实体清单：`/iuap-metadata-base/metadata-designer/businessobject/getEntityListByBOId?boId=<BOID>&version=2&businessObjectCode=<CODE>`
   - 审批流完整定义与变量/字段树：`/iuap-apcom-workflownew/ubpm-web-process-designer-be/api/v2/processDesigner?timeout=false&preview=false&modelId=<modelId>&serviceCode=XTLCZX007`（内置浏览器对大响应体截断时，配合 `yonsuite-cdp-capture` 刷新一次即可无截断落盘，避免逐节点 UI 点击）
4. **嵌套 iframe 止损红线**：在「业务模型管理」等嵌套 iframe 页面，若坐标点击连续 2 次无网络响应，**立即停止盲试坐标**，改走语义模型数据源字段树或上述只读 API。
