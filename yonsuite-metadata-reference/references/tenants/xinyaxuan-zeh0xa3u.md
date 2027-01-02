# 租户差异档案：四川新雅轩食品有限公司（`zeh0xa3u`）

> 核查日期：2026-12-25 ｜ 地址：`https://c4.yonyoucloud.com/` ｜ 标准物理表见上级 `../standard-schema-and-sql.md`

## 1. 租户特有标识与特征槽位映射

| 差异项 | 本租户核实值 |
| :--- | :--- |
| **租户 ID (`ytenant_id` / `tenant_id`)** | `zeh0xa3u` / `4108950636729600` |
| **YonBuilder 对象前缀** | `o85182_`（子实体 `o85182_<后缀>Child1`） |
| **RLS 全量白名单角色** | `GLY`, `rl006`, `YWGLY1` |
| **客户特征槽位 (`merchant_character_1`)** | `vcol2` -> `bd_cust_doc` = **客户级别**；`lcol1` -> `merchant` = **客户总公司**；`vcol55`（纯文本，特征编码 `khpp`，不关联档案）= **客户品牌**（另：`vcol53`=`dps` 店面数、`vcol52`=`njyze` 预估年合作额、`vcol51`=城市） |
| **CRM 有效拜访口径 (`yycrm.act_action`)** | 租户配置 `issignin=true, issignout=false`（未开签退，`sign_out_id` 全空，**不可过滤签退**）；有效已完成口径：`ytenant_id='${var('租户id')}' AND finished_condition='1'` 且关联 `act_actiontypesetting.associationBusinessObject='0'`（无 `dr` 列） |
| **订单行特征槽位 (`orderdetail_character_define_1`)** | `vcol8` -> `bd_cust_doc` = **异常分类**（见 `DDYCTJ`） |
| **应用内枚举现状** | 已有自建应用下「枚举管理」均为空（0 条） |

## 2. 本租户 YonBuilder 自建/扩展应用清单（共 30 个）

### 自建应用（自）
| 应用名称 | 应用编码 | 领域 | 状态 | 已知对象 / 备注 |
| :--- | :--- | :--- | :---: | :--- |
| 销售目标与重点客户管理 | `AT258C9AF652740002` | 销售服务 | 开发中 | 枚举 `progress_status_C` (`NORMAL`/`DELAY`)、`month_enum_C` (`1`~`12`)；对象 `o85182_BMXSMB`/`GRXSMB`/`ZDKHMB`/`ZDKHJD` |
| 样品申请 | `AT258C006A53740002` | 销售服务 | 未发布 | `o85182_tyyp` / `o85182_tyypChild1` |
| OA表单参照 | `AT2567B74C52540012` | 协同办公 | 未发布 | — |
| 计件工资 | `AT255D129253E4000A` | 生产制造 | 已发布 | 7 个 `o85182_` 对象（含 `o85182_PKSJ`、`o85182_CJYCN`）；含 `cxcn` API |
| 销售报价变更单 | `AT25521DF653E40008` | 销售服务 | 已发布 | — |
| 商机参照 | `AT252D352A52E8000A` | CRM | 未发布 | 空应用 |
| 销售预测 | `AT250604F65300000D` | 销售服务 | 已发布 | `o85182_xsyc` / `o85182_xsycChild1` |
| 任务达成 | `AT24F6022053A80010` | 销售服务 | 未发布 | `o85182_xsrwdc`（销售任务达成，已发布） |
| 订单下推回写 | `AT24E125BE52D00013` | 销售服务 | 已发布 | 2 个对象 + `o85182_ddxthx_invokeFeScript_fb6f` |
| 审批 / 销售分析 / 销售订单统计 | `XTLCZX` / `NCP232AF41852A40010` / `NCP230EB224523C0019` | 平台/销售 | 未/未/已 | 销售订单统计为仪表板应用 |
| 生产派单 / 应付查询-业务 / 银行记账登记管理 | `AT1FF4990253080003` / `AT1FAFB6F652C80002` / `AT1E3F191852B8000B` | 制造/财务/建模 | 已/未/已 | — |

### 扩展应用（扩）
`DPMCUS`（客户信息）、`ACT`（行为管理，含 `act_followrecordcard_invokeFeScript_9b6b`）、`SFA`（销售自动化，含 `sfa_opptcard_invokeFeScript_7503`）、`SCMSA`（销售管理，含 `sqLCES`/`tzbz`/`sqlTest`、`voucher_order_invokeFeScript_4470` 及 `voucher_saleinvoice_invokeFeScript_916a`［`V1` 已启用，销售发票新增/编辑态解除 `*发票类型` 只读］）、`SQ`、`SDDC`、`Marketingpublic`、`HRED`、`EAR`、`EAP`、`CM`、`RBSM`、`ST`、`PO`、`GZTBDM`、`ED`。

## 3. 本租户既有自建语义模型索引
- `/销售分析`：`salesout_analysis`（销售出库分析，供应链仓，已含 `客户类别`）、`customer_sales_collection`（客户销售与回款分析，ID `a332b129-c925-46f3-9973-fabb434d32b8`，脚本表 `t_customer_sales_col`，供应链仓，已含 `客户类别`）、`customer_order_alert`（客户下单预警，ID `240466c9-1dd1-4757-bd5e-5db1aba0fb70`，脚本表 `t_cust_order_alert`，供应链仓，**0 参数**，`DATEDIFF > 30` 天，全量 `1,120` 家）、`DDYCTJ`（销售订单异常统计，公共仓）、`AR001`、`SD_SA_SO001_copy2`、`grossAnalysis_copy1`
- `/销售报表` 仪表板：`销售分析`（ID `363e1090-1d83-45b5-9f0e-90038f0a8e4b`，`专业版` / `分析1`）：顶部 `统计日期` + 3 列并行排名图（`区域出库排名` / `个人出库排名` / `个人回款排名`［聚合过滤 `[求和]回款额 > 0`］）+ `客户回款表`（8 列，`万` 2 位小数，`474px`）+ `出库明细`（7 列，元，仅按 `客户所有人` 小计，`474px`）+ `客户下单预警`（8 列，无总计，整数居中 `#E04F4F` 红底白字，`474px`，独立于 `统计日期`）
- `/销售分析`（2026-12-25 新建目标与重点客户模型，全部已验证并保存）：
  - `SM_KEY_CUST_VISIT`（ID `0af5b0a0-9d2a-4714-93c3-73ee90b73033`，`TP查询仓-营销云`，2026-11 有效拜访 2 条）
  - `SM_KEY_CUST_SALES`（ID `ba1a222e-4c90-4141-8ca2-d3b9f515f3c4`，`TP查询仓-公共`）
  - `SM_PERSONAL_TARGET_RPT`（ID `68e440e8-6a37-4570-807c-04adbe2d3b49`，个人销售目标达成，`TP查询仓-公共`，目标明细未填部门时自动关联 `bd_staff.dept_id`，2026 全年出库实绩 `322,724,034.94` / 95 行）
  - `SM_DEPT_TARGET_RPT`（ID `0c1d0fa0-fd37-4b6e-9be3-c96c48d3efc5`，部门销售目标达成，`TP查询仓-公共`，2026 全年出库实绩 `322,724,034.94` / 19 部门）
- `/销售报表`（2026-12-25 新建自由报表 `report-51`）：
  - `个人目标`（ID `84a34c01-ff7e-4dd9-a769-201d8cb556e2`，绑定 `SM_PERSONAL_TARGET_RPT`）
  - `部门目标`（ID `5222d8a3-423e-4f34-b793-840d6e7a57d8`，绑定 `SM_DEPT_TARGET_RPT`）
