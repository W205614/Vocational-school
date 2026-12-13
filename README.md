# 职学堂 · 职业教育在线学习与班级教学平台

学生可以自主选课、观看视频、参加考试和复习错题，也可以加入班级，按教学安排提交作品、向老师提问并根据反馈修改。教师在工作台处理作业、答疑和阅卷，管理员负责开班、分配教职员和管理课程交易。

职学堂采用 Java 21、Spring Boot 4 和 Vue 3，适合本机学习与演示。新环境使用合成课程和账号，支付与短信默认在本地模拟。

[获取源码预览](#获取方式与发布状态) · [首次部署](#全新环境准备) · [登录体验](#首次登录与体验) · [已有环境启动](#已有环境启动) · [源码导航](#源码导航)

## 学生门户实拍

从首页搜索课程，按难度、预计学习时长和试看条件筛选。登录后可直接进入学习中心、班级和实操作业。[更多界面](#界面预览) · [截图来源和范围](docs/assets/20261213/README.md)

![职学堂学生门户，展示课程搜索、筛选和我的班级入口](docs/assets/20261213/portal-1440.png)

当前品牌为 **职学堂 / Zhixuetang**，业务模块使用 `zxt-` 前缀和 `com.zhixuetang` 包名。历史交付记录保留当时的名称、素材来源、截图及验证范围。

生产接入提供支付宝、阿里云短信、腾讯 COS 适配，以及安全试看、跨域隐私任务、首次配置和验收工具。真实供应商、云环境、容量与容灾仍待验收；软件交付状态、本地验证范围及接入顺序见[生产就绪说明](docs/production-readiness.md)。

项目按需维护，日常改动合入 `dev`。参与开发见[贡献指南](CONTRIBUTING.md)，安全问题报告见[安全政策](SECURITY.md)。

最新源码预览为 [v0.1.0-preview.12](https://github.com/W205614/Vocational-school/releases/tag/v0.1.0-preview.12)。本版更新 MySQL 和 Elasticsearch 镜像的系统安全补丁，沿用 [preview.11 的学习与教学功能](docs/releases/v0.1.0-preview.11.md)。升级步骤和仍需跟踪的 6 条高危记录见 [preview.12 版本说明](docs/releases/v0.1.0-preview.12.md)。`dev` 用于跟进开发，`pom.xml` 的 `1.0.0` 是独立的 Maven 构建版本。

多班级的开课配置、教师与助教职责、学员转班和结班规则见[班级教务](docs/classroom-teaching.md)。

## 获取方式与发布状态

| 方式 | 当前状态与用途 |
| --- | --- |
| 从源码构建并运行 | 按[首次部署步骤](#全新环境准备)克隆发布源码，生成本地配置，用 Docker Compose 运行自建镜像 |
| 跟进开发 | 克隆 `dev`，按[贡献指南](CONTRIBUTING.md)使用独立开发和验收环境 |
| 查阅历史版本 | [GitHub Tags](https://github.com/W205614/Vocational-school/tags)保留各版源码，[历版说明](docs/README.md#当前交付记录)记录改动和验证范围 |

应用镜像按下文从发布源码在本机构建。

源码 ZIP 不含 Git 元数据，而构建工具需要核对提交和源码绑定，请使用下文的 Git 克隆方式。新源码不会自动替换已有日常容器；已有环境先按[升级说明](docs/stability-operations.md#升级已有部署)核对完整构建绑定和恢复前提，不用初始化空库代替升级。

## 快速部署

### 全新环境准备

默认方式为**本机源码构建 + Docker Compose 部署**。准备以下工具并加入 `PATH`：

- Git、JDK 21（含 `javac` 和 `keytool`）、Maven、支持自动工具链选择的 Go（用于锁定 `go1.27.5` 重编 `gosu`）。
- Node.js 22.x（最低 22.12.0）和 npm、Python 3.12+。
- Docker Engine 与 Compose v2；Windows 可使用 Docker Desktop 的 Linux 容器模式。
- HTTPS 入口另需 OpenSSL、覆盖 `localhost` 的证书和客户端信任配置，见[运行凭据与 HTTPS](docs/runtime-credential-security.md)。Linux 新环境还需从外部凭据管理系统注入稳定的 `ZXT_SECRET_KEY`。
- 能下载 Maven/npm 依赖及 Docker 镜像的网络。Docker 内存预算建议预留 12 GB（按当前容器内存上限估算，并非实测最低配置）。

本机日常环境实测平台为 Windows x86-64、Docker Desktop Linux 容器（`linux/amd64`）。ARM64 和 macOS 尚未完成整套启动验收。下列命令使用 Windows PowerShell，克隆后进入仓库根目录执行。

```powershell
git clone --branch v0.1.0-preview.12 https://github.com/W205614/Vocational-school.git
cd Vocational-school
python -m pip install -r deploy/compact/requirements.txt
npm --prefix frontend ci
```

### 配置与初始化

按顺序逐条执行；某一步报错时先处理错误，再继续：

```powershell
# 校验并构建两套基础设施补丁镜像，生成绑定实际镜像 ID 的本地配置
python deploy/compact/security_images.py
python deploy/compact/setup.py prepare --security-images

# 启动基础服务，初始化数据库、演示数据与登录账号
python deploy/compact/setup.py init
```

### 构建并启动

```powershell
# 从源码构建后端、前端及应用镜像；首次执行需下载依赖
python deploy/compact/setup.py build

# 如需三种浏览器的完整刷新流程，先按 HTTPS 文档配置证书
# python deploy/compact/enable_tls.py --home deploy/compact --certificate C:/private/localhost.crt --private-key C:/private/localhost.key

# 启动应用与网页，等待健康检查
python deploy/compact/setup.py up

# 创建课程搜索索引，并同步课程数据
python deploy/compact/prepare_search.py
python deploy/compact/rebuild_search.py
```

不需要私有历史 JAR、旧数据库备份或真实支付密钥。构建脚本要求生产源码已提交；首次体验直接使用克隆后的代码即可。默认 Compose 项目名为 `zhixuetang-compact`，包含 11 个业务／基础设施容器和 3 个本机监控容器。

`prepare` 新生成的宿主凭据加密保存于 `.local/*.enc`，`.env` 只保留说明；已有明文部署不会自动迁移。`accounts.json`、签名材料和运行配置仅留本机；`objects/` 与 Docker 命名卷存放媒资和业务数据。关闭页面或停止容器不会生成备份。备份、恢复与保留策略见[稳定性与运维](docs/stability-operations.md)，不要将运行卷视为恢复集。

源码调试使用同样的 JDK／Node 工具链；组合应用依赖完整配置、数据库、Redis、RabbitMQ 和搜索服务，不提供一条绕过初始化的 `java -jar` 命令。测试和热更新使用独立环境，入口见[贡献指南](CONTRIBUTING.md)及[隔离验收说明](deploy/acceptance/README.md)，避免写入已有日常库。

## 访问地址

下表是未配置 TLS 的回环地址；配置后网页使用 `https://localhost` 和相同端口。新构建使用 Secure Cookie，完整登录刷新建议配置 HTTPS，WebKit 必须配置，见[HTTPS 操作](docs/runtime-credential-security.md#https)。

| 入口             | 地址                                                             | 登录角色                                                                                 |
| ---------------- | ---------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| 学生门户         | [http://127.0.0.1:24500/](http://127.0.0.1:24500/)               | 游客可浏览；学生登录后购买、学习                                                         |
| 教师与管理工作台 | [http://127.0.0.1:24501/](http://127.0.0.1:24501/)               | 教师、管理员                                                                             |
| API 网关         | [http://127.0.0.1:24310/api/v2/](http://127.0.0.1:24310/api/v2/) | 接口入口，非网页首页                                                                     |
| 监控面板         | [http://127.0.0.1:24592/](http://127.0.0.1:24592/)               | Grafana 用户 `zhixuetang`，通过本机 `secret_store.environment(home)` 读取 `ACCEPTANCE_GRAFANA_PASSWORD`，见[凭据说明](docs/runtime-credential-security.md) |
| 本机告警         | [http://127.0.0.1:24591/](http://127.0.0.1:24591/)               | Alertmanager，无外部通知                                                                 |

## 首次登录与体验

初始化后，在本机查看登录信息：

```powershell
Get-Content deploy/compact/.local/accounts.json
```

分别使用 `student`、`teacher`、`admin` 下的 `username` 和 `password` 登录对应端。密码随机生成，账号文件仅保存在本地，不要提交或公开。

1. **游客**可在目录按难度、预计学习时长和试看状态筛选，打开课程详情核对学习目标与先修要求。
2. **学生**可报名免费课或使用模拟支付选课，在「我的学习」继续播放与记笔记，提交课程作业、查看教师反馈，收到更正提醒后对照原版与新版要求。限期免费课到期且仍开放报名时，可以重新报名并继续学习。考试讲评、错题本和积分记录也从学生端进入。
3. **教师**可从「教学待办」查看授权课程的阅卷、答疑和待反馈作业，按课程筛选，处理后打开下一项。
4. **管理员**可盘点历史课程资料和变更记录，批量准备草稿或已上架课程的试看片段，更正已发布作业，并在删除媒资前查看引用它的课程与小节。

启动成功后，可以在学生门户搜索到演示课程并打开详情，在管理工作台用对应角色登录。页面打不开或搜索为空时，见[日常启停与排障](deploy/compact/README.md#日常启停与常见问题)。

## 已有环境启动

已完成初始化和构建的环境，在仓库根目录运行：

```powershell
python deploy/compact/setup.py up
```

升级或启动失败时查阅[默认部署手册](deploy/compact/README.md)。保留本机配置、媒资和数据卷。

## 常见问题

- **网页没有打开**　用 `docker compose ls` 查看项目状态，并在部署日志中检查失败的服务。
- **课程搜索为空**　确认初始化成功，再执行上文的搜索索引创建与同步命令。
- **登录后无法刷新会话**　按[HTTPS 配置说明](docs/runtime-credential-security.md#https)核对证书信任和浏览器地址。

## 源码导航

默认部署由网关和四个组合应用对外提供服务。在业务模块中修改功能，在组合应用中查看这些模块如何一起启动。

| 想做什么                     | 从哪里开始                                                                                                            |
| ---------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| 改学生页面、教师或管理员页面 | [学生端](frontend/apps/student/)、[管理端](frontend/apps/admin/)；共用请求和组件在[共享包](frontend/packages/shared/) |
| 改学习进度、课程或订单规则   | [学习](zxt-learning/)、[课程](zxt-course/)、[交易](zxt-trade/)                                                           |
| 查请求入口或跨模块调用契约   | [网关](zxt-gateway/)、[调用契约](zxt-api/)                                                                              |
| 查业务模块如何组合运行       | [组合应用](zxt-compact/)；学习模块由 [education](zxt-compact/education/) 装配                                           |
| 部署或排障                   | [本机部署手册](deploy/compact/README.md)、[运维工具索引](deploy/compact/TOOLS.md)                                     |

首次读代码可跟着[视频进度保存路径](docs/project-structure.md#视频进度如何保存)，从学生页面走到数据库和测试。

默认调用关系为双端网页 → API 网关 → 四组组合应用；MySQL 存储业务状态，Redis 提供缓存和任务协调，RabbitMQ 承载可靠消息，Elasticsearch 提供课程搜索。模块装配、Outbox／Inbox 与事务边界见[架构图和源码阅读路径](docs/project-structure.md#默认部署的调用关系)。

## 验证与已知边界

[preview.9](docs/releases/v0.1.0-preview.9.md) 的隔离验收覆盖恢复、学生端课程探测、赛季结算和 HTTPS 交卷评测。[preview.10](docs/releases/v0.1.0-preview.10.md) 记录两套基础设施补丁的构建、验收和剩余发现。

preview.8 的定向复验覆盖 RabbitMQ 空卷启动、Grafana 慢启动和真实浏览器的视频续签。验证环境与结果见 [本版说明](docs/releases/v0.1.0-preview.8.md)。

preview.7 的[发布提交检查](https://github.com/W205614/Vocational-school/commit/896baa41102a5266fb83de03300855d4c5cc8702/checks)包含后端、前端、隔离浏览器业务流程及镜像安全检查。最终 JAR 与镜像的软件包版本见[本版说明](docs/releases/v0.1.0-preview.7.md)。

preview.6 的隔离回归覆盖同一课程的两期班、教职员授权、报名与模拟退款、作业和班级考试。恢复演练核对了 226 张表和 385 个媒资文件，本机升级应用三项迁移并通过清理后的冷启动检查。测试及镜像来源见 [preview.6 版本说明](docs/releases/v0.1.0-preview.6.md)和[验收提交检查](https://github.com/W205614/Vocational-school/commit/2d362e841f84c3975c71448daf4bc2957c32c20c/checks)。

2026-11-22 的隔离验收使用合成账号、模拟支付和本地视频，覆盖购买与权益、学习与答疑、考试阅卷、退款，以及课程资料补录、批量试看、作业更正和并发编辑。各轮测试条件、结果和候选提交见[多角色体验](docs/product-experience-acceptance.md)、[四项后续需求](docs/product-experience-followup-acceptance.md)和[七项产品改进](docs/product-improvements-acceptance.md)。

源码检查结果见 [GitHub Actions](https://github.com/W205614/Vocational-school/actions)。在本地复现可从[贡献指南](CONTRIBUTING.md#修改与验证)进入前端检查及隔离回归。真实支付、短信、对象存储，以及生产容量、高可用和容灾的验证范围见[生产就绪说明](docs/production-readiness.md)。

## 来源与许可

后端历史包含虎哥、`tjxt` 等原有提交与教学代码署名；前端代码和界面示例素材也来自课程或第三方。当前“职学堂”品牌、Git 提交作者及后续工程改动不改变原作品的作者归属。原始资料的完整来源与再分发授权尚未核清，本仓库也没有统一 LICENSE。能够浏览源码不等于已获得任意使用、再许可或镜像再分发的授权；不以 MIT 或唯一作者方式描述项目。课程媒资和私有数据不随源码提供。

## 深入文档

- [文档导航](docs/README.md) · [目录职责与阅读顺序](docs/project-structure.md)
- [贡献指南](CONTRIBUTING.md) · [安全政策与报告渠道](SECURITY.md)
- [生产就绪状态与接入步骤](docs/production-readiness.md) · [供应商配置与验证命令](docs/production-integrations.md)
- [学习与教学使用说明](docs/learning-experience.md) · [账户安全](docs/account-security.md)
- [消息、支付与补偿排障](docs/reliability-runbook.md) · [稳定性与运维](docs/stability-operations.md)
- [商业部署包及目标环境验收要求](deploy/production/README.md) · [历次部署与专项验证范围](deploy/compact/reports/README.md)

## 界面预览

完成本地部署后，可在[学生门户](http://127.0.0.1:24500/)查看选课与学习页面，在[管理工作台](http://127.0.0.1:24501/)查看教学与管理页面。

下图来自独立合成环境。[截图说明](docs/assets/20261213/README.md)记录数据范围、视口和拍摄方式。

**教师工作台 · 按课程处理教学待办，按班级跟进作业与成绩**

![教师工作台](docs/assets/20261213/teacher-1440.png)

<details>
<summary>查看移动端的课程、学习中心和管理工作台</summary>

<p>
  <img src="docs/assets/20261213/portal-390.png" alt="移动端课程搜索" width="260">
  <img src="docs/assets/20261213/student-390.png" alt="学习中心的班级任务和实操作业" width="260">
  <img src="docs/assets/20261213/admin-390.png" alt="管理工作台的班级与交易概览" width="260">
</p>

</details>

[2026-11-07 品牌截图](docs/assets/20261107/README.md)和[2026-10-16 界面截图](deploy/compact/reports/assets/20261016/)作为历史记录保留，包含当时的品牌与合成演示数据；不代表本轮页面或验证结果。
