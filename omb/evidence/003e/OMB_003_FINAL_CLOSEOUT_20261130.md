# AARS-OMB-003 最终收口裁决

2026-11-30（Asia/Shanghai）。候选版本 `0.3.0b9`。**总裁决 `BLOCKED`，`BASELINE_FREEZE_PASS = false`，不进入 V0.5。**

本记录取代 2026-11-28 收口报告，并吸收 Apple 签名范围变更和 2026-11-29/30 的本人审批与操作者隔离补验。没有把未通过的实机项改写成通过，没有批量批准数据资源，也没有用模拟数据冒充真实数据。

## 范围变更

依据操作者决定，Apple Developer 账号、Apple 签发的代码签名身份、Team ID 和正式签名 XPC 退出 OMB-003 必验范围。批准权改为本机操作者本人，经 Secure Enclave P-256 `privateKeyUsage + userPresence` 逐次认证。签名库存为零不再构成阻塞；本机代码签名有效身份仍为 0。

## 通过范围

- 全量回归 `344/344` 通过，含 32 项 OMB-002-FIX 历史测试，失败、错误、跳过均为 0。
- 四项冻结输入 SHA-256 全部匹配。开发候选 ZIP `AARS_OMB_003_DEVELOPMENT_CANDIDATE_20261130.zip` 含 231 个条目、344 项测试记录，`testzip` 通过，`.sha256` 已生成。
- 本机桌面本人确认三用例通过：批准 → `COMPLETED`/1 条决定，拒绝 → `REJECTED`/1 条决定，系统认证取消 → `REVIEW_PENDING`/0 条决定。仅操作临时合成库。
- 真实 MCP stdio 隔离通过：Bot 能 `aars_task_review_request_v1` 提交审核，但 `prepare_challenge`、`submit_receipt`、`approve_result` 均被拒绝，任务状态与版本不变，审批挑战和决定为 0。
- OpenMausBot 工具发现通过：界面显示“已连接 9 个工具”，API 确认仅 AARS-Test 可见，其余 5 个 Bot 看不到探针。
- Magpie 真实调用通过：`grok/grok-4.7` 实际完成列表、创建、查询与 Evidence 指纹/状态读回。
- TM-MAC-07 本机网络边界通过：OpenMausBot、Magpie 及 node 的 TCP 监听全部为 `127.0.0.1` 回环，无非预期公网监听。`~/.openmausbot/config.json` 权限 `0600`。见 `OMB_003_NETWORK_BOUNDARY_20261130.json`。
- TM-MCP-01 旧五工具兼容、TM-MCP-03 协议版本、TM-MCP-04 输入边界、TM-MCP-05 分页、TM-MCP-06 业务错误、TM-MCP-07 幂等均通过，证据在 003E 各验收目录。

## 仍为 PARTIAL / BLOCKED

| 项目 | 状态 | 缺口 |
|---|---|---|
| TM-MAC-06 本人在场 | `PARTIAL` | 桌面批准/拒绝/取消已通过；正式操作者服务与信任存储未部署，无法给出实际 Bot 执行环境与操作者宿主间的文件、进程及权限隔离结论；无人值守与重启后旧挑战仅在协议层验证。 |
| TM-MAC-07 网络边界 | `PARTIAL` | 回环监听已确认；完整矩阵的未授权访问和正式候选边界仍待实测。 |
| TM-MCP-08 界面注入隔离 | `PARTIAL` | 无害文本与 Evidence 摘要原样显示通过；HTML/脚本执行隔离尚未在应用内实测。 |
| TM-MAC-04 应用重启 | `PARTIAL` | 草稿和事件重启读回通过；Evidence 在应用内重启读回仍待实测。 |
| TM-MAC-05 并发实机 | `PARTIAL` | 自动化版本冲突通过；两个明确授权的应用绑定竞争同一版本仍待实测。 |
| 003F / 003G | `HOLD` | 正式阶段门未满足。 |
| GitHub 提交 | `BLOCKED_ENVIRONMENT` | MCP 连接器后端 `chatgpt.com/backend-api/ps/mcp` 传输失败，本机无有效 GitHub token。远端 `review/omb-003e-20261127` 已停在 `63d0a3af`（2026-11-29）。 |

## 冻结判定

正式冻结未达成。解除条件：在操作者本机完成正式操作者服务与信任存储部署，实测 Bot 对操作者宿主/信任配置/审批服务无写权限；完成应用内 HTML 隔离、Evidence 重启读回、应用内并发冲突；恢复 GitHub 提交后逐文件可验证地推送源码与证据。全部通过前维持 `BLOCKED`，不进入 V0.5。