- `/报表模型`：`YSMX_ZGS`（应收明细_总公司_销售出库，公共仓，含 `lcol1` 总公司映射）
- `/计件工资`：`YGZMXHZ`、`CJCL`（公共仓）

## 4. 本租户待补充槽位（确认或新建后追加）
- [x] 客户「品牌名」物理列：`merchant_character_1.vcol55`（`khpp` 纯文本）；「大区」= 客户负责人所属部门 `s_dept.name`
- [x] CRM「有效拜访」口径：`yycrm.act_action` (`finished_condition='1'` + `act_actiontypesetting.associationBusinessObject='0'`)
- [x] 新建应用 `AT258C9AF652740002`（销售目标与重点客户管理）动态表实证：
  - Schema：`iuap_yonbuilder_dynamic_ds`（`${context('mdd_schema.developplatform')}`），子表外键列 `foreign_key_varchar`
  - `o85182_BMXSMB` / `Child1`：`iuap_yonbuilder_o85182_104_o85182_bmxsmb` / `...child1`（PC 页 `PT2705737013124923397` / `PT2705737013124923396`）
  - `o85182_GRXSMB` / `Child1`：`iuap_yonbuilder_o85182_104_o85182_grxsmb` / `...child1`（PC 页 `PT2705734487686250519` / `PT2705734487686250518`）
  - `o85182_ZDKHMB` / `Child1`：`iuap_yonbuilder_o85182_104_o85182_zdkhmb` / `...child1`（PC 页 `PT2705730871313302046` / `PT2705730871313302067`；列映射：`int_0`=year, `fidstr_0`=month; 子表 `bigint_0`=customer, `string_0..3`=custCode/brandName/regionName/custLevel, `fidstr_0`=ownerStaff, `decimal_0..1`=yearTarget/monthTarget）
  - `o85182_ZDKHJD` / `Child1`：`iuap_yonbuilder_o85182_104_o85182_zdkhjd` / `...child1`（PC 页 `PT2705726696605090185` / `PT2705726696605089807`，按钮 `btnFetchData`）
  - 脚本与授权：后端 `fetchKeyCustProgress`（ID `2705738250077601806`，V1 已启用）；前端 `o85182_ZDKHJD_invokeFeScript_ad08`（ID `2705741265134157848`，V2 已启用）；已开通 `集成配置 -> API授权 -> 语义模型-取数接口 V2`（`/yonbip/CPC/semantic/v1/query`，APPKEY `2e275f9824424fe8990a0f8b76543e05`）
- [x] 全部 4 张单据、4 个语义模型、2 张自由报表与零脏数据预览终验已收官（整应用发布按规范交由用户自行决定）
- [x] 2026-12-27 销售发票 `*发票类型` 解锁：确认预置规则 `salesout_saleinvoicelist` 为 `isSys: true` 不可直接修改 `modifyInvoiceType`；已在 `SCMSA` → `销售发票显示模板`（`voucher_saleinvoice`）启用前端脚本 `voucher_saleinvoice_invokeFeScript_916a`（`funcScript` ID `2707194243990945794`，`V1`），仅 `add`/`edit` 态解锁并经 `1000SM2612230025`（`发票类型可改=0`）下推零脏数据实测通过、`1000AR2612260068` 浏览态仍只读（待用户用真实业务单据最终确认保存放行）
- [x] 2026-12-29 通用报销单进项税按税率自动分流制证（方案一落地）：
  - `事项分录模板`（`fiaai002`）：`GROUPRBSM000019`（通用费用-审批，ID `2686970789184405516`）第 4 行与 `GROUPRBSM000018`（通用费用-结算，ID `2685642845435985924`）第 3 行全部 9 处引用切换至 `CommonExpInvoiceDetailVO` / `expinvoicedetails`（`ndeducttaxmny`/`nnatdeducttaxmny`/`vinvoicecurrency`/`vnatexchratetype`/`dnatexchratedate`/`nnatexchrate`/`nnatexchrateOps`/`pk_taxrate`），`GROUPRBSM000019` 启用分录合并规则 `SYS001 系统默认规则`（ID `2154290425247563854`）。
  - `影响因素关联`（`fiaai024`）：`通用费用（审批）`（ID `2686973769892233313`）与 `通用费用（结算）`（ID `2686983759990358024`）的 `税目` 改为 `CommonExpInvoiceDetailVO@pk_taxrate`（`税目税率[通用报销单发票明细]`，`usingStatus=1`）。
  - `RBSM` 前端校验脚本 `znbzbx_expensebill_invokeFeScript_e5cf`（ID `2685610641758617613`，`V2` 已启用，通用于 `通用报销单` 与 `商旅月结账单-财务专用`）：挂载 `beforeSave` + `beforeSubmit`，整数分精度校验账单可抵扣行必填税率、分摊与报销明细税额一致、单据申报税额与账单明细可抵扣税额合计一致。
  - 验收实证：`GRRD2612290002` 模拟事项分录精准生成 `2221010102`（9%）=`71.84`、`2221010104`（3%）=`2.01`，借贷 `988.84==988.84` 平衡；`GRRD2612250004` 模拟分录精准算出进项税 `656.41`（提示差 1 分）且浏览态点「提交」被前端脚本精准拦截（零脏数据）。
- [x] 2026-12-29 差旅费报销单（`RBSM01` / `znbzbx_travelexpbill`，`srcBillTypeId=1990902147649792`）进项税按税率自动分流制证（方案一落地）：
  - **关键差异（商旅企业支付订单过滤）**：`expinvoicedetails` 混杂美团商旅企业直付订单（`9976 火车订单`、`9977 用车订单`、`9978 酒店订单`、`9979 飞机订单`，审计 211 条 100% `orderNo != null`、`pk_taxrate == null`，含 `ncompanypaymny == 0` 退改/服务费单）。因 `travelExpApportMnySource = 0`，分摊及审批凭证仅核算个人报销部分，故凭证模板与前端脚本均须过滤企业支付订单。
  - `事项分录模板`（`fiaai002`）：`GROUPRBSM000020`（差旅费用-审批，ID `2687028247256891409`）第 1 行切至 `TravelExpInvoiceDetailVO` / `expinvoicedetails.*`，清空 5 条 `blnDeletable=0, blnMustInput=0` 的 `expapportions.*` `businessProperty` 引用，配置 `conditionFormula` = `(isNull(expinvoicedetails.orderNo) || expinvoicedetails.orderNo == "") && (isNull(expinvoicedetails.ncompanypaymny) || expinvoicedetails.ncompanypaymny == 0)`，并启用 `SYS001 系统默认规则`（ID `2154290425247563854`）；`GROUPRBSM000021`（差旅费用-结算，ID `2687071781045403652`）第 1 行同步切至 `expinvoicedetails.*` 并保留 `1==0`。`GROUPRBSM002422`/`2423`（差旅跨组织）不涉税未改。
  - `影响因素关联`（`fiaai024`）：`差旅费用（审批）`（ID `2687028943038971910`）与 `差旅费用（结算）`（ID `2687072236316655638`）的 `税目` 改为 `TravelExpInvoiceDetailVO@pk_taxrate`（`税目税率[差旅费报销单发票明细]`，`usingStatus=1`）。
  - `RBSM` 前端校验脚本 `znbzbx_travelexpbill_invokeFeScript_e7a6`（ID `2705655752352071683`，`V2` 已启用）：通过 `isCompanyPayOrder(inv)`（`hasValue(inv.orderNo) || toCents(inv.ncompanypaymny) !== 0`）排除企业支付订单，其余与通用报销单同口径校验并挂载 `beforeSave` + `beforeSubmit`；全量 38 张真实差旅单单测 `38/38`、合成边界用例 `9/9` 通过，运行态零脏数据拦截实测通过。
  - 模拟事项分录（`fiaai040` `RBSM0101`）4 场景验算全平衡：`TERD2612180001` `1030==1030`（`2221010102` 9%=`80.92`）、`TERD2612010002` `2110==2110`（`2221010103` 6%=`6.74`）、`TERD2612140001` `603.36==603.36`（含 `ncompanypaymny=0` 退改单在内的 10 条企业订单全被过滤）、`TERD2612090003` `987==987`（2 条企业订单全被过滤）。
