# 职学堂文档导航

首次运行从[项目 README](../README.md)开始。了解模块边界和部署依赖，请看[项目结构](project-structure.md)。

## 当前使用与维护

[生产就绪说明](production-readiness.md)列出供应商配置和真实环境的验收要求。私有云媒资接入见 [COS 配置说明](../zxt-media/CLOUD_MEDIA.md)。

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

| 记录                                                                                | 适用范围                                                  |
| ----------------------------------------------------------------------------------- | --------------------------------------------------------- |
| [v0.1.0-preview.13 源码预览](releases/v0.1.0-preview.13.md)                         | 系统包和监控镜像更新、隔离验收与已有环境升级               |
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

## 历史专项验收

以下记录仅适用于各自的提交和执行环境。历史品牌、截图和本机路径按当时的记录解读。

- 2026-11-22 的隔离业务回归覆盖选课、学习、阅卷、退款和并发编辑，详见[多角色体验](product-experience-acceptance.md)、[四项后续需求](product-experience-followup-acceptance.md)和[七项产品改进](product-improvements-acceptance.md)。
- [2026-11-10 安全与发布复核](security-review-20261110.md)记录当时的告警、误报证据和镜像分发限制。
- [2026-11-07 本地验证](production-readiness.md#本地验证2026-11-07)覆盖短信回执、安全试看和隐私任务。
- [部署与专项验收索引](../deploy/compact/reports/README.md)汇总历史部署、商业化工具和真实课程测试。

请勿上传含有账号、凭据、业务数据的日志或备份。
