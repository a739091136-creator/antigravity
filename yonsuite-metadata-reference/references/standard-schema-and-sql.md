# YonSuite（YS / U8C3.0）跨租户标准物理表、SQL 模板与只读 API 速查

本文件全部内容为 **YS 平台标准元数据与通用写法（无任何单一租户硬编码）**，可直接复用于任意 YonSuite 租户。

---

## 1. 标准业务单据物理列速查

### 1.1 销售出库单（`TP查询仓-供应链`：`ustock` 域）
- **主表 `${context('mdd_schema.ustock')}.st_salesout`**：
  `id`, `code`, `vouchdate`（单据日期）, `audit_date`, `iCustID`（客户ID）, `isalesorg`（销售组织）, `iOrgid`（库存组织）, `department`（销售部门）, `iOperatorId`/`ioperatorid`（销售员）, `iwarehouse`（仓库）, `ibustypeid`（交易类型）, `status`（已审=`1`）, `verifystate`（已批=`2`）, `write_off_status`（未冲销=`0`）, `fRealMoney`, `payMoney`, `salesOutDefineCharacter`, `ytenant_id`
- **子表 `${context('mdd_schema.ustock')}.st_salesouts`（`imainid = st_salesout.id`）**：
  `id`, `imainid`, `iProductid`, `qty`, `subQty`, `oriTaxUnitPrice`, **`natSum`**（本币含税金额）, **`oriSum`**（原币含税金额）, `natMoney`（本币无税金额）, `oriMoney`（原币无税金额）, `order_id`, `order_detail_id`, `order_code`, `salesOutsDefineCharacter`
- **关联销售订单避坑**：销售出库单关联 `uorders.orders` **必须使用 `order_id` / `order_detail_id` / `order_code`**（实测 100% 命中）；**严禁误用 `firstsourceid`**（经过销售报价单 `quote.quote_salesquotation` 的链路下 `firstsourceid` 仅命中约 35%）。
- **红字退货处理**：退货出库行 `natSum` 为负数，按 `status=1 AND verifystate=2 AND write_off_status=0` 直接 `SUM(natSum)` 即可自动净额冲减。

### 1.2 销售订单（`uorders` 域）
- **主表 `uorders.orders`**：
  `id`, `cOrderNo`, `vouchdate`, `iAgentId`（客户ID）, `iSalesOrgId`, `fRealMoney`（实付/含税金额）, `fPayMoney`, `iSubmitSource`, `verifystate`（`2` 已审）, `status`（`1, 2` 有效，`2` 为整单关闭）, `cNextStatus`（如 `'CONFIRMORDER'`, `'DELIVERY_PART'`, `'DELIVERGOODS'`, `'TAKEDELIVERY'`, `'DELIVERY_TAKE_PART'`）, `iDeleted`（`0` 未删）, **`ytenant_id`**（无 `tenant_id` 列）
- **金额与表避坑**：
  - `orders_price.fRealMoney_domestic` 在纯本币租户下可能 **100% 为 `NULL`**，直接取 `uorders.orders.fRealMoney`（如需核对本币 `fPayMoney` 可对照 `orders_price.fPayMoney_domestic`）；
  - `status = 2`（整单关闭）可能出现 `fRealMoney = 0` 但 `fPayMoney > 0`，计算真实成交/应收优先 `fRealMoney`。
- **订单收款执行明细 `uorders.paymentexedetail`**：`iVouchId = orders.id`，`fPaidMoney` 为订单级已收金额（若需求为「不关联订单、只看客户财务回款」，改用 1.3 `arap_ledger_h`）。
- **子表 `uorders.orderdetail`（`iorderId = orders.id`）**：
  `id`, `iorderId`, `iProductId`, `fMasterMeasureQuantity`, `fOutBoundQty`, `fSalePayMoney`, `fOutBoundSumMoney`, `orderDetailDefineCharacter`（关联 `uorders.orderdetail_character_define_1`）