- [x] 2026-12-29 计件工资 `员工月薪资绩效`（`o85182_YGYXZJX`）强关联人事与定调薪改造：
  - **HR 跨模块 YonQL 实证**：`ObjectStore.queryByYonQL` 可直查 `hrcloud-staff-mgr` 的 `hred.staff.StaffJob`（含 `staffId.code`/`staffId.name`/`deptId.name`/`postId.name`/`beginDate`/`endDate`/`endFlag`/`lastFlag`/`isMainJob`/`orgId` 及自定义项 `staffJobDefines.RZ001`，`JJ001`=计件、`JS001`=计时），免 `openLinker` / `appKey` 报错；**注意** YonBuilder 后端脚本运行时触发 URL 为 `/iuap-yonbuilder-runtime/web/function/invoke/<scriptId>?terminalType=1`（误打 `/iuap-yonbuilder-designer/web/function/invoke/...` 会报 `无法从池中获取v8`）。
  - **定调薪加密与分页避坑**：`yonbip-hr-paybiz` 下 `hrxc.changeDoc.ChangeDoc.salary` 在数据库/YonQL 层为加密密文（如 `400.00` 存为 `2604.945889002`），`WaSalaryApplyBill`/`Detail` 为空表；须改由前端在同源登录态下调官方 `POST /yonbip-hr-paybiz/bill/list?serviceCode=HRXZHS_MDD_020030&locale=zh_CN&sbillno=changedoc_list_overview&terminalType=1`（`billnum: 'salaryapply_changedoc_list'`, `simpleVOs: [{op:'eq',field:'listType',value1:'0'}]`, 省略 `postStatus` 以含离职），遵循原生 RBAC 获取解密明文；**`HRBillController.list` 存在分页 Bug**：当 `recordList.length === pageSize` 时误返回 `recordCount: 1`，前端翻页必须判 `rl.length >= pageSize` 而非 `pageIdx * pageSize < recordCount`。未录值的 `salary` 返回数字 `0`，已录值（含 `"0.00"`）返回字符串。岗位工资项目 ID 为 `zeh0xa3uitem00000102`（`f_n_102`）；组织 `四川新雅轩食品有限公司` = `2154802703170535432`。
  - **落地对象与脚本**：`o85182_YGYXZJXChild1` 新增纯文本 `hrDept`（`string_5`、`人事部门`）与 `hrPost`（`string_6`、`人事岗位`），原 `string_0..4`/`fidstr_0`/`decimal_0..3` 未偏移（通过 `iuap_metadata_base.md_attribute` / `design_attribute` 核实）；PC 详情 `PT2700486982534430893` 设 `hrDept`/`hrPost` 只读、`postSalary` 保持可编辑，子表工具栏新增 `btnFetchPieceStaff`（`获取计件人员`）；后端 `fetchPieceRateStaff`（ID `2708834363141783561`，`V6`）+ 前端 `o85182_YGYXZJX_invokeFeScript_29f7`（ID `2708854987591516169`，`V4`）；语义模型 `YGZMXHZ`（`79b03ae4-ccee-4aa7-b29e-ca056928ccd6`）与自由报表 `报表1`（`6bb63726-fdaf-4e9d-b79e-3c22a1433404`）均已在 `岗位` 后新增 `人事部门`/`人事岗位`（`J`/`K` 列，原 `J..T` 右移至 `L..V`，8 个合计聚合公式齐备，`2026-11` 汇总 `897,641.44` 一致）。
- [x] 2026-12-31 `YGZMXHZ` 新增可选参数 `staff_code`（`员工编码`，`must: false`，`defaultValue: ""`）：Intelliv `${param('staff_code')}` 为**无引号直替**（`CAST(${param('staff_code')} AS CHAR)` 在空值时报 `非法参数异常: expr`，且会剥离 `00000245` 前导零），须写成 `'${param('staff_code')}'` 并在 **`FROM emp_final`** 之后过滤（严禁放进 `emp_base`，否则破坏 `pool_summary` 班组人均时薪），支持单编码及中英文逗号多编码（`FIND_IN_SET`）。
- [x] 2026-12-30 费控服务（RBSM）12月结账体检实证（纯只读排查，`voucherGenerationTime=2` 双制证模式）：
  - **多组织科目对照（`fiaai008`）缺口与兜底污染**：4 家核算组织（`1000 四川新雅轩` / `1001 河北` / `1002 蜀来宝` / `1003 川肴妹`）均缺 **`GROUPRBSM006 预付类`**（致 `PPAY2612260001` 报 `[1020201506503]`）；3 家子公司（`1001`/`1002`/`1003`）均缺 **`GROUPRBSM008 借款类`**（致河北 `PLNS2612140001` 报 `[1020201506503]`，且 `fiaai040` 实证川肴妹冲借款报销 `GRRD2612220005` 必炸）；4 套 `费用类`（`BK000324`/`333`/`334`/`335`）均设默认兜底 `660213 管理费用_咨询服务费`，导致漏配或空费用项静默错账；`BK000328`/`BK000338` 存在 `食堂微信` 前后裂变（`100202` vs `100204`）及川肴妹对公户 `恒丰3217` 误映射 `100204 个人储蓄户`。
  - **双制证模式下 5 套标准结算模板致命缺陷**：`GROUPRBSM000018`（通用结算）与 `GROUPRBSM000021`（差旅结算）仍按报销总额取 `expapportions` 且重复保留 `loancavs` 贷记行（`18` 亦重复摊销/预提/代扣税行），造成部分冲借款报销单双倍冲销或报 `[1020201509500]`；`GROUP774`（对公预付结算）借 `预付类`、`GROUP772`（还款结算）贷 `借款类`、`GROUP778`（退款结算）贷 `预付类`，未改为对冲 `GROUPRBSM002 报账过渡科目`，审结即双倍记账；`GROUPRBSM000019` 对美团 `pk_cusdoc.code=='S0908'` 硬编码贷 `22410303`，但 `GROUPRBSM000018` 无对称分支而默认借 `224101`，导致跨科目永久挂账。
  - **成本要素与辅助核算坑点**：制造费用 `510103` 为成本要素强校验成本中心（`[1020201531500]`），而部门-成本中心对照未配且单据端未必填；审批/结算两端 `224101` 部门辅助核算不对称（实证审批 23/23 行为空、结算 33/33 行带部门，且曾发生部门串行）。
  - **跨月关账约束**：全部 RBSM 审批模板 `makeDate` 取单据日期 `vouchdate`，关账前未清的旧月在途单据若留至次月审批会因会计期间已结账直接报错。
