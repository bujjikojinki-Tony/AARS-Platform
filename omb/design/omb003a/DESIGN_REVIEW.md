# WP-10 设计审查记录

审查类型：本轮内部设计一致性审查，不声称第三方独立审查，不替代操作者对003B的正式批准。授权始终DESIGN_ONLY。

已审内容：Core/SDK实际能力边界、任务聚合/引用、19条允许状态边与终态、旧5/新9工具契约、13类内部/传输Schema定义、事务/CAS/幂等同提交、租约fencing与重启、Evidence来源与用途、独立人工审批、隔离部署回滚、80项新增测试与32项历史实际回归。

|发现|级别|处理/准入影响|
|---|---|---|
|F-01 实际源码无可核实Git Commit|MAJOR，OPEN|包与源码字节核查PASS，但Commit来源PENDING；阻止当前READY_FOR_IMPLEMENTATION。补真实匹配Commit，或操作者批准归档哈希来源例外并单独登记后建导入Commit。|
|F-02 人工在场broker尚无已验证部署能力|MAJOR，PLATFORM_GATE|设计指定P-256/userPresence及独立控制面；003D前必须实机证明，之前operator动作锁定，不能用stub或CLI自批。|
|F-03 SQLite3.50.4的WAL并发风险|MAJOR，DESIGN_MITIGATED|选择DELETE/FULL与有界BEGIN IMMEDIATE；不改002，不在本版本启用WAL，升级只在独立环境。|
|F-04 普通stdio不能证明密码学Bot身份|LIMITATION，DOCUMENTED|使用单操作者可信启动绑定+范围检查；不夸大同UID隔离；人工批准不能依赖该弱绑定。|
|F-05 当前选择不是Magpie|COMPATIBILITY_NOTE|历史6轮Magpie按turn ID证明；003F须明确选择并记录真实引擎，不擅改当前模型。|
|F-06 历史查询预览截断及Bot参数改写|EVIDENCE_LIMITATION|保留原样并用完整快照/直接请求交叉核验；不能把错误参数Bot调用算production拒绝。|

设计一致性修订：补Task ACL及authorization_scope_hash；区分Task.version/definition_revision；明确首事件version0→1和hash输入；补审批重启challenge失效；补每工具返回结构、分页字节限额及未知结果幂等重试；明确Schema不能独自保证权限/时间/签名。

判定：设计材料齐备，**CONDITIONAL_DESIGN_REVIEW_COMPLETE**；WP-01来源Commit未关闭，人工门存在未来平台验证项。不能将“文档已完成”改写为实现已获准。无Task Manager功能测试已执行，无003数据库迁移已执行。

进入003B的条件：F-01来源处置有正式记录；操作者审查并接受本设计及F-02分阶段锁定方案；确认独立开发分支/环境计划并给出003B新授权。003D/F/G仍分别需要人工审批机制/实机/最终发布门，不随003B一次性解锁。
