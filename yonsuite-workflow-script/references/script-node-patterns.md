# YonSuite 工作流「脚本环节」参考手册：契约、模板与排坑

本文档整理自用友 YonSuite（`c4.yonyoucloud.com`）生产环境 HREM 审批流实测（6 个真实运行脚本）与官方帮助文档《工作流设计》（`XTLCZX007`）、《流程变脚本指南》（`Process_Change_Script_Guide`）。

---

## 1. `execute(context, param)` 入参明细

`脚本环节` 绑定的后端脚本继承 `AbstractTrigger`，运行时由工作流引擎调用 `execute(context, param)`（实测 6 份生产脚本均直接读取 `param`，无需操作 `context`）。

| 入参路径 | 含义 | 说明与实测示例 |
| :--- | :--- | :--- |
| `param.variablesMap` | 变量信息表（Map/Object） | 存储流程运行到本 `脚本环节` 前已产生的所有单据/流程变量。<br>实测 HREM 键名示例：<br>- 离职单：`param.variablesMap.deptid`<br>- 转正单：`param.variablesMap.regdeptid`<br>- 调动单（原部门）：`param.variablesMap.olddeptid`<br>- 调动单（新部门）：`param.variablesMap.newdeptid`<br>- 入职/录用（嵌套点号键）：`param.variablesMap['candidateId.currentJob.deptId']`、`param.variablesMap['candidateId.candidateJob.deptId']` |
| `param.businessKey` | 单据 ID | 用于反查业务单据实例（注：部分领域或回调中可能呈 `billNum_billId` 拼接形式，首次对接建议先打脱敏日志确认格式）。 |
| `param.yht_access_token` | 鉴权校验令牌 | **敏感凭证，严禁在生产日志中打印完整 `param`**。 |
| `param.procInstId` | 流程实例 ID | 可用于日志追踪或关联流程实例信息。 |
| `param.source` | 业务流程隔离源 | 如 `HREM`、`pu` 等，用于多业务域区分。 |
| `param.procDefId` | 流程定义 ID | 用于区分流程定义版本。 |

### 安全入参探针（首次对接未知单据时临时使用）

```javascript
let AbstractTrigger = require('AbstractTrigger');
class MyTrigger extends AbstractTrigger {
  execute(context, param) {
    // 仅打印非敏感字段，跳过 yht_access_token
    console.error('__WF_SCRIPT_PROBE__ ' + JSON.stringify({
      businessKey: param && param.businessKey,
      source: param && param.source,
      procInstId: param && param.procInstId,
      variablesMap: param && param.variablesMap
    }));
    return '';
  }
}
exports({ entryPoint: MyTrigger });
```
> 启用探针后，在脚本编辑器右上角 **`日志`** 弹窗（默认最近 7 天，可搜 `__WF_SCRIPT_PROBE__`）查看实际 `variablesMap` 键名与 `businessKey` 格式；排查完毕务必删除探针日志并重新 **`保存并启用`**。

---

## 2. 返回值契约完整速查

### 2.1 单变量绑定（`流程变量设置` 绑定单个变量）

| 序号 | 返回格式 | 示例 | 配套 `数据结构` / 说明 |
| :--- | :--- | :--- | :--- |
| 1 | 单值（字符串 / 数值） | `return yhid;` 或 `return 2;` | `数据结构 = 单值`。选人时默认为**用户 ID（`user_id`）**。 |
| 2 | 数组 | `return ['uid1', 'uid2'];` 或 `return [1, 2];` | `数据结构 = 数组`。用于**多人审批**或集合判断。 |
| 3 | JSON 封装（默认类型） | `return { data: 'uid1' };`<br>`return { data: ['uid1', 'uid2'] };` | `data` 可为单值或数组，选人默认仍为用户 ID。 |
| 4 | JSON 封装（指定人员 ID） | `return { dataType: 'staff', data: staffId };`<br>`return { dataType: 'staff', data: [staffId1, staffId2] };` | 官方规则：设置 `dataType: 'staff'` 后可直接返回**员工主键 `Staff.id`**（如 `AdminOrgVO.principal`），**其他 `dataType` 暂不支持**。 |

### 2.2 多变量绑定（单脚本一次赋值多个流程变量）

