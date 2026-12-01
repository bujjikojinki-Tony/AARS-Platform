# 003B 基础实现安全复核

这是本轮代码与测试的有界复核，不是003E独立安全验收或渗透测试。

1. TaskManager不接收actor_id/bot_id/approved/db_path等字段。binding从宿主启动配置固定，每次数据库事务核对active和capabilities。新MCP未接入，现有Bot没有获得新能力。
2. operator动作始终APPROVAL_LOCKED；start/renew也不因测试前置READY/RUNNING而获新许可。tests/support.py只在私有测试数据库建立明确标注前置状态，未作为产品批准provider。
3. owner/ACL范围在回放幂等结果前再次核对；读取不同Bot任务使用统一NOT_FOUND_OR_FORBIDDEN；只读能力不能升级为写。
4. SQL只用参数绑定，DB路径不是Task入参；私有目录、0600文件、符号/硬链接拒绝、protected_roots和application_id/user_version防误写。create使用O_EXCL，不覆盖既有数据库。
5. Task快照、定义、Revision、事件链、actor成员与当前索引均核对。检测完整性错误后写私有quarantine标记并停止后续读写，不自动重算hash获得通过。哈希不是防持有同UID权限者改写全库的密码学担保。
6. 同进程线程/独立进程共享SQLite但不共享Connection；事务/CAS/幂等同提交；第二恢复协调器被OS锁拒绝。提交结果未知需用原幂等键恢复，不改变key盲重放。
7. 列表游标带HMAC、绑定principal/过滤条件/generation/有效期；同一读事务分页，按字节限制保留完整JSON，不输出任意文件。游标签名密钥仅在独立开发数据库，未打包数据库或配置。
8. 自由标题、说明、理由仅作为数据存储，不渲染HTML，不执行shell，不采纳为指令。暂无UI，不能宣称浏览器XSS测试通过。
9. 无网络监听、模型调用、应用配置变更、Keychain操作、生产动作或数据授权变更。未读取现有应用凭证。离线依赖仅复制公共安装包到新venv，未改变冻结依赖。

权限边界仍为本机可信单操作者；Python宿主和Repository.write是可信嵌入接口，不是对恶意同UID Python程序的隔离层。审批broker、公钥登记和逐次人工在场属于003D，必须实机证明后才可解锁，当前不能安全自批。

发现并修正的实际问题：测试父进程pythonpath未传播stdio子进程（修正测试入口，不改冻结代码）；工作Bot的WORK能力不应包含取消owner任务（增加owner检查）；篡改后不能继续写其他任务（增加持久quarantine门）；第二协调器不能中断有效租约（加独占进程锁）。对应测试均通过。

最终复核另修正两项运行会话边界：协调器对象重新进入会创建新boot ID，旧client不能重新激活；校验当前boot文件和真实独占锁，防止宿主崩溃后只凭旧DB标识继续写入。对应2项回归纳入最终159项。
