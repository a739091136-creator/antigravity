---
name: yonbuilder-frontend-script
description: >-
  Use this skill when writing, debugging, enabling, or verifying document
  frontend scripts (前端脚本 / MDF viewModel scripts) in Yonyou BIP / YonSuite
  (YS / U8C3.0) YonBuilder — including beforeSave validation, multi-table
  GridModel lookup, feature fields (特征字段), multirefer (多选参照) empty/value
  handling, safe runtime diagnostics without affecting real users, and
  zero-dirty-data preview verification using sentinel rows.
---

# YonBuilder（YS / U8C3.0）单据前端脚本开发标准流程

本技能用于规范用友 YonSuite / BIP（YonBuilder）标准扩展单据与自建单据的 **前端脚本（`funcScript` / MDF `viewModel`）** 开发、运行态摸底、保存并启用与零脏数据预览验收流程。

> **详细参考（按需读取）**：
> - MDF 常用事件、运行态诊断探针脚本、特征字段/多选参照取值模板与高频避坑清单：[mdf-frontend-patterns.md](./references/mdf-frontend-patterns.md)
> - 后端 `api脚本`（`AbstractAPIHandler`）、跨领域 `YonQL` 与 `cb.rest.invokeFunction` 联调：参见同级技能 `yonbuilder-backend-script`
> - 整体业务对象建模、Excel 导入导出及后端 API / 语义模型取数：参见同级技能 `yonbuilder-app-builder`
> - **前置检查（必做）**：开始任何 YS 相关实操前，先确认专用 Chrome（`9222` 端口）与 `yonsuite-cdp-capture` 抓包进程已就绪；否则先拉起并提示用户完成登录后再继续（详见 `yonsuite-cdp-capture`）。

---

## 阶段一：需求对齐与静态摸底（先查后写，不改设计器）

1. **对齐 3 项核心口径**（有歧义先向用户确认，不盲猜）：
   - **判定层级与匹配规则**：按主表还是按子表**逐行**判断；参照字段按显示名精确匹配、包含关键字、编码还是上级分类判断。
   - **拦截范围**：仅 `beforeSave`，还是需同时覆盖 `保存为草稿`（`cmdSaveDraft`）、`保存并新增`（`cmdSaveAndAdd`）、`提交`（`cmdSaveAndSubmit`）等。
   - **交互方式**：阻止保存（`cb.utils.alert(..., 'error')` + `return false;`）还是仅提示放行；报错文案是否需列出具体行号与页面字段标题。
2. **只读核查设计器与脚本页**：
   - **脚本页（`funcScript`）**：确认当前是否已有脚本代码与历史版本（`版本` 抽屉），避免误覆盖既有逻辑。
   - **单据设计器（`层级` / `实体清单` / 右侧属性面板）**：记录目标子表实体与集合名、目标字段的 `编码`、`组件类型`、`标题`、`关联数据源`、`关联字段名称`（特别是特征字段与参照配置）以及保存类按钮命令。
   - ⚠️ **设计器防误删红线**：在单据设计器中，**切勿在弹窗（如 `参照配置`）打开或字段被选中时直接向左侧 `层级` 搜索框输入/按退格/回车**，部分按键会被画布误当删除键删掉字段；操作完务必确认右上角 **`保存`** 保持置灰（若意外出现 `未保存` 徽标，立即点击撤销图标还原）。**仅编写前端脚本时，绝不点击单据设计器的「保存」按钮。**

---

## 阶段二：无干扰运行态数据结构诊断（按需）

静态设计器往往无法确定以下运行时事实，**涉及多子表、特征字段、多选参照或未知参照字段时必须先跑一次诊断探针**：

- **表体 `GridModel` 准确键名**：容器编码（如 `*_body_page_base_data`）不等于 `viewModel.getGridModel(...)` 入参，需实测获取 `childrenField` / `getName()`（如 `MemoapplyBVO`）。
- **参照字段可用属性**：行对象可能只有 ID 与 `*_name`，不含 `*_code`（如仅 `pk_busimemo` 和 `pk_busimemo_name`）。
- **特征字段（Dcs）与多选参照（`multirefer`）结构**：运行态通常**同时**存在嵌套对象（如 `row.memoapplyBDcs.FK001`）与扁平键（`row.memoapplyBDcs__FK001`），未编辑过时可能为 `{}`；`afterCellValueChange` 中多选参照的 `args.value` 是**对象数组**（清空为 `[]`），而 `gridModel.getRows()` / `beforeSave` 中可能是 **ID 字符串数组**（清空为 `null`）。

### 标准安全诊断做法

1. 使用 [mdf-frontend-patterns.md](./references/mdf-frontend-patterns.md) 第 2 节的 **ES5 无干扰诊断探针模板**：
   - 使用防循环引用的 `safeStringify`（避免嵌套对象与扁平引用同时序列化时触发 `[Circular]` 丢数据）；
   - **双通道输出**：同时写入 `console.log('[DIAG] ...')`（方便人工 DevTools）和屏外隐藏 `<textarea id="__yb_diag_log">`（方便自动化浏览器通过 `inputValue()` 完整读取，且对普通用户不可见）；
   - **UI 可控安全拦截开关**：`beforeSave` 仅当测试单据的 `申请事由`/`备注` 等字段包含唯一标记（如 `__YB_DIAG_BLOCK__`）时返回 `false` 并弹窗拦截——既不依赖 `sessionStorage`/控制台注入，也**绝不会误拦截真实用户保存**。