当一个 `脚本环节` 需要同时产出审批人、抄送人或分支判断值时，返回 `bindType: 'multiVar'`，其中 `variables` 的每个键必须严格对应 `流程变量设置` 中的 **`变量编码`**：

```javascript
return {
  bindType: 'multiVar',
  variables: {
    'v001': 'yhtUserId_1',                                  // 单值文本（用户 ID）
    'v002': ['yhtUserId_2', 'yhtUserId_3'],                 // 数组文本（多人用户 ID）
    'v003': { data: 'YES' },                                // 单值 JSON 封装（供分支判断）
    'v004': { dataType: 'staff', data: 'staff_id_12345' }   // 员工 ID 封装
  }
};
```

> **提示**：实测 `c4` 生产脚本均显式解析 `bd.staff.Staff.user_id` 后直接 `return yhid;`（最稳妥兼容）；如采用 `{ dataType: 'staff', data: ... }` 简写或 `multiVar`，建议先用副本流程的 **`流程仿真`** 验证目标租户版本兼容性。

---

## 3. 生产级防御脚本模板（5 套）

### 模板 A：沿部门树向上爬升至指定层级（如二级部门/大区）取负责人 `user_id`
> 源自生产脚本 `离职查询二级部门负责人` / `转正二级部门负责人` / `调动查询二级部门负责人` / `查询调动后二级部门负责人` / `查询二级部门负责人`，并补齐空值与防死循环保护。

```javascript
let AbstractTrigger = require('AbstractTrigger');
class MyTrigger extends AbstractTrigger {
  execute(context, param) {
    var TARGET_LEVEL = 2; // 目标部门层级（如二级部门）
    var yhid = '';
    var variablesMap = (param && param.variablesMap) ? param.variablesMap : {};
    // 按实际单据替换键名：deptid / regdeptid / olddeptid / newdeptid / variablesMap['candidateId.candidateJob.deptId']
    var deptid = variablesMap.deptid;
    if (!deptid) {
      return yhid;
    }

    var sqllv = "select level, parent from bd.adminOrg.AdminOrgVO where id = '" + deptid + "'";
    var reslv = ObjectStore.queryByYonQL(sqllv, 'ucf-org-center');
    if (!reslv || reslv.length === 0) {
      return yhid;
    }

    var curDeptId = deptid;
    var level = Number(reslv[0].level);
    var guard = 0;
    while (level > TARGET_LEVEL && curDeptId && guard < 20) {
      var sqlsj = "select parent as sjbm from bd.adminOrg.AdminOrgVO where id = '" + curDeptId + "'";
      var ressj = ObjectStore.queryByYonQL(sqlsj, 'ucf-org-center');
      if (!ressj || ressj.length === 0 || !ressj[0].sjbm) {
        break;
      }
      curDeptId = ressj[0].sjbm;
      level--;
      guard++;
    }

    var sqlld = "select principal from bd.adminOrg.AdminOrgVO where id = '" + curDeptId + "'";
    var resld = ObjectStore.queryByYonQL(sqlld, 'ucf-org-center');
    if (!resld || resld.length === 0 || !resld[0].principal) {
      return yhid;
    }

    var fzr = resld[0].principal;
    var sqlyh = "select user_id from bd.staff.Staff where id = '" + fzr + "'";
    var resyh = ObjectStore.queryByYonQL(sqlyh, 'ucf-staff-center');
    if (resyh && resyh.length > 0 && resyh[0].user_id) {
      yhid = resyh[0].user_id;
    }
    return yhid;
  }
}
exports({ entryPoint: MyTrigger });
```

### 模板 B：读取带点号嵌套键 + 查询上级部门分管领导（`branchleader`）
> 源自生产脚本 `查询分管领导`（防御增强版）。

