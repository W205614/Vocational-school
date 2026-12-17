# 职学堂 · 职业教育在线学习与班级教学平台

职学堂面向职业技能学习和班级教学。学生可以自主选课，也可以跟班学习。教师按班安排教学任务，管理员负责开班、分配教职员和管理课程交易。

项目采用 Java 21、Spring Boot 4 和 Vue 3，适合本机学习与演示。新环境使用合成课程和账号，支付与短信默认在本地模拟。

[获取源码预览](#获取方式与发布状态) · [首次部署](#全新环境准备) · [登录体验](#首次登录与体验) · [已有环境启动](#已有环境启动) · [源码导航](#源码导航)

## 学生门户实拍

从首页搜索课程，按难度、预计学习时长和试看条件筛选。登录后可直接进入学习中心、班级和实操作业。[更多界面](#界面预览) · [截图来源和范围](docs/assets/20261213/README.md)

![职学堂学生门户，展示课程搜索、筛选和我的班级入口](docs/assets/20261213/portal-1440.png)

## 三种角色如何协作

| 角色 | 主要操作 | 查看结果 |
| --- | --- | --- |
| 学生 | 自主选课或加入班级，观看视频、提交作品、提问和参加考试 | 续播进度、教师反馈、错题复习和班级成绩 |
| 教师 | 安排班级任务，答疑、批改作品和阅卷 | 教学待办、学生学习情况和班级总评 |
| 管理员 | 维护课程与媒资、开班、分配教职员、处理订单与退款 | 报名名册、课程变更记录和交易状态 |

例如，管理员开班并分配教师后，学生可从课程详情入班。教师发布班级作业，学生提交作品，教师批改后学生可查看评语。具体权限和结班规则见[班级教务](docs/classroom-teaching.md)。

同一课程的不同班级分别安排作业和考试。学生转班后保留课程进度，仍可查看原班已发布的成绩。视频小节按服务端累计的有效播放时长判定完成，拖动进度条只改变续播位置。考试评分完成后，学生可以复习错题，在「积分与签到」查看学习奖励。详见[学习与教学使用说明](docs/learning-experience.md)。

## 获取方式与发布状态

最新源码预览为 [v0.1.0-preview.13](https://github.com/WangJinyangX/Vocational-school/releases/tag/v0.1.0-preview.13)。本版更新 MySQL、Elasticsearch 和 Grafana 的系统包，以及新安装的监控组件版本。学习与教学功能沿用 [preview.11](docs/releases/v0.1.0-preview.11.md)。升级步骤与剩余风险见 [preview.13 版本说明](docs/releases/v0.1.0-preview.13.md)。`pom.xml` 的 `1.0.0` 是独立的 Maven 构建版本。

| 方式 | 当前状态与用途 |
| --- | --- |
| 从源码构建并运行 | 按[首次部署步骤](#全新环境准备)克隆发布源码，生成本地配置，用 Docker Compose 运行自建镜像 |
| 跟进开发 | 克隆 `dev`，按[贡献指南](CONTRIBUTING.md)使用独立开发和验收环境 |
| 查阅历史版本 | [GitHub Tags](https://github.com/WangJinyangX/Vocational-school/tags)保留各版源码，[历版说明](docs/README.md#当前交付记录)记录改动和验证范围 |

项目按需维护，日常改动合入 `dev`。安全问题请通过[安全政策](SECURITY.md)中的私密渠道报告。

源码 ZIP 不含 Git 元数据，而构建工具需要核对提交和源码绑定，请使用下文的 Git 克隆方式。新源码不会自动替换已有日常容器；已有环境先按[升级说明](docs/stability-operations.md#升级已有部署)核对完整构建绑定和恢复前提，不用初始化空库代替升级。

## 快速部署

### 全新环境准备

默认方式为**本机源码构建 + Docker Compose 部署**。准备以下工具并加入 `PATH`：

- Git、JDK 21（含 `javac` 和 `keytool`）、Maven、支持自动工具链选择的 Go（用于锁定 `go1.27.5` 重编 `gosu`）。
- Node.js 22.x（最低 22.12.0）和 npm、Python 3.12+。
- Docker Engine 与 Compose v2；Windows 可使用 Docker Desktop 的 Linux 容器模式。
- HTTPS 入口另需 OpenSSL、覆盖 `localhost` 的证书和客户端信任配置，见[运行凭据与 HTTPS](docs/runtime-credential-security.md)。Linux 新环境还需从外部凭据管理系统注入稳定的 `ZXT_SECRET_KEY`。
- 网络需能访问 GitHub、Go 模块代理和校验服务、Maven、npm、PyPI、镜像仓库及[补丁锁文件](deploy/compact/security-images/inputs.json)中的软件包地址。Docker 内存预算建议预留 12 GB（按当前容器内存上限估算，并非实测最低配置）。

本机日常环境实测平台为 Windows x86-64、Docker Desktop Linux 容器（`linux/amd64`）。补丁构建锁定 `linux/amd64`。ARM64 和 macOS 尚未完成整套启动验收。下列命令使用 Windows PowerShell，克隆后进入仓库根目录执行。

```powershell
git clone --branch v0.1.0-preview.13 https://github.com/WangJinyangX/Vocational-school.git
cd Vocational-school
python -m pip install -r deploy/compact/requirements.txt
npm --prefix frontend ci
```

### 配置与初始化

按顺序逐条执行；某一步报错时先处理错误，再继续：

```powershell
# 构建 MySQL、Elasticsearch 和 Grafana 三个补丁镜像，再将镜像 ID 写入本地配置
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

### 初始化后即可体验

1. 在学生门户搜索「开发环境入门」，打开课程详情，用学生账号报名免费课。
2. 搜索「Java 接口开发实训」，体验下单和模拟支付。权益生效后，从「我的学习」查看已选课程。
3. 在工作台分别用教师和管理员账号登录，查看「教学学情与答疑」和「班级教务」。待办内容取决于授课授权和学生提交记录。

这些课程名适用于全新初始化的演示数据。已有环境沿用原有课程。页面打不开或搜索为空时，见[日常启停与排障](deploy/compact/README.md#日常启停与常见问题)。

### 需要先准备内容的体验

| 想体验的功能 | 先完成的操作 |
| --- | --- |
| 视频播放、续播和时间点笔记 | 上传已获授权的视频，关联课程小节并发布课程。也可以按[本机课程导入手册](deploy/compact/LOCAL_COURSE_IMPORT.md)导入独立免费课 |
| 作品提交、教师反馈和作业更正 | 管理员发布课程实操作业，已选课学生提交作品，授课教师再处理[教学待办](docs/learning-experience.md#课程实操作业与班级任务) |
| 入班、班级考试和成绩发布 | 管理员[创建班级并分配教师](docs/classroom-teaching.md)，开放招生后由学生入班，教师安排考核 |

初始化提供合成课程和目录。课程里列出视频小节，不代表已有可播放的文件。仓库不附带本机教学视频。

## 已有环境启动

已完成初始化和构建的环境，在仓库根目录运行：

```powershell
python deploy/compact/setup.py up
```

停止时运行 `python deploy/compact/setup.py stop`，保留本机配置、媒资和数据卷。查看容器状态和日志见[日常启停与常见问题](deploy/compact/README.md#日常启停与常见问题)。

## 常见问题

- **网页没有打开**　用 `docker compose ls` 查看项目状态，并在部署日志中检查失败的服务。
- **课程搜索为空**　确认初始化成功，再执行上文的搜索索引创建与同步命令。
- **登录后无法刷新会话**　按[HTTPS 配置说明](docs/runtime-credential-security.md#https)核对证书信任和浏览器地址。

## 源码导航

职学堂（Zhixuetang）的业务模块使用 `zxt-` 前缀，Java 包名以 `com.zhixuetang` 开头。默认部署由网关和四个组合应用对外提供服务。在业务模块中修改功能，在组合应用中查看这些模块如何一起启动。

| 想做什么                     | 从哪里开始                                                                                                            |
| ---------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| 改学生页面、教师或管理员页面 | [学生端](frontend/apps/student/)、[管理端](frontend/apps/admin/)；共用请求和组件在[共享包](frontend/packages/shared/) |
| 改学习进度、课程或订单规则   | [学习](zxt-learning/)、[课程](zxt-course/)、[交易](zxt-trade/)                                                           |
| 查请求入口或跨模块调用契约   | [网关](zxt-gateway/)、[调用契约](zxt-api/)                                                                              |
| 查业务模块如何组合运行       | [组合应用](zxt-compact/)；学习模块由 [education](zxt-compact/education/) 装配                                           |
| 部署或排障                   | [本机部署手册](deploy/compact/README.md)、[运维工具索引](deploy/compact/TOOLS.md)                                     |

首次读代码可跟着[视频进度保存路径](docs/project-structure.md#视频进度如何保存)，从学生页面走到数据库和测试。

默认调用关系为双端网页 → API 网关 → 四组组合应用；MySQL 存储业务状态，Redis 提供缓存和任务协调，RabbitMQ 承载可靠消息，Elasticsearch 提供课程搜索。跨模块消息通过 Outbox 记录待发送事件，接收方通过 Inbox 去重。模块装配与事务边界见[架构图和源码阅读路径](docs/project-structure.md#默认部署的调用关系)。

## 验证与已知边界

[preview.13 本机验收](docs/releases/v0.1.0-preview.13.md#本机升级验收)在基础设施升级后核对了 240 张表和 385 个媒资文件。14 个服务健康，课程搜索、三种角色的 9 项查询及双端首页和静态资源检查通过。

[preview.12 本机验收](docs/releases/v0.1.0-preview.12.md#本机验收)覆盖双端 6 个页面视图。应用沿用 [preview.11](docs/releases/v0.1.0-preview.11.md#部署和验证)，该版回归覆盖切班、答疑、批改、退款后班籍和成绩查询。浏览器验证使用隔离账号和模拟支付。

早期版本的恢复演练和业务回归见[历版说明](docs/README.md#当前交付记录)和[专项验收](docs/README.md#历史专项验收)。

源码检查结果见 [GitHub Actions](https://github.com/WangJinyangX/Vocational-school/actions)。在本地复现可从[贡献指南](CONTRIBUTING.md#修改与验证)进入前端检查及隔离回归。

[账户隐私功能](docs/production-readiness.md#完整隐私导出与审批清理)支持跨业务域导出和清理审批。

项目已提供支付宝、阿里云短信和腾讯 COS 适配。真实供应商、云环境、容量、高可用与容灾仍待验收，接入条件见[生产就绪说明](docs/production-readiness.md)。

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
