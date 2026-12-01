# AARS-OMB-002-FIX — 本机部署验收基线

**BASELINE_FREEZE_PASS**，限定为本机可信单操作者、合成测试图与 SQLite Evidence Store 的部署基线。不是生产数据准入、生产执行授权或理论基线冻结；不进入 OMB-003。

本机最终回归 32/32。OpenMausBot 的 AARS-Test 专用会话留下 13 次 AARS 工具调用，按 turn ID 与用量记录关联到 6 轮 Magpie / grok-4.7。健康、9 对象认证、首次写入、幂等和查询均有实际记录。查询输出预览有截断，原样保留；完整对象以独立 SQLite 哈希检查与官方 MCP 查询证据补充。

用户确认原有应用功能正常，并执行了本轮 OpenMausBot 完全退出重开。助手独立核验后台 PID 从 20916 变为 38472、全部 5 个 Bot 保留、127.0.0.1:8799 监听恢复、只有 AARS-Test 获得 AARS MCP。重启后仍有 1 Evidence、9 对象，指纹一致。

## 运行配置

现有启动器：`/Users/maolei/Documents/Codex/2026-11-25/aars-pdip-v0-4-3-pwb/work/omb002fix/launch-aars-mcp`。对应私有数据库为同级 runtime/evidence.sqlite。不要移动或删除此运行目录。

MCP 使用 stdio，只有客户端调用时才启动，不新增 TCP 服务。桌面启动不依赖终端 PATH。所有返回 execution_authorized=false；对象为 SYNTHETIC_ONLY。图认证不是用户认证。

openmausbot-scoped-import.json 是限定 Bot 的恢复模板，默认停用；它不是用户完整应用配置。当前已安装配置为启用且绑定 AARS-Test。其他 Bot 不应自动获得此工具。

## 重现与迁移

当前 MacBook 可执行：

```sh
PYTHONPATH=work/omb002fix/source/src work/omb002fix/venv/bin/python -m pytest work/omb002fix/source/tests -q
```

此命令从原工作区运行。迁移时从 source 建立独立 Python 环境、安装 source/requirements.txt，设置 PYTHONPATH 指向其 src，并设置 AARS_OMB_DB 为私有 0700 目录中的绝对数据库路径，以 `python -m aars_omb.server` 启动。requirements-mac-lock.txt 记录本机完整依赖版本，不代表其他平台已验证。

交付不含用户凭证、完整应用配置、无关聊天或虚拟环境。查看 RELEASE_DECISION.md、REGRESSION_REPORT.md、SECURITY_REVIEW.md 与 ROLLBACK.md 了解证据和边界。