### 1.3 销售回款（`fiearapbill` 域）
- **台账主表 `${context('mdd_schema.fiearapbill')}.arap_ledger_h`**：
  `customer_id`, `acc_date`, `acc_amount`, `object_type`（`'1'` 客户）, `arap_event_type`（`'126'` 收款、`127` 收款退款，天然存负；不含 `'106'` 期初与 `'211'/'221'` 核销）, `status`（`'1'`）, `bln_effect`（`'1'`）, `bln_write_off`（`0`）, `dr`（`0`）, `ytenant_id`
- **4 个高频踩坑**：
  1. **严禁加 `verifystate = '2'`**：`arap_ledger_h` 上 `126/127` 行的 `verifystate` 恒为 `'0'`（源单 `ar_collection_h` 才是 `'2'`），须用 `status='1' AND bln_effect='1' AND bln_write_off=0`；
  2. **必须加 `dr = 0`**：存在大量逻辑删除行（不可漏过滤）；
  3. **必须用 `acc_amount`，不可用 `org_amount`**：`org_amount` 存在空填 `0` 值；
  4. **主子关联防放大**：若需按子表 `arap_ledger_b`（`dept_id`/`staff_id`）拆解，因 `qt=2` 存在 `1:N`，金额须对 `b.acc_tax_included_amount` 求和，不可重复 `SUM(h.acc_amount)`。

### 1.4 客户档案、特征项与负责人（`productcenter` / `iuap_apdoc_*`）
- **主表 `iuap_apdoc_coredoc.merchant`**：`id`, `cCode`, `cName`, `createOrg`, **`create_time`**（业务模型「创建时间」，`datetime`，与 `create_date` 日期一致；⚠️ `cBuildTime` 是「成立时间」，常仅少部分维护）, `oCustomerClass_id`, `oCustomerLevel_id`, `oChannCustomerLevel_id`, `oCustomerArea_id`, `oCustomerIndustry_id`, `merchant_character`, `ytenant_id`
- **`拓新 / 老客户` 通用口径**（建档 12 个月内为 `拓新`）：
  `CASE WHEN m.create_time IS NULL THEN '未维护' WHEN DATE(m.create_time) >= DATE_SUB(CURDATE(), INTERVAL 12 MONTH) THEN '拓新' ELSE '老客户' END AS 客户类别`
- **特征表 `iuap_apdoc_coredoc.merchant_character_1`**：`id = merchant.merchant_character`，通用列 `vcol1..55`, `lcol1..50`, `ncol1..50`, `dcol1..50`, `bcol1..50`（单选自定义档案 `vcolN -> iuap_apdoc_basedoc.bd_cust_doc.id`）
- **分配范围与专管业务员**：`${context('mdd_schema.productcenter')}.merchantapplyrange`（`id, merchantId, orgId, ytenant_id`）+ `iuap_apdoc_coredoc.principal`（`imerchantid, merchantapplyrangeid, bdefaultprincipal, cprofesssalesman, ytenant_id`）

### 1.5 CRM 拜访与外勤（`TP查询仓-营销云`：`yycrm` 域）
- **拜访行为/临时拜访**：`${context('mdd_schema.yycrm')}.act_action`（`id, customer, ower, org, dept, task_id, actiontime, actiontypesetting`）+ `act_actiontypesetting`（`associationBusinessObject = '0'` 表示拜访类）
- **拜访任务**：`${context('mdd_schema.yycrm')}.act_task`（`id, code, start_date, customer_id, org, dept, verifystate, obsoleteStatus`）+ `act_task_executor`（`executor`）
- **外勤明细**：`yycrm.act_signcompute`（业务对象位于 `ACT` 行为管理）

