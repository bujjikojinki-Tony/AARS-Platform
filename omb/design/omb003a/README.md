# OMB-003A — Task Manager 详细设计审查包

授权：**DESIGN_ONLY**。日期：2026-11-26，Asia/Shanghai。此包是设计交付，不是新功能发行版，不包含 Task Manager 实现或可执行迁移。

当前结论：**DESIGN_DELIVERED / BASELINE_PROVENANCE_PENDING / IMPLEMENTATION_HOLD**。不标记 READY_FOR_IMPLEMENTATION；OMB-003B～003G 保持 HOLD。

OMB-002-FIX 的包、Manifest、运行源码和启动器字节一致，隔离副本历史回归32/32。本轮读取冻结数据库和本地应用元数据，没有运行新功能或更改冻结环境。Commit 核查发现实际源码不是 Git 仓库，旧冻结清单没有原始 Commit，不能用后来新建提交冒充原冻结 Commit。归档身份仍可由 SHA256 验证；该缺口不改写旧部署裁决，但未满足本轮新增的完整来源核验要求。

|工作包|交付|结果|
|---|---|---|
|WP-01|BASELINE_VERIFICATION.md/.json、RUNTIME_COMPATIBILITY.md、RUNTIME_COMPATIBILITY_EVIDENCE.json|字节核查PASS；Commit来源PENDING|
|WP-02|TASK_MANAGER_METAMODEL.md、TASK_MANAGER_SCHEMA.json|设计完成待评审|
|WP-03|TASK_STATE_MACHINE.md、STATE_TRANSITIONS.json|默认拒绝契约完成|
|WP-04|MCP_INTERFACE_CONTRACT.md、MCP_TOOLS_CONTRACT.json|旧5工具保留，新接口仅草案|
|WP-05|SQLITE_DATABASE_DESIGN.md|隔离、事务、版本号、幂等和回滚设计|
|WP-06|BOT_IDENTITY_AUTHORIZATION.md|单操作者、可信启动绑定、默认拒绝|
|WP-07|TASK_EVIDENCE_LINKAGE.md|复用Core/SDK，指纹与来源分别验证|
|WP-08|HUMAN_REVIEW_APPROVAL.md|Bot不可批准，人工在场签名控制面|
|WP-09|TEST_MATRIX.md/.json、REGRESSION_REPORT.md|80项新增用例设计，尚未执行；历史32/32实际通过|
|WP-10|DESIGN_REVIEW.md、REVIEW_DECISION.md/.json、REQUIREMENTS_TRACEABILITY.md|条件审查；实现准入HOLD|

阅读顺序：先基线与裁决，再元模型/状态机/MCP/数据库/身份/证据/审批，最后测试与追溯。STATUS中的设计检查PASS不能解释为新功能测试通过。模型、DDL和JSON样例均为设计数据；本轮未创建Task Manager开发数据库、开发分支或新接口。

补充阅读：COMPONENT_AND_PHASE_ALLOCATION.md定义未来模块与阶段责任；DESIGN_VALIDATION_REPORT.md说明静态检查范围；SOURCES_AND_ASSUMPTIONS.md区分实测事实、历史证据和未实现设计。
