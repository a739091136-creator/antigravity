# YonSuite 仪表板（report-21）与行级数据权限参考手册

本文档沉淀用友 YonSuite / BIP（YS / U8C3.0）构建销售/业务分析仪表板、SQL 语义模型及行级数据权限（RLS）时的实测表结构方法论、探测模板、权限表达式与高频避坑清单。

---

## 1. 数据源与物理表摸底方法

### 1.1 两种查询仓数据源规范差异

| 数据源 | 常见表限定写法 | 租户隔离 | 备注 |
| :--- | :--- | :--- | :--- |
| **`TP查询仓-供应链`** (`MYSQL8`) | `${context('mdd_schema.ustock')}.st_salesout`、`${context('mdd_schema.productcenter')}.merchantapplyrange`（同时兼容直连 `iuap_apdoc_basedoc.*`、`iuap_apdoc_coredoc.*`） | `T0.ytenant_id = '${var('租户id')}'` | 推荐用于供应链/销售类 SQL；不支持在 `选择字段` 中配 `BIP数据权限` |
| **`TP查询仓-公共`** | 直连 schema（如 `uorders.orders`、`iuap_apdoc_basedoc.bd_cust_doc`） | 按表字段补充 `ytenant_id` | 适合公共/跨领域业务对象 |

### 1.2 用 `业务模型管理` 查物理表与特征字段（关键隐性操作）

在设计器里直接盲猜字段容易出错（例如 `merchant` 表无 `code`/`name`，实际为 **`cCode`/`cName`**；`merchant_principal` 表可能是空的 **0 行**，真正生效的是 **`principal`**）。标准排查顺序：

1. 打开 `业务模型管理`，全局搜索实体或中文业务名（如 `销售出库单`、`客户档案`、`负责人`、`员工`、`部门`）。
2. 逐项核实：
   - `schema` / `服务域` / `表名`
   - 属性的 **`表字段名`**（为空时通常等于属性 `编码`，如 `st_salesouts.natSum`）
   - 特征字段展开子项：通常映射到 `*_character_1` / `*_character_define_1` 表的 `vcolN`，若为 `单选引用` 自定义档案，再根据目标 `URI` 编码关联 `iuap_apdoc_basedoc.bd_cust_doc`（例如客户等级 `T_20009` → `merchant_character_1.vcol2` → `bd_cust_doc.id`，取 `bd_cust_doc.name`）。
3. **销售出库常用已验证映射示例**：
   - 主子表：`ustock.st_salesout` (`T0`) `INNER JOIN ustock.st_salesouts` (`T1`) `ON T0.id = T1.imainid`
   - 常用字段：`T0.vouchdate`（单据日期）、`T0.audit_date`、`T0.status`（已审=`1`）、`T0.verifystate`（已批=`2`）、`T0.write_off_status`（未冲销=`0`）、`T0.department`（销售部门）、`T0.isalesorg`（销售组织）、`T0.iCustID`（客户）、`T1.natSum`（本币含税金额）、`T1.natMoney`（本币无税金额）
   - 客户与默认业务员（防翻倍）：
     - `iuap_apdoc_coredoc.merchant`（`m.id = T0.iCustID`，编码 `m.cCode`、名称 `m.cName`）
     - `productcenter.merchantapplyrange`（`mar.merchantId = T0.iCustID AND mar.orgId = T0.isalesorg`）
     - `iuap_apdoc_coredoc.principal`（`p.imerchantid = T0.iCustID AND p.merchantapplyrangeid = mar.id AND p.bdefaultprincipal = 1`）
     - `iuap_apdoc_basedoc.bd_staff`（`s.id = p.cprofesssalesman`，部门 `s.dept_id`）
   - 部门与员工主职表：`iuap_apdoc_basedoc.org_orgs`（`id, code, name, parentid, principal, path, level, isEnd, enable`）、`iuap_apdoc_basedoc.bd_staff_mainjob`（核对与 `bd_staff.dept_id` 是否一致）。

---