```javascript
let AbstractTrigger = require('AbstractTrigger');
class MyTrigger extends AbstractTrigger {
  execute(context, param) {
    var yhid = '';
    var variablesMap = (param && param.variablesMap) ? param.variablesMap : {};
    // 含点号的键必须使用方括号读取
    var deptid = variablesMap['candidateId.currentJob.deptId'];
    if (!deptid) {
      return yhid;
    }

    var sqlsj = "select parent as sjbm from bd.adminOrg.AdminOrgVO where id = '" + deptid + "'";
    var ressj = ObjectStore.queryByYonQL(sqlsj, 'ucf-org-center');
    if (!ressj || ressj.length === 0 || !ressj[0].sjbm) {
      return yhid;
    }

    var sjbm = ressj[0].sjbm;
    var sqlld = "select branchleader from bd.adminOrg.AdminOrgVO where id = '" + sjbm + "'";
    var resld = ObjectStore.queryByYonQL(sqlld, 'ucf-org-center');
    if (!resld || resld.length === 0 || !resld[0].branchleader) {
      return yhid;
    }

    var fgld = resld[0].branchleader;
    var sqlyh = "select user_id from bd.staff.Staff where id = '" + fgld + "'";
    var resyh = ObjectStore.queryByYonQL(sqlyh, 'ucf-staff-center');
    if (resyh && resyh.length > 0 && resyh[0].user_id) {
      yhid = resyh[0].user_id;
    }
    return yhid;
  }
}
exports({ entryPoint: MyTrigger });
```

### 模板 C：通过 `param.businessKey` 反查单据 + 返回多人审批数组
> 适用于 `variablesMap` 缺少所需单据明细字段，且需要返回多个审批人（配套 `数据结构 = 数组`、`数据类型 = 文本`）。

```javascript
let AbstractTrigger = require('AbstractTrigger');
class MyTrigger extends AbstractTrigger {
  execute(context, param) {
    var userIds = [];
    var rawKey = (param && param.businessKey) ? String(param.businessKey) : '';
    if (!rawKey) {
      return userIds;
    }
    // 兼容纯 billId 或 billNum_billId 拼接格式（实际格式请先用探针确认）
    var billId = rawKey.indexOf('_') >= 0 ? rawKey.slice(rawKey.lastIndexOf('_') + 1) : rawKey;

    // 1) 按单据主键反查业务数据（替换实际实体名与 domainKey）
    var billSql = "select id, org, applyDept from <domain.entity.BillVO> where id = '" + billId + "'";
    var billRes = ObjectStore.queryByYonQL(billSql, '<domainKey>');
    if (!billRes || billRes.length === 0) {
      return userIds;
    }
    var deptId = billRes[0].applyDept;

    // 2) 查询目标部门下（或角色∩部门）的员工 user_id 并去重
    var jobSql = "select staff_id from bd.staff.StaffMainJob where dept_id = '" + deptId + "'";
    var jobRes = ObjectStore.queryByYonQL(jobSql, 'ucf-staff-center');
    if (!jobRes || jobRes.length === 0) {
      return userIds;
    }

    var seen = {};
    for (var i = 0; i < jobRes.length; i++) {
      var sid = jobRes[i].staff_id;
      if (!sid) continue;
      var uRes = ObjectStore.queryByYonQL(
        "select user_id from bd.staff.Staff where id = '" + sid + "'",
        'ucf-staff-center'
      );
      if (uRes && uRes.length > 0 && uRes[0].user_id) {
        var uid = String(uRes[0].user_id);
        if (!seen[uid]) {
          seen[uid] = true;
          userIds.push(uid);
        }
      }
    }
    return userIds;
  }
}
exports({ entryPoint: MyTrigger });
```

### 模板 D：利用 `dataType: "staff"` 直接返回员工 ID（免查 `Staff` 表）
```javascript
let AbstractTrigger = require('AbstractTrigger');
class MyTrigger extends AbstractTrigger {
  execute(context, param) {
    var deptid = param && param.variablesMap ? param.variablesMap.deptid : '';
    if (!deptid) return '';
    var res = ObjectStore.queryByYonQL(
      "select principal from bd.adminOrg.AdminOrgVO where id = '" + deptid + "'",
      'ucf-org-center'
    );
    var staffId = (res && res.length > 0 && res[0].principal) ? res[0].principal : '';
    if (!staffId) return '';
    return {
      dataType: 'staff',
      data: staffId
    };
  }
}
exports({ entryPoint: MyTrigger });
```

### 模板 E：`multiVar` 一次计算审批人 + 分支标志
> 假设 `流程变量设置` 中维护了两行：编码 `001`（审批人，`单值`/`文本`）、编码 `002`（是否跨级，`单值`/`文本`），均关联本脚本。

