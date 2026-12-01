# 来源、假设与证据分级

本机第一手输入：已冻结ZIP及外置SHA256、68条文件清单、RUNTIME_BINDING、部署源文件、锁定虚拟环境元数据、应用Info.plist、本地只读API、历史实际工具日志与turn关联、冻结SQLite只读检查、当前隔离副本回归。

外部资料核对于2026-11-26；只借鉴相应机制，不宣称标准认证。本文及设计是项目约束的工程推导。

- [SQLite事务](https://www.sqlite.org/lang_transaction.html)：单写事务、BEGIN IMMEDIATE与SQLITE_BUSY；据此设计有界重试与CAS，不把SQLite描述为多writer系统。
- [SQLite WAL](https://www.sqlite.org/wal.html)：WAL-reset与修复版本；据此保留DELETE，WAL在独立升级验证前禁止。
- [MCP Tools 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)：工具schema、调用结果及注释不能承担授权；不把annotation当人工批准。
- [Apple Secure Enclave密钥](https://developer.apple.com/documentation/security/protecting-keys-with-the-secure-enclave.md)与[userPresence](https://developer.apple.com/documentation/security/secaccesscontrolcreateflags/userpresence)：P-256硬件密钥与在场访问控制借鉴。它们不证明本机broker已实现或签名/ACL已验收；该路径属于F-02平台门。

事实层级：VERIFIED为本轮直接核查；HISTORICAL_VERIFIED为已归档记录本轮校验；USER_CONFIRMED为用户此前反馈；DESIGN_SPECIFIED为设计尚未实现；PENDING为事实或证据不足。彼此不能互相升级。

假设：本机可信单操作者，真实数据授权机制独立保持；当前新增用途仅合成验证/目录元数据；不引入公网、多人租户、生产执行或自动研究结论。UEOT/PDKG理论仍独立演进，本轮不将其冻结或作为已经实现的Core Task类型。

本机代码定位：ObjectType为domain/common.py:14；Scheduler为runtime/scheduler.py:24；SDK create_evidence为aars_sdk/client.py:71，certify为:287，来源hash默认值为builders.py:55。具体完整源码身份由BASELINE_VERIFICATION.json及原包Manifest确认。