## 2. 保存语义模型前必跑的 4 类探测 SQL

在 `语义模型` 新增页（不保存）用 `SQL预览` 执行：

### 2.1 状态分布、红字与金额基准

```sql
SELECT
  T0.status,
  T0.verifystate,
  T0.write_off_status,
  COUNT(DISTINCT T0.id) AS doc_cnt,
  COUNT(T1.id) AS line_cnt,
  SUM(CASE WHEN T1.natSum < 0 THEN 1 ELSE 0 END) AS neg_lines,
  ROUND(SUM(T1.natSum), 2) AS sum_all,
  ROUND(SUM(CASE WHEN T0.vouchdate >= '2026-12-01' AND T0.vouchdate < '2027-01-01' THEN T1.natSum ELSE 0 END), 2) AS sum_month
FROM ${context('mdd_schema.ustock')}.st_salesout T0
INNER JOIN ${context('mdd_schema.ustock')}.st_salesouts T1 ON T0.id = T1.imainid
WHERE T0.ytenant_id = '${var('租户id')}'
GROUP BY T0.status, T0.verifystate, T0.write_off_status
ORDER BY doc_cnt DESC
```

### 2.2 子表/负责人关联基数检查（防 N 倍翻倍）

```sql
SELECT
  COUNT(*) AS raw_lines,
  COUNT(DISTINCT T1.id) AS distinct_lines,
  SUM(CASE WHEN p.cprofesssalesman IS NULL THEN 1 ELSE 0 END) AS null_owner_lines,
  ROUND(SUM(T1.natSum), 2) AS sum_nat_sum
FROM ${context('mdd_schema.ustock')}.st_salesout T0
INNER JOIN ${context('mdd_schema.ustock')}.st_salesouts T1 ON T0.id = T1.imainid
LEFT JOIN ${context('mdd_schema.productcenter')}.merchantapplyrange mar
  ON mar.merchantId = T0.iCustID AND mar.orgId = T0.isalesorg AND mar.ytenant_id = '${var('租户id')}'
LEFT JOIN iuap_apdoc_coredoc.principal p
  ON p.imerchantid = T0.iCustID AND p.merchantapplyrangeid = mar.id
  AND p.bdefaultprincipal = 1 AND p.ytenant_id = '${var('租户id')}'
WHERE T0.ytenant_id = '${var('租户id')}'
  AND T0.status = 1 AND T0.verifystate = 2 AND T0.write_off_status = 0
```

> **判据**：`raw_lines` 必须等于 `distinct_lines`，且 `sum_nat_sum` 必须与 2.1 基准 **0.00 差异**。

### 2.3 `org_orgs.path` 分隔符与空串检查

```sql
SELECT
  COUNT(*) AS total,
  SUM(CASE WHEN principal IS NULL THEN 1 ELSE 0 END) AS pri_null,
  SUM(CASE WHEN principal = '' THEN 1 ELSE 0 END) AS pri_empty,
  SUM(CASE WHEN path IS NULL THEN 1 ELSE 0 END) AS path_null,
  SUM(CASE WHEN path LIKE '%|' THEN 1 ELSE 0 END) AS path_pipe,
  SUM(CASE WHEN path LIKE '%/' THEN 1 ELSE 0 END) AS path_slash
FROM iuap_apdoc_basedoc.org_orgs
WHERE ytenant_id = '${var('租户id')}'
```

### 2.4 单据部门 vs 业务员人事部门差异检查

统计 `T0.department <> s.dept_id` 的行数占比，提前决定权限归属是“跟单据部门走”、“跟客户负责人及其人事部门走”还是取并集，并核对 `bd_staff.dept_id` 与 `bd_staff_mainjob.dept_id` 是否一致。

---

## 3. 可用权限标签与系统变量速查（实测有效）

