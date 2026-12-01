# WP-01 冻结输入核查

输入为 AARS_OMB_002_FIX_BASELINE.zip，SHA256：
`c36b6ef5ec43f543d8f7e08867d7c23bb7ef04a369fc5e0d13eb314bf65bd7aa`。

已逐条校验68个Manifest文件记录、ZIP条目完整性、无额外归档条目、外置SHA256及实际运行源码/启动器。检查详情与时间见 BASELINE_VERIFICATION.json。运行目录为原工作区 work/omb002fix，不作为003开发目录。

|核查|结果|边界|
|---|---|---|
|ZIP与外置SHA256、ZIP内部CRC|PASS|不是数字签名或可信第三方见证|
|68条Manifest与源码/启动器对应|PASS|文件清单不包含Manifest本身|
|实际Git Commit|PENDING / NOT_AVAILABLE|工作区和实际source目录均git rev-parse失败；归档无.git，旧清单无Commit|
|历史32项完整回归|PASS|本轮从归档提取到独立目录后执行，32/32|
|历史Bot验收|PASS（记录可追溯）|13次AARS调用，6个turn ID关联Magpie；缩略预览不冒充完整原始响应|
|当前本机边界|PASS|127.0.0.1监听；5个Bot中仅AARS-Test获得AARS工具|
|冻结数据库未改|PASS|本轮前后SHA256相同；只读打开，journal_mode=delete|

源码复用依据：`source/src/aars_core/domain/common.py`中的ObjectType只有9类，没有Task；`source/src/aars_core/runtime/scheduler.py`中的Scheduler是内存定时器；`source/src/aars_sdk/client.py`提供create_*和certify；`source/src/aars_sdk/builders.py`默认content_hash=sha256:unavailable；`source/src/aars_omb/store.py:48`已存在名称为tasks的合成存储表，不能改造/覆盖该表承担新任务管理。

旧冻结是本机合成部署范围，原32项回归包括6项新增，不能混用PDIP的37项。SDK认证只表示对象图符合性，不表示授权、来源真实性或人工批准。旧兼容Session声明0.2.0，但实际stdio入口使用官方SDK并声明0.2.1-fix（server.py:81～106）；版本核查以运行入口为准。

来源缺口的解除方式：提供能够逐文件匹配冻结源码的真实历史仓库及Commit；如历史Commit从未存在，由操作者正式接受“归档哈希作为原始来源”的例外，再在独立恢复仓库建立可核对的新导入Commit，并明确它是后建的来源登记。两种路径都不得改写旧冻结包或伪造历史。本轮不创建补造Commit，也不自动批准例外。
