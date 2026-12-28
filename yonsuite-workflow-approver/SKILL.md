---
name: yonsuite-workflow-approver
description: >-
  Use this skill when designing, implementing, debugging, or verifying dynamic
  approval-node participant routing in Yonyou BIP / YonSuite (YS / U8C3.0)
  workflows (审批流 / iuap-apcom-workflownew) — including mapping business
  objects, Excel imextmp reference mapping (参照对照), document header custom
  feature fields (特征字段 / 基础档案多选), backend #AROUND_PROCESS extension
  plugins (beforeProcess/afterProcess), cross-domain YonQL queries across
  material class trees, staff main/part-time jobs, and role org permissions
  (RoleUserDataPermissionVO), and 按业务数据选人 workflow verification.
---

# YonSuite（YS / U8C3.0）审批流动态选人标准流程

本技能沉淀在用友 YonSuite / BIP 中实现**基于业务明细分类/组织动态计算审批人**（如「计划归口部门负责人」「采购执行部门 ∩ 采购专员角色」）的可复用架构、开发规范与高频踩坑清单。

> **详细参考（按需读取）**：
> - 后端插件模板、零脏数据哨兵探针、全量跨域 `YonQL` 速查表及报错对照：[workflow-and-plugin-patterns.md](./references/workflow-and-plugin-patterns.md)
> - 纯流程 `脚本环节`（`AbstractTrigger` + `流程变量设置` + `param.variablesMap` / `businessKey` + `YonQL` 取值）完整规范：参见同级技能 `yonsuite-workflow-script`
> - 对照表实体建模与 Excel 导入基础流程：参见同级技能 `yonbuilder-app-builder`
> - 单据前端脚本与安全诊断规范：参见同级技能 `yonbuilder-frontend-script`
> - **前置检查（必做）**：开始任何 YS 相关实操前，先确认专用 Chrome（`9222` 端口）与 `yonsuite-cdp-capture` 抓包进程已就绪；否则先拉起并提示用户完成登录后再继续（详见 `yonsuite-cdp-capture`）。

---

## 阶段一：先摸底流程设计器与方案选型

### 0. 极速摸底提效规范（禁止 50+ 步逐节点盲点 UI）
1. **先查本地租户档案**：先读 `yonsuite-metadata-reference/references/tenants/`，命中则直接复用组织树、既有流程拓扑与选人公式，不重复摸底。
2. **优先 CDP 一次抓全量模型 JSON**：打开/刷新新版设计器时，通过 `yonsuite-cdp-capture` 捕获 `/iuap-apcom-workflownew/ubpm-web-process-designer-be/api/v2/processDesigner`、`/processes/<modelId>/forms`、`/processes/<modelId>/variables` 与 `POST /queryBizObjPropTree`（完整速查见 `yonsuite-metadata-reference`），5 秒拿到全部节点/分支/选人配置，替代人工逐个点击。
3. **纯内置浏览器摸底设硬预算（≤20 步）**：若未启 CDP，仅点击**目标分支 + 目标待改节点 + 1~2 个同类参考节点**，**禁止逐个点开每个节点的「操作/高级」全量开关抄录**；遇到同名分支（如多个 `分支12`）务必记录 ID 前缀与画布位置。
4. **摸底即沉淀**：首次摸底新租户或新审批流后，立即将组织编码、流程 `modelId`、核心字段与选人惯例追加写入 `yonsuite-metadata-reference/references/tenants/<tenant>.md`。

在决定写 `脚本环节` 还是用业务字段回写前，先只读核查目标审批流（`iuap-apcom-workflownew` 新版设计器 `#/newDesigner`）：

1. **新版设计器 6 个关键事实**：
   - 左侧 `扩展` 中的 **`脚本环节`** 本身即承载新版设计器的 **`流程变量设置`**（顶部 `高级` 无独立入口；选中 `脚本环节` 点击右侧 **`编辑`** 即可维护变量与关联 `AbstractTrigger` 脚本，详参同级技能 `yonsuite-workflow-script`）。
   - **`按业务数据选人` 字段暴露边界**：主表自定义项特征属性组（如 `applyOrderDefineCharacter`）及其中的 **`基础档案(多选)`（`base.user.BipUser`）** 可直接被选作参与人；而子表物料通常**不可展开**到 `manageClass`（仅 `分支设置` 条件支持展开 `productn.manageClass`）。
   - **`直接选人 → 角色` 局限**：页签内仅支持**组织级**限定；部门级过滤需在环节面板开启 `开启已选参与人限定 → 按组织/部门限定`。
   - **多条选人规则是叠加并集，不是兜底**：在 `选择参与人` 中同时添加「按部门字段选负责人 + 某兜底角色」会让两批人同时收到待办；空值防卡死应使用 `操作 → 常用 → 找不到人跳过`，人员兜底应在脚本计算阶段完成。
   - **`按公式选人` 支持直接取组织负责人**：如 `puorgDocId.principal.id`（取单据采购组织的组织负责人），适合总/子公司按组织动态找总经理，使用前需核实各组织 `principal` 维护完整性。
   - **兜底分支防「分支条件为空」校验报错**：无条件兜底分支必须配置在 **`以上都不满足执行 → 流程跳转到`**，不要留在「满足条件时」下建空条件组。
