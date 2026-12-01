# 003B 实现范围及003A落实情况

|设计组件/行为|003B结果|限制|
|---|---|---|
|Task值对象与默认拒绝状态规则|IMPLEMENTED|Task与Core ObjectType分离；没有伪造Observation/Evidence|
|TaskApplicationService|IMPLEMENTED|内部Python facade，未提供MCP/HTTP接口|
|TaskRepository|IMPLEMENTED|独立B1库，事务/CAS/幂等、Revision/Event同提交|
|RecoveryCoordinator|IMPLEMENTED|单一OS进程锁协调器；普通client附着，不互相触发重启恢复|
|创建/编辑/读/分页/取消|IMPLEMENTED|仅获分配范围；目录purpose不可执行|
|活动租约守卫和安全停止/失效恢复|IMPLEMENTED|通过明确前置状态fixture验证；不会创建未经审批的新执行|
|计划批准、结果批准、开始执行、续租|LOCKED|审批provider未获准实现；不能用测试stub推进实际Task|
|Evidence adapter及研究证据链|HOLD_003C|未开放导入、来源许可扩大或新证据生成|
|新MCP及人工在场broker|HOLD_003D|无新工具投放、无普通CLI批准入口|
|80项跨阶段集成矩阵|PARTIAL_UNIT_COVERAGE|本轮125新增测试不是80矩阵全部通过；Mac/审批/发布门保留|
|完整安全集成验收/实机部署/冻结|HOLD_003E_F_G|当前仅B阶段基础验证，没有新版本Bot/Magpie联调|

003A的12表全模型分期落实：B1创建meta、workspaces、principals、tm_tasks、task_events、task_revisions、attempts、task_acl、idempotency_records共9表；ObjectSnapshot/链接和Review/Approval表随003C/D未来迁移评审，不在本轮空造已实现能力。application_id=0x4F4D4233、user_version=1；遇未来版本拒绝写，不自动迁移。

## 并发恢复澄清

每个stdio进程都以新boot_id恢复全库会中断其他Bot，这是实现时识别的设计细化。TaskRuntime在独立库私有目录持fcntl独占锁，只有协调器能启动/恢复；普通TaskManager客户端绑定该boot。第二协调器（含另一进程）被拒绝。跨进程客户端可以并发事务，但不能以“客户端启动”改变全库租约。未来003D必须提供可信宿主附着方式，不能让每个Bot各自新建协调器。

## 其他明确选择

- SQLite3.50.4使用DELETE/FULL，不启用WAL；每次连接独立，busy_timeout=500ms，初次加最多3次重试，总等待有界。
- JSON序列化复用冻结aars_omb.store.canonical/digest；不是RFC8785符合性声明。
- scope、owner、state不接受自由补丁。只有DRAFT定义编辑增加definition_revision；状态事件只增加version。
- 任何身份/权限撤销先于幂等回放重新校验；原结果回放标replayed=true，不冒充当前版本。
- 永久幂等记录不设自动淘汰；确定性业务错误当前不缓存，符合设计允许缓存但不强制的范围。
- 本轮API错误是Python TaskError，不是已上线的MCP错误码标准化；003D需按契约做映射，不能直接宣称新MCP兼容测试通过。
- Quarantine标记阻止后续库访问，不自动修复/删除；不声称能防止同UID恶意进程修改全部内容、密钥或源码。

运行会话复用必须生成新boot ID；每次操作还核实独占锁仍由当前boot持有，持久化active_boot不能单独证明宿主存活。真实子进程退出后遗留boot标识不可被孤儿client复用。

当前仅提供源码目录运行方式，未声称wheel安装或GUI部署已验证。
