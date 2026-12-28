# YonSuite 审批流动态选人：YonQL 速查、后端插件模板与避坑手册

本文档沉淀实测验证通过的用友 YonSuite / BIP（`c2.yonyoucloud.com`）跨域 `YonQL` 查询规范、`#AROUND_PROCESS` 后端插件代码模板、哨兵探针与常见报错对照。

---

## 1. 跨域 `YonQL` 实体与字段速查（全部实测通过）

> **铁律**：
> - 禁止 `SELECT *`，显式列字段。
> - YonQL `WHERE` 中**禁止写布尔字面量**（如 `= true`、`= false`），会触发 Druid `SQLBooleanExpr` 解析异常；改在 JS 中过滤。
> - `ObjectStore.openLinkerPure` 调权限 OpenAPI 常报 `310037 API未被授权`，而纯 `ObjectStore.queryByYonQL` 无需额外 APPKEY 授权即可跑通以下全部实体。

| 用途 | `domainKey` | 实体 / 表 | 实测可用字段与关键说明 |
| :--- | :--- | :--- | :--- |
| **自建对照表** | `developplatform` | `ATxxxx.<prefix>_XXX.<ENTITY>` | 显式列名查询；`enabled` 在 JS 中判 `!== false && !== 0 && !== 'false'` |
| **组织（业务单元）** | `ucf-org-center` | `org.func.BaseOrg` | `id, code, name, enable, orgtype, parent`（**必加 `where enable = 1`**，防停用重名组织） |
| **部门与负责人** | `ucf-org-center` | `bd.adminOrg.AdminOrgVO` | `id, code, name, parent, path, principal, orgid, enable`（**`principal` 为 `StaffNew.id`，不是 `user_id`**） |
| **物料** | `productcenter` | `pc.product.Product` | `id, code, name, manageClass`（`manageClass` 为 `Long` 字符串 ID） |
| **物料分类树** | `productcenter` | `pc.cls.ManagementClass` | `id, code, name, parent, path, level`（`path` 用 `|` 分隔，含根到叶完整链路） |
| **员工档案** | `ucf-staff-center` | `bd.staff.StaffNew` | `id, code, name, user_id`（`user_id` = `yhtUserId` UUID；无顶层 `begindate`） |
| **员工主职** | `ucf-staff-center` | `bd.staff.StaffMainJob` | `id, staff_id, org_id, dept_id, begindate, enddate`（无 `ismainjob`） |
| **员工兼职** | `ucf-staff-center` | `bd.staff.StaffPtJob` | `id, staff_id, org_id, dept_id, begindate, enddate`（不要写成 `StaffJobNew` / `StaffPartJob`） |
| **角色** | `u8c-auth` | `sys.auth.Role` | `id, code, name` |
| **用户-角色关系** | `u8c-auth` | `sys.auth.UserRole` | `id, role, user`（字段为 `role`/`user`，不是 `roleId`/`userId`；`user` 为数字用户 ID，**无 `org` 字段**） |
| **用户主表** | `u8c-auth` | `base.user.User` | `id, code, name, yhtUserId`（把 `UserRole.user` 映射成 `yhtUserId` UUID） |
| **BIP 用户参照** | `u8c-auth` | `base.user.BipUser` | `id, code, name`（**`BipUser.id === yhtUserId === StaffNew.user_id`**，可直接写入多选特征字段） |
| **角色-组织授权** | `u8c-auth` | `sys.auth.RoleUserDataPermissionVO` | `id, userId, roleId, resourceId, resourceTreeId`（支撑「授权查询」`bipUserRoleRpt`；`userId` 为 `yhtUserId`；`resourceId = "666666"` 代表全局 `global00`，应跳过；`"child://<orgId>"` 代表含下级组织） |
| **请购单** | `upu` | `pu.applyorder.ApplyOrder` | `id, code, org, applyDept, operator, applyOrderDefineCharacter.id, applyOrders.productn`（`operator` 为请购人 `bd.staff.StaffNew.id`，需转查 `user_id` 写入多选用户特征字段；`ApplyOrders` 无 `applyOrderId`/`manageClass`） |