### 1.6 销售发票与销售出库下推开票标准元数据（`SCMSA` / `udinghuo` 域）
- **页面与业务对象**：单据 `billNo: voucher_saleinvoice`（列表 `voucher_saleinvoicelist`）、`appCode: SCMSA`、`domainKey: udinghuo`（服务端 `domain=udinghuodomain`）、`serviceCode: saleinvoice`、`busiObj: udinghuo.voucher_saleinvoice`
- **发票类型与隐藏控制开关**：
  - 表头 `*发票类型` 字段：`bdInvoiceTypeName`（参照 `ucfbasedoc.bd_invoiceref`，关联主表 `bdInvoiceTypeId` / `bdInvoiceTypeCode`，模板默认 `bCanModify=true`）
  - 左侧隐藏控制复选框：`modifyInvoiceType`（`发票类型可改`，模板默认 `false`、`visible=false`、`bCanModify=false`）；标准前端据此将 `bdInvoiceTypeName` 置为只读（`readonly=""` + `refer-real-readonly`）
  - 销售出库单同步存在 `modifyInvoiceType`（列表列「发票类型可改」，取值 `0` / `1`）
- **预置单据转换规则**：
  - `salesout_saleinvoicelist`（`ustock.st_salesout` → `udinghuo.voucher_saleinvoice`，`groupCode=st_salesout2voucher_saleinvoice`）：**系统规则（`isSys: true`）**，全量 215 行中的 `modifyInvoiceType` 映射行位于纯只读「查看全部」视图，外层「新建」目标字段下拉不开放覆盖
  - `signconfirmationToSalesOut`（签收确认生成销售出库单）：外层映射将 `modifyInvoiceType` 设为关联选择 `常量`，文本值为 `1`（非布尔字面量 `true`）

---

## 2. 跨租户标准 SQL 复用模板

### 2.1 客户唯一默认负责人（跨组织防 1:N 翻倍）
```sql
LEFT JOIN (
  SELECT mar_p.merchantId, mar_p.cprofesssalesman
  FROM (
    SELECT
      mar.merchantId,
      p.cprofesssalesman,
      ROW_NUMBER() OVER (
        PARTITION BY mar.merchantId
        ORDER BY
          CASE WHEN p.cprofesssalesman IS NOT NULL AND p.cprofesssalesman <> '' THEN 0 ELSE 1 END,
          CASE WHEN mar.orgId = m0.createOrg THEN 0 ELSE 1 END,
          mar.id
      ) AS rn
    FROM ${context('mdd_schema.productcenter')}.merchantapplyrange mar
    INNER JOIN iuap_apdoc_coredoc.merchant m0 ON m0.id = mar.merchantId
    LEFT JOIN iuap_apdoc_coredoc.principal p
      ON p.imerchantid = mar.merchantId
      AND p.merchantapplyrangeid = mar.id
      AND p.bdefaultprincipal = 1
      AND p.ytenant_id = '${var('租户id')}'
    WHERE mar.ytenant_id = '${var('租户id')}'
  ) mar_p
  WHERE mar_p.rn = 1
) owner_map ON owner_map.merchantId = m.id
LEFT JOIN iuap_apdoc_basedoc.bd_staff s ON s.id = owner_map.cprofesssalesman
LEFT JOIN iuap_apdoc_basedoc.org_orgs s_dept ON s_dept.id = s.dept_id
```

### 2.2 日期区间左闭右开防漏数（通用 Freemarker 参数）
```sql
<#if (param('startDate')!'') != ''>
AND T0.vouchdate >= DATE('${param('startDate')}')
</#if>
<#if (param('endDate')!'') != ''>
AND T0.vouchdate < DATE_ADD(DATE('${param('endDate')}'), INTERVAL 1 DAY)
</#if>
```

### 2.3 组织层级向下继承 RLS 片段（替换 `<ADMIN_ROLE_1>`）
```sql
AND (
  FIND_IN_SET('<ADMIN_ROLE_1>', REPLACE('${label('roleCode')}', ' ', '')) > 0
  OR (
    '${label('staffId')}' <> ''
    AND (
      owner_map.cprofesssalesman = '${label('staffId')}'
      OR EXISTS (
        SELECT 1
        FROM iuap_apdoc_basedoc.org_orgs mgr_dept
        WHERE mgr_dept.ytenant_id = '${var('租户id')}'
          AND mgr_dept.principal = '${label('staffId')}'
          AND mgr_dept.enable = 1
          AND (
            s_dept.id = mgr_dept.id
            OR (
              mgr_dept.path IS NOT NULL AND mgr_dept.path <> ''
              AND s_dept.path LIKE CONCAT(
                CASE WHEN RIGHT(mgr_dept.path, 1) = '|' THEN mgr_dept.path ELSE CONCAT(mgr_dept.path, '|') END,
                '%'
              )
            )
          )
      )
    )
  )
)
```

