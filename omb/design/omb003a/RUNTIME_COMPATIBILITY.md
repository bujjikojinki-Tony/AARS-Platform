# 版本与兼容性契约

本轮实际读取已安装应用Info.plist、冻结虚拟环境包元数据、Python/SQLite版本及本机只读API。原始值见RUNTIME_COMPATIBILITY_EVIDENCE.json；它不是应用供应商兼容性认证。

|组件|实际版本|设计处理|
|---|---|---|
|OpenMausBot|0.1.181|保留专用Bot范围；GUI进程须使用绝对启动器路径|
|Magpie|0.1.4790|历史6轮实际grok/grok-4.7调用可追溯；003F必须重新执行实机联调|
|Python|3.13.7，arm64 macOS|003独立虚拟环境，不能升级或复用写入002冻结环境|
|MCP Python SDK / types|2.3.0 / 2.3.0|锁定依赖后验证；本轮不安装、不升级|
|SDK latest协议常量|2026-07-28|常量不等于协商结果，不据此宣称客户端支持|
|冻结证据中实际协商协议|2025-11-25|以initialize返回和完整生命周期测试为准|
|应用原生探测请求|2025-06-18|安装源码mcp-probe.js:194，仅证明探测器请求值|
|SQLite（Python内置）|3.50.4|003数据库默认journal_mode=DELETE、synchronous=FULL；禁止在此版本直接开启WAL|

当前AARS-Test的模型选择为antigravity/gemini-3.8-flash；这不改写历史Magpie记录。本轮不擅自更改模型。003F验收时操作者须明确选择Magpie，并按turn ID核对实际引擎；静默回退其他模型不能算Magpie通过。

SQLite官方披露WAL-reset问题影响包括当前版本在内的旧版本，修复版含3.51.3及3.50.7回移植。此处选择DELETE以保持当前版本下可实施的事务设计；将来如启用WAL，应在独立环境核实已修补版本并重新测试，不升级冻结环境。依据：[SQLite WAL说明](https://www.sqlite.org/wal.html)。

协议兼容测试覆盖2024-11-05、2025-06-18、2025-11-25及未知版本的协商/拒绝行为，均为003后续计划，不宣称当前全部已通过。保留MCP content文本JSON作为互操作基线；structuredContent/outputSchema作为协商兼容后才启用的补充，不能成为旧客户端必需项。工具annotations只作提示，不承担授权判断，参见[MCP Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)。

兼容等级：当前002实测路径 VERIFIED；003设计路径 SPECIFIED_NOT_IMPLEMENTED；供应商新版本 UNVERIFIED。任何依赖、应用或协议变化都触发兼容矩阵与实机门重跑。
