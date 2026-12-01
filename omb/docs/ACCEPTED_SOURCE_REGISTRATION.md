# OMB-002-FIX 后建源码登记候选

这是在冻结之后建立的、未批准的源码登记候选，不是原始历史仓库。

- frozen_archive/ 保存原冻结ZIP完整字节；SHA256见PROVENANCE_IMPORT.json。
- frozen_payload/ 保存原ZIP全部69份交付文件，未改动内容；逐文件映射与SHA256可核对。
- 本仓库的根提交是本次自动登记行为，不代表原始开发者、原冻结时间或历史Git Commit。禁止回填它为原历史Commit。
- 原历史Commit无法核实。是否接受“归档哈希+后建登记”作为003A来源核查替代证据，仍待操作者正式审查。
- 未开发新业务功能、未改动运行环境、未批准来源例外、未解锁003B～003G、未向远端发布。

原包中的历史README和测试记录逐字保留；现行部署裁决以frozen_payload/RELEASE_DECISION.md及对应Manifest为准，不将旧README中的原型限制误读为本次登记已新增修复。