### 1.1 `RoleUserDataPermissionVO` 组织授权判定规则

```javascript
// orgAncestors = [当前组织ID, 上级组织ID, ..., 根组织ID]
function isAuthorizedForOrg(permRows, userId, orgId, orgAncestors) {
  for (var i = 0; i < permRows.length; i++) {
    var p = permRows[i];
    if (String(p.userId) !== String(userId)) continue;
    var rid = String(p.resourceId || '');
    if (!rid || rid === '666666') continue; // 忽略全局占位 global00
    if (rid === String(orgId)) return true;
    if (rid.indexOf('child://') === 0) {
      var baseId = rid.slice(8);
      for (var j = 0; j < orgAncestors.length; j++) {
        if (baseId === String(orgAncestors[j])) return true;
      }
    }
  }
  return false;
}
```

---

## 2. `#AROUND_PROCESS` 零脏数据哨兵探针模板

用于摸清标准单据后端插件 `newBillVO` 真实结构（**对正常用户零影响**）：

```javascript
beforeProcess(context, diffBillVO, newBillVO, oldBillVO, extData) {
  try {
    var target = Array.isArray(newBillVO) ? newBillVO[0] : newBillVO;
    var memo = target ? String(target.memo || '') : '';
    var vouchdate = target ? String(target.vouchdate || '') : '';
    // 若单据模板隐藏了 memo，可用远期日期（如 2099-12-31）作为 OR 哨兵
    if (memo.indexOf('__YB_PROBE__') >= 0 || vouchdate.indexOf('2099-12-31') >= 0) {
      var info = {
        isArr: Array.isArray(newBillVO),
        hasGet: Boolean(target && typeof target.get === 'function'),
        keys: target ? Object.keys(target) : [],
        org: target && target.org,
        applyDept: target && target.applyDept,
        defChar: target && target.applyOrderDefineCharacter,
        line0: target && Array.isArray(target.applyOrders) ? target.applyOrders[0] : null
      };
      throw new Error('__PROBE_DATA__:' + JSON.stringify(info).slice(0, 1500));
    }
  } catch (e) {
    if (String((e && e.message) || e).indexOf('__PROBE_DATA__:') >= 0) {
      throw e;
    }
  }
}
afterProcess(context, diffBillVO, newBillVO, oldBillVO, returnVOs, extData) {}
```

---

## 3. `#AROUND_PROCESS` 生产级核心模板（`afterProcess` 幂等落库）

关键要点：
1. **`beforeProcess` 留空**（标准单据中直接改 `newBillVO`/`diffBillVO` 不会持久化）。
2. **`afterProcess` 遍历 `returnVOs`**，计算目标部门与用户 UUID 数组（`List`）。
3. **先查 `defId`，再做幂等比对**（防止 `ObjectStore.updateById` 触发重入死循环）。
4. **`CGZY` 多选参照必传 JS 数组**（如 `["uuid1", "uuid2"]`），空值传 `null`。
5. **回写后同步更新 `returnVOs`** 中的嵌套对象与扁平键 `*_name`。
6. 外层 `try/catch` 兜底（当业务要求不阻塞保存/提交时）。

