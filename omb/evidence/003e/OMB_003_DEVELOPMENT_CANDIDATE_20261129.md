# OMB-003 开发候选与剩余验收

2026-11-29（Asia/Shanghai）。本包将已审查的 D4 迁移故障测试、MCP Evidence 重启与并发测试、Evidence 摘要功能合入可直接解包测试的源码。合成库和本机 OpenMausBot 配置独立保管。

- Evidence 摘要实机显示已通过。AARS-Test 经 Magpie 读回证据集合和快照指纹，结果为 `USABLE_FIXTURE`、`execution_authorized: false`。另五个 Bot 看不到探针，验收结束后已停用。
- 应用内读写路径已有实测。新版 Magpie 创建并更新了合成草稿，额外工具调用使整轮保持 `PARTIAL`。应用内提交审核待验。
- 真实 MCP 子进程并发写入和权限边界已验证。OpenMausBot 内并发仍待补证。
- 真实应用重启已验证草稿与事件回读。Evidence 在独立 stdio 下通过重启回读，在应用内通过显示测试。正式应用重启后 Evidence 回读仍待实测。
- `TM-MCP-08` 保持 `PARTIAL`。既有无害文本和 Evidence 摘要的显示均有证据，HTML 执行隔离尚未验收。
- 按操作者决定正式签名和本人在场审批暂缓。003F、003G 的正式阶段门保持 `HOLD`，发布和基线冻结保持 `BLOCKED`。

在 macOS 的 Python 3.13 环境安装 `docs/requirements-development-lock.txt` 的锁定依赖，再执行 `python scripts/run_tests.py --scope full`。包内 `CANDIDATE_MANIFEST.json` 记录固定源码快照、补丁来源和逐文件哈希。源快照内的旧裁决保留作历史记录，以本文件说明当前状态。

## 构建清单摘要

```json
{
  "classification": "DEVELOPMENT_REVIEW_ONLY",
  "formal_release": "BLOCKED",
  "source_snapshot_commit": "051a8a7809537078759c5948d8eda2a5402bbc2a",
  "base_archive_sha256": "3bc4ad6e9b0cf2ff5e1caa3141cab5560f36fe3baff130fb6e7392711286c9e6",
  "patch_sources": {
    "omb/evidence/003e/OMB_003_ROLLBACK_RETEST.md": {
      "commit": "eed3072ea4e525f84a185080be4b268a694ed52e",
      "git_blob": "23045e52bda5bd81fe5bf32f56d97e810b37ab1e"
    },
    "omb/evidence/003e/OMB_003_MCP_CONCURRENCY_RETEST.md": {
      "commit": "acc78c0fb4117f76a03bd5d20965ae995f9e23cc",
      "git_blob": "a53d2f8401288e602117d118510c3c1f27974199"
    },
    "omb/evidence/003e/OMB_003_EVIDENCE_QUERY_REVIEW.md": {
      "commit": "82510b7e0adeaae6b630314d02ce1a3d3c945fd7",
      "git_blob": "495c1c9cd93171e8c29db17ac0bf425bb130a49e"
    }
  },
  "evidence_ui_commit": "dc413f52dfcff08a4f7ccdb0981cde1c31e787c8",
  "integrated_source_files": [
    "design/omb003a/MCP_INTERFACE_CONTRACT.md",
    "design/omb003a/MCP_RESULT_SCHEMA.json",
    "design/omb003a/MCP_TOOLS_CONTRACT.json",
    "src/aars_task_manager/evidence.py",
    "src/aars_task_manager/mcp_server.py",
    "src/aars_task_manager/service.py",
    "tests/test_d4_migration.py",
    "tests/test_mcp_adapter.py"
  ],
  "regression": {
    "tests": 332,
    "failures": 0,
    "errors": 0,
    "skipped": 0
  },
  "junit_sha256": "b91a04be4e26174dc7a92d8b6e07c54c153b37d3d090dcf60c78b2e69d0d3d83",
  "archive_sha256": "92b6600cbbaeef16b9e9159966b45d281abdf8c44d5b56d026cf99e6e657d26f",
  "entries": 160
}
```