- [x] 2026-12-30 费控服务（RBSM）第一类结账阻塞项修复与模拟终验：
  - **7 套事项分录模板（`fiaai002`）改造与统一**：`GROUPRBSM000018`（通用结算，`2685642845435985924`：`#1` 切至 `CommonExpSettleInfoVO` 并清 `expapportions.*` 部门维度、`#3~#11` 置 `1==0`、新增 `#12` 美团 `pk_cusdoc.code=='S0908'` 借 `22410303` 对称分支）、`GROUPRBSM000021`（差旅结算，`2687071781045403652`：`#2` 切至 `TravelExpSettleInfoVO` 并清部门、`#4` 置 `1==0`）、`GROUPRBSM000022`/`23`（差旅跨组织，`23 #1` 清 `busiDeptId`）；预置模板 `GROUP774`/`772`/`778` 经 `/bill/save` 自动派生租户覆盖模板 `GROUPRBSM000024`（对公预付结算，`2709241087951110180`）/ `GROUPRBSM000025`（还款结算，`2709241096541044740`）/ `GROUPRBSM000026`（退款结算，`2709241096540520481`），均改为对冲 `GROUPRBSM002 报账过渡科目` 并清 `busiDeptId`；7 套统一设 `sendGlType="0"` + `mergeRuleId="SYS001 系统默认规则"`（`2154290425247563854`）。
  - **`fiaai002` `/bill/save` 序列化避坑**：须剥离顶层 `isJSON`（否则 `templateProperty.fieldValue` 双重包裹）；全部布尔字段递归转 `0`/`1`（否则 Jackson 报 `Integer` 反序列化错误）；`voucherType`/`makerId`/`makeDate` 的 `fieldValue` 须解包为最内层 `id` 字符串，且 `mergeRuleId` 的 `fieldValue` 与 `fieldValueData` 均须传规则 ID（否则报 `[1020204501501]`）。
  - **子公司借款科目对照补齐（`fiaai008` 153→156）**：新增 `GROUPRBSM008 借款类` → `122101 其他应收款_员工`：`BK000339`（1001 河北，`2709241216825294878`）、`BK000340`（1002 蜀来宝，`2709241216818479152`）、`BK000341`（1003 川肴妹，`2709241225415229447`），4/4 组织齐备。
  - **前端校验脚本升至 `V3`**：`znbzbx_expensebill_invokeFeScript_e5cf`（`2685610641758617613`，版本 `4G5pxim2X`）与 `znbzbx_travelexpbill_invokeFeScript_e7a6`（`2705655752352071683`，版本 `4G5pyi5xU`）新增 `validateApportionItems`（强制 `expapportions.pk_busimemo` 非空）及 `e7a6` 专属 `validateNonEmptyTravelBill`（拦截双零空差旅单），经真实设计器 Ace 编辑器保存启用并核验运行态注册 JS（**避坑**：直调 `POST /saveAndEnableVersion` 会遭 WAF 403/AES Hex 校验拦截；点 `保存并启用` 后弹窗确认按钮文本为 `'保存'` 而非 `'确定'`）。
  - **模拟与单笔重推终验**：`fiaai040` 中 `GRRD2612220005`（川肴妹冲借款）`ok=2,fail=0` 借贷精准平衡，`GRRD2612250004`（美团 `S0908`）结算精准命中 `22410303` 平衡；`fiaai020`（须先传字符串 `fiEventAccentityId`，弹窗可见确认按钮为 `button.btnBatchRecompute`）调用 `POST /yonbip-fi-eaai/recompute/logAsyncRecompute` 单推 `GRRD2612220008`（`2707722782678974485`, `mode:0`, `taskId:2709252229095227413`）1/1 成功，异常日志清零，生成事项分录 `10002026122200000496` 并自动生成总账凭证 `记-494`（`2709252306409095786`：`借 224101【张佳佳】1,212.49 / 贷 100202【食堂微信】1,212.49`，零 `122101` 重复行，与审批 `记-472` 对称冲平）。另核实 `fiaai020` 无原生忽略/删除命令，`TERD2612100001` 零额提示保留不影响关账。
  - **模拟连带发现待财务核查**：`成都川肴妹`（`BK000335`）将 `电商运营部` 的 `食材费`/`其他`/`快递费` 映射至 `66020106 管理费用_职工薪酬及福利费_职工教育经费`，须纳入第二类科目对照整改确认。
- [x] 2026-12-30 差旅费报销单审批中编辑员工银行账户/开户行修复及取消费用项目校验（`znbzbx_travelexpbill_invokeFeScript_e7a6`，ID `2705655752352071683`，升级至 `V5` / 版本 `4G62vmk5R`）：
  - **校验调整**：按用户要求移除 `validateApportionItems`（因差旅报销单费用项目均为差旅费，不再强校验 `expapportions.pk_busimemo` 非空；`通用报销单` `e5cf` 不变）；保留空单拦截（`validateNonEmptyTravelBill`）与进项税一致性校验（`validateTaxConsistency`）。
  - **结算信息三重修复**：① `multiplebank` `beforeBrowse` 对员工行（`igathertype == 0`）改写 `args.billnum = 'znbzbx_settlementalter'` 并按行/表体报销人 `staff_id` 过滤，彻底解决审批人无 `代理委托` 时只能选本人银行账户的问题；② 编辑态解锁 `vbankdocname`（`readOnly: false`）支持直接参照修改开户行并回填联行号；③ `afterEdit` 对开户行为空的员工行自动调 `/yonbip-fi-expsrbsm/bill/getDefaultBankAccountInfo` 同步员工档案最新开户行与联行号。
  - **实单零脏数据验收**：在 `TERD2612180001`（徐亮，`2700367281817387016`）强刷后点 `编辑`，自动带出 `招商银行成都分行玉双路支行`（`2699779463979728901`）与联行号 `308651020066`，`银行账户` 参照精准返回徐亮账户、`开户行名称` 参照可正常弹窗修改，运行态 JS 已核验 `hasValidateApportionItems=false`，全程 0 次单据保存。
- [x] 2026-12-30 差旅费报销单连续出差补助防重配置（方案一落地并回查确认）：
  - **`差旅报销规则`（`znbzbx_travelexprule`）**：将 `四川新雅轩食品有限公司`（`CLgz`，ID `2682611345847746569`）与 `企业账号级`（`001`，ID `2659540173089406989`）的智能算法开关 `多行程日期重叠时，扣减前一段返程行补贴`（`isDeductWelfare`）均改为 `true`（`是`）并回查确认。
  - **`稽核规则` & `交易类型-稽核规则`**：将预置主规则 `9938`（`9938_YXTRAVEL050503` `同一日期段不得重复报销`）的参数 `ruleparams` 设为 `"1"`（仅校验不同单据、不校验同一张单据，避免误报同单多行程），并在 `交易类型-稽核规则`（企业账号级 `666666`）为 `差旅费报销单`（`bustype=2084943754465536`）新增绑定 `9938`（ID `2709404709030985736`，`icontrolprop=1` 柔性提示，`vsourceaction=save` 保存时触发，已启用）。
