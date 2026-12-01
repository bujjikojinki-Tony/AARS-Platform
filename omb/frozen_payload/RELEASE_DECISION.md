# AARS-OMB-002-FIX 部署冻结裁决

**BASELINE_FREEZE_PASS**。

范围：当前 MacBook、OpenMausBot AARS-Test 专用 Bot、Magpie 历史实际工具回合、固定合成图、SQLite 本机持久化。此名称只适用于 OMB-002-FIX 部署基线，不改变 PDIP / PDKG 的版本或理论基线状态。

|阶段|结果|证据|
|---|---|---|
|FIX-01 本机环境|PASS|ENVIRONMENT.json；重启后环回监听恢复|
|FIX-02 源码完整与回归|PASS|输入哈希清单；原始26/26、最终32/32|
|FIX-03 MCP 互操作|PASS|官方 SDK 初始化与5工具发现；Bot实际调用全部5工具|
|FIX-04 SQLite 持久化|PASS|写入、哈希、幂等、并发、回滚及跨进程查询|
|FIX-05 OpenMausBot|PASS|专用会话13次实际AARS调用；重启后限定范围与Bot记录恢复|
|FIX-06 Magpie|PASS|6轮工具记录与用量表turn ID关联，instanceId=magpie，model=grok/grok-4.7|
|FIX-07 发布管理|PASS|代码、日志、回归、单项配置变更、哈希清单和回滚说明已归档|

证据限定：部分历史工具查询结果保存为缩略预览，原样留存并明确标注；完整合成对象及指纹由 SQLite 读取与官方客户端查询独立验证。Bot 的 production 负向测试未真正发出指定参数，不计为通过；拒绝覆盖由另行保存的直接 MCP 请求完成。

用户已确认测试均正常、原有 OpenMausBot/Magpie/Codex 功能正常。本轮用户重启后，助手独立核验后台 PID 变化、5 Bot ID 保留、仅测试 Bot 获得 AARS、对象指纹一致。未把当前 Antigravity 模型选择误当成历史调用的实际执行引擎。

不授予生产执行或真实数据准入，不新增业务功能，不自动推进 AARS-OMB-003。当前停止点为本机部署验收基线归档。