---

## 3. 登录态浏览器同源只读元数据 API 速查（所有 YS 租户通用）

| 查询目标 | 只读接口路径（相对当前 `https://c*.yonyoucloud.com`） | 用途 |
| :--- | :--- | :--- |
| **语义模型完整配置与 SQL** | `/semantic/model/get/<modelId>`（或打开设计页拦截该响应） | 1 步拿到数据源、参数、SQL 源码与全部输出字段 |
| **应用下全部业务对象** | `/iuap-metadata-base/metadata-designer/businessobject/getLitByAppCode?appCode=<APP>` | 快速盘点自建应用实体编码与状态 |
| **业务对象下实体清单** | `/iuap-metadata-base/metadata-designer/businessobject/getEntityListByBOId?boId=<BOID>&version=2&businessObjectCode=<CODE>` | 查看标准/自建业务对象下全部实体，避免在 iframe 盲点 |
| **租户自建前缀** | `/iuap-metadata-base/metadata-designer/businessobject/getPrefix` | 确认租户自动实体前缀（如 `o85182_`） |

### 3.1 新版工作流设计器（`iuap-apcom-workflownew` / `XTLCZX007`）只读 API 速查

基础路径前缀：`/iuap-apcom-workflownew/ubpm-web-process-designer-be`

| 查询目标 | 方法与路径（相对当前 `https://c*.yonyoucloud.com`） | 用途 |
| :--- | :--- | :--- |
| **完整流程定义** | `GET /api/v2/processDesigner?timeout=false&preview=false&modelId=<modelId>&serviceCode=XTLCZX007` | 一次拉取全部节点、分支条件与参与人规则 |
| **流程关联表单列表** | `GET /api/v2/processes/<modelId>/forms` | 获取当前审批流绑定的表单清单 |
| **业务对象属性树** | `POST /api/v2/queryBizObjPropTree` | 获取分支条件 / 公式选人可用字段（主子表属性树） |
| **流程变量定义列表** | `GET /api/v2/processes/<modelId>/variables` | 读取流程变量 `data` 数组及 `startConditions` |
| **组织树选人定义** | `GET /api/v2/orgTreeDefines` | 查看「按组织树选人」可用组织树定义 |
| **选人器部门 / 用户查询** | `GET /api/v2/data/dept?modelId=<modelId>&name=`<br>`GET /api/v2/data/user?modelId=<modelId>&pageNumber=1&pageSize=50&name=` | 快速核查部门与用户档案匹配情况 |
| **设计器综合元数据** | `POST /api/v2/allData` | 一次性拉取设计器基础配置汇总 |

> **抓包提速提示**：内置 `browser` 子代理（`webview_browser`）禁用 `page.evaluate` 且会截断/置空大 JSON 响应体预览（`textLen: 0`）；若需 5 秒内拿到无截断完整流程 JSON 与业务对象字段树，优先配合 `yonsuite-cdp-capture` 在打开或刷新设计器时抓包，彻底避免在 UI 中逐节点盲点 50~100 步。