```javascript
beforeProcess(context, diffBillVO, newBillVO, oldBillVO, extData) {

}
afterProcess(context, diffBillVO, newBillVO, oldBillVO, returnVOs, extData) {
  function normalizeArr(val) {
    if (!val) return [];
    var arr = Array.isArray(val) ? val : String(val).split(',');
    var seen = {}, out = [];
    for (var i = 0; i < arr.length; i++) {
      var s = arr[i] !== null && arr[i] !== undefined ? String(arr[i]).trim() : '';
      if (s && !seen[s]) { seen[s] = true; out.push(s); }
    }
    return out;
  }
  function sameArr(a, b) {
    if (a.length !== b.length) return false;
    var sa = a.slice().sort(), sb = b.slice().sort();
    for (var i = 0; i < sa.length; i++) {
      if (sa[i] !== sb[i]) return false;
    }
    return true;
  }

  try {
    var list = Array.isArray(returnVOs) ? returnVOs : (returnVOs ? [returnVOs] : []);
    for (var idx = 0; idx < list.length; idx++) {
      var target = list[idx];
      if (!target || !target.id) continue;

      // 1) 读取 org / applyDept / 首个有效明细行的 materialClassId (缺失时回查 ApplyOrder -> Product)
      // 2) 沿 pc.cls.ManagementClass.path 从叶到根查询对照表 (org + manageClass in chain)，取最深层启用规则
      // 3) 解析 planDeptId / execDeptId (支持 *UseApplyDept 开关取表头 applyDept)
      // 4) 3层匹配 buyerUsers (yhtUserId UUID):
      //    ① 精确部门 (StaffMainJob + StaffPtJob) ∩ 角色
      //    ② 同组织上级中心/下级部门 (停在组织根节点以下) ∩ 角色
      //    ③ 集中采购部等跨组织场景：RoleUserDataPermissionVO 显式授权该组织
      //    ④ 兜底角色 (优先按组织过滤，为空取全量，再空取二级兜底)
      var planDeptId = null;     // 计算结果
      var execDeptId = null;     // 计算结果
      var buyerIdsArr = [];      // 去重后的 yhtUserId 字符串数组

      // 5) 查询已有特征子表主键 defId
      var rDef = target.applyOrderDefineCharacter;
      var defId = (rDef && rDef.id) ? String(rDef.id)
        : (target.applyOrderDefineCharacter__id ? String(target.applyOrderDefineCharacter__id) : null);
      if (!defId) {
        var defQ = ObjectStore.queryByYonQL(
          "select applyOrderDefineCharacter.id from pu.applyorder.ApplyOrder where id = '" + target.id + "'",
          'upu'
        );
        if (defQ && defQ.length && defQ[0].applyOrderDefineCharacter_id) {
          defId = String(defQ[0].applyOrderDefineCharacter_id);
        }
      }

      // 6) 幂等校验，防递归死循环
      var curPlan = rDef && rDef.JHGKBM ? String(rDef.JHGKBM) : null;
      var curExec = rDef && rDef.CGZXBM ? String(rDef.CGZXBM) : null;
      var curUsers = normalizeArr(rDef ? rDef.CGZY : null);
      if (curPlan === planDeptId && curExec === execDeptId && sameArr(curUsers, buyerIdsArr)) {
        continue;
      }

      // 7) 持久化 (CGZY 必须为 JS Array / List，空值传 null)
      var defPayload = {
        JHGKBM: planDeptId || null,
        CGZXBM: execDeptId || null,
        CGZY: buyerIdsArr.length ? buyerIdsArr : null,
        _status: defId ? 'Update' : 'Insert'
      };
      if (defId) defPayload.id = defId;

      var updRes = ObjectStore.updateById('pu.applyorder.ApplyOrder', {
        id: String(target.id),
        applyOrderDefineCharacter: defPayload
      }, 'pu_applyorder');

      // 8) 同步内存返回值
      if (updRes && updRes.applyOrderDefineCharacter) {
        var ud = updRes.applyOrderDefineCharacter;
        if (rDef && typeof rDef === 'object') {
          rDef.id = ud.id || defId;
          rDef.JHGKBM = ud.JHGKBM || null;
          rDef.JHGKBM_name = ud.JHGKBM_name || null;
          rDef.CGZXBM = ud.CGZXBM || null;
          rDef.CGZXBM_name = ud.CGZXBM_name || null;
          rDef.CGZY = ud.CGZY || null;
          rDef.CGZY_name = ud.CGZY_name || null;
        }
        target.applyOrderDefineCharacter__JHGKBM = ud.JHGKBM || null;
        target.applyOrderDefineCharacter__JHGKBM_name = ud.JHGKBM_name || null;
        target.applyOrderDefineCharacter__CGZXBM = ud.CGZXBM || null;
        target.applyOrderDefineCharacter__CGZXBM_name = ud.CGZXBM_name || null;
        target.applyOrderDefineCharacter__CGZY = ud.CGZY || null;
        target.applyOrderDefineCharacter__CGZY_name = ud.CGZY_name || null;
      }
    }
  } catch (e) {
    // 按业务口径决定抛错或静默放行
  }
}
```