- [x] 2026-12-30 现金管理 `资金付款单`（`ficmp0026` / `CM14`）无事项分录根因排查（纯只读）：
  - **API 抓包避坑**：`fiaai002`（`事项分录模板`）查询模板明细必须用 `billnum=vouchertemplate_new_card&pageDetail=true&fiServiceCode=CM&fiServiceId=...&fiEventId=...&busiObjMetaUri=cmp.fundpayment.FundPayment`（误传 `fieaai_vouchertemplateCard` 会报 `Integer.intValue()` 空指针）；`fiaai008` 卡片明细用 `billnum=fieeac_subjectmapping_card`。
  - **影响因素关联缺失（`fiaai024`）**：`资金付款-审批通过`（`fiEventId=1461105714756321286`，模板 `GROUPCM000010` ID `2262599020703121416`）仅关联 9 项（`税目`/`供应商`/`客户`/`部门`/`项目`/`费用项目`/`企业现金账户`/`企业银行账户`/`款项类型`），**缺少 `结算方式`、`交易类型`、`是否统收统支`**；致所有无银行账户的 `现金收付款` 单据（如 `FDP20261223000647` 等 4 张）在 `GROUPCM000010` 第 5 行查 `BK000031`（`GROUPST001`）报 `[1020204504500]` 会计科目为空。
  - **供应商辅助核算必输冲突**：`GROUPCM000010` 第 1 行 `supplierId = iif(FundPayment_b.caobject==2, FundPayment_b.oppositeobjectid, "")`，而 4 套 `费用类`（`BK000324`/`333`/`334`/`335`）均将 `BZJ`/`ZCL`/`FWL`/`SDQ` 映射至 `22410301~22410304`（必输 `供应商` 辅助核算）；当单据 `付款对象=其他`（`caobject=4`，如 `FDP20261221000632` 及 2026-12 共 17 张）时全报 `[1020201509500]`。
  - **漏配费用项与静默兜底错账**：4 套 `费用类` 均漏配 `F1022 市场费用` 且默认兜底 `660213 管理费用_咨询服务费`（`GROUPCM000010` 第 1 行优先级 2 亦硬编码 `660213`），实证 `FDP20261217000625` 事项分录 `10002026122100000196` 已静默错入 `660213`（`2,300.88`）。
  - **跨组织配置缺口**：`四川新雅轩食品有限公司成都分公司` 缺 `GROUPST001` 科目对照（`FDP20261217000621` 报 `[1020201506503]`）；`BK000320`（河北，`27` 行）与 `BK000329`（川肴妹，`29` 行）各有 `19` 行（`sortNum` `4..20, 26, 27`）所有影响因素均为空（`classValue5` 丢失）。
- [x] 2026-12-30 清理 `是否统收统支` 并补加 `资金付款-审批通过` `结算方式` 关联（已实单验证）：
  - **`fiaai008` 删中间因素列避坑**：通过 `/yonbip-fi-eeac/bill/save` 删除 `subjectMappingInfluenceBody` 中间列（如 `classTypeName2`）时，若明细行置 `_status: "Unchanged"`，后端会把后续列左移但**残留原末列脏值**（显示 `"undefined(档案已删除)"` 并错写入前一因素槽位，如把 `现金收付款` ID 错写进 `交易类型`）；必须采用**两段式保存**（Save 1 删因素列并全删旧明细行 -> Save 2 按新列号 `1..N` 重插干净行）并回查确认无 `档案已删除` 残留。
  - **清理完成**：`BK000031`（30→28 行、`f4` 银行 20 行）、`BK000320`（27→25 行）、`BK000321`（12→10 行、`f4` 银行 2 行）、`BK000329`（29→27 行）均已删除第 2/3 行与 `是否统收统支` 列（无脏值残留、`cashRow` 全部保留 `现金收付款=>1001`）；`fiaai024` 删除 4 条应收/应付 `T_30029` 关联（`sucessCount:4`）；`fiaai023` 已删除自定义影响因素 `是否统收统支`（`2262605007906930689`）。
  - **补加关联与终验**：`fiaai024` 为 `资金付款-审批通过`（`1461105714756321286`）新增 `结算方式`（`1443778416509714500` → `cmp.fundpayment.FundPayment_b@settlemode`，ID `2709430332823175187`，现共 10 项）。单笔重推 `FDP20261217000617`（`FWL`+`现金收付款`，`taskId: 2709431552570294274`）后，已从第 5 行 `[1020204504500]` 顺利推进至第 1 行 `[1020201509500]`（`22410303` 供应商为空），实证第 5 行 `1001 库存现金` 修复生效。
  - **额外排查缺口**：已审批 `FDP202612*`（76 张）中，40 行 `费用项目` 为空；另有 4 个已选费用项目在 `BK000324` 均未映射（`F1022:市场费用`、`FK022:其他`、`F1002:销售运输`、`F1008:销售其他运输费`），均存在兜底错入 `660213` 风险。
- [x] 2026-12-30 `资金付款单`（`ficmp0026` / `cmp_fundpayment`）移动端可行性与最小 OpenAPI 契约验证（全程零脏数据，测试单与临时授权均已清除）：
  - **原厂移动端限制**：`ficmp0026` 配置 `phoneStatus=false`、`nativeMobileStatus=false`、`ykjId=0`；`CM` 扩展应用仅支持「扩展原厂页面」无新建移动表单入口；预置移动模板 `2261841835164434444`（`terminalType=3`）仅为审批只读页且影像组件报 `Module "./SscImgMdf" does not exist in container.`；无 `iuap-yonbuilder-businessflow` 下推规则。可行路径为「自建应用原生生成 `MobileList` + `MobileArchive` + 调 OpenAPI 推单」。
  - **实测 OpenAPI 契约（`/iuap-api-gateway`，`selfAppAuth` 未发布自建应用也可签发 `access_token`）**：
    - `POST /yonbip/fi/fundpayment/save`：顶层包裹 `{ "data": { ... } }`；表头/表体参照必传编码字段（`accentity_code`、`accentityRaw_code`、`org_code`、`tradetype_code`、`currency_code`、`natCurrency_code`、`exchangeRateType_code`、`quickType_code`、`expenseitem_code`、`settlemode_code`［银行转账=`system_0001`］）；必传 `resubmitCheckKey`（≤32 位，如 32 位 hex UUID）与 `FundPayment_b[0].settlestatus=1`；`oppositebankaddr` 强校验 `银行网点` 档案并自动回填 `oppositebankaddrid`/`oppositebanklineno`/`oppositebankType`；服务端自动计算 `signature`。
    - **自定义特征字段实证 100% 落库**：`characterDef`（`T_40007` 付款申请人员、`HTZJE`、`LJYZFJE`、`OALC`）与 `characterDefb`（`bz` 行备注）经 OpenAPI 与 PC `bill/detail` 双向回查一致。
    - **创建人限制**：OpenAPI `/save` 将 `creator` 固定写为 `默认用户`（`userId: null`），若走原厂审批流（`/submit`）会导致按发起人路由失真。
    - `POST /yonbip/ctm/commonapi/submit`：入参契约为 `{ "data": { "id": "<billId>" } }`（空传报 `[data]` 必填，传数组报 `getJSONObject is null`）。
    - `POST /yonbip/fi/fundpayment/delete`：入参契约为 `{ "data": [{ "id": "<billId>" }] }`（对象数组，单对象会报 `999-999-000002`）。
  - **附件上传契约限制（`iuap-apcom-file`）**：
    - `资金付款单` 原厂附件组为 `objectName/businessType="yonbip-fi-ctmcmp"`、`code="ctm-cmp.cmp_fundpayment"`，分组含 `defGroup_Invoice`（发票）、`defGroup_Circle`（回单）、`defGroup_Attchment`（文件）；PC 端通过 `/iuap-apcom-file/rest/fe/file/businessFileCount` 与 `groupFiles` 读取。
    - OpenAPI `POST /yonbip/uspace/iuap-apcom-file/rest/v1/file`：`businessType`/`businessId`/`groupId` 须放 URL Query、文件字段名须为复数 **`files`**；未绑定用户的 `selfAppAuth` 应用必报 **`[1090003500084] 开放平台接口使用需要绑定用户`**（即使显式传入 `yhtUserId`/`userId` 亦无法绕过）。
    - 同源浏览器直调 `POST /iuap-apcom-file/rest/v1/file`（`FormData`）返回 `HTTP 415`（需使用平台前端上传 SDK/接口或先给 OpenAPI 应用完成用户绑定）。
    - 另：`PAY` 替代参考——应付管理 `付款申请单`（`eap_bill_payment_apply`）原生已支持移动端（`phoneStatus=true`、`ykjId=2814`）。