2. **推荐方案选型（3 选 1）**：
   - **方案 A（推荐长期维护）**：**对照表业务对象 + 单据表头只读特征字段 + 后端 `#AROUND_PROCESS` 扩展插件 + 审批流 `按业务数据选人`**。单据直观可见结果、可覆盖页面/下推/导入/移动端、运维改表不改流程不改代码。
   - **方案 B（纯流程动态算人）**：`脚本环节`（`AbstractTrigger` 读 `param.variablesMap` / `businessKey` 查 `YonQL` 返回 `user_id` / 数组 / `dataType: "staff"` 给流程变量，下游 `直接选人 → 流程变量`，详参 `yonsuite-workflow-script`）。适合禁止新增表头字段的场景。
   - **方案 C（纯零代码）**：`分支` / `路径表环节` / `子流程环节` + `直接选人` + `开启已选参与人限定`。仅适合映射分组少、变动极低（如 ≤10 条分支）的场景。

---

## 阶段二：需求口径与主数据核查（先对齐，后建表）

### 1. 必对齐口径
- **适用组织与分支范围**：明确是否同时覆盖集团/股份公司与各子公司分支；逐组织维护（`org + 分类`）优先于按名称模糊匹配两套表，可避免各公司部门名称不一或独立采购部错配。
- **动态部门字段**：对照表中的「各需求部门」统一取表头部门（如 `applyDept`）还是表体部门（`demandDep`）。
- **人员解析方式与兼职/多人**：按「部门 ∩ 角色」动态计算还是直存人员；是否包含**兼职**（`StaffPtJob`）；命中多人时走 `抢占` 还是 `会签`。
- **异常与兜底**：多分类/未匹配/部门∩角色无人时，是报错拦截还是放行并走兜底角色（明确一级兜底角色与二级兜底角色）。
- **字段展示与发布控制**：表头回写字段设为**只读显示**还是隐藏；线上审批流先 `保存` 仿真还是验证后直接 `保存并发布`。

### 2. 必做的真实主数据体检（避免上线大批误兜底）
1. **组织去重**：`org.func.BaseOrg` 可能存在停用重名记录（`enable = 2`），查询必须加 `where enable = 1`，并区分正式组织与测试镜像组织（如 `CS-*`）。
2. **部门与负责人**：导出或查 `bd.adminOrg.AdminOrgVO`，核对部门真实名称/编码及 `principal` 是否维护（注意 `principal` 存的是 `StaffNew.id`，不是 `user_id`）。
3. **角色与人员真实归属**：
   - 检查角色是否存在、是否已分配人员（空角色要提前标记）；
   - **实查 `StaffMainJob` / `StaffPtJob`**：很多租户下员工主职挂在上级中心（如 `采购中心` 而非下级 `采购部`），或跨公司兼职**只配了角色组织授权而未录 `StaffPtJob`**！
   - 核查 `sys.auth.RoleUserDataPermissionVO` 中授权挂在正式组织还是测试组织（`CS-*`）。
4. **分类树与重复行 Diff**：导出全量 `pc.cls.ManagementClass`，比对重名分类（如原料 vs 成品）、近义改名项及**是否存在下级子分类**（决定必须沿 `path` 向上逐级回溯匹配）。

---

## 阶段三：对照表建模、参照对照配置与批量导入

1. **业务对象建模**（详参 `yonbuilder-app-builder`）：
   - 推荐字段：`org`（必填，`org.func.BaseOrg`）、`manageClass`（必填，`pc.cls.ManagementClass`）、`planUseApplyDept`（布尔）、`planDept`（`bd.adminOrg.AdminOrgVO`）、`execUseApplyDept`（布尔）、`execDept`（`bd.adminOrg.AdminOrgVO`）、`buyerRoleCode` / `buyerRoleName`（文本，避免角色参照不稳定）、`enabled`（布尔，默认 `true`）、`memo`（备注）。
   - 建联合唯一约束 **`uk_org_manageClass`**（`org + manageClass`）。
   - 开启 `场景支持` 中的 **`导入导出 (imextmp)`** 与 **`API接口 (api)`**，**保存并发布**实体并生成 PC/移动页面。
2. **配置导入模板 `参照对照`（必做！避免 `Long` 主键报错）**：
   - 在列表页预览点击 **`导入 → 模板下载`（`下载/制作模板`）→ `更多设置 → 参照对照`**。
   - 确认并保存 **`租户级映射字段`**：组织/部门设为 **`编码`**，物料分类设为 **`分类编码`**。未配置时导入含 `Long` 主键参照（如 `pc.cls.ManagementClass`）的编码字符串会报 `NumberFormatException: ... cannot be normalized`。