### 通用脚本调用规范
- **前端调后端**：`cb.rest.invokeFunction('<19位脚本ID>', reqData, cb, viewModel, { async: true, diworkCode: viewModel.getDiworkCode() })`
- **后端调语义模型**：`ObjectStore.openLinker('POST', ObjectStore.env().url + '/iuap-api-gateway/yonbip/CPC/semantic/v1/query', appCode, body)`（优先 `CPC` 网关避免 `sjzt` 未授权；**新建自建应用必须先在 `集成配置 -> API授权 -> 添加` 勾选 `语义模型-取数接口 V2`，否则报 `310037 API未被授权`**）
- **后端查标准实体 YonQL**：`ObjectStore.queryByYonQL(sql, '<domain>')`（如 `'productcenter'`、`'production_order'`）
- **YonBuilder 动态物理表与 SQL 防坑**：自建对象物理表落在 `iuap_yonbuilder_dynamic_ds`（`${context('mdd_schema.developplatform')}`），字段存为类型槽位（`int_0`/`fidstr_0`/`bigint_0`/`string_0`/`decimal_0`），子表外键为 `foreign_key_varchar`；在 Intelliv 语义模型「标准SQL」模式中**不可写 `SELECT *` 或 `--` / `/* */` 注释**，19 位 BIGINT ID 传给 JS 后端前务必 `CAST(... AS CHAR)` 防精度丢失。

---

## 4. Intelliv 语义模型 SQL 调优、无损测速与脚本 IDE 实操速查

### 4.1 语义模型只读测速与保存要点（CDP / 同源 API）
- **SQL 源码编码**：`/iuap-data-common/semantic/model/get/<modelId>?source=INTELLIV_WEB` 返回的 `data.model.tables[i].sql` 采用 **`#0` + Base64（UTF-8）** 编码。
- **只读测速与逐行对账（零线上修改）**：`POST /iuap-data-common/semantic/model/exec?isAjax=1&start=1&pageSize=5000&systenant=U8C3&locale=zh_CN&listType=DIRSEMANTIC&` **可直接接受明文 JSON 请求体**（`{ model, obj, info, ts, funFilter }`，无需前端的 `Datas` gzip + `xsrfIntellivSplit` 封装），可在不改动线上模型的情况下逐分支测速、跑 `information_schema` 探测及与原结果逐行对账。
- **设计器保存权限坑（`012-501-130192`）**：直接通过 URL 打开 `#/semantic/query/edit/<modelId>` 时，若缺少 `&serviceCode=intellivworkbenchplatform-28`，点击保存会触发 `/semantic/model/save` 报 `对不起,您无权访问该请求`；补齐该 query 参数即可正常保存。编辑 SQL 脚本时底层为 **CodeMirror 6**，可通过 `.cm-content.cmView.view.dispatch({ changes: { from: 0, to: len, insert: sql } })` 无损写入后点「执行 → 确认并返回 → 保存」。

### 4.2 `TP查询仓-供应链`（MySQL 8）超 30 秒语义模型调优铁律
1. **消灭非 SARGable 日期函数与隐式类型转换**：
   - `st_salesout`/`st_storein`/`st_storeout`/`st_storeprorecord`/`st_morphologyconversion` 的 `vouchdate` 均为 `DATE` 列，严禁 `DATE_FORMAT(r.vouchdate, '%Y-%m-%d') BETWEEN ...`（必废索引），改用 `r.ytenant_id = '${var('租户id')}' AND r.vouchdate BETWEEN '${param('start')}' AND '${param('end')}'`；
   - `st_salesout.csrcbilltype` 为 `varchar(50)`，严禁写 `csrcbilltype = 1` / `3`（整型比对字符列触发隐式转换），改用 `r.csrcbilltype IN ('1', '3')`。
2. **MySQL 8 多分支 `UNION ALL` 物化 CTE 复用**：
   - 同一业务大表被 5~15 个 `UNION ALL` 分支反复扫描时，提取为 `WITH` CTE；**MySQL 8 中无 `GROUP BY`/`DISTINCT` 的 CTE 默认会被合并展开并在各分支重复执行**，必须加 `GROUP BY` 或 `DISTINCT` 强制单次物化；
   - 对 `st_salesout + st_salesouts` 这类主子大表，先用 `SELECT STRAIGHT_JOIN ... GROUP BY r.csrcbilltype, r.vouchdate, r.iwarehouse, rs.iproductid` 预聚合到数千行，再关联物料/分类/仓库，可防止优化器从物料分类反向全表扫出库子表（实测 7 分支从 59.1s 降至 1.3s）。