- [x] 2026-12-31 `资金费控移动端`（`AT259C2ED6539C001C`，已绑定用户 `简嘉伟`）附件 OpenAPI 端到端实测通过（零脏数据，测试文件与哨兵单均已删除）：
  - **绑定用户双收益实证**：① `/yonbip/fi/fundpayment/save` 创建人不再是 `默认用户`，正确记录为绑定用户 `简嘉伟`（`creatorId=2616462029077615649`）；② 彻底解除 `1090003500084`，`POST /yonbip/uspace/iuap-apcom-file/rest/v1/file`（Query：`businessType=yonbip-fi-ctmcmp&businessId=<billId>&groupId=defGroup_Attchment`，multipart 复数字段 `files`）返回 `HTTP 200` / `code="200"`，并**在原厂 `资金付款单 -> 附件集` 实时显示 `附件 (1)`、所属分组 `文件`、上传者 `简嘉伟`**。
  - **安全注意**：OpenAPI 上传返回的 `filePath` 位于公共桶 `iuap-apcom-file-public`（不同于 PC 前端直传的私有签名桶 `iuap-apcom-file-private`），涉及敏感票据/合同时需留意或向用友核实是否支持私有桶参数。
  - **其他附件接口契约**：
    - 删除 `POST /yonbip/uspace/iuap-apcom-file/rest/v1/file/delete`：Query 必传 `businessType`、`businessId`、**`fid`**（非 `fileId`），返回 `{"code":"200","data":{"success":1}}`。
    - 绑定 `POST /yonbip/uspace/fileBinding`：本公有云租户两次探测均报 `[539000264] 服务器未知异常`（不可用于跨单绑定，移动端附件推单须**拉取文件流后重传 `/rest/v1/file`**）。
    - 下载 `GET /yonbip/uspace/iuap-apcom-file/rest/v1/openapi/{businessType}/{fileId}/queryFile`：单独校验 `token` Query 参数，且传入 `selfAppAuth` 的 `access_token` 时报 `authentication failed ... with types [KEY_SECRET_TOKEN]`（需另行核实该接口的 `KEY_SECRET_TOKEN` 鉴权方式，或直接通过上传返回/PC `groupFiles` 获取文件 URL）。
  - **应用当前最终授权（共 8 项）**：用户原有的 5 项 `资金付款单` 接口（`单个保存`/`详情查询`/`列表查询`/`提交`/`撤回`）+ 3 项文件接口（`文件上传`/`获取文件下载地址`/`文件删除`）；测试用 `资金付款单删除` 与 `混合云-绑定文件业务关系` 已移除。
- [x] 2026-12-31 `物料申请单`（`pc_productapply`）审批节点「业务属性」始终不可编辑修复（`GZTBDM` 前端脚本 `pc_productapply_invokeFeScript_3bc0`，ID `2675316988129050634`，升级至 `V14` / 版本 `4G6lKDm2I`）：
  - **根因**：审批流字段权限接口 `/iuap-apcom-workflownew/approve-component/api/v1/activity/authority/pc_productapply_<id>/` 返回的 458 个 `mainTable` 字段仅包含 4 个拆分布尔项（`applyProductId.productDetail.businessAttributePurchase`/`Sale`/`SelfCreate`/`OutSourcing`），缺少组合控件字段 `applyProductId.productDetail.businessAttribute`（对比 `saleChannel` 两者皆有）；导致 `cb.utils.processWorkflow` 将子视图 `pc_product` 的 `detail!businessAttribute` 设为 `bCanModify=false, disabled=true`，且 `BaseModel.setDisabled(false)` 在 `bCanModify===false` 时会强制置回 `disabled=true`。
  - **修复与实单验收**：保留既有 `afterSave`/`afterSubmit`/`afterDelete`/`afterAbandon` 逻辑，追加 ES5 IIFE 按上述 4 个官方字段权限合成 `detail!businessAttribute` 权限补写回 `mainTable`，同步恢复 `subViewModel` 中 `detail!businessAttribute` 的 `bCanModify`/`disabled`/`readOnly`（浏览态保持只读，未授权节点保持锁定，部分授权按 `dataSource` 单项置灰）。在 `物料申请单2612310032`（`2709967169356562437`）强刷复测通过：浏览态只读、编辑态 4 项均亮红可点、勾选 `自制` 实时联动解锁 `是否直接生产`、取消退出全程 0 次单据保存。
- [x] 2026-12-31 `销售预测`（`AT250604F65300000D` / `o85182_xsyc` + `o85182_xsycChild1`）按预测跟踪清单 PC + 移动端双端改造（零脏数据终验通过）：
  - **实体与物理字段**：主表 `o85182_xsyc`（`2667825929518055458`，已发布）新增 `xsbm`（销售部门，`bd.adminOrg.AdminOrgVO`）、`byycmbe`（本月预测目标额）、`sjxsje`（实际销售金额合计）、`ycwcl`（预测完成率）、`sfhg`（合格）；子表 `o85182_xsycChild1`（`2667825929518055459`，已发布）新增 `sjxszl`（实际销售重量 kg）。
  - **后端 `getxsck`（`2669361260066242565`，`V23` 已启用）**：双模式支持：① `mode='history'` 按表头 `year`/`month` 推近 3 月，改为单品近三月任意一月出库量 `>= 1000kg`（1 吨）即展示，并回传业务员默认部门；② `mode='actualSales'` 跨领域 `udinghuo` 查询 `voucher.order.Order` + `OrderDetail`（`verifystate=2 AND status in (1,2) AND iDeleted=0`），按 `khcode|wlcode` 与 `cus|product` 双键汇总当月含税金额（`natSum`/`oriSum`）与数量（`qty` kg）。
  - **4 张页面与双端前端脚本**：PC 详情 `PT2667852257657619481`、PC 列表 `PT2667852257657619096`、移动详情 `PT2672232093516300293`、移动列表 `PT2672232230946340869` 均已保存（隐藏 `tjyc` 推荐预测值、重命名 `近第三月/近第二个月/近第一个月/实际销售金额(元)/实际销售重量(kg)`、补齐新增按钮 `btnPullActualSales`「拉取当月实际销量」）；PC 前端 `o85182_xsyc_invokeFeScript_422a`（`V10`）与移动前端 `o85182_xsycMobileArchive_invokeFeScript_f7ca`（`V8`）同步启用，实现双按钮拉取与编辑态实时重算（主表 `预测完成率 = 实际销售金额合计 / 本月预测目标额`，子表 `精准率 = 实际销售重量 / 实际预测值`，`80%~120%` 判「合格」否则「不合格」）。
  - **移动端设计器/预览实测避坑**：① 移动列表复制行容器须生成全新唯一 `cGroupCode`/`cCode`（否则报错 `容器编码重复...数据重复不允许保存`）；② 移动网页预览用 `/mdf-node/viewer/preview.html?...`（`qrCodeUrl` 的 `/iuap-yonbuilder-mobilenode/runtime-mobile/view/...` 在桌面 Web 直开返回 503）；③ 移动卡片底栏默认直显 3 个按钮（`拉取历史数据`/`取消`/`保存`），第 4 个自定义按钮（`拉取当月实际销量`）自动收纳至左下角 `···`（`btnMore`）更多菜单中。