3. **程序化生成导入文件并校验**：
   - 基于模板自身的 `参照` 页校验全部编码唯一性与合法性后再上传导入（`新增` 模式），确认 `失败 0 条` 并抽检代表行（含动态开关行、留空行、跨级父分类行、多公司差异行）。

---

## 阶段四：单据表头只读特征字段绑定

1. 在 **`特征`**（`base_characterlist`）新建并启用特征字段：
   - 部门类字段：`基础档案`（单选），引用 `部门树`（`ucf-org-center.bd_adminorgsharetreeref` / `bd.adminOrg.AdminOrgVO`）。
   - 人员类字段（支持多人）：**`基础档案(多选)`**，引用 `用户参照`（`u8c-auth.ba_user_ref` / `base.user.BipUser`，存储 `yhtUserId` UUID，与 `bd.staff.StaffNew.user_id` 一致）。
2. 在 **`单据自定义项设置`**（`mdd_customSetList`）将字段绑定至目标单据主表自定义项特征实体父类（如 `pu.applyorder.ApplyOrderDefineCharacterParent`）。
3. 在单据页面模板（如 `请购单显示模板`）将字段设为 **显示 + 只读** 并保存（HTTP 200）。
4. 刷新审批流设计器，确认 **`按业务数据选人`** 中能直接勾选到部门字段与多选人员集合字段。

---

## 阶段五：后端 `#AROUND_PROCESS` 扩展插件开发与验证

详细代码模板与 YonQL 规范见 [workflow-and-plugin-patterns.md](./references/workflow-and-plugin-patterns.md)。

1. **挂载扩展点**：`应用构建 → 目标扩展应用 → 数据建模 → 目标单据 → 插件管理 → 扩展插件`，将**同一份后端脚本**同时绑定到 **`#save#AROUND_PROCESS`** 与 **`#submit#AROUND_PROCESS`**（如有下推/API 入口则同样覆盖）。
2. **先跑零脏数据哨兵探针**（确认 `newBillVO` 真实结构）：
   - 如表头 `memo` 被模板隐藏，可用远期单据日期（如 `2099-12-31`）作为哨兵条件，`throw new Error('__PROBE_DATA__:' + JSON.stringify(...))` 回滚读取结构，测完立即停用或替换。
3. **落库核心铁律**：
   - **`beforeProcess` 直接改 `newBillVO` 不会落库**——须在 **`afterProcess`** 里带**幂等防重校验**调用 `ObjectStore.updateById` 写入数据库（并同步回填 `returnVOs` / 扁平键）。
   - **多选参照（`multirefer`）必须传 JS 数组（`List`）**，传逗号字符串会抛数据类型错误。
   - **无 `SELECT *`、YonQL `WHERE` 不写布尔字面量（`= true` / `= false`）**——布尔字段在 JS 中过滤。
   - **3 层 `部门 ∩ 角色` 解析 + 兜底**：① 精确部门（`StaffMainJob` + `StaffPtJob`）→ ② 同组织上级中心/下级部门 → ③ 针对集中采购部按 `RoleUserDataPermissionVO` 跨组织授权（跳过 `666666` 全局占位，支持 `child://` 含下级）→ ④ 兜底角色（先按组织筛，再全量兜底）。
   - **提交时序复核**：若业务要求「草稿保存后修改了角色，直接点提交不点保存也必须立刻按新角色走审批」，须用真实测试单验证 `submit#afterProcess` 是否早于审批流启动；若晚于启动，则需在 `submit` 的前序钩子同步更新 DB。
4. **实测与清理**：覆盖**单人、跨级分类回溯 + 多人数组、动态请购部门 / 0 人兜底**至少 3 条草稿（**不点提交以免发通知给真实同事**），重开详情页核对落库结果，随后**全部删除**并核对列表行数恢复至基线。

---

## 阶段六：审批流配置、`流程仿真` 与发布复核

1. 将目标节点全部改为 **`按业务数据选人`**：
   - 部门负责人节点：`按部门字段选部门负责人 → <部门特征字段>`，勾选 **`找不到人跳过`**，按口径设 `抢占`。
   - 多人经办节点：`直接选择人员字段 → <多选用户特征字段>`，保持 **`抢占`**，勾选 **`找不到人跳过`** 作安全网。
2. 先点 **`保存`**（暂不发布），用 **`流程仿真`** 分别测试各分支（如股份公司单人、子公司多人及无负责人部门跳过）。
3. 仿真通过且无配置报错后执行 **`保存并发布`**（如已获用户授权），**刷新重载设计器**复查全部改动节点持久化状态。
4. 交付时附上**运维待办清单**：未授权到正式组织的角色、空角色、缺部门/缺负责人的组织、暂跳过的组织/冲突行、首次新建保存后界面需重开才显示回填值的序列化提示。
