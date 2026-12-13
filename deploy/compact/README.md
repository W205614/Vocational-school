# 本机合并部署与验收

本手册说明本机部署、回归、备份恢复与性能工具的操作。默认运行组为 `zhixuetang-compact`，共 11 个业务／基础设施容器和 3 个本机监控容器，使用合成演示数据与模拟支付，所有入口绑定 `127.0.0.1`。既有数据、配置及媒资保留。已有部署的镜像来源以本机 `.local/compose.runtime.yaml` 和 `.local/build-source.json` 为准，部署与各轮验证按日期和提交查阅[交付索引](reports/README.md)。外部旧生产正式导入及割接尚未验收，其他项目不在操作范围。

功能与架构概览见 [项目 README](../../README.md)；当前部署、真实课程专项和商业化代码的证据范围集中在 [交付索引](reports/README.md)。

当前预览版按源码发布。按[首次部署](../../README.md#全新环境准备)从固定版本构建七个本地应用及网页镜像。已有部署先核对实际运行绑定和备份，再按[升级说明](../../docs/stability-operations.md#升级已有部署)操作。

本机真实教学视频的清单、三文件隔离演练、可重入全量导入及导入窗口关闭方法见[受控本地课程视频导入](LOCAL_COURSE_IMPORT.md)。视频字节与私有清单保存在 `.local`，不提交 Git；全新初始化不会自动获得本机素材。服务端使用 `ffprobe` 读取真实时长，`support` 构建时安装 FFmpeg 包，首次构建需要访问发行版软件仓库。脱离容器运行媒资模块时，需安装 `ffprobe` 并配置 PATH 或 `zxt.local-storage.ffprobe-command`。

媒资复制与探测默认分别最多 2 路（`zxt.local-storage.upload-concurrency`、`probe-concurrency`，范围 1～4），单次探测默认 30 秒（`probe-timeout-seconds`，范围 1～60）；饱和返回 429，异常释放许可。签名默认 600 秒（`signature-ttl-seconds`，范围 1～600），缩短仅用于隔离过期验证。学生页面续签保留播放状态并重新检查权益，新的计时会话直接使用媒资毫秒时长，目录的整数秒仅用于展示。这些限制用于本机资源保护，容量按实际负载测量。

本机自动备份计划和一次性恢复点状态见[稳定性与运维说明](../../docs/stability-operations.md#备份状态空间与计划任务)。已有环境应保留业务数据卷、媒资与配置，按受控升级流程更新。

## 结构

| 应用      | 原模块                         | 默认端口 |
| --------- | ------------------------------ | -------- |
| identity  | auth、user                     | 24001    |
| commerce  | trade、pay、promotion          | 24002    |
| education | course、learning、exam、remark | 24003    |
| support   | media、search、message、data   | 24004    |
| gateway   | 网关                           | 24310    |

| 入口         | 默认本机地址与页面                                                                                                                                         |
| ------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 学生门户     | `http://127.0.0.1:24500/`；游客选课 `/`、课程 `/courses/:id`、学习 `/learning`、积分 `/points`、复习 `/review`、笔记 `/notes`、考试 `/exams`、结算 `/cart` |
| 教师／管理端 | `http://127.0.0.1:24501/`；授课学情与答疑 `/teaching`、授权评分 `/exams`、管理员赛季奖励 `/seasons`                                                        |
| API 网关     | `http://127.0.0.1:24310/api/v2/`                                                                                                                           |

游客仅能读取公开课程介绍和目录；登录后回到原操作，个人数据和收费媒体仍由后端校验。教师授课权限和评分权限独立。业务仍使用原来的 12 个数据库。每个模块有独立 Spring Bean 容器、Mapper、连接池、事务管理器、任务和消费者，共享宿主的 HTTP 服务器；禁止 Bean 定义覆盖。普通业务 JAR 由四个启动模块组装。默认 Maven 构建仍保留独立应用，`-Pcompact` 构建合并应用。compact 与媒资 worker 的配置已禁用 Nacos，相关交付包不包含 Nacos 客户端和 starter。独立应用使用官方 `nacos-client:pure`、同版本 `nacos-api`／`nacos-common` 和统一管理的外部 Guava，避免默认 SDK 内嵌旧依赖绕过版本管理；CI 检查独立网关真实 JAR 的依赖结构及所有严重级别漏洞。连接用户自己的 Nacos 服务仍须按其地址、认证和命名空间配置验收。

内部路由为 `/_modules/{alias}/...`，必须提供服务凭证。网关保留 `/api/v2` 路径、响应结构及角色检查。优化分支使用标准 Feign HTTP：同宿主调用回环地址，跨宿主调用服务地址，连接超时 1500ms、读取超时 5000ms。身份、请求 ID 与调用深度随内部请求传递；深度超过四层时拒绝，按深度保留内部处理容量。模块之间仍执行各自事务和幂等、补偿协议，不将远程业务隐式并入同一事务。

新构建的 Secure Cookie、POST 刷新接口、宿主凭据加密和 HTTPS 配置见[运行凭据与 HTTPS](../../docs/runtime-credential-security.md)。已有日常配置保持原样，以下 HTTP 地址不代表 WebKit 的刷新流程已适配。独立网关及所有候选镜像均使用全严重级别漏洞门禁。

## 干净启动

实际生效的 Compose 为本部署被忽略的 `.local/compose.runtime.yaml`；版本库中的 `compose.yaml` 仅作公共模板。所有 Python 运维入口使用统一解析器并显式指定项目目录，因此配置移入 `.local` 后，媒资、密钥及配置的相对挂载仍相对于本部署目录。

旧版本升级前，先在原 checkout 保存当前生效配置；此步骤不依赖新版本脚本：

```powershell
if (Test-Path deploy/compact/.local/ops-status/resume.json) { throw '先在原版本恢复未完成的备份，再更新源码' }
New-Item -ItemType Directory -Force deploy/compact/.local | Out-Null
if (-not (Test-Path deploy/compact/.local/compose.runtime.yaml)) {
    Copy-Item -LiteralPath deploy/compact/compose.yaml -Destination deploy/compact/.local/compose.runtime.yaml
}
```

确认私有副本存在后再更新源码，保留 `.env`、`.local` 和卷。新版本直接采用该私有文件；不要把更新后的公共模板复制覆盖它。`setup.py migrate-runtime` 用于公共文件仍是旧生效配置时的解析等价核对，不适用于已将公共文件恢复为模板后的再次迁移。升级、搜索切换和备份只更新私有运行文件；旧备份包中的配置仍命名 `compose.yaml`，恢复时写入新的私有运行位置。过时批次的专用探针已移出工作目录；恢复验收使用下文当前工具。

需要 Java 21、Maven、Node.js 22.x（最低 22.12.0）和 npm、Python 3.12+、Docker Compose 和可用镜像源。构建基础设施补丁还需要 Git 和支持自动工具链选择的 Go。Windows PowerShell 中请确认这些命令已加入 PATH。

```powershell
python -m pip install -r deploy/compact/requirements.txt
npm --prefix frontend ci
python deploy/compact/security_images.py
python deploy/compact/setup.py prepare --security-images
python deploy/compact/setup.py init
python deploy/compact/setup.py build
python deploy/compact/setup.py up
python deploy/compact/prepare_search.py
python deploy/compact/rebuild_search.py
```

补丁构建适用于 Linux amd64 容器。[锁文件](security-images/inputs.json)固定上游镜像摘要、`gosu` 源码和 Go 版本以及 RPM、Python wheel 的 SHA-256。新环境使用 `prepare --security-images` 读取本机构建的镜像 ID。已有环境按 [preview.12 的升级说明](../../docs/releases/v0.1.0-preview.12.md#获取与升级)先备份并在隔离环境验证数据兼容性，再切换两个服务的镜像 ID，保留原卷。已有环境不要重新运行 `prepare` 或 `init`。

2026-12-13 的补丁保持 MySQL 8.4.13 和 Elasticsearch 9.6.0，更新 MySQL 镜像的 [OpenSSL](https://linux.oracle.com/errata/ELSA-2026-111468.html) 和 Elasticsearch 镜像的 [glibc](https://access.redhat.com/security/cve/cve-2026-136270)。课程搜索不依赖 Watcher 或 ES|QL 外部数据源，补丁镜像默认关闭这两项功能。升级后在 `/_nodes/settings?flat_settings=true` 中核对 `xpack.watcher.enabled` 和 `esql.federation.enabled` 均为 `false`。相关 Java 包仍随 Elasticsearch 分发，需跟踪上游修复并复扫。

初始化只使用版本库中的结构、权限目录和合成演示数据，不读取本机历史 JAR 或旧用户订单。遇到已有业务库但没有本初始化器日志时直接拒绝覆盖。`.env`、签名密钥、账号、配置、对象和报告保存在被忽略的 `.local` 中；演示登录账号查看 `.local/accounts.json`，不要提交该文件。每个运行账号只有所属库的 DML 权限，DDL 由迁移入口执行。

Linux 构建使用当前非 root 用户的 UID/GID 创建镜像用户，匹配媒资 bind mount 的所有者，避免上传文件和宿主备份互相失去权限；Windows 或 root 执行构建时仍使用非 root UID/GID 10001。恢复到不同 UID 的 Linux 主机时，需要单独核对对象目录与镜像用户的权限。CI 失败诊断只导出已脱敏的状态和日志片段，私有配置不上传。

升级现有库时通过 `python deploy/compact/setup.py migrate` 执行版本化增量迁移。新赛季自动创建月份记录，沿用统一的持久积分事实、榜单投影和最终快照，不为新增月份动态建表，也不要求每月运行迁移。旧月份只读，迁移不补造历史积分或奖励；运行账号仍没有建表权限。数据库触发器更新账号安全版本；改密、禁用或修改角色后，网关最长缓存 5 秒，旧会话随后失效。刷新必须携带 `audience=student` 或 `audience=admin`，会话可独立撤销。

旧品牌部署需在新 JAR 启动前执行私有配置迁移，先计划后应用；新建环境无需执行：

```powershell
python deploy/compact/brand_migration.py --home deploy/compact
python deploy/compact/brand_migration.py --home deploy/compact --apply
```

确认计划目标是实际部署目录；工具保留原 Compose 项目、卷、数据库、密钥及媒资路径，不把已有资源重命名。原配置保存在该部署受保护的 `.local/brand-migration/<UTC批次>/`，故障时保留现场重新核对；完整顺序及持久协议兼容边界见[已有部署升级](../../docs/stability-operations.md#升级已有部署)。

通用受控升级需要提交源码和迁移文件、构建候选镜像，并在切换前校验本项目的完整停写备份。`upgrade_existing.py deploy` 可使用经校验的一次性备份，自动计划任务可保持停用。旧配置缺少 Feign context 时，在启动新版应用前执行下列补全命令。完整顺序见[本机升级说明](../../docs/stability-operations.md#升级已有部署)。

```powershell
python deploy/compact/client_contexts.py
```

它根据当前源码补入缺失的 Feign context，从已有对应服务配置复制 URL 和超时等值，不覆盖已存在的 context／自定义配置，不重建 Compose。工具先验证全部待更新模块，原始配置保存在本部署的私有 `.local/client-context-sync/<UTC批次>/`；该目录不提交 GitHub。不要用重新运行 `setup.py prepare` 替代这一既有部署配置补全步骤。

部署配置升级还会为既有 user 模块补入持久私有导出目录，为 media 模块追加 `/trial-content/**` 的签名访问路径，保留已有自定义配置。私有目录权限设置与全新部署一致。

操作独立副本时先设置对应 `ZXT_COMPACT_HOME`、`ZXT_COMPACT_PROJECT` 和 `ZXT_COMPACT_PORT_OFFSET`，确认同步目标属于该副本；默认命令目标为 `deploy/compact`。配置同步后重新绑定最终配置指纹及运行镜像，不把同步前指纹当作新版部署证据。

单批启动可用 `setup.py up --group identity`，随后 commerce、education、support、gateway。所有合并组件都应通过验收后才允许历史入口切换。

## 日常启停与常见问题

```powershell
# 查看容器状态
docker compose -p zhixuetang-compact --project-directory deploy/compact -f deploy/compact/.local/compose.runtime.yaml --env-file deploy/compact/.env ps

# 暂停（保留数据）
docker compose -p zhixuetang-compact --project-directory deploy/compact -f deploy/compact/.local/compose.runtime.yaml --env-file deploy/compact/.env stop

# 恢复启动
python deploy/compact/setup.py up
```

| 遇到的问题           | 处理方式                                                                                                                                                                      |
| -------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 命令找不到或构建失败 | 确认工具已加入 `PATH`、Docker 已启动、依赖与镜像下载可用；脚本诊断日志位于 `deploy/compact/.local/`，例如 `maven.log`、`frontend.log`、`infra.log`、`up-None.log`             |
| 页面打不开或启动失败 | 用上面的 `ps` 查看状态；检查本机端口是否被占用，实际端口与挂载见本机 `deploy/compact/.local/compose.runtime.yaml`；用同一 Compose 命令将 `ps` 换成 `logs --tail 100` 查看日志 |
| 门户搜索不到课程     | 确认启动成功，并已执行两个搜索初始化与同步命令                                                                                                                                |
| 不知道登录账号       | 查看 `deploy/compact/.local/accounts.json`，学生与教师／管理员使用不同网页入口                                                                                                |
| 已有环境需要升级     | 按[学习体验升级与隔离迁移演练](#学习体验升级与隔离迁移演练)完成迁移、配置补全和重新构建，遵循当前备份策略；不要重复执行首次准备步骤                                           |

数据库等数据保存在 Docker 命名卷，上传文件在 `deploy/compact/.local/objects`。保留 `.env`、`.local` 和数据卷；**不要用 `docker compose down -v` 清理有数据的部署**。所有默认发布端口仅绑定本机回环地址，其他设备不能直接访问。

## 回归

以下完整回归会创建合成账号、订单及学习记录，应在独立验收副本或临时 CI 中执行；本机日常更新只运行本轮指定的窄范围验证。

```powershell
python deploy/compact/check_policy.py
python deploy/compact/run_backend_tests.py
# 已准备独立回归库时，也可直接选取集中维护的清单：
python deploy/acceptance/run_tests.py --suite regression
python deploy/acceptance/run_tests.py --suite core
npm --prefix frontend run typecheck
npm --prefix frontend run test:unit
python deploy/compact/security_smoke.py
# 安全测试会短暂限制生成的学生账号，等待 32 秒再运行浏览器。
Start-Sleep -Seconds 32
cd frontend
npx playwright install chromium firefox webkit
cd ..
$env:ZXT_BROWSER_ENGINE='chromium'
python deploy/compact/run_browser.py
$env:ZXT_BROWSER_ENGINE='firefox'
python deploy/compact/run_browser.py
$env:ZXT_BROWSER_ENGINE='webkit'
python deploy/compact/run_browser.py
$env:ZXT_BROWSER_ENGINE='chromium'
python deploy/compact/audit_smoke.py
```

数据库测试仅初始化 `acceptance_*` 专用库；完整后端入口还串行执行真实套接字与模块准入测试，要求指定用例全部执行且没有跳过，失败日志按次保留。普通浏览器每次新建明确标识的合成夹具并重建搜索投影；验证游客选课及登录回跳、购买、媒资、周计划、签到、积分、笔记问答、考试草稿冲突、评分、退款和退款后的考试历史。高级错题、历史榜展示、成就和奖励链路使用独立夹具，仅在明确隔离副本或临时 CI 启用。失效权益保留本人历史读取，页面解释原因；开始考试、保存草稿及收费视频继续受权益限制。管理订单分别显示课程快照和学员，回归同时核对接口字段与表格。管理端新增按模块查询的操作审计；教师待评分列表有分页及课程、学生筛选。异步操作关联操作记录，`ACCEPTED` 表示持久受理，完成结果查看操作状态。

完整、核心和传输清单统一在 `deploy/acceptance/test_suites.py` 维护。`--suite` 与显式 `--tests` 互斥；无参数仍仅运行原 `zxt-common` 两项，显式 `--modules/--tests` 保持兼容。真实支付与短信测试仍需分别显式设置 `ZXT_REAL_PAYMENT_TESTS=true`、`ZXT_REAL_SMS_TESTS=true`，本轮未启用。

重复浏览器运行会累积业务数据。结算返回全部可用券，展示名称、规则及本人券的实际到期时间；最多选择 6 张参与方案计算，也可以不用券。持券超过 6 张时提示选券，显式无券仍可购买，优惠计算超时或不可用时显示原因提示。客户端限制选择数量，服务端再次校验归属及最多 6 张的边界，不能把重复验收累积的券删除后宣称解决问题。

独立恢复先核对原备份内容与原账号历史，再使用独立合成账号验证新增业务，保留所有历史记录。复习掌握状态的接口使用布尔值，版本号按原值回传；浏览器覆盖未掌握→已掌握→重新复习，并核对跨设备读取和原考试成绩不变。当前保留记录的测试来源与边界见 [交付索引](reports/README.md)。

CI 的 `backend`、`frontend`、`compact-browser` 分别验证后端与部署工具、双端类型／单元／构建、合并启动及实际浏览器流程。Chromium 执行完整浏览器回归；Firefox、WebKit 各运行学生和管理端的核心流程，使用真实隔离后端验证会话续期、模拟支付与权益、笔记持久化和角色访问，并检查390像素布局。WebKit 桌面仿真不等同于真实 iOS／iPadOS 或系统 Safari 验收。三引擎报告分别写入 `.local/browser-result.json`、`browser-result-firefox.json`、`browser-result-webkit.json`，不相互覆盖。高级回归在临时环境创建合成历史展示及待发请求，真实应用完成考试、学习事件、扣库存发券并核对发放回执。自然月结算另由可控时钟及真实数据库边界测试验证，不修改主机时间。

运行镜像、源码版本及打包产物分别查看本机 `.local/compose.runtime.yaml`、`.local/build-source.json` 和 `.local/package-source.json`，各批验证范围见[交付索引](reports/README.md)。CI 按提交 SHA 查看 [Reliability and frontend gates](https://github.com/W205614/Vocational-school/actions/workflows/reliability.yml) 与 [Production security](https://github.com/W205614/Vocational-school/actions/workflows/production-security.yml) 的实际运行结果。

## 备份与独立恢复

恢复结果保存在独立目录的 `.local/recovery-result.json`。报告逐阶段记录原始数据核对、迁移（如适用）、启动、重建索引、学生端课程列表和详情、业务检查及浏览器结果。需要单独核对学生端时，使用该部署的 `ZXT_COMPACT_HOME`、项目名及端口偏移运行 `python deploy/compact/student_catalog.py`。探测走学生网页的实际入口，可等待索引收敛最多 120 秒。录有已发布课程的部署必须在列表及详情看到同一课程。无已发布课程时，探测检查目录是否正常返回空列表。浏览器验收另覆盖游客从目录进入详情、登录后试看与视频首帧。

本机 Grafana 的 **Season settlement status** 和 **Season settlement age** 显示结算状态、上次调度完成时间、最近成功结算时间及最老逾期时间。超过三个默认调度周期仍未完成的调度或逾期赛季会告警，采样陈旧单独告警。


在维护窗口可手动创建完整备份。准备独立恢复时，先确认数据包和镜像归档相互对应，再校验备份内容。自动计划任务状态及本机保留的恢复点见[运维说明](../../docs/stability-operations.md#备份状态空间与计划任务)。

```powershell
python deploy/compact/backup.py
python deploy/final/final_backup.py --verify <完整备份目录>
python deploy/compact/restore.py <完整备份目录> --home <新的空目录> --project zhixuetang-recovery-demo --offset 1000
# 自动演练、保存验收结果，并恢复原来运行的服务：
python deploy/compact/rehearse_recovery.py <完整备份目录> --pause-source
# 单独验证非空 Redis 的二进制、多种类型、TTL 及覆盖拒绝：
python deploy/compact/redis_roundtrip.py
```

默认备份暂停该项目的应用和网页，完成后恢复之前运行的服务，并等待健康检查通过；恢复启动失败时命令返回非零。SQL 含表、数据、触发器；包内还包括私有配置、签名密钥、实际媒资字节、Redis DUMP 及绝对到期时间、停写后的 RabbitMQ 数据目录、镜像标识、表行数和 SHA-256。校验通过后才将临时目录发布为不可变 UTC 时间戳目录。当前镜像包也验证成功后，只保留最新受管完整恢复点，将旧受管备份移入 Windows 回收站。失败目录保留供排错；新包失败不会处置上一份完整备份。

`--online` 提供部分在线导出，完整跨资源恢复使用默认停写备份。恢复程序要求新的空目录和从未拥有资源的 recovery 项目，禁止镜像向消息队列恢复卷自动复制初始化内容，拒绝非空 Redis、错误卷归属和镜像标签漂移；首先核对每张表的精确行数、内容校验和及每个媒资文件哈希，再重建搜索投影、读取原业务历史并在恢复环境运行新的浏览器完整流程。恢复环境会占用额外资源，可以先暂停自己的 compact 项目；不得操作其他项目。

不要使用 `docker compose down -v` 清理有数据的部署。恢复失败时保留恢复目录和卷；重新演练使用另一个新的目录、项目名和未占用端口。

## 性能验证

默认每个网关将普通 API 与视频传输分别限制为 160／16 个并发请求，每个网关的媒体请求按可信客户端 IP 最多4路。签名校验后的每位学生最多2路播放连接由 Redis 原子租约在媒体副本间共享，默认租约60秒、每10秒续租；正常关闭释放许可，续租失败关闭源流，进程退出后的额度随租约到期回收。Redis 无法核验额度时拒绝新流，不退回进程内独立计数。普通接口也使用 Redis 原子请求额度，登录业务按身份、游客查询按可信 IP 计算，超限返回429和重试提示；登录失败保护另行生效。这些参数用于资源保护，吞吐和容量另行测量。

`demo_release_gate.py` 用于核对受影响后端测试、角色体验、恢复及增量迁移、历史数据保留和镜像来源，并明确记录性能未验收。运行此工具需要对应批次的实际证据；各批次按实际执行的范围与版本保存结果。

以下为性能协议与工具；200 并发容量和 RSS 降低 20% 为待验证目标。当前协议与证据边界见 [性能工具说明](OPTIMIZATION.md)。

```powershell
python deploy/compact/load_fixture.py
python deploy/compact/load_test.py --users 50 --seconds 60
```

上面的旧负载入口只覆盖查询与笔记，作为链路诊断保留，不作为本轮正式验收。当前正式协议为 `perf-3h-v1`，入口是 `mixed_load.py`，由 `run_baseline.py` 和 `run_post_measurements.py` 串行编排冻结的测量环境。每种配置按 10/50/100 并发各 300 秒、200 并发 600 秒三轮执行，合计 45 分钟；修复前独立、修复前合并、修复后独立、修复后合并共 180 分钟正式采样。初始化、快照恢复、串行登录、每轮 300 秒查询预热、调参诊断和失败重测另计。

总并发包含全部业务用户，固定随机种子 20261007、250ms 思考时间；查询/笔记/进度/考试评分/购买支付退款/热点领券比例为 50/10/15/10/10/5，低并发档每类至少一人。教师、管理员动作在所属流程内串行执行，不增加独立业务用户。每轮恢复基础快照，使用足量合法夹具，测量期间不得运行构建、浏览器、恢复演练或镜像下载。

每个阶段的独立与合并部署须使用相同业务源码、基础快照和基础设施镜像。200 并发三轮中，每类查询 P95 ≤500ms，每类命令机器处理 P95 ≤3s，成功样本至少 100；预热及正式阶段的非预期拒绝、429、5xx、超时都会导致验收失败。RSS 包含全部业务 Java 服务和网关，取每轮最后六分钟的时间中位数，再取三轮中位数；合并部署须相对同阶段独立部署降低至少 20%。持续增长、采样不足或背景干扰均不能判定通过。

同时保留整套环境资源、业务吞吐、连接等待、SQL/锁等待、队列及 GC 证据。默认候选为连接池 8、操作与调度线程 2、轮询间隔 250ms，仍需正式验收；工具保留 4/8、1/2、750/250ms 的有界候选。12 个业务连接池加 16 个观察连接、16 个控制预留，连接预算为 128，不超过数据库上限 160。观察查询取消冗余逐次 ping，连接等待与所有失败仍计入结果，并单独记录观察耗时。修正测量工具后使用新批次重测四组，拒绝混用旧指纹报告。不得取消业务校验、无限扩容或排除失败样本。该协议覆盖本机合成数据的短周期容量；长期稳定性、多节点和真实供应商场景使用独立验证。原始报告绑定要求与未验证范围见 [性能工具说明](OPTIMIZATION.md)。

## 切换与回退约束

`python deploy/compact/release_gate.py --scope functional` 要求同批次的后端、浏览器、安全、审计、非空 Redis、完整独立恢复、搜索回退和既有记录保留证据；提交、镜像、配置或基础快照不匹配，以及缺失、陈旧或失败的证明均返回非零。具体变更按直接影响范围验证，整套门禁及 CI 分别按实际执行结果记录。

默认 `python deploy/compact/release_gate.py` 保留完整 `perf-3h-v1` 门槛；`--historical` 另要求原历史数据一致性证据。原离线历史数据切换需另行通过历史门禁，再安排入口变更。安全检查或高频浏览器登录后应等待登录窗口自然到期再开始下组检查；不要删除限流键或关闭防护。

历史切换必须先在独立副本验证迁移和接口一致性，再安排停写窗口：停止旧入口的写请求、旧后台任务及消费者，检查数据库操作/Outbox 和 RabbitMQ 积压，取得一致备份，恢复到目标，完成行数、媒资和关键业务校验后切换路由。保留原镜像及配置。新实例发生写入后，回退必须让旧代码兼容读取当前数据或先做增量回迁；禁止用切换前备份覆盖新订单、评分、退款等数据。新旧消费者不能同时消费同一业务队列。

当前入口为最终个人演示部署；原入口已停用，原历史数据保留离线。原历史数据切换继续使用历史门禁。默认搜索为 Elasticsearch 9.5.5，7.17.29 兼容版本仅用于本机隔离回退验证；每次切换暂停本项目写入及相关消费者，创建新卷，从当前 MySQL 重建并核对元数据、销售数和财务事实，再恢复服务。真实渠道、多节点高可用及目标云环境按生产协议独立验收。

本机使用模拟支付，真实支付适配器未启用。真实渠道使用受保护的独立配置与有效凭据，按[生产部署说明](../production/README.md)和[商业化运行手册](../../docs/commercial-ha.md)分别验证签名、回调、结算与退款。

## 容器退役操作

常规容器退役工具为 `retire_old.py`、`retire_images.py` 和 `retire_test_volumes.py`，按各自契约核验所有权与引用。此次用户明确不保留本地恢复包和旧版本回滚，按本次审计清单清理；当前业务卷、配置和媒资保留，归属不明或被其他项目引用的资源保留。普通文件移入 Windows 回收站，不使用全局 prune 或 `down -v`。更新验证后恢复原有容器启停状态。

## 学习体验升级与隔离迁移演练

学生端提供游客选课、学习计划工作台、可搜索的时间点笔记、月赛季与成就、错题复习；教师与管理端提供授课学情、答疑及赛季奖励管理。学习目标统一为 1–50 小节／周，答卷全部评分完成后才显示快照答案和反馈；错题复习不改变原成绩。权益失效后历史保留，收费媒体和业务写入仍受限制。

待完成考试按当前有效权益课程中“每个考试小节的最新已发布试卷”计数：尚未通过，且没有待评分答卷；包括尚未开始、作答中和未通过可重考。待评分数量单列。未读互动通知统计本人未读、已发布且未过期的互动消息，包含课程回复、教师采纳和公共互动，按完整数据计数并避免公共通知重复计入。任一提醒依赖不可用时，该项显示未知及原因，可独立重试；不能用 0 代替失败，也不影响已有课程和学习计划展示。

本人赛季奖励按全部月份分页查询，奖励标签、页码和榜单月份保存在 URL，刷新可恢复；榜单月份不冒充奖励列表的月份过滤。管理员配置奖励优惠券时，可按名称进行服务端查询并逐页加载，不限于本地前 100 张；已有选券保留名称，失败时禁用陈旧选项及保存，重试继续原查询。

赛季按 `Asia/Shanghai` 自然月划分；未来赛季显示未开始。当月榜按积分降序、达到积分时间升序、用户 ID 升序排列，无积分不虚构排名。首次完成小节每次 10 分、每天最多 50 分；学生回答被授课教师采纳每次 5 分、每天最多 20 分；签到基础 1 分，保留连续 7／14／28 天额外 10／20／40 分。重复事实和消息不重复计分，普通发言、笔记及评价不计分。

次月 2 日零点后核对生产事件和消费回执再冻结榜单；依赖异常或未完成事件会阻断结算，冻结后迟到积分进入核对，不自动改写名次。奖励默认关闭，仅允许配置未开始的赛季，启用名次区间不重叠，开季后锁定。发券遵守库存、个人限领、发放期及有效期，跨服务失败持久记录并允许管理员重试。旧月份仅保留只读历史，不补造积分或历史奖励。

详细使用规则和证据边界见 [学习体验说明](../../docs/learning-experience.md)，当前品牌界面入口见[项目 README](../../README.md#界面预览)。以下历史截图放在 `reports/assets/20261016/`，均于2026-10-16从生产源码`8dcf8e7d44c6048318ad1e306e1425c8fd40fb70`对应的实际8dc主部署重新捕获，逐张视觉与隐私检查并在复制后核对SHA-256；不含身份、账号、手机号、答卷答案或敏感日志：

- [桌面游客门户](reports/assets/20261016/portal-1440.png)
- [手机游客门户](reports/assets/20261016/portal-390.png)
- [手机积分日历](reports/assets/20261016/points-calendar-390.png)
- [管理员赛季运营](reports/assets/20261016/season-admin-1440.png)

图片保留 2026-10-16 对应源码的原始捕图像素与哈希。门户功能片段明确标为“界面示例”；积分图截取日历与本人赛季摘要，管理图截取赛季聚合数据及真实奖励空态，排除账号栏。截图中的合成数据用于演示界面。

隔离升级演练需要已校验的完整停写备份，以及从目标源码构建的七个应用／网页镜像。先在独立副本恢复和核对原始内容，再验证增量迁移与新版业务流程。

```powershell
python deploy/compact/restore.py <完整备份目录> --home .local/upgrade-rehearsal-<唯一标识> --project zhixuetang-recovery-upgrade-<唯一标识> --offset 1000 --upgrade-from deploy/compact
```

目标目录必须为空且位于源部署目录及备份目录之外。工具验证新镜像的提交、七个镜像标识和本地源码关系；原始恢复证据与升级迁移证据分别记录；新版启动前同步缺失 Feign context 并保留原配置备份，失败保留现场。演练不会更新主部署。需要释放资源时只暂停本项目，并在演练结束后恢复原先运行的服务。

高级激励回归仅允许显式的隔离副本（`ZXT_MOTIVATION_FIXTURE=1` 且项目名不是 `zhixuetang-compact`）或临时 GitHub Actions 环境，覆盖真实考试、学习事件、发券及回执。历史榜展示夹具与待发事件重放会明确标为合成数据，自然月结算另由可控时钟数据库测试验证。

## 历史部署记录

2026-11-10 曾仅更新两个网页至 `31d89ad`，五个后端当时仍为 `dd1870b`。该批次在候选和日常环境各通过 53 项只读／路径检查，验收后 14 个容器恢复停止。当天的镜像许可和安全审查范围见[复核记录](../../docs/security-review-20261110.md)。

2026-10-31 本机七个应用／网页镜像已更新至源码 `c796f6709f1e17b7f933f5cda840f0350d550c48`，来源与镜像标识见本机 `.local/package-source.json`、`.local/images.json`。私有 Compose 仅替换七个镜像 SHA 标识，其余字节保留；七个基础／监控容器身份、七个数据／监控卷、34份配置文件及385个媒资文件（11,866,348,646字节）均按原内容核对保留。`565fba9` 至本次源码没有新增数据库迁移文件，历史迁移不计为本轮新增执行。

更新前后对204张表核对行数和校验和，并对23张关键表的2,288条原记录逐项核对，未发现原记录缺失或内容变化。窄验证新增的合成学习及审计记录继续保留，合成账号、会话和临时权益已退役；这不表示全库没有写入。

本轮学生登录HTTP 200；1080p视频实际播放9.016248秒、解码274帧，206 Range抽样字节与源文件一致；学习进度在MySQL保存为9秒，累计观看与折算时长均为9,072毫秒，刷新后从9秒续播。该结果只覆盖登录、实际播放和进度持久化／续播，没有重新执行全面业务或容量验收。七个应用／网页镜像来源及14个容器健康曾完成核对，验证后14个容器全部恢复停止。

部署证据在仓库根目录 `.local/daily-deploy-20261031/` 的 `publication.json`、`healthy.json`、`narrow-result.json`、`preservation.json`、`stopped.json`。源码维护及隔离验证另存于 `.local/runtime-maintenance-20261031/`；后续文档提交与这批镜像的源码来源分别记录。该历史批次结束时，自动备份计划任务为 Disabled，旧数据包、镜像归档及恢复指针已经退役。当时保留的业务数据卷、课程视频和必要配置用于日常运行。

验证结束后，清理本项目已替换的七个旧版镜像、构建重试留下的三个无引用中间镜像，以及上一轮两个停止的临时测试容器和其一个网络，没有删除数据卷；当前七个卷和日常网络保留。约1.31 GiB的可再生构建文件移入Windows回收站，未清空回收站，不将其记作已释放的宿主磁盘空间。逐项记录见同一私有目录中的 `docker-cleanup.json` 和 `recycled-builds-*.json`；其他项目、共享基础镜像及归属不明资源未操作。

[真实课程专项](reports/real-local-course-20261026.md)保留原源码与分次测试来源；[商业化交付记录](../../docs/commercial-implementation-20261026.md)说明代码、工具的本地验证和目标云环境待验收范围。两份记录分别按各自提交和验证范围查阅。旧批次报告、旧专用探针与过时回滚材料已按本次清理范围移出工作目录，当前测试、恢复和性能工具继续保留。