```javascript
let AbstractTrigger = require('AbstractTrigger');
class MyTrigger extends AbstractTrigger {
  execute(context, param) {
    var approverUid = '';
    var needCrossLevel = 'N';
    // ... 通过 YonQL 计算 approverUid 与 needCrossLevel ...
    return {
      bindType: 'multiVar',
      variables: {
        '001': approverUid,
        '002': needCrossLevel
      }
    };
  }
}
exports({ entryPoint: MyTrigger });
```

---

## 4. `脚本环节` 常用跨域 `YonQL` 速查

> 通用铁律：禁 `SELECT *`；`WHERE` 禁写布尔字面量（`= true`/`= false`）；组织查询加 `enable = 1`。

| 用途 | `domainKey` | 实体名 | 实测可用关键字段 |
| :--- | :--- | :--- | :--- |
| 部门树 / 负责人 / 分管领导 | `ucf-org-center` | `bd.adminOrg.AdminOrgVO` | `id, code, name, level, parent, path, principal, branchleader, orgid, enable`（`principal`/`branchleader` 均为 `Staff.id`） |
| 业务单元 / 组织 | `ucf-org-center` | `org.func.BaseOrg` | `id, code, name, enable, orgtype, parent`（必加 `enable = 1`） |
| 员工档案（取用户 ID） | `ucf-staff-center` | `bd.staff.Staff` / `bd.staff.StaffNew` | `id, code, name, user_id`（`c4` 脚本环节实测 `bd.staff.Staff`；`user_id` = `yhtUserId`） |
| 员工主职 / 兼职 | `ucf-staff-center` | `bd.staff.StaffMainJob` / `bd.staff.StaffPtJob` | `id, staff_id, org_id, dept_id, begindate, enddate` |
| 角色 / 用户角色 / 组织授权 | `u8c-auth` | `sys.auth.Role` / `sys.auth.UserRole` / `base.user.User` / `sys.auth.RoleUserDataPermissionVO` | 详参同级技能 `yonsuite-workflow-approver` 的 `workflow-and-plugin-patterns.md` |
| 自建对照表 / 低代码实体 | `developplatform` | `ATxxxx.<prefix>_XXX.<ENTITY>` | 显式列名查询；布尔字段在 JS 中过滤 |

---

## 5. 三种工作流扩展脚本机制对比选型

| 维度 | `脚本环节`（`AbstractTrigger`） | 顶部 `高级 → 脚本`（`AbstractWorkflowAPIHandler`） | `#AROUND_PROCESS` 扩展插件 + 表头特征字段 |
| :--- | :--- | :--- | :--- |
| **适用范围** | **标准模块（HREM/SCM 等）+ 低代码** | 仅**应用构建（低代码）**，需开 `是否支持函数` | 标准单据 + 低代码（需允许新增只读特征字段） |
| **触发时机** | 流程流转到该 `脚本环节` 时 | `processInstanceStart` / `activityComplete` / `processInstanceEnd` | 单据保存/提交时落库回写 |
| **核心用途** | 计算流程变量，供下游**选人 / 分支 / 逐级跳出 / 时限**使用 | 审批过程回调、终审/撤回/退回后置业务回写（调外部/openAPI） | 把计算好的审批人/部门固化在单据表头供直观查看与 `按业务数据选人` |
| **可否直查 YonQL** | **可以**（实测直调 `ObjectStore.queryByYonQL`） | 混合查改受限（官方文档建议经 `openLinker` 调 openAPI） | **可以**（`afterProcess` 幂等 `updateById`） |
| **选型建议** | **禁止改单据表头**、或需要基于实时流程状态算人/路由时首选 | 仅做流程生命周期后置事件联动时使用 | 需要单据界面直观展示审批人、且运维改对照表不动流程时首选 |

---

## 6. 高频踩坑与排错速查表

