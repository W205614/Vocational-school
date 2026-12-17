# 职学堂安全政策

项目按需维护，安全修复优先合入 `dev`，历史版本按具体问题评估。

## 报告安全问题

如果发现潜在漏洞，请通过 [GitHub 私密漏洞报告](https://github.com/WangJinyangX/Vocational-school/security/advisories/new) 直接联系维护者。请勿在公开 Issue、Pull Request 或评论中披露漏洞细节。提交私密报告前，请移除凭据、个人资料和真实业务数据。

私下报告建议包含受影响的提交或版本、运行模式、前置条件、最小复现步骤、影响及脱敏证据。使用隔离环境和合成数据验证；涉及真实支付、短信、云资源或他人数据时，先取得资源所有者授权。

## 部署与凭据

默认本机部署面向演示，使用模拟支付、短信及合成账号。对外部署按[生产部署手册](deploy/production/README.md)配置 HTTPS、管理员 MFA、服务身份和真实供应商，并完成目标环境验收。

账号文件、Secret、签名材料、隐私导出和备份应限制读取权限。凭据疑似泄露时，及时撤销或轮换、核对访问记录并保留脱敏证据；轮换顺序见[认证密钥维护](docs/key-maintenance.md)，服务凭据见[账户安全说明](docs/account-security.md#私有服务凭据生成与轮换)。

[生产安全工作流](.github/workflows/production-security.yml)检查依赖、已跟踪源码中的敏感信息、独立网关 JAR 和媒资 worker 镜像。[可靠性工作流](.github/workflows/reliability.yml)扫描本次构建的五个后端和两个网页镜像。数据库、搜索和监控等基础设施镜像另行复扫，结果见[版本说明](docs/releases/v0.1.0-preview.13.md#补丁和复扫结果)。

检查结果绑定具体提交和执行时间。漏洞和配置门禁包含 UNKNOWN、LOW、MEDIUM、HIGH、CRITICAL，未修复项不会因严重级别较低而自动放行。该扫描不覆盖 Git 历史、本地忽略文件或其他部署的镜像；历史凭据暴露仍需在供应商侧核对并撤销或轮换。

GitHub CodeQL 与 Dependabot 已启用。请按提交和扫描日期核对结果。[2026-11-10 安全复核](docs/security-review-20261110.md)记录当时的告警处置和分发限制。

实际部署方负责云 IAM、入口、备份、监控及后续安全更新，配置导航见[生产就绪说明](docs/production-readiness.md)。