3. **嵌套 `${semantic(...)}` 无日期下推优化**：
   - 若子语义模型内部无日期过滤而外层在 `GROUP BY` 后才做日期筛选，每次引用都会全历史扫描；应将子模型内联为 CTE 并把日期条件前置到入库明细/特征表，再反查 `po_order_product`/`po_order`/`po_order_material`（关联 `po_order_material.order_product_id` 务必补 `AND T2.ytenant_id = '${var('租户id')}'`；若原模型 `SELECT DISTINCT` 包含物料编码，须保留 `DISTINCT` 物料编码维度防止多料件口径偏差）。

### 4.3 YonBuilder 脚本 IDE 与调度同步脚本加固要点
- **脚本直达与编辑器写入**：后端脚本树列表可通过 `GET /iuap-yonbuilder-designer/extmenu/menutreeByAppId?serviceCode=ybbase&appId=<appId>&fkAppCode=<appCode>` 拉取；单个脚本 IDE 直达 URL 为 `/iuap-yonbuilder-designer/ucf-wh/designer/funcScript/func/#/functions?funcDesignerVersion=5&id=<scriptId>`；底层为 **Ace Editor**（`document.querySelector('.ace_editor').env.editor.setValue(code, -1)`），点「保存并启用」后会弹出版本确认框，需再点击弹窗内「保存」按钮并回查 `getExtFileContent` 确认版本号递增。
- **调度同步脚本防坑**：统一用 `toBeijingDate` 避免 UTC 容器月初 `00:00~07:59` 跨月误判；对语义模型网关调用做 `code === '200'` 校验 + 自动翻页（防止单月超 `pageSize` 截断）；先确认全部拉取成功再删旧插新；切勿在正常分支 `console.error(JSON.stringify(全量结果))` 撑爆日志表。

---

## 九、跨租户通用运维与排错同源 API 速查（CDP 已验证）

### 1. 流程监控（`XTLCJK008`）：撤回到上一处理人 & 转交待办
基础路径：`/iuap-apcom-workflownew/ubpm-process-center-be/rest`
- **按单据号查流程实例**：`POST /process/monitor/querySkipCount`，入参 `{"pageIndex":1,"pageSize":10,"billInstNo":"<单据号>","procInstStates":[]}`（返回 `id`/`procInstId`/`procDefId`/`businessKey`/`startTime`/`createTime`/`appSource`/`procInstState`/`currentActivity`）。
- **已审批流程撤回到上一处理人**：`POST /process/monitor/execute/procInstWithdraw?tenantAppSource=<appSource>`，入参：
  ```json
  {"id":"<inst.id>","startTime":0,"procDefId":"<inst.procDefId>","procInstId":"<inst.procInstId>","businessKey":"<inst.businessKey>","comments":"<原因>","procInstEndNotCallback":false}
  ```
  *(⚠️ `procInstEndNotCallback` 必须为 `false`，单据状态才会同步从已审批回退为审批中。)*
- **查流程当前活跃任务**：`POST /process/monitor/task/detail`（传 `procInstId`/`startTime`/`createTime`/`businessKey`/`id`），筛 `buttons.reassign.visible === true` 或 `endTime` 为空的任务。
- **按姓名查目标用户 ID**：`GET /process/monitor/getUserByName?name=<姓名>&page.size=20&page=1`（取 `data.users.content[].id`）。
- **转交活跃待办**：`POST /process/monitor/execute/task/taskTransmit?tenantAppSource=<appSource>`，入参 `{"userIds":["<targetUserId>"],"taskId":"<task.id>","procDefId":"...","executeId":"<task.executeId>","activityId":"...","activityName":"...","procInstId":"...","startTime":0,"createTime":0,"businessKey":"..."}`。