| 表达式 | 含义 | 对应库表字段 / 格式 |
| :--- | :--- | :--- |
| `${label('staffId')}` | 当前登录员工 ID | 匹配 `bd_staff.id` / `org_orgs.principal` |
| `${label('staffCode')}` / `${label('staffName')}` | 员工编码 / 姓名 | 匹配 `bd_staff.code` / `name` |
| `${label('deptId')}` / `deptCode` / `deptName` | 当前登录人所属部门 | 匹配 `org_orgs.id` / `code` / `name` |
| `${label('orgId')}` / `${label('orgList')}` | 当前组织 / 组织列表 | 逗号分隔 ID |
| `${label('roleCode')}` | 当前登录人角色编码集合 | **逗号分隔**（用 `FIND_IN_SET` + `REPLACE(..., ' ', '')` 判断） |
| `${label('roleId')}` / `${label('roleName')}` | 角色 ID / 角色名称列表 | 逗号分隔 |
| `${var('租户id')}` | 当前租户 ID | 匹配 `ytenant_id` |
| `${var('userId')}` | 用户中心 UUID | 匹配 `bd_staff.user_id` |

> **关键区分**：`语义模型` / `仪表板` 列表行 `... -> 设置对象权限` 仅控制对象本身的查看/编辑/删除权限，**不会过滤表内业务行**。

---

## 4. SQL 行级数据权限（RLS）完整模板

适用场景：
- 指定管理员/管理层角色（如 `GLY`、`YWGLY1`）看全量；
- 普通业务员看自己负责的客户（`p.cprofesssalesman`）；
- 区域/部门负责人看本部门及**下级全部子部门**下业务员负责的客户 + 本人负责的客户（按客户归属控权，不截断跨部门单据）。

```sql
SELECT
  COALESCE(dept.name, '未分配') AS 所属部门,
  COALESCE(s.name, '未分配') AS 客户所有人,
  m.cCode AS 客户编码,
  m.cName AS 客户名称,
  COALESCE(lvl.name, '未维护') AS 客户级别,
  SUM(T1.natSum) AS 销售额
FROM ${context('mdd_schema.ustock')}.st_salesout T0
INNER JOIN ${context('mdd_schema.ustock')}.st_salesouts T1
  ON T0.id = T1.imainid
LEFT JOIN iuap_apdoc_basedoc.org_orgs dept
  ON dept.id = T0.department
LEFT JOIN iuap_apdoc_coredoc.merchant m
  ON m.id = T0.iCustID
LEFT JOIN ${context('mdd_schema.productcenter')}.merchantapplyrange mar
  ON mar.merchantId = T0.iCustID
  AND mar.orgId = T0.isalesorg
  AND mar.ytenant_id = '${var('租户id')}'
LEFT JOIN iuap_apdoc_coredoc.principal p
  ON p.imerchantid = T0.iCustID
  AND p.merchantapplyrangeid = mar.id
  AND p.bdefaultprincipal = 1
  AND p.ytenant_id = '${var('租户id')}'
LEFT JOIN iuap_apdoc_basedoc.bd_staff s
  ON s.id = p.cprofesssalesman
LEFT JOIN iuap_apdoc_basedoc.org_orgs s_dept
  ON s_dept.id = s.dept_id
LEFT JOIN iuap_apdoc_coredoc.merchant_character_1 mc
  ON mc.id = m.merchant_character
LEFT JOIN iuap_apdoc_basedoc.bd_cust_doc lvl
  ON lvl.id = mc.vcol2
WHERE T0.ytenant_id = '${var('租户id')}'
  AND T0.status = 1
  AND T0.verifystate = 2
  AND T0.write_off_status = 0
  <#if (param('startDate')!'') != ''>
  AND T0.vouchdate >= DATE('${param('startDate')}')
  </#if>
  <#if (param('endDate')!'') != ''>
  AND T0.vouchdate < DATE_ADD(DATE('${param('endDate')}'), INTERVAL 1 DAY)
  </#if>
  AND (
    -- 1. 全量查看白名单（扩展财务/高管只需新建角色并加入此处）
    FIND_IN_SET('GLY', REPLACE('${label('roleCode')}', ' ', '')) > 0
    OR FIND_IN_SET('YWGLY1', REPLACE('${label('roleCode')}', ' ', '')) > 0
    OR (
      '${label('staffId')}' <> ''
      AND (
        -- 2. 普通业务员：本人负责的客户
        p.cprofesssalesman = '${label('staffId')}'
        -- 3. 部门/区域负责人：所负责部门及其全部下级子部门下业务员负责的客户
        OR EXISTS (
          SELECT 1
          FROM iuap_apdoc_basedoc.org_orgs mgr_dept
          WHERE mgr_dept.ytenant_id = '${var('租户id')}'
            AND mgr_dept.principal = '${label('staffId')}'
            AND mgr_dept.enable = 1
            AND (
              s_dept.id = mgr_dept.id
              OR (
                mgr_dept.path IS NOT NULL
                AND mgr_dept.path <> ''
                AND s_dept.path LIKE CONCAT(
                  CASE
                    WHEN RIGHT(mgr_dept.path, 1) = '|' THEN mgr_dept.path
                    ELSE CONCAT(mgr_dept.path, '|')
                  END,
                  '%'
                )
              )
            )
        )
      )
    )
  )
GROUP BY
  COALESCE(dept.name, '未分配'),
  COALESCE(s.name, '未分配'),
  m.id,
  m.cCode,
  m.cName,
  COALESCE(lvl.name, '未维护')
```

