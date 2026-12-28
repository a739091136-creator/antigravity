---
name: yonsuite-workflow-script
description: >-
  Use this skill when designing, writing, debugging, or verifying Workflow
  Script Activity nodes (脚本环节 / 脚本取值 / 流程变量设置) in Yonyou BIP /
  YonSuite (YS / U8C3.0) workflows (iuap-apcom-workflownew / XTLCZX007) —
  including defining process variables (单值/数组, 文本/数值), writing
  AbstractTrigger scripts that read document/workflow context from
  param.variablesMap and param.businessKey, querying approvers or routing
  values via ObjectStore.queryByYonQL, returning single/multi approvers
  (user_id, Array, dataType="staff", or multiVar JSON), enabling versions
  (保存并启用), binding process variables to downstream approval nodes
  (直接选人 → 流程变量), branch conditions, progressive exit rules, or timeout
  notifiers, and troubleshooting via script logs and 流程仿真.
---

# YonSuite（YS / U8C3.0）工作流「脚本环节」动态取值开发规范

本技能沉淀用友 YonSuite / BIP 工作流新版设计器（`iuap-apcom-workflownew` / `XTLCZX007`）中通过 **`脚本环节` + `流程变量` + `AbstractTrigger` 后端脚本 + `YonQL`** 动态计算审批人或流程路由变量的完整操作流程、入参/出参契约、代码模板与排坑清单。

> **详细参考（按需读取）**：
> - `param` 入参全量表、5 种返回值契约、5 套防御级生产脚本模板、YonQL 实体速查、方案对比与排错表：[script-node-patterns.md](./references/script-node-patterns.md)
> - 如需采用「对照表 + 单据表头特征字段 + `#AROUND_PROCESS` 后端插件 + 按业务数据选人」方案：参见同级技能 `yonsuite-workflow-approver`
> - 自建对照表实体建模与 Excel 导入：参见同级技能 `yonbuilder-app-builder`
> - **前置检查（必做）**：开始任何 YS 相关实操前，先确认专用 Chrome（`9222` 端口）与 `yonsuite-cdp-capture` 抓包进程已就绪；否则先拉起并提示用户完成登录后再继续（详见 `yonsuite-cdp-capture`）。

---

## 阶段一：核心架构与入口定位（先辨清机制，不找错入口）

1. **新版设计器变量维护入口（无顶部独立菜单）**：
   - 在新版工作流设计器（`XTLCZX007`）中，顶部 `高级` 菜单仅含 `自定义动作名称` / `流程字段权限` 等，**没有独立的 `流程变量设置` 按钮**。
   - 流程变量统一在 **`扩展 → 脚本环节`** 节点的右侧属性面板点击 **`编辑`**（打开 `流程变量设置` 抽屉）中新增和维护；同一个变量可在不同 `脚本环节` 被多次赋值或关联不同脚本。
2. **画布拓扑铁律**：
   - `脚本环节` 必须放置在消费该变量的审批环节、分支或逐级环节**之前**（上游）。
   - 多条上游分支连线可直接汇入同一个 `脚本环节`，再输出到下游审批节点（如 `分支46` / `分支37` → 脚本环节「上级机构负责人」→ 审批环节「上级机构负责人」）。
3. **严防混淆两类工作流脚本**：
   - **`脚本环节`（变量取值脚本，本技能核心）**：基于 **`AbstractTrigger`**（`execute(context, param)`），返回值直接赋给流程变量；**标准模块（人力 HREM / 供应链等）与低代码单据均适用**。
   - **顶部 `高级 → 脚本`（生命周期回调脚本）**：基于 **`AbstractWorkflowAPIHandler`**（`processInstanceStart` / `activityComplete` / `processInstanceEnd`），**仅应用构建（低代码）领域开放**且需配合 `是否支持函数` 参数。`XTLCZX007` 帮助文档 2.23 节配图展示的是该回调类，**切勿照搬到 `脚本环节`**。

---

## 阶段二：配置 `脚本环节` 与下游消费节点

### 1. 配置 `脚本环节` 与 `流程变量设置`
1. 从左侧 **`扩展`** 拖入 **`脚本环节`**（深色 `</>` 图标），接入流程中需要动态算人/算值的位置之前。
2. 选中该节点，在右侧属性面板点击 **`编辑`** 打开 `流程变量设置` 抽屉，点击 **`增行`** 维护以下列：
   - **`变量编码`**（最长 255，流程内唯一；**多变量返回 `bindType: "multiVar"` 时用作 JSON Key**）。
   - **`变量名称`**（最长 64，下游选人/分支下拉框展示名称，如 `大区负责人`）。
   - **`数据结构`**：**`单值`**（单审批人 / 单条件值）或 **`数组`**（多审批人集合）。
   - **`数据类型`**：**`文本`**（用户 ID / 人员 ID / 编码）或 **`数值`**（金额/天数/等级等）。
   - **`关联脚本`**：下拉选择同领域已有脚本（点右侧 **`编辑`** 打开 `funcScript` 编辑器），或直接在下拉框底部输入新脚本名称后点 **`新增`** 创建并自动绑定。**⚠️ `createFunction` 脚本名称禁止包含中文**（否则报 `errcode: 30002, 不能包含中文`），须使用纯英文 ASCII（变量显示名可用中文）。