### 2. 数据权限排错（参照莫名只剩几条记录时优先查）
- **场景**：单据（如资金付款 `ficmp0026`）参照只显示寥寥几条供应商，但档案菜单 `aa_vendorlist` 能看到全量；直接调 `getRefData` 不传单据体 `data` 返回全量，传 `data` 才被过滤。
- **10 秒定位**：`POST /iuap-apcom-auth/u8c-auth/bill/list?serviceCode=GZTACT0110&terminalType=1&locale=zh_CN`，`billnum="gztact_dataPermissionUserReport"`、`filtersId="2005628"`、`solutionId="1000352776"`，`commonVOs` 传 `userIds: ["<userId>"]` 或 `managerReferIds: ["2672052221219073"]`（供应商）；若返回 `roleCode=null` + `controlEntityTypeName="高级设置"`，即「特殊数据权限（`DATAPERMISSION003`）」挂在个人名下的白名单限制。

### 3. 供应商档案全量查询与银行账户维护（`aa_vendorlist`）
- **全量供应商（含全组织分配）**：`POST /iuap-apdoc-vendor/bill/list?serviceCode=aa_vendorlist&locale=zh_CN&terminalType=1`（⚠️ 必须用 `totalCount: 1` + `pageSize: 50` 翻页；去掉默认 `vendorApplyRange_isCreator=1` 可拿全组织分配记录）。
- **查询网点档案（带联行号）**：`POST /iuap-apdoc-vendor/bill/ref/getRefData?terminalType=1&serviceCode=aa_vendorlist&locale=zh_CN`，`refCode="ucfbasedoc.bd_bankdotref"`，`simpleVOs: [{"field":"name","op":"like","value1":"<关键词>"}]`（优先选带 `linenumber` 联行号的支行记录）。
- **补录供应商银行账户**：先 `GET /iuap-apdoc-vendor/bill/detail?billnum=aa_vendor&id=<vid>&orgId=<orgId>&serviceCode=aa_vendorlist&terminalType=1` 取完整详情，主表与 `vendorextends` 置 `_status="Update"`，`vendorbanks` 追加含 `_status="Insert"`、`defaultbank=true`、`stopstatus=false`、`accountType=0`、`country`/`currency`/`bank`/`openaccountbank`/`accountname:{zh_CN}`/`account` 的行后，`POST /iuap-apdoc-vendor/bill/save?action=save&terminalType=1&serviceCode=aa_vendorlist&locale=zh_CN`（`body={"billnum":"aa_vendor","data":JSON.stringify(detail)}`），保存后可用资金付款 `yssupplier.aa_vendorbankref` 验证即时带出。
- **`fiaai008`（科目对照）`blnIncludeSubNode=true` 上下级部门遮蔽陷阱**：启用「包含下级」时，匹配按表体 `sortNum` **自上而下命中即停**。若上级部门行（如 `集成供应中心 → 5101*`）的 `sortNum` 小于其下级子部门行（如 `采购控本部 → 6602*`），子部门会永远被上级行截胡。解决：将更细粒度的**子部门行 `sortNum` 排在父部门行之前**（全部保留原行 ID，仅调整 `sortNum` 并置 `_status="Update"`），保存后可调 `POST /yonbip-fi-eaai/recompute/logAsyncRecompute?serviceCode=fiaai020&terminalType=1&busiObj=clue&locale=zh_CN&sbillno=fieaai_accplatformlog_event_list`（`{"ids":["<logId>"],"mode":0}`）单笔重推验证。
- **`fiaai024`（影响因素关联）费控结算类单据现金账户漏配**：`GROUPRBSM004 银行类` 同时以 `企业现金账户`（`1444069177231409154`）和 `企业银行账户`（`1444068902353502208`）作为影响因素；若某结算会计事务（如 `个人借款(结算)`、`通用费用（结算）`）在 `fiaai024` 中仅配了 `企业银行账户` 而未关联 `企业现金账户`，现金结算单即使表体已选企业现金账户且 `fiaai008` 已配 `1001 库存现金`，仍会报会计科目为空。