> **替代方案（特例较多时）**：在 `数字化建模 > 报表平台 > 系统管理 > 权限标签` 新增自定义标签并在 `用户权限标签矩阵` 按人维护可看区域/人员，或在方案 A 基础上以 `OR` 叠加自定义权限标签兜底。

---

## 5. 5 类角色模拟验证清单

保存动态 SQL 前，用字面值替换 `roleCode` 与 `staffId` 逐一验证：

1. **管理员白名单**（含 `GLY`/`YWGLY1`）：行数、金额与无权限 SQL 基准 **0.00 差异**。
2. **上级部门负责人**（如挂在中心/大区上级节点）：确认覆盖所有下级部门，且排查兄弟中心（如挂在其他中心的 `电商运营部`）是否符合预期。
3. **末级区域负责人**：确认仅含该部门（及本人）负责客户，与独立查询 **0.00 差异**。
4. **普通销售业务员**：`COUNT(DISTINCT 客户所有人)` 必须为 `1`（本人），与独立查询 **0.00 差异**。
5. **无权限虚拟账号**（`roleCode='CC01'`、`staffId='0000000000000000000'`）：必须返回 **`0` 行**。

---

## 6. 高频避坑清单

1. **日期筛选上界漏数**：`vouchdate <= '${param('endDate')}'` 在字段含时分秒时可能漏掉末日数据，统一改用 `< DATE_ADD(DATE('${param('endDate')}'), INTERVAL 1 DAY)`。
2. **模型参数未同步到仪表板**：只有 SQL 中**实际被使用**的参数才会自动同步到仪表板 `模型参数绑定` 并生成同名 `分析参数`；多模型共用同一对 `startDate/endDate` 时，在 `参数设置 -> 模型参数绑定` 手动绑定到共用参数；后续改动模型字段/参数需在仪表板点 **`更新模型`**。
3. **`轻量版` 功能受限**：`轻量版` 仪表板只能拖放已保存 `卡片`；需要 `排名图`、`分组表`、`全局筛选面板`、自定义格式和 `联动设置` 时应切到 **`专业版`**。
4. **`万` 单位被个人首选覆盖**：配置 `缩放比例 = 10000` + `后缀 = 万` + `小数位数 = 2` 时，必须**关闭 `启用首选项数据格式`**，并在标签里开启 **`显示为格式化值`**。
5. **默认联动防环**：`A -> B + C`、`B -> C` 生效后，系统会自动禁用 `B -> A` 以防循环联动，属正常行为；再次点击已选中项即可解除联动；**跨模型联动**必须手动配置字段映射（如 `所属部门 -> 所属部门`、`客户所有人 -> 客户所有人`、`客户编码 -> 客户编码`）。
6. **返回条数默认 200**：若大区或业务员超过 200 人/部门，记得在图表属性调大 **`返回条数`** 避免静默截断。
7. **无 `cprofesssalesman` 客户的归属**：若权限严格按客户负责人控制，空负责人客户仅对白名单角色可见，需明确告知业务维护专管业务员。
8. **保存语义模型弹出引用提示**：修改已被仪表板引用的语义模型保存时会弹出提示，确认无字段/参数破坏性改动后点击 `修改` 完成保存（HTTP 200），再刷新仪表板预览验收。
9. **截图留证防陈旧**：在仪表板预览态切换 `统计日期` 区间后，务必**点击查询按钮并等待图表与表格重绘完成**再截图核验，避免日期框已是新月、图表仍显示旧月。
10. **无意义测试模型清理**：用于探测 SQL 的临时模型尽量不保存；若意外生成了草稿壳记录，收尾时务必在列表删除，保持目录整洁。
11. **脚本表编码 20 字符硬上限**：`report-28` SQL 脚本表编码（表名）校验 `长度不能超过20`（外层语义模型编码无此限制），命名时提前截短（如 `t_customer_sales_col`、`t_cust_order_alert`）。
12. **`排名图` 负数柱条偏移修复**：当个别业务员当月净回款为负（退款 > 收款）导致 `0` 轴右移、名次与正柱之间出现空白时，**使用 `数据过滤 -> 聚合过滤`（`[求和]回款额 > 0`，空值不返回数据）**，**严禁用行级 `普通过滤`**（否则会误删正数业务员名下的正常退款抵减，造成净额虚增）。
13. **加权比率防错误 `SUM`**：`回款率` 等比率字段不要作为普通原始度量放入语义模型 SQL；在仪表板 `自定义字段` 中用 `IF SUM([销售额]) = 0 THEN NULL ELSE SUM([回款额]) / SUM([销售额]) END`，并将 `行合计设置` 设为 `聚合依据 = 明细数据`、`聚合类型 = 指标聚合类型`，确保总计行精准且除零显示空白。
14. **一客一行去合并排行表与 `客户下单预警` 模式**：
    - `分组表` 取消全部维度 `合并` 勾选 + 关闭维度 `小计` + `自定义排序`（删默认维度排序行，改按度量降序）+ `支持表头排序`；
    - 预警表使用 **0 参数独立语义模型**（`HAVING DATEDIFF(CURDATE(), MAX(DATE(o.vouchdate))) > 30`），在 `统计日期` 切月时保持不变；关闭 `行合计`（天数不求和），设整数/0 小数/无千分位/居中，并用 `条件格式 -> 突出单元格规则 -> 大于` 整格红底 `#E04F4F` + 白字 `#FFFFFF`。