| 现象 / 报错 | 根因 | 解法 |
| :--- | :--- | :--- |
| 顶部 `高级` 菜单找不到 `流程变量设置` | 新版设计器（`XTLCZX007`）已取消独立顶栏入口 | 拖入 `扩展 → 脚本环节`，在节点属性面板点 **`编辑`** 打开 `流程变量设置` |
| 照抄 `XTLCZX007` 2.23 截图写 `AbstractWorkflowAPIHandler` 不生效 | 2.23 是顶部 `高级 → 脚本` 的回调基类，非 `脚本环节` 基类 | `脚本环节` 必须继承 **`AbstractTrigger`** 并实现 `execute(context, param)` |
| 改完脚本保存后，流程跑的还是旧逻辑 | 仅点了 **`保存`**，未启用新版本 | 点击 **`保存并启用`**，并在 `版本 → 查看版本` 确认带 **`启`** 标识 |
| 取 `param.variablesMap.candidateId.currentJob.deptId` 报 `TypeError` | `variablesMap` 存的是扁平化的带点号键名字符串，不是嵌套对象 | 改用方括号访问：`param.variablesMap['candidateId.currentJob.deptId']` |
| 返回了部门 `principal` 但下游节点提示找不到审批人 | `AdminOrgVO.principal` 是员工主键 `Staff.id`，而选人变量默认要求用户 ID `user_id` | 查 `bd.staff.Staff` 转成 `user_id` 返回，或显式返回 `{ dataType: 'staff', data: staffId }` |
| 返回多个用户 ID 数组但只生效一个或报错 | `流程变量设置` 中 `数据结构` 仍为 `单值`，或下游未配多人方式 | 将变量 `数据结构` 改为 **`数组`**，并在审批节点配置 `多人处理时的方式` |
| 照抄帮助文档配图写 `return {res};` 导致变量拿到对象或选人失败 | `{res}` 等价于 `{ res: '11' }`，仅是文档示意草稿 | 按规范直接 `return res;`、`return { data: res };` 或 `return { bindType: 'multiVar', variables: { '编码': res } };` |
| 某部门没配负责人或已是顶级部门时脚本直接异常中断 | 脚本未判空就访问 `res[0].sjbm` / `res[0].principal` / `resyh[0].user_id` | 每次 YonQL 查询后均做判空，爬树加 `guard < 20` 护栏；无审批人返回 `''`/`[]` 并在下游按需勾选 `找不到人跳过` |
| 生产日志中泄露敏感 Token | 调试遗留 `console.error(JSON.stringify(param))`，含 `yht_access_token` | 调试只打 `variablesMap` 与 `businessKey`，上线前清除调试日志 |
| 下游节点勾了 `连岗审批` 但仍重复审批 | 后一环节配置了 `指派`（官方限制） | 按 `XTLCZX007` 规则关闭后一环节指派，或调整节点排布 |
| `createFunction` 新建脚本报 `errcode: 30002, 不能包含中文` | 工作流脚本名称仅允许 ASCII 字符 | 脚本名改为纯英文（如 `getSingleSourceFinanceApprover`），中文含义写在变量名称上 |
| 保存脚本报 `010-503-130500: 禁止在循环内执行查询: ObjectStore.queryByYonQL` | YonBuilder 静态校验禁止在 `for`/`while` 循环内发 YonQL | 改为循环外单次查询全量或用 `IN (...)` 批量拉取后，在 JS 内存关联过滤 |
| `AdminOrgVO` 用 `orgid = <公司ID>` 或 `name like '%财务%'` 查部门返回空数组 | `orgtype=2` 部门行的 `orgid` 为部门自身 `id`（非所属公司），且部分租户多语名称 `LIKE` 匹配失效 | 查公司直属一级部门改用 `orgtype = 2 and parent = '<公司ID>'`，并在 JS 中按 `name` 过滤 |
| `数组`/`文本` 流程变量脚本返回空数组 `[]` 报 `Range [1, 0) out of bounds for length 0` | 引擎序列化/截取空数组字符串时越界，在脚本环节直接中断 | 无匹配结果或异常时改为 **`return '';`**，让下游审批节点干净提示「未找到参与人」并按勾选控制阻断或跳过 |
| 用 `bd.adminOrg.AdminOrgVO` 查公司上下级树（配合 `child://`）时 `parent` 全为空 | 公司级（`orgtype = 1`）上下级父子关系存储在 `org.func.BaseOrg`，`AdminOrgVO` 业务单元行 `parent` 常为空 | 改查 `org.func.BaseOrg where enable = 1 and orgtype = 1` 构建祖先链 `parentMap` |
| `hpaExtCodeLog` 脚本日志单条超长被截断（约 2900 字符） | 后端日志表对单条 `logContent` 有长度截断 | 调试探针按对象拆分多条 `console.error` 或压缩为 `名称 -> 编码` 短汇总 |
