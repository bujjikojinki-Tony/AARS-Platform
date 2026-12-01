# 003B 撤回与回滚

本轮没有替换运行服务，所以撤回不需要改OpenMausBot/Magpie/Codex配置。停止独立演示/测试即可；保留.devdata及artifacts用于追溯，不自动删除。

代码位于独立clone的omb-003b/task-manager分支；父Commit是已接受的后建来源登记。审查旧基线可另建只读副本读取父提交，不对当前运行目录执行reset/clean。不得回写002源文件或数据库。

B1遇更高user_version/application_id不符直接拒绝；未实现在线迁移或逆向降级。将来003C/D要先在新副本迁移并有备份恢复测试，不能把当前拒绝机制说成迁移已经验收。

检测quarantine后，保存损坏副本及原始日志，离线核查/从经过校验的独立备份恢复。不要仅删quarantine标记或重算hash绕过错误；没有自动“清库重试通过”接口。实际003二进制/新schema回滚与002恢复演练属于003F/G，未在本轮冒充完成。