15. **三列并行布局与栅格等高**：顶部 3 张 `排名图` 用 `24` 列均分为 `8 + 8 + 8` 同行同高；下方多张通栏明细表扩展总栅格行时务必选 **`保持组件栅格数`**，统一设为 `17` 栅格行（约 `473~474px`）。

---

## 7. 扩展多模型 SQL 模板（订单+回款一客一行 / 无参数下单预警）

### 7.1 客户订单销售额 + 财务净回款一客一行（`UNION ALL` 合并）

```sql
SELECT
  COALESCE(s_dept.name, '未分配') AS 所属部门,
  COALESCE(s.name, '未分配') AS 客户所有人,
  m.cCode AS 客户编码,
  m.cName AS 客户名称,
  COALESCE(lvl.name, '未维护') AS 客户级别,
  CASE
    WHEN m.create_time IS NULL THEN '未维护'
    WHEN DATE(m.create_time) >= DATE_SUB(CURDATE(), INTERVAL 12 MONTH) THEN '拓新'
    ELSE '老客户'
  END AS 客户类别,
  SUM(agg.sales_amt) AS 销售额,
  SUM(agg.collect_amt) AS 回款额,
  SUM(agg.sales_amt) - SUM(agg.collect_amt) AS 差额
FROM (
  SELECT o.iAgentId AS cust_id,
    CAST(o.fRealMoney AS DECIMAL(24, 8)) AS sales_amt,
    CAST(0 AS DECIMAL(24, 8)) AS collect_amt
  FROM uorders.orders o
  WHERE o.ytenant_id = '${var('租户id')}'
    AND o.iDeleted = 0 AND o.verifystate = 2 AND o.status IN (1, 2)
    <#if (param('startDate')!'') != ''>AND o.vouchdate >= DATE('${param('startDate')}')</#if>
    <#if (param('endDate')!'') != ''>AND o.vouchdate < DATE_ADD(DATE('${param('endDate')}'), INTERVAL 1 DAY)</#if>
  UNION ALL
  SELECT h.customer_id AS cust_id,
    CAST(0 AS DECIMAL(24, 8)) AS sales_amt,
    CAST(h.acc_amount AS DECIMAL(24, 8)) AS collect_amt
  FROM ${context('mdd_schema.fiearapbill')}.arap_ledger_h h
  WHERE h.ytenant_id = '${var('租户id')}'
    AND h.dr = 0 AND h.object_type = '1' AND h.arap_event_type IN ('126', '127')
    AND h.status = '1' AND h.bln_effect = '1' AND h.bln_write_off = 0
    <#if (param('startDate')!'') != ''>AND DATE(h.acc_date) >= DATE('${param('startDate')}')</#if>
    <#if (param('endDate')!'') != ''>AND DATE(h.acc_date) < DATE_ADD(DATE('${param('endDate')}'), INTERVAL 1 DAY)</#if>
) agg
LEFT JOIN iuap_apdoc_coredoc.merchant m ON m.id = agg.cust_id
-- 接 owner_map (ROW_NUMBER 防跨组织翻倍) + bd_staff + org_orgs s_dept + merchant_character_1 + bd_cust_doc + RLS WHERE
GROUP BY COALESCE(s_dept.name, '未分配'), COALESCE(s.name, '未分配'), m.id, m.cCode, m.cName, COALESCE(lvl.name, '未维护'),
  CASE WHEN m.create_time IS NULL THEN '未维护' WHEN DATE(m.create_time) >= DATE_SUB(CURDATE(), INTERVAL 12 MONTH) THEN '拓新' ELSE '老客户' END
```

