# 独立验收环境

此目录使用 Compose 项目 `vocational-acceptance`，所有发布端口绑定 127.0.0.1。历史 `tianji-desktop` 容器、数据卷和配置不由这里的脚本修改。数据库克隆和故障注入只用于验收，不可直接对生产执行。

新建凭据的加密存储、Linux 外部密钥注入与 HTTPS 刷新契约见[运行凭据与 HTTPS](../../docs/runtime-credential-security.md)。下列开发 HTTP 地址不提供 WebKit 的 Secure Cookie 刷新；API 冒烟需把 `ZXT_ACCEPTANCE_ORIGIN` 指向已配置 HTTPS 的入口。

## 先选择验收方式

| 目标 | 所需环境 | 入口 |
| --- | --- | --- |
| 首次体验完整业务 | 全新 compact 环境，使用合成数据 | [首次部署](../../README.md#全新环境准备) |
| 验证后端和数据库 | 独立验收基础设施，无需历史库 | [专用测试库](#专用测试库) |
| 在合成环境跑浏览器回归 | 单独准备的可丢弃 compact 副本 | [隔离回归](../compact/README.md#回归) |
| 复现历史独立服务环境 | Windows 和可读取的历史容器 `tianji-desktop-mysql-1` | [历史环境克隆](#历史环境克隆) |

所有命令从仓库根目录执行。安装[开发依赖](../../CONTRIBUTING.md#开发准备)和 `deploy/acceptance/requirements.txt` 中的 Python 包。完整媒资测试需要 `ffmpeg`、`ffprobe` 和符号链接权限。Linux 需事先注入稳定的 `ZXT_SECRET_KEY`。

## 专用测试库

在全新的独立验收环境按以下顺序执行。此路线准备 `acceptance_common`、`acceptance_learning`、`acceptance_exam` 和 `acceptance_pay` 四个测试库及搜索结构。它不提供完整业务数据和网页服务，执行完后无需继续下面的历史克隆或业务冒烟步骤。

```powershell
python -m pip install -r deploy/acceptance/requirements.txt
python deploy/acceptance/prepare.py
python deploy/acceptance/compose.py -f deploy/acceptance/compose.extras.yaml --profile search up -d --wait elasticsearch
python deploy/acceptance/initialize_test_schemas.py
python deploy/acceptance/prepare_search.py --schema-only
python deploy/acceptance/run_tests.py --suite regression
```

对应的 Linux CI 步骤见 [Reliability 工作流](../../.github/workflows/reliability.yml)。

## 历史环境克隆

仅当历史 MySQL 容器存在、正在运行且允许复制其业务数据时执行。`--clone` 从 `tianji-desktop-mysql-1` 读取 12 个数据库，拒绝覆盖已有验收业务库。没有该容器时选用上方路线，勿将克隆源替换为日常数据库。迁移检测到历史重复记录时会停止，须先核对数据。

```powershell
python -m pip install -r deploy/acceptance/requirements.txt
python -m pip install bcrypt
python deploy/acceptance/prepare.py --clone
python deploy/acceptance/migrate.py
mvn -B -DskipTests install
python deploy/acceptance/compose.py -f deploy/acceptance/compose.extras.yaml --profile search up -d --wait elasticsearch
python deploy/acceptance/prepare_search.py
python deploy/acceptance/seed_accounts.py
python deploy/acceptance/restart_all.py
python deploy/acceptance/rebuild_search.py
python deploy/acceptance/prepare_observability.py
```

本地随机凭据、克隆备份、对象、运行配置、PID 和报告保存在被忽略的 `.env`/`.local`。不要提交、展示或分享这些文件。启动器从完成构建的可执行 JAR 创建 SHA-256 校验的固定副本，运行中的 JVM 不读取 Maven target/classes；先完成构建再启动。当前 Windows Java 路径见 `start_service.py`，迁移到其他电脑前调整路径。

两个开发服务器分别占用一个终端，先安装依赖，再在各自终端启动。

```powershell
npm --prefix frontend ci
npm --prefix frontend run dev --workspace @school/student
npm --prefix frontend run dev --workspace @school/admin
```

开发服务器默认端口为学生端 3200、管理端 3201；浏览器验收专用端口为学生端 23500、管理端 23501，网关为 23310。账户在 `.local/accounts.json`，只在本机查看。显式本地模式支持持久化模拟支付、短信和真实文件/视频字节；生产环境不得启用模拟标志。

## 回归及证据

以下步骤要求已启动完整的独立服务环境。按顺序执行，浏览器、重启、状态投影修改、压测不能互相重叠：

```powershell
python deploy/acceptance/run_tests.py --modules zxt-remark,zxt-user,zxt-promotion,zxt-learning,zxt-exam,zxt-pay/zxt-pay-service,zxt-auth/zxt-auth-service,zxt-search,zxt-gateway,zxt-trade --tests PageQueryTest,ReliabilityDatabaseTest,ResponseConverterTest,CookieBuilderTest,AcceptanceFaultsTest,LearningReliabilityTest,DelayTaskTest,ExamReliabilityTest,ObjectiveScoringTest,DiscountServiceTest,ProviderSettlementTest,CourseRepositoryBulkTest,FeignBulkheadTest,ReliabilityMetricsTest,AsyncSmsClientReliabilityTest,VerificationCodeReliabilityTest,LikeConcurrencyReliabilityTest
python deploy/acceptance/api_smoke.py
python deploy/acceptance/coupon_concurrency.py
python deploy/acceptance/financial_smoke.py
python deploy/acceptance/auxiliary_smoke.py
python deploy/acceptance/browser_fixture.py
npm --prefix frontend run test:e2e
python deploy/acceptance/concurrency_edges.py
python deploy/acceptance/projection_security_smoke.py
python deploy/acceptance/recovery_smoke.py
python deploy/acceptance/browser_fixture.py
python deploy/acceptance/runtime_faults.py
python deploy/acceptance/migration_audit.py
python deploy/acceptance/verify_observability.py
```

故障测试会停止本验收 RabbitMQ 或学习/交易 JVM，必须在专用验收窗口执行。测试使用新 ID 的业务夹具，管理页面按实际覆盖的浏览器路径记录结果。支付成功模拟器调用本项目支付服务，真实支付宝渠道需独立凭据和环境验证。

`api_smoke.py` 每次创建独立免费课程，通过真实报名、Outbox 和学习权益投影后再验证笔记与收藏，不直接插入课表冒充权益。已通过授权检查、只需复验持久化部分时，可使用 `python deploy/acceptance/api_smoke.py --persistence-only`；结果中的 `selection` 与 `checks` 会记录实际覆盖范围。刷新 Cookie 检查仍要求上文的 HTTPS 入口。

### Windows 上的原生媒资用例

缺少 `ffmpeg`／`ffprobe` 或符号链接权限时，使用与 Linux CI 相同的平台条件，不跳过用例或修改 Windows 全局安全设置。测试镜像包含 JDK 21、Maven、视频工具；只在本机构建，不发布：

```powershell
docker build -t zhixuetang-test/media:local -f deploy/acceptance/docker/Dockerfile.media-tests deploy/acceptance/docker
```

将源码挂载到 `/workspace`，通过 `--network container:<隔离 MySQL 容器名>` 共享其网络，设置 `ACCEPTANCE_DB_PORT=3306`，并用 `-e ACCEPTANCE_DB_PASSWORD -e ZXT_INTERNAL_TOKEN` 从当前进程环境传入独立测试库密码及测试签名令牌（与 `run_tests.py` 一致，令牌至少 32 字符）。可挂载本机 Maven 缓存并用 `-Dmaven.repo.local` 指定容器内路径。不得连接日常数据库。

Windows 跨文件系统挂载编译较慢时，将当前源码快照解包到容器内部的 `/workspace` 再运行 Maven；快照仅包含当前源码与测试资源，不包含 `.env`、`.local` 或日常媒资。

只复验以下八个原生媒资用例时，容器内的 Maven 参数为：

```bash
mvn -B -pl zxt-media -am '-Dtest=FfprobeNativeMediaDurationTest,TrialMediaDatabaseTest,TrialMediaNativeTest#physicallyClipsRealVideoToTheTrialLimit,LocalMediaImportControllerTest#rejectsSymlinkFileAndDirectoryComponents' -Dsurefire.failIfNoSpecifiedTests=false test
```

前三组验证真实探测、物理裁剪与专用 MySQL 持久化；最后一项在容器 `/tmp` 中实际创建文件和目录符号链接，再验证拒绝逻辑。期望执行八项、零失败／错误／跳过；不要把其他已经通过的类一并加入重跑。

### 性能实验与契约生成

空闲窗口运行 `load_claims.py`、`sustained_claims.py --seconds 60`。五档并发依次为 1、10、50、100、200；指标包含客户端轮询耗时，按短时工作流吞吐记录；生产容量另按持续负载测量。压测会写入验收优惠券与合成用户 ID，不会创建真实用户或访问原部署。

```powershell
python deploy/acceptance/export_openapi.py learning exam promotion trade course user auth media remark search message pay data
node frontend/scripts/generate-types.mjs
npm --prefix frontend run typecheck
npm --prefix frontend run build
```

公开的 v2 OpenAPI 保存到 frontend/openapi，共享生成类型在 frontend/packages/shared/src/generated。真实文件响应不包装为 JSON；Long 按字符串发布。当前界面还有人工维护字段类型，不能把类型生成当作所有 API 调用都已静态校验。当前交付资料见 [交付索引](../compact/reports/README.md)；原始日志、账户、运行配置和数据库备份继续留在 .local。固定旧批次的证据导出脚本已移除，不再生成旧日期目录。

## 切换和回退

先阅读 [可靠性运行手册](../../docs/reliability-runbook.md)；商业部署另按 [生产部署说明](../production/README.md) 操作。迁移工具是独立验收工具，发布到真实环境应由部署流程引用同一批已校验 SQL 和校验和，替换数据库连接，独立演练备份恢复。不要把验收环境账号、模拟渠道或密钥复制到生产。

## Linux 镜像与两端 Nginx 验收

先完成后端构建、宿主机启动和两端构建，再创建固定产物的镜像。私有运行配置由已有验收配置转换，原部署不参与：

```powershell
python deploy/acceptance/container_apps.py prepare
python deploy/acceptance/container_apps.py build
python deploy/acceptance/container_smoke.py
```

容器检查按服务逐个启动，非 root 用户、384 MiB 堆、768 MiB 容器上限，校验 Sentinel 日志目录可写、无 OOM、优雅停机，并访问真实 readiness 和 OpenAPI/网关接口；跨服务依赖使用同一验收库和宿主机验收服务。该检查覆盖各 Linux 镜像启动；完整容器栈及高可用场景分别验收。

`compose.apps.yaml` 提供 14 个应用和两个 Nginx 的完整容器配置，依赖 search profile；全栈启动前先停止占用相同端口的验收 JVM，检查 WSL 可用内存，避免与旧部署同时启动造成内存不足。该同时运行模式仍需专用资源窗口验证：

```powershell
docker compose -p vocational-acceptance -f deploy/acceptance/compose.yaml -f deploy/acceptance/compose.extras.yaml -f deploy/acceptance/compose.apps.yaml --env-file deploy/acceptance/.env --profile search --profile apps config --quiet
```

前端容器回归由 `container_browser.py` 创建两个有界 Nginx 容器，代理至宿主机验收网关，再执行同一套完整业务浏览器测试，完成后只清理新建容器：

```powershell
python deploy/acceptance/container_browser.py
```

镜像基于本机已有 Temurin 21 和 Nginx 标签用于隔离验收；真实发布需要锁定经过安全审查的镜像 digest、配置及资源。不要直接将本地模拟配置作为生产配置。

## 释放本次临时资源

```powershell
python deploy/acceptance/stop_acceptance.py
```

只停止命令行与 PID 身份匹配的验收进程，以及 Compose 项目标签和服务名匹配的验收容器；不删除任何数据卷，不停止历史 `tianji-desktop` 或其他项目。只有进程身份发生变化时跳过；启动工具还会检查端口占用。若后续只想停止验收 JVM、继续保留基础服务，使用 `--keep-infra`。不要结束 VmmemWSL 或执行全局 WSL 关闭来保留原容器访问。
