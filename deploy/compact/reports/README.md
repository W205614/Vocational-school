# 部署与专项验收索引

[preview.13](../../../docs/releases/v0.1.0-preview.13.md) 记录数据库、搜索和监控补丁，以及[本机切换后的数据、服务与监控检查](../../../docs/releases/v0.1.0-preview.13.md#本机升级验收)。

[preview.12](../../../docs/releases/v0.1.0-preview.12.md) 记录 MySQL 和 Elasticsearch 补丁、镜像复扫和本机验收。应用功能与回归范围见 [preview.11](../../../docs/releases/v0.1.0-preview.11.md)。其他版本见[历版说明](../../../docs/README.md#当前交付记录)。

核对已有环境时，请查看部署目录下的 `.local/compose.runtime.yaml`、`.local/build-source.json` 和对应的验收记录。提交源码或文档不会自动更新运行镜像。升级前按[运维说明](../../../docs/stability-operations.md#备份状态空间与计划任务)检查备份和配套镜像。

## 历史记录

记录中的环境、镜像和恢复点仅对应当次验收。原始配置、账号、业务数据、日志和镜像归档不随仓库分发。

| 记录 | 验证范围 |
| --- | --- |
| [2026-11-28 preview.6](../../../docs/releases/v0.1.0-preview.6.md) | 三项数据库迁移、多班级教学与恢复演练 |
| [2026-11-23 preview.4](../../../docs/releases/v0.1.0-preview.4.md) | 七个应用和网页镜像更新，无新增迁移 |
| [2026-11-10 和 10-31 本机部署](../README.md#历史部署记录) | 双端网页定向升级，以及此前七个镜像更新后的数据核对、播放和续播 |
| [2026-10-31 源码维护](https://github.com/WangJinyangX/Vocational-school/commit/c796f6709f1e17b7f933f5cda840f0350d550c48) | 共享播放连接租约、认证密钥维护和三引擎浏览器回归 |
| [2026-10-27 本机部署](current-deployment-20261026.md) | `f4ba96d` 的部署、登录和学习进度持久化 |
| [2026-10-26 商业化工具](../../../docs/commercial-implementation-20261026.md) | 账户、隐私、云媒资和部署工具的本地验证，目标云环境仍待验收 |
| [2026-10-26 真实课程](real-local-course-20261026.md) | 本地课程导入、时长探测、播放续签和四角色体验 |
| [2026-10-16 界面截图](assets/20261016/) | 当时的桌面和手机界面，近期截图见[项目 README](../../../README.md#界面预览) |

[告警规则测试夹具](20261021-alert-rule-tests.yml)供 `promtool test rules` 使用。