3. 确认保存抽屉设置（节点属性表会展示 `序号 | 流程变量名称 | 关联脚本`）。

### 2. 配置下游消费点（支持 4 类位置）
1. **动态选人（最常用）**：
   - 下游普通审批环节 → **`选人` → `选择参与人` → `直接选人` → `流程变量`** 页签 → 勾选目标变量（如 `大区负责人`）。
   - 核对 **`操作 → 常用`**：
     - **`多人处理时的方式`**：返回 `数组` 多审批人时必确认 `抢占`（任一人通过）/ `并行`（会签）/ `串行`。
     - **`找不到人跳过`**：若脚本查无审批人返回 `''` / `[]` 且业务允许放行而非阻断，务必勾选。
     - **`连岗审批`**：如选 `连续连岗`，注意官方限制——**若后一环节开启了 `指派`，当前环节连岗不生效**。
2. **分支条件**：`分支 → 分支设置` → 左侧条件选 **`流程变量`** + 运算符与目标值。
3. **逐级环节跳出条件**：`逐级环节 → 选人 → 条件跳出规则 → 跳出条件` → 选 **`流程变量`**。
4. **时限非当前办理人**：`审批环节 → 高级 → 时限 → 非当前办理人 → 到期时间及发送人` → 选 **`流程变量`**。

---

## 阶段三：编写 `AbstractTrigger` 取值脚本

详细协议与 5 套生产模板见 [script-node-patterns.md](./references/script-node-patterns.md)。

### 1. 标准代码结构
```javascript
let AbstractTrigger = require('AbstractTrigger');
class MyTrigger extends AbstractTrigger {
  execute(context, param) {
    // 1) 从 param.variablesMap / param.businessKey 获取单据与流程上下文
    // 2) 通过 ObjectStore.queryByYonQL(sql, domainKey) 查询审批人或业务值
    // 3) 按返回值契约返回结果
    return '';
  }
}
exports({ entryPoint: MyTrigger });
```

### 2. 入参 `param` 探底与读取规范
- `param` 包含 6 个标准字段：`variablesMap`（前置全部流程/单据变量）、`businessKey`（单据 ID，部分场景可能为 `billNum_billId`）、`procInstId`、`procDefId`、`source`、`yht_access_token`。
- **点号嵌套键必须用方括号访问**：不同单据注入 `variablesMap` 的键名各异（如 `deptid`、`regdeptid`、`olddeptid`、`newdeptid`、`candidateId.currentJob.deptId`），含 `.` 的键**必须写 `param.variablesMap['candidateId.currentJob.deptId']`**。
- **首次开发先做安全探针**：若不确定某单据注入了哪些键，临时打印 `console.error(JSON.stringify({ businessKey: param.businessKey, source: param.source, variablesMap: param.variablesMap }))`，在脚本编辑器右上角 **`日志`** 中查看实参。
  - ⚠️ **安全红线**：**不要在生产脚本中保留 `console.error(JSON.stringify(param))`**，因为完整 `param` 包含 `yht_access_token` 鉴权凭证，且会产生大量冗余错误日志。