---

## 4. 高频报错与避坑速查表

| 报错 / 现象 | 根因 | 解法 |
| :--- | :--- | :--- |
| 导入报 `key type [Long] current value [10HX] cannot be normalized` | 默认导入模板未配置 `参照对照`，`Long` 主键参照编码未被翻译 | `下载/制作模板 → 更多设置 → 参照对照`，把组织/部门设为 `编码`、物料分类设为 `分类编码` 并保存 |
| `beforeProcess` 改了 `newBillVO` 但单据库里仍为空 | 标准单据 `#AROUND_PROCESS` 的 `beforeProcess` 变更不保证落库 | 改为 `afterProcess` + 幂等校验 + `ObjectStore.updateById` |
| `多选引用属性:CGZY，数据类型必须为List，当前数据类型为java.lang.String` | 多选特征字段传了逗号拼接字符串 | 传入 JS UUID 字符串数组 `["uuid1", "uuid2"]`（为空传 `null`） |
| 新建保存后瞬间界面显示 `--`，重开才看到值 | 首次 `/bill/save` 响应在 `afterProcess` `updateById` 之前已完成序列化 | 属正常现象，数据库已即时写入；从列表重开或 `编辑→保存` 可立即回显 |
| `Failed to parse SqlExpression ... SQLBooleanExpr` | YonQL `WHERE` 写了 `= true` / `= false` | 从 `WHERE` 移除布尔条件，改为 JS 中过滤 |
| `元数据实体未找到: bd.staff.StaffJobNew` | 猜测了错误的任职实体名 | 主职用 `bd.staff.StaffMainJob`，兼职用 `bd.staff.StaffPtJob` |
| `Property [userId] was not found on entity [sys.auth.UserRole]` | 误写了驼峰/下划线外键名 | `sys.auth.UserRole` 字段名为 `role` 与 `user` |
| `API未被授权: ... APPKEY[...] 310037` | 使用 `openLinkerPure` 调用权限 OpenAPI 未授权 | 改用纯 `YonQL` 查询 `sys.auth.Role` / `UserRole` / `base.user.User` / `RoleUserDataPermissionVO` |
| 员工在 `CGZX 001 采购部` 下查不到人 | 员工主职挂在上级 `CGZX 采购中心`，或跨公司仅配了角色权限未配 `StaffPtJob` | 使用「① 精确部门 → ② 同组织上级中心/下级部门 → ③ 角色跨组织授权」三层匹配 |
| `保存` 时找不到 `memo` 输入框 | 单据显示模板隐藏了表头备注 `memo` | 哨兵探针改用可见必填字段（如远期 `vouchdate = 2099-12-31`）触发回滚 |
| 审批流里加了「按部门字段 + 兜底角色」结果两批人都收待办 | `选择参与人` 多条规则是**并集**，不是条件兜底 | 部门节点只保留部门规则并勾 `找不到人跳过`；人员兜底放在后端脚本计算阶段 |
| `流程仿真` 显示多条重复姓名但库里只有 2 人 | 仿真日志界面展示渲染瑕疵 | 以真实保存单据的 `/bill/save` 或 `/report/detail` JSON 数组为准 |