2. 在脚本页 **`保存并启用`** 诊断脚本，然后从单据设计器点击 **`预览`**（打开全新新增页，**不要修改用户已打开的真实业务单据**）。
3. 填入标记 `__YB_DIAG_BLOCK__` 后，依次实测：
   - 选定触发条件、目标字段**全未填**；
   - 文本框填入值、**清空**；
   - 多选参照选 1~2 项、**清空**；
   - 记录 `afterLoadMeta` / `afterMount` / `afterLoadData` / `afterCellValueChange` / `beforeValidate` / `beforeSave` / `beforeSaveArgs` 全量 JSON，并确认无内置必填校验提前阻断 `beforeSave`。

---

## 阶段三：编写正式前端脚本（ES5 规范与边界防护）

完整代码模板见 [mdf-frontend-patterns.md](./references/mdf-frontend-patterns.md) 第 3 节。核心原则：

1. **纯 ES5 + IIFE 包裹**：使用 `(function () { ... })();`、`var`、`function`，避免旧版编辑器语法检查报错或污染全局作用域。
2. **强制编写清晰中文注释（后续所有前端脚本必遵守）**：
   - **顶部说明块（`/** ... */`）**：简明写明适用单据、核心业务规则/公式、关键字段映射（含易混淆特征编码）及触发时机。
   - **常量与状态注释**：说明子表 `GRID_KEY`、特征组、硬编码档案 ID、触发列清单、防抖/防重入锁及请求序号的作用。
   - **分段与关键逻辑注释**：按“配置常量 / 工具函数 / 核心业务计算或校验 / 事件绑定与生命周期”分段注释，重点解释边界处理与“为什么这样写”（如 `browse` 态守卫、防陈旧扁平键回退、`/bill/check` 异步回写兜底、防回声抑制窗口等），确保后续维护者能快速看懂。
3. **显式指定子表模型**：多子表单据务必传入实测的 `childrenField`（如 `viewModel.getGridModel('MemoapplyBVO')`）。
4. **取活数据并跳过已删行**：校验时优先使用 `gridModel.getRows() || []`（而非 `args.data.data`，后者在编辑态可能只含脏行），并显式跳过 `row._status === 'Delete'`。
5. **特征字段防陈旧回退**：先判 `row[group]` 是否存在自有属性且非 `undefined`（即使值被清空为 `null` 也直接返回 `null`，避免误读陈旧的扁平键），否则再回退 `row[group + '__' + code]`。
6. **通用判空**：统一兼容 `null`/`undefined`、数组（`[]` 或元素全空）、参照对象（`id`/`value`/`name`）与纯空白字符串（`.trim() !== ''`）。
7. **一次汇总报错**：收集所有不合规的 1-based 行号（`i + 1`），用一次 `cb.utils.alert(..., 'error')` 清晰列出全部问题行与页面字段标题，最后 `return false;`。
8. **严格控制拦截范围**：仅绑定用户要求的事件（如 `beforeSave`），不要擅自扩展其他按钮事件；可在交付时提醒用户是否需要补充 `保存为草稿`/`提交`。

---

## 阶段四：本地校验、启用与“哨兵行”零脏数据预览验收

1. **本地逻辑单测**：用 Python 或 Node.js 对提取自诊断日志的**真实 `beforeSaveArgs` 行 JSON** 及边界用例（仅空格、嵌套 `null` 覆盖扁平旧值、扁平键回退、空数组 `[]`、已删行 `_status: 'Delete'`、非目标业务行、多行混合）逐一断言验证。
2. **清除诊断代码并正式启用**：
   - 全选替换脚本编辑器内容为正式代码，确认无残留 `__yb_diag_log`、`__YB_DIAG_BLOCK__` 或语法警告/报错。
   - 点击 **`保存并启用`**，记录版本号（如 `V4`）并确认按钮置灰。
3. **预览页实测（严禁落库测试脏单）**：
   - 刷新预览页，确认 `#__yb_diag_log` 已不存在。
   - **「哨兵行」测试法**：需要同时验证“合规放行”与“不合规拦截”而不想落库时，**新增第 2 行并故意保持不合规作为哨兵行**，只切换第 1 行测试：
     - 第 1 行全空 / 仅空格 / 清空多选参照 → 点击 **`保存`** 应提示 **`第 1、2 行...`**（或单行时 **`第 1 行...`**）；
     - 第 1 行分别填文本框 / 选多选参照 A / 选多选参照 B → 点击 **`保存`** 应**仅提示 `第 2 行...`**（证明第 1 行各分支均正确放行）。
   - 检查网络面板 / POST 请求列表，确认全程**零真实单据保存 `save` 请求**（仅允许 `getRefData`、`batchSetHots`、`transferCommonRest`、`checkBillAuditRule`、`genericstandard/doCheck` 等查询/规则检查请求）。

---

## 阶段五：交付与验收清单

完成交付前逐项确认：

- [ ] **脚本版本与状态**：正式脚本已 **`保存并启用`**，包含完整的中文头注释与分段逻辑注释，编辑器 0 报错/0 警告，无诊断代码残留。
- [ ] **设计器洁净**：单据设计器未做未授权修改或保存。
- [ ] **环境无脏数据**：预览测试全程 0 次单据保存 `POST`；明确告知用户“全部合规保存”路径已故意跳过落库，建议用真实业务单据确认最终放行。
- [ ] **交付内容完整**：输出实测确认的模型名/字段结构表、已启用的完整脚本代码、实测用例矩阵与截图证据，以及可选后续项（如 `保存为草稿`/`提交` 拦截范围确认）。
