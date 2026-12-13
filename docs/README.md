# 职学堂文档导航

首次运行从[项目 README](../README.md)开始；需要理解源码时阅读[项目结构](project-structure.md)。

当前产品名称为“职学堂 / Zhixuetang”。历史报告保留当时的品牌、素材来源和环境名称，按报告对应的源码与执行时间解读，不作为新版本的复测证明。

## 当前使用与维护

[生产就绪与外部服务接入](production-readiness.md)列出本轮软件实现、供应商配置、真实环境验收和仍由运营决定的边界。

| 任务                               | 文档                                                                                |
| ---------------------------------- | ----------------------------------------------------------------------------------- |
| 参与开发或报告安全问题             | [贡献指南](../CONTRIBUTING.md) · [安全政策](../SECURITY.md)                         |
| 学生学习、考试、教师评分及赛季奖励 | [学习与教学使用说明](learning-experience.md)                                        |
| 开设班级、教师与助教协作、结班      | [班级教务](classroom-teaching.md)                                                     |
| 首次部署、升级、备份与恢复         | [默认部署手册](../deploy/compact/README.md)                                         |
| 查找具体脚本及其用途               | [部署与运维工具索引](../deploy/compact/TOOLS.md)                                    |
| 自动备份、监控、稳定性维护         | [稳定性与运维说明](stability-operations.md)                                         |
| 消息、支付与补偿排障               | [可靠性运行手册](reliability-runbook.md)                                            |
| 账户、MFA 与隐私申请               | [账户安全说明](account-security.md)                                                 |
| JWT 公钥重叠与 MFA 密文重加密维护  | [认证密钥维护](key-maintenance.md)                                                  |
| 独立商业部署与目标环境验收         | [生产部署说明](../deploy/production/README.md) · [商业化运行手册](commercial-ha.md) |

## 当前交付记录

[2026-11-10 安全与发布复核](security-review-20261110.md)记录工程修正、全严重级别门禁、逐项误报证据和 GHCR 待发布状态；另区分已完成的本机双端网页定向升级与尚未完成的全栈交付。

| 记录                                                                                | 适用范围                                                  |
| ----------------------------------------------------------------------------------- | --------------------------------------------------------- |
| [v0.1.0-preview.12 源码预览](releases/v0.1.0-preview.12.md)                         | OpenSSL、glibc 补丁，已有环境升级与剩余风险                 |
| [v0.1.0-preview.11 源码预览](releases/v0.1.0-preview.11.md)                         | 学习与教学入口、班级切换、作业批改、答疑和退款后的班籍处理 |
| [v0.1.0-preview.10 源码预览](releases/v0.1.0-preview.10.md)                         | MySQL 和 Elasticsearch 安全补丁的本机构建与部署             |
| [v0.1.0-preview.9 源码预览](releases/v0.1.0-preview.9.md)                           | 分阶段恢复验收、学生端目录探测、赛季结算监控与交卷评测     |
| [v0.1.0-preview.8 源码预览](releases/v0.1.0-preview.8.md)                           | RabbitMQ 首次启动、Grafana 就绪等待与视频续签回归修正     |
| [v0.1.0-preview.7 源码预览](releases/v0.1.0-preview.7.md)                           | 后端 Tomcat 补丁、验收监控升级与旧部署入口退役说明         |
| [v0.1.0-preview.6 源码预览](releases/v0.1.0-preview.6.md)                           | 同课程多期开班、班级权限、作业考试、成绩和结班             |
| [v0.1.0-preview.5 源码预览](releases/v0.1.0-preview.5.md)                           | 限期免费课程续报、报名人数和恢复点说明修正               |
| [v0.1.0-preview.4 源码预览](releases/v0.1.0-preview.4.md)                           | 答疑读取授权、课程简介纯文本预览及安全回归                 |
| [v0.1.0-preview.3 源码预览](releases/v0.1.0-preview.3.md)                           | 课程资料、试看、作业版本、教学待办及隔离补验               |
| [v0.1.0-preview.2 源码预览](releases/v0.1.0-preview.2.md)                           | 退出登录后取消旧操作跟踪、双端网页定向更新与验证边界     |
| [v0.1.0-preview.1 源码预览](releases/v0.1.0-preview.1.md)                           | 播放计时重试修复、源码构建方式与验证边界                 |
| [生产就绪补全与本地验证](production-readiness.md#本轮本地验证2026-11-07)             | 短信回执、安全试看、完整隐私任务、配置与验收工具         |
| [2026-10-31 历史本机部署核验](../deploy/compact/README.md#历史部署记录)                 | 七镜像更新至 `c796f67` 后的数据保留、登录、播放与续播核验 |
| [2026-10-27 历史部署核验](../deploy/compact/reports/current-deployment-20261026.md) | 对应 `f4ba96d` 的部署、迁移与进度持久化验证               |
| [商业化交付记录](commercial-implementation-20261026.md)                             | 商业部署代码与工具的本地测试，目标云环境仍待验收          |
| [真实课程专项记录](../deploy/compact/reports/real-local-course-20261026.md)         | 真实本地素材、时长探测与长视频续签的专项历史测试来源      |

[交付索引](../deploy/compact/reports/README.md)列出各次部署与专项验证的版本和范围，复核时按对应提交查阅。

原始日志、账号、备份及当前必要的本机证据保存在被 Git 忽略的目录；不要直接上传。