- [x] 2026-12-31 `资金费控移动端`（`AT259C2ED6539C001C` / `o85182_YDZJFKD` + `o85182_YDZJFKDChild1`）移动端资金付款单全套开发、3 套审批流草稿改造与 `0.01 -> 0.02` 元全闭环验收通过（应用及 3 套审批流均按发布边界保持**未发布草稿态**，全程零脏数据）：
  - **实体与页面（已发布实体 / 4 张模板已保存）**：6 个枚举（`pay_tradetype_C`/`pay_quicktype_C`/`pay_caobject_C`/`pay_taxrate_C`/`pay_pushstatus_C`/`pay_approvestatus_C`）；主实体 `AT259C2ED6539C001C.o85182_YDZJFKD.o85182_YDZJFKD`（物理表 `iuap_yonbuilder_o85182_104_o85182_ydzjfkd`，`creator` 实测为 `yhtUserId` UUID）；子实体 `...o85182_YDZJFKDChild1`（外键 `fkid`，集合 `o85182_YDZJFKDChild1List`）；PC 详情 `PT2710209585912741927`（`o85182_YDZJFKD`）、PC 列表 `PT2710209585912741924`（`o85182_YDZJFKDList`）、移动详情 `PT2710209585912742236`（`o85182_YDZJFKDMobileArchive`，内层 `iTplId=2710209594502676528`）、移动列表 `PT2710209585912742464`（`o85182_YDZJFKDMobileList`，内层 `iTplId=2710209594502676549`）。
  - **8 个脚本全部已启用（目录 `fundPayApi`）**：后端 `getCurrentStaffInfo`（`2710219498696212490`, `V2`）、`pushFundPayment`（`2710219593185493002`, `V4`）、`withdrawFundPayment`（`2710219593186541582`, `V2`）、`syncApproveStatus`（`2710219593186541588`, `V2`，直查 `cmp.fundpayment.FundPayment` / `ctm-cmp`）；前端 `o85182_YDZJFKD_fe`（`2710223639052550152`, `V2`）、`o85182_YDZJFKDMobileArchive_fe`（`2710223639044685841`, `V2`）、`o85182_YDZJFKDList_fe`（`2710223647642484742`, `V1`）、`o85182_YDZJFKDMobileList_fe`（`2710223647634620421`, `V1`）。
  - **3 套原厂审批流草稿（`publishStatus=0`，线上仍为 `v13`/`v5`/`v4`）**：企业账号级 `4f1ac9c3-e3fe-11f1-b3df-12ad24192f56`、川肴妹（1003）`21508b36-f36c-11f1-84e5-d6d92e87a59c`、河北（1001）`e21d5d32-ee22-11f1-9359-8aa80da13c03`；前两级节点改为按 `characterDef.T_40007` 路由，`分支10` 切换为 `bpmBean.formulaEqual("characterDef.T_40007.code==\"00000234\" || characterDef.T_40007.code==\"00000218\"",true)`，6/6 `流程仿真` 通过。
  - **实测关键避坑与可复用模式**：
    1. **`ObjectStore.openLinker` 传参陷阱**：第 4 个参数必须传**纯 JS 对象**（GET 传 `{}`），严禁传 `JSON.stringify(...)`，否则双重序列化报 `code: "999"`（`detailMsg: null`）。
    2. **`/yonbip/fi/fundpayment/save` Update 契约**：撤回后同单更新须带上最新 `pubts`、`characterDef.id`/`pubts`、子表 `id`/`pubts` 与 `characterDefb.id`/`pubts`，且须生成新的 `resubmitCheckKey`；实测明细行省略 `settlemode_code` 可正常保存与提交；`Fee_OS` 为不可用费用项目编码（实单需用有效末级编码如 `FK01702`）。
    3. **前端脚本模板注册**：仅 `hpaextcode/saveFile` + 启用不会写入页面 `extscripturls`；须调用 `POST /iuap-yonbuilder-designer/hpapaas-passport-be/hpaextcode/add`（`type: "billFront"`）写入 `customDefs` 指向 `getHpaExtCodeRegister`，且 MDF 会用 IndexedDB 缓存 `/mdf-node/meta`，注册后首次刷新后需**再刷新一次**才拉取新脚本。
    4. **附件私有桶跨单拷贝**：同源 `POST /iuap-apcom-file/rest/v1/file/copyFile`（`iuap-yonbuilder-runtime` -> `yonbip-fi-ctmcmp`，`targetGroupId: "defGroup_Attchment"`）可无密钥保留 `iuap-apcom-file-private` 私有桶；实测虽返回 `groupId: null`，但在原厂 `资金付款单 -> 附件集 -> 附件 (1) -> 所属分组: 文件` 正常展示与加载缩略图。
    5. **工作流保存与仿真**：`POST /api/v2/model/<id>/save` 拒绝 `source: "sourceAll"`，须改为 `"CM"` 并带 `uniqueId` 请求头；JUEL 分支含点号 `characterDef.T_40007.code` 须包在 `bpmBean.formulaEqual("...", true)` 中（否则仿真报 `包含不存在的条件变量`）。
    6. **多语言按钮文案与移动预览**：复制按钮需清空继承的 `cShowCaption_resid` 并同步更新 `mul_language.zh_CN.cShowCaption`；`preview.html` 须使用 `engine=MDF&billType=Voucher|VoucherList&billNo=<billNo>`，直开 `/mdf-node/meta/...` 移动端预览时 `tplid` 须传内层 **`iTplId`**（非模板包装 ID）。
    7. **前端撤回后 `pubts` 刷新提示**：后端 `withdrawFundPayment` 更新 `approveStatus` 会递增数据库 `pubts`；后续可在 `frontend_card.js` 撤回/推送完成后补调一次 `viewModel.execute('refresh')` 避免用户点「编辑→提交」报 `010-010-001206 当前单据不是最新状态`。