### 7.2 无参数客户下单预警（`DATEDIFF > 30` 天）

```sql
SELECT
  COALESCE(s_dept.name, '未分配') AS 所属部门,
  COALESCE(s.name, '未分配') AS 客户所有人,
  COALESCE(lvl.name, '未维护') AS 客户级别,
  CASE
    WHEN m.create_time IS NULL THEN '未维护'
    WHEN DATE(m.create_time) >= DATE_SUB(CURDATE(), INTERVAL 12 MONTH) THEN '拓新'
    ELSE '老客户'
  END AS 客户类别,
  m.cCode AS 客户编码,
  m.cName AS 客户名称,
  DATE_FORMAT(lo.last_order_date, '%Y-%m-%d') AS 上次下单日期,
  DATEDIFF(CURDATE(), lo.last_order_date) AS 距离上次下单天数
FROM (
  SELECT o.iAgentId AS cust_id, MAX(DATE(o.vouchdate)) AS last_order_date
  FROM uorders.orders o
  WHERE o.ytenant_id = '${var('租户id')}'
    AND o.iDeleted = 0 AND o.verifystate = 2 AND o.status IN (1, 2)
  GROUP BY o.iAgentId
  HAVING DATEDIFF(CURDATE(), MAX(DATE(o.vouchdate))) > 30
) lo
INNER JOIN iuap_apdoc_coredoc.merchant m ON m.id = lo.cust_id
-- 接 owner_map (ROW_NUMBER 防跨组织翻倍) + bd_staff + org_orgs s_dept + merchant_character_1 + bd_cust_doc + RLS WHERE
```
