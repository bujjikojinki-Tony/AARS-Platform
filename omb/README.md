# AARS-OMB-003D 数据库版本与回滚

开发版本 `0.3.0b9`。D4 可离线迁移为独立 D5 副本，人工在场平台为 `BLOCKED_APPROVAL_PLATFORM`。见 [迁移和回滚记录](docs/OMB_003D_STORAGE_VERSION.md)。

# AARS-OMB-003D 审批后可用状态

开发版本 `0.3.0b8`。任务查询、证据授权和审计变更已完成本地回归，人工在场平台为 `BLOCKED_APPROVAL_PLATFORM`。见 [可用状态及回滚记录](docs/OMB_003D_RESULT_USABILITY.md)。

# AARS-OMB-003D 审批挑战恢复

开发版本 `0.3.0b7`，同一服务会话内可恢复响应丢失的挑战。人工在场平台为 `BLOCKED_APPROVAL_PLATFORM`。见 [恢复规则与实测](docs/OMB_003D_CHALLENGE_RECOVERY.md)。

# AARS-OMB-003D 结果审批事务

开发版本 `0.3.0b6`，候选事务已通过回归并可评审。人工在场平台为 `BLOCKED_APPROVAL_PLATFORM`。见 [审批事务及回滚记录](docs/OMB_003D_APPROVAL_TRANSACTIONS.md)。

# AARS-OMB-003D 审批收据验证

开发版本 `0.3.0b5`。收据的绑定和签名校验可供评审，当前人工在场平台为 `BLOCKED_APPROVAL_PLATFORM`。见 `docs/OMB_003D_APPROVAL_RECEIPTS.md`。以下保留以前的交付记录。

# AARS-OMB-003D 本机协议加固

开发版本 `0.3.0b4`，MCP 读取加固已验证，审批平台仍为 `BLOCKED_APPROVAL_PLATFORM`。见 `docs/OMB_003D_HARDENING.md`。以下为上一版记录。

# AARS-OMB-003D — 审核门控与 MCP

开发候选 `0.3.0b3`。MCP 与审核申请已验证，人工在场审批 `BLOCKED_APPROVAL_PLATFORM`。运行、回滚和实测范围见 [003D 记录](docs/OMB_003D.md)。以下保留前阶段交付历史。

# AARS-OMB-003C — 事件与 Evidence 集成

当前版本 `0.3.0b2`，状态 `READY_FOR_003C_CODE_REVIEW`。003C 证据来源、版本、回归与回滚说明见 `docs/OMB_003C.md`；以下为 003B 基础交付历史。

# AARS-OMB-003B — Task Manager foundation

状态：**IMPLEMENTED / READY_FOR_003B_REVIEW**。本轮用户指示“进一步开发”，据此限定进入已设计的003B基础开发；不自动批准003C～003G。

已实现独立Task管理库：创建DRAFT、读取/分页、DRAFT编辑、owner取消；严格版本CAS、UUID幂等键、事务内Task+Revision+Event+幂等记录同提交；私有SQLite、独立协调器进程锁、旧租约失效/安全暂停、完整性失败隔离。Task不是新增Core业务对象，复用冻结序列化与既有Core/SDK依赖，旧9类型及5个MCP工具不改。

**边界：没有新MCP服务器、没有GUI/真实Bot接入、没有人工审批broker。** approve_plan/approve_result等返回APPROVAL_LOCKED；READY下start和RUNNING续租也保持锁定，不能用布尔值、普通CLI或测试stub放行。Evidence关联/审核请求为PHASE_HOLD。目录元数据用途只能DRAFT管理，不允许运行。执行权限始终false。

## 已验证

127项新增基础测试 + 32项完整历史回归 = **159/159通过**。覆盖线程/独立进程并发幂等、版本竞争、事务中断回滚、锁忙有界重试、访问范围、路径/文件权限、分页、篡改隔离、真实子进程崩溃后的恢复。临时RUNNING/READY记录由tests/support.py明确标注为单元测试前置状态，不是实际批准或生产执行。

开发演示数据库只位于本仓库.devdata/，创建/编辑/重开后同一Task仍为DRAFT、version=2；再次运行幂等。它不连接OpenMausBot/Magpie。002冻结包、启动器、数据库、003A设计包及69份归档文件均保持原hash。

## 当前MacBook运行

独立开发环境为本仓库.venv，依赖从既有冻结环境离线复制到新目录，未升级或写入旧环境；pip check通过。没有把虚拟环境打包。

```sh
.venv/bin/python scripts/run_tests.py --scope full
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:frozen_payload/source/src .venv/bin/python examples/task_manager_demo.py
```

从本仓库目录运行。测试入口必须设置子进程可继承的绝对PYTHONPATH，并移除AARS_OMB_DB；只设置pytest父进程pythonpath不足以让历史stdio子进程导入库。示例不提供approve参数，也不会注册Bot或替换已有服务。

迁移审查副本时，建立新的Python3.13环境并按docs/requirements-development-lock.txt安装依赖；该锁仅记录当前平台版本，不宣称其他系统已验证。完整项目代码与冻结依赖源码保存在src/和frozen_payload/source/src；历史冻结payload不可修改。AUTHORIZATION.json记录本轮授权解释，docs/IMPLEMENTATION_SCOPE.md解释分阶段锁定范围。

## 来源

父Commit 161d08556c4c7e84fa1489feb0026cd2c6a17200是用户已接受的后建登记，不是原始历史开发Commit。完整原冻结ZIP和69份交付内容保留在frozen_archive/、frozen_payload/；原始历史Commit继续NOT_AVAILABLE。docs/SOURCE_EXCEPTION_ACCEPTANCE.json记录正式接受事实，旧PROVENANCE_IMPORT.json的PENDING值是登记时点记录，不回写伪造历史。

此交付是开发审查候选，不是003G冻结版。后续阶段需要新授权和各自验收；002正常运行环境保持不变。
