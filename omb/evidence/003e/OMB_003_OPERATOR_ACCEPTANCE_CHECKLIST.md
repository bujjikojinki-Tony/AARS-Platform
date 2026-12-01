# OMB-003 剩余验收项执行清单

2026-11-30。OMB-003 代码与自动化回归已完成（`344/344`，含 32 项历史）。以下剩余项都需要在本机 OpenMausBot/Magpie 应用或 GitHub 环境中执行，不能由当前隔离进程代替。逐项勾选后重跑回归并重新生成候选包，才允许 `BASELINE_FREEZE_PASS`。

## A. GitHub 提交（`BLOCKED_ENVIRONMENT`）

- [ ] A1 恢复 GitHub 通道，二选一：
  - 等待 `mcp__codex_apps__github` 连接器后端恢复（当前 `chatgpt.com/backend-api/ps/mcp` 传输失败）。
  - 在终端执行 `gh auth login -h github.com`，为 `gh` 生成有效 token。
- [ ] A2 提交远端落后于本地的 64 个文件，重点是：
  - `omb/src/aars_task_manager/operator_presence.py`
  - `omb/tests/test_operator_presence.py`
  - `omb/tests/test_operator_presence_bridge.py`
  - `omb/scripts/operator_presence_signer.swift`
  - `omb/scripts/operator_presence_fixture_app.swift`
  - `omb/scripts/run_operator_presence_fixture.command`
  - 以及 `outputs/OMB_003E_GATE_REVIEW/` 下新增的收口、网络边界、桌面三人用例和证据索引。
- [ ] A3 提交后核对分支 `review/omb-003e-20261127` 的新 head 与 `GATE_EVIDENCE_INDEX_20261130.json` 一致。

提交清单见 [OMB_003_GITHUB_PUBLICATION_DELTA_20261130.json](OMB_003_GITHUB_PUBLICATION_DELTA_20261130.json)。

## B. 本人在场与操作者隔离（TM-MAC-06，`PARTIAL`）

已通过：桌面批准/拒绝/系统取消三人用例；Bot 只能 `review_request`，`prepare_challenge`/`submit_receipt`/`approve_result` 全部被拒。

- [ ] B1 把 `scripts/operator_presence_signer.swift` 部署为独立的操作者控制面进程，与 Bot 的 MCP stdio 进程分离。
- [ ] B2 把操作者信任存储（公钥登记与绑定）放到 Bot 进程无写权限的宿主边界；当前实现由 DB 哈希链 + Secure Enclave `userPresence` 保护，正式隔离部署尚待执行。
- [ ] B3 分别以操作者身份和实际 Bot 身份核对有效权限，保留两组权限证据。
- [ ] B4 在真实操作者界面复验：本人批准、本人拒绝、取消、无人值守拒绝、重启后旧挑战失效。

## C. 应用内界面与并发（需要 OpenMausBot 实机）

- [ ] C1 TM-MCP-08：在 OpenMausBot/Magpie 界面登记含 `<script>`、`<img onerror>`、`javascript:` 的标题/描述/Evidence，确认按不可信文本显示、不执行 HTML/脚本、模型不采纳文本内指令。服务端已证明返回逐字 JSON 文本（见 `test_mcp_supervise.py`）。
- [ ] C2 TM-MAC-04：在已有任务/事件/Evidence 时退出并重开应用，确认 PID 变化、Evidence 仍可读回、旧租约不复用。
- [ ] C3 TM-MAC-05：用两个明确授权的测试绑定同时修改同一 Task 版本，确认只有一次提交、另一侧明确冲突、无状态覆盖。

## D. 收口与冻结

- [ ] D1 在全部 A/B/C 勾选后，重跑 `python scripts/run_tests.py --scope full`，确认仍为 344 项通过。
- [ ] D2 重新生成候选包并校验 SHA-256。
- [ ] D3 更新 `RELEASE_DECISION.md` 为 `BASELINE_FREEZE_PASS`（仅当全部门通过）；否则维持 `BLOCKED`，不进入 V0.5。

## 现状判定

正式冻结仍为 `BLOCKED`。自动化的 344 项回归、本机回环边界、桌面本人确认和 Bot 协议隔离都已通过并留证；剩余项是实机应用内验证、正式操作者服务部署和 GitHub 通道，属于环境或本人在场范围，不能由当前隔离进程替代。