- [x] 2026-12-31 资金付款单（`ficmp0026` / `GROUPCM000010`）跨组织科目对照与影响因素关联修复及结构性阻塞实证：
  - **已落地并回查通过的配置修复**（均保留备份于会话 `scratch/backups/before_fix_20261231.json`）：
    1. **5 家核算组织 `GROUPST001 资金结算` 全部齐备且零空脏行**：`BK000320`（河北，`2295298994758221850`，25→9 行，清 19 行空脏行并补中行 6485 `100498506485 -> 100201` + 其他收/退款 `224199`）；`BK000329`（川肴妹，`2699622027678449664`，27→13 行，清 19 行空脏行并补 5 个真实账户：招行 0601/工行 0611/豪友恒丰 0429 → `100201`，成都银行 5312/恒丰 3217 → `100204`）；`BK000031`（新雅轩，`2167493756009316367`，28→29 行，补工会委员会 `4402251209100180517 -> 100202`）；**新建 `BK000342`**（成都分公司，`2710298972779970560`，账簿 `1004 / 2154827656916893705`，9 行，含工行 7971 `4402243709100097971 -> 100201` + `现金收付款 -> 1001`）；`BK000321`（蜀来宝，10 行）经核对与财务账户表 100% 一致。
    2. **`fiaai024` 补加 `交易类型` 关联**：为 `资金付款-审批通过`（`1461105714756321286`）新增 `交易类型`（`1443778416509714446` → `cmp.fundpayment.FundPayment@tradetype`，ID `2710299170340077572`，`usingStatus=1`，现共 11 项）。
    3. **子公司 `GROUPRBSM001 费用类` 同步 `F1022`**：`BK000333`（河北）、`BK000334`（蜀来宝）、`BK000335`（川肴妹）均补加第 136 行 `F1022 市场费用 (2699019847492173824) → 66011401 (2154944239525429256)`（与 `BK000324` 对齐）。
  - **新实证的 3 个关键结构性陷阱（待财务拍板前严禁盲改兜底或批量重推）**：
    1. **`6601*` 科目强校验「部门必输」与 `GROUPCM000010` 缺 `busiDeptId` 冲突**：`新雅轩标准科目表` 中 `660199`/`66011401`/`66011403`/`660109` 均设 `部门 allowEmpty=False`，`660115` 更强校验 `部门+人员+客户` 三必输（对比 `660213`/`660299` 部门允许为空）；而 `GROUPCM000010` 全部 8 行未配 `busiDeptId`，且 12 月 103 行资金付款单子表 `FundPayment_b.dept` 全空（仅 `characterDef.T_40007` 申请人 103/103 有值）。实证 `FDP20261223000647` 在 `BK000324` 命中 `66011401` 后于 12-30 16:37 即报 `[1020201509500] 业务部门-辅助核算项[部门]取值为空`；故未在解决部门来源前将兜底从 `660213` 盲改为 `660199`。
    2. **`GROUPRBSM001` 前 123 行绑定 `交易类型=通用报销单` + `部门` 致资金付款单普遍跌落兜底**：通过 `fiaai033`（卡片 `billnum=fieaai_regenvoucher_card`）实证 `FDP20261217000623`（`FK004`）与 `FDP20261230000674`（`FK01702`）均静默借记 `660213`；且成都分公司目前 0 套 `GROUPRBSM001`。
    3. **费控 `GROUPRBSM004 银行类` 同源差异**：`BK000336`（河北）与 `BK000337`（蜀来宝）亦各含 18 行空条件脏行，`BK000328`（新雅轩）多张个人卡/食堂微信映为 `100202`（财务归属 `100204`），`BK000338`（川肴妹）`豪友0429` 映为 `100204`（财务归属 `100201`），可待确认后按同一银行归属表一并校准。
  - **已落地「部门取付款单申请人任职部门」双处公式配置（2026-12-31 20:58）**：
    - 统一公式：`iif(isNull(FundPayment_b.dept)||FundPayment_b.dept=="",getValue("bd.staff.StaffNew","dept_id","id",characterDef.T_40007),FundPayment_b.dept)`（优先取单据子表手工部门，空则通过 `getValue` 查 `bd.staff.StaffNew.dept_id` 取付款申请人员 `characterDef.T_40007` 的任职部门；经 `/yonbip-fi-eaai/formula/validate` 校验通过，并经 `/yonbip-fi-eaai/formula/execute` 实测 12 月全部 **25/25** 真实付款申请人 100% 命中、0 空值、0 差异）。
    - **`fiaai002` `GROUPCM000010`（`2262599020703121416`）**：Line `#1~#8` 全部 8 行已补加 `busiDeptId`（业务部门）公式并回查无误（备份：`scratch/backups/tpl_GROUPCM000010_before_dept.json`）。
    - **`fiaai024` `资金付款-审批通过`（`1461105714756321286`）**：`部门` 影响因素（`1443778416509714445`）已派生租户覆盖记录 `2710312287175442439`（`blnFormula=True, usingStatus=1`），同步启用同一公式，支持后续 `GROUPRBSM001` 按部门区分科目。
- [x] 2027-01-02 四川新雅轩费控（RBSM）`TERD2612160002` 双重根因修复与实单重推清零（备份均存于 `scratch/backups/`）：
  - **`BK000324`（`2682563474146459654`）上下级部门行序遮蔽修复**：核实 `采购控本部`（`2154970662166331396`）为 `集成供应中心`（`2154966882594062342`）下级部门，且 `BK000324` 启用了 `blnIncludeSubNode=true`，此前共有 15 组费用项目因 `集成供应中心（5101*）` 排在 `采购控本部（6602*）` 上方导致全部被截胡至制造费用。已将 `采购控本部` 全部 18 行重排至 `sortNum 1..18`（置于 `集成供应中心` 之前），136 行完整回查无误。
  - **`GROUPRBSM000020`（差旅费用-审批，`2687028247256891409`）第 4 行补齐人员维度**：重推 `TERD2612160002` 后 `510103` 成本中心报错消失，随即暴露出第 4 行（`122101` 冲借款贷方，`2687028247256891476`）缺 `salesmanId`（业务员，对照 `GROUPRBSM000019` 第 8 行）。已为第 4 行补配 `salesmanId = pk_handlepsn` 并保存回查通过；再调 `logAsyncRecompute`（`taskId=2711656938358177799`）重推 `TERD2612160002`（`2710766806386081800`），`fiaai020` 异常日志清零（`0` 条报错）。
  - **`fiaai024` 补齐 `企业现金账户`（`1444069177231409154`）关联并清零 `PLNS2612140002`**：为 `个人借款(结算)`（`1456660097170669569`）新增公式关联 `2711659214692417537`（`getValue("stwb.settlebench.SettleBench","settleBench_b.ourcashaccount","settleBench_b.bizbillno",code)`，`usingStatus=1`），为 `通用费用（结算）`（`1456659590364528659`）新增字段关联 `2711659214689271820`（`znbzbx.commonexpensebill.CommonExpSettleInfoVO@pk_enterprisecashacct`，`usingStatus=1`）；重推 `PLNS2612140002`（`2710766746256539658`，`taskId=2711659214681407503`）后 `fiaai020` 异常清零（`0` 条报错）。`GRRD2612050001` 仍待确认 `票据结算`（`2154290519730553078`）银行/现金双空处理方式。
  - **新增 `GROUPRBSM006 预付类` 并双端补齐对公预付 `224101` 人员维度（清零 `PPAY2612260001`）**：在 `fiaai008` 为四川新雅轩新增 `BK000343`（`2711674839783440390`，`GROUPRBSM006 预付类` → 默认科目 `22410302 其他应付款_外部单位_资产类`）；重推暴露预置审批模板 `GROUP000422` 第 3 行（`224101`）缺 `salesmanId`，已保存派生租户模板 `GROUPRBSM000027`（`2711675389538205699`，第 3 行补 `salesmanId=pk_handlepsn`），并同步为结算模板 `GROUPRBSM000024`（`2709241087951110180`）第 1 行补 `salesmanId=pk_handlepsn` 确保审批/结算对称冲平；重推 `PPAY2612260001`（`2710766737666605267`，`taskId=2711675398122897411`）后 `fiaai020` 异常清零（`0` 条报错）。