### 3. `YonQL` 查询与防御规范
- 使用 `ObjectStore.queryByYonQL(sql, domainKey)` 跨域取数（如 `'ucf-org-center'` 查 `bd.adminOrg.AdminOrgVO` 的 `level` / `parent` / `path` / `principal` / `branchleader`；`'ucf-staff-center'` 查 `bd.staff.Staff` 或 `bd.staff.StaffNew` 的 `user_id`）。
- **6 条防御铁律**：
  1. **严禁无保护访问 `res[0].xxx`**：每次 `queryByYonQL` 后必须判 `res && res.length > 0` 以及字段非空，避免部门缺负责人或员工未绑定用户时抛 `TypeError` 中断流程。
  2. **向上爬组织树加防死循环护栏**：按 `level` / `parent` 逐级上溯（如找二级部门负责人）时，除了 `level > targetLevel`，还须检查 `parent` 非空并设最大迭代上限（如 `guard < 20`）。
  3. **遵循 YonQL 语法限制**：显式列字段（禁 `SELECT *`）、`WHERE` 不写布尔字面量（`= true`/`= false`）、查组织加 `enable = 1`。
  4. **单据缺字段时用 `businessKey` 反查**：若目标字段不在 `variablesMap` 中，先解析 `param.businessKey` 得到单据主键，再通过 `ObjectStore.queryByYonQL` 查单据主子表。
  5. **禁止在循环内调用 `ObjectStore.queryByYonQL`**：YonBuilder 静态校验会直接拦截保存（报错 `010-503-130500: 禁止在循环内执行查询`）；须合并为单次查询或 `IN (...)` 批量查出后在 JS 内存匹配。
  6. **避开 `YonQL LIKE` 与 `AdminOrgVO` 部门行 `orgid` / 公司行 `parent` 陷阱**：实测部分租户对 `AdminOrgVO` / `Staff` 名称使用 `name like '%关键词%'` 会返回空数组；`bd.adminOrg.AdminOrgVO` 中 `orgtype = 2`（部门）行的 `orgid` 等于部门自身 `id`（非所属公司），查公司直属一级部门须写 `where enable = 1 and orgtype = 2 and parent = '<orgId>'` 并在 JS 中过滤名称；而公司级上下级树（`orgtype = 1`，如配合 `RoleUserDataPermissionVO` 的 `child://`）须查 **`org.func.BaseOrg.parent`**（`AdminOrgVO` 业务单元行 `parent` 常为空）。

### 4. 返回值契约（严格按规范，勿抄占位示例）
- **单变量绑定**（匹配该行 `数据结构`：`单值` / `数组`）：
  1. 单值：`return yhid;`（字符串或数值）
  2. 数组：`return ['uid1', 'uid2'];`（多审批人时 `数据结构` 选 **`数组`**；**⚠️ 无匹配结果时切勿直接 `return []`**，会触发 `Range [1, 0) out of bounds for length 0` 脚本异常，须改返回 **`''`** 让下游审批节点干净触发「未找到参与人」）
  3. JSON 包装：`return { data: yhid };` 或 `return { data: ['uid1', 'uid2'] };`
  4. 指定人员 ID：`return { dataType: 'staff', data: staffId };`（或数组）
- **选人 ID 类型铁律**：用于 `直接选人 → 流程变量` 时，**默认返回值必须是用户 ID（`Staff.user_id` / `yhtUserId`）**；仅当返回 JSON 显式声明 **`dataType: "staff"`** 时引擎才按员工 ID（`Staff.id` / `AdminOrgVO.principal`）解析，**不支持其他 `dataType`**。
- **多变量一次赋值（`multiVar`）**：单脚本可同时给多个流程变量赋值，Key 必须严格等于各行的 **`变量编码`**：
  ```javascript
  return {
    bindType: 'multiVar',
    variables: {
      '001': yhid,
      '002': ['uid1', 'uid2'],
      '003': { dataType: 'staff', data: staffId }
    }
  };
  ```
- ⚠️ **避免照抄官方文档占位图**：`流程变脚本指南` 第 2 节截图里的 `return {res};` 仅为演示编辑器操作，**不是合法返回结构**（合法封装键为 `data` 或 `bindType: "multiVar"` + `variables`）。

---

## 阶段四：启用、仿真验证与交付验收

1. **必须点击 `保存并启用`**（不是仅点 `保存`）：
   - 在脚本编辑器点击 **`保存并启用`**，并在顶部 **`版本 → 查看版本`** 确认目标版本带有 **`启`** 标识；仅保存草稿不会被工作流运行时加载。
2. **先仿真 / 测副本，再发布正式流**：
   - 在审批流设计器先点 **`保存`**（不覆盖线上发布版本），优先使用副本流程（如 `*_copy1`）配合 **`流程仿真`** 或测试单据验证：
     - 正常命中路径（单人 / 多人数组）；
     - 边界路径（部门已在目标层级或更高层、部门无 `principal`/`branchleader`、员工无 `user_id`、字段为空）。
   - 打开脚本编辑器顶部 **`日志`**（默认查近 7 天，可按日志编码或关键字检索）核对执行轨迹与返回值；私有化/运维排查可查 `/data/logs/app/iuap-apcom-workflownew/yms-application.log`。
3. **上线前清理与交付清单**：
   - [ ] 调试期 `console.error(...)` 已移除或脱敏（严禁残留完整 `param` 日志泄露 `yht_access_token`）。
   - [ ] 正式脚本已 **`保存并启用`**，编辑器 0 报错，已记录启用版本号（如 `V6`）。
   - [ ] `流程变量设置` 中的 `变量编码`、`数据结构`（`单值`/`数组`）、`数据类型` 与脚本返回值结构完全一致。
   - [ ] 下游节点已正确绑定 `流程变量`，并确认多人策略（`抢占`/`并行`/`串行`）与空人策略（`找不到人跳过`）。
   - [ ] 如已获授权发布审批流，执行 **`保存并发布`** 后刷新重载设计器复查持久化状态。
