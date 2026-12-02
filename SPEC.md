# 数据库实例管理系统 — 任务书

> 本文件是本项目**唯一的需求与设计权威来源**。代码与 README 只描述实现，需求口径以本文件为准。

## 1. 目标

企业内部数据库实例的集中管理后台。解决三件事：

1. **资产不清** — 实例散落在各业务线，集群归属、负责部门、主从角色没有统一台账。
2. **凭据失控** — 账号密码明文存在共享文档里，长期不换，谁用过查不到。
3. **容量与可用性无据** — 没人知道某个部门到底有多少实例、上一次探测是否可达。

## 2. 功能范围

| # | 需求 | 交付物 |
|---|---|---|
| F1 | 实例 / 集群 / 部门三张核心表的建模与关联 | 模型 + 迁移 + Admin |
| F2 | 三张表的增删改查接口 | DRF ViewSet |
| F3 | 探测某实例 TCP 端口可达性 | `POST /instances/{id}/probe/` |
| F4 | 每 12 小时随机轮换实例密码，加密落库 | Celery Beat 任务 + Fernet 加密 + 凭据历史 |
| F5 | 每日 00:00 按「部门 × 集群」统计实例数量并入库 | Celery Beat 任务 + 统计结果表 |
| F6 | 中间件统计每个请求耗时 | 自定义 Middleware |

### 2.1 主动扩展（非题目要求，用于体现工程完整度）

| # | 扩展 | 理由 |
|---|---|---|
| E1 | 凭据版本化：轮换保留历史、旧版本标记失效 | 题目只要求「加密记录」，但轮换必然产生历史，删掉就无法审计 |
| E2 | 探测结果落表 `ProbeRecord` | 只有返回值无法回答「这个实例过去一周可达率多少」 |
| E3 | 统计任务幂等（`update_or_create`，唯一键 = 日期 + 部门 + 集群） | 定时任务重跑不能产生重复行 |
| E4 | 轮换任务幂等（批次窗口判定） | Celery 会重投，同一批次不能连轮两次 |
| E5 | 手动触发的探测 / 轮换接口 | 排障时不希望等到下一个周期 |
| E6 | 统一返回结构与统一异常处理 | 接口返回形态一致，前端不用逐接口判断 |
| E7 | pytest 覆盖模型 / 加密 / 接口 / 任务 / 中间件 | 改动有回归网 |

### 2.2 明确不做

- **不做鉴权与权限体系**。题目未要求，接口默认开放；扩展点在 `config/settings/base.py` 的 `REST_FRAMEWORK` 注释里标明。
- **不做前端**。仅 DRF 可浏览 API + Django Admin。
- **不做真实密码下发**。轮换只负责「生成 + 加密 + 记录」，不连接目标库执行 `ALTER USER`——那需要各类型数据库的驱动与权限，超出本题边界。README 中写明这是刻意的边界。
- **不做分布式部署**。单机 SQLite / MySQL 均可，Redis 仅作 Celery broker。

## 3. 技术选型

| 项 | 选择 | 说明 |
|---|---|---|
| 语言 | Python 3.13 | 本机可用版本；Django 5.2 支持 3.10–3.13 |
| Web 框架 | Django 5.2 LTS | 与 Django 4.2 的 ORM / 中间件 API 兼容，仅默认配置项有差异 |
| 接口层 | Django REST Framework | ViewSet + Serializer + 统一异常 |
| 异步与定时 | Celery 5.4 + Celery Beat | broker / backend 均用 Redis |
| 消息中间件 | Redis 5.0+ | Celery 5.5+ 的 kombu 需 Redis 6.2+（`ZADD GT` / `ZRANGE BYSCORE`），故锁 5.4 |
| 数据库 | SQLite（默认）/ MySQL 8.0（可选） | 通过 `.env` 切换，代码不硬编码 |
| 加密 | `cryptography` 的 Fernet（AES-128-CBC + HMAC） | 对称加密，密钥来自环境变量 |
| 测试 | pytest + pytest-django | |

## 4. 分层架构

职责自外向内单向依赖，**下层不知道上层的存在**。

```
请求 → 中间件 → URL → View(参数与响应) → Serializer(校验) → Service(业务规则) → Model(持久化)
                              ↑                                              ↑
                         统一异常处理 ←───────────────────────────── Celery Task 复用 Service
```

| 层 | 目录 | 只负责 | 禁止 |
|---|---|---|---|
| 路由 | `config/urls.py` | DefaultRouter 集中注册路径到视图的映射 | 写业务逻辑 |
| 视图 | `apps/*/views.py` | 取参、调 Service、组装响应 | 直接写 ORM 查询、写业务分支 |
| 序列化 | `apps/*/serializers.py` | 字段校验、出入参形态 | 跨表业务规则、写库 |
| 服务 | `apps/*/services/` | 全部业务规则、事务边界 | 处理 HTTP 概念（request / status_code） |
| 模型 | `apps/*/models.py` | 字段、约束、索引、模型内派生属性 | 跨表业务流程 |
| 任务 | `apps/*/tasks.py` | 调度入口、异常兜底、日志 | 业务实现（下沉到 Service） |

### 4.1 目录结构

```
db-instance-manager/
├── manage.py
├── requirements.txt
├── .env.example
├── pytest.ini
├── SPEC.md                      # 本文件
├── README.md                    # 运行说明 + 接口清单
├── config/
│   ├── __init__.py              # 引入 celery_app
│   ├── settings/
│   │   ├── base.py              # 公共配置，全部读环境变量
│   │   ├── dev.py               # DEBUG=True
│   │   ├── test.py              # 内存库 + 固定密钥 + 任务同步执行
│   │   └── prod.py              # DEBUG=False + 安全项
│   ├── celery.py                # Celery 实例 + beat 调度表
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── apps/
│   ├── common/
│   │   ├── crypto.py            # Fernet 封装：加密 / 解密 / 密钥加载
│   │   ├── response.py          # 统一返回结构
│   │   ├── exceptions.py        # 业务异常 + DRF 异常处理器
│   │   ├── pagination.py        # 统一分页
│   │   ├── permissions.py       # 预留
│   │   └── middleware.py        # F6 请求耗时
│   ├── organization/            # 部门
│   │   ├── models.py  serializers.py  services.py  views.py  admin.py
│   ├── assets/                  # 集群 / 实例 / 凭据 / 探测记录
│   │   ├── models.py  serializers.py  views.py  admin.py  tasks.py
│   │   ├── services/
│   │   │   ├── cluster.py       # 集群停用规则
│   │   │   ├── probe.py         # TCP 探测
│   │   │   └── credential.py    # 密码生成与轮换
│   │   └── management/commands/rotate_credentials.py
│   └── statistics/              # 统计结果
│       ├── models.py  serializers.py  services.py  views.py  admin.py  tasks.py
│       └── management/commands/aggregate_stats.py
├── tools/
│   └── smoke.py                 # 端到端冒烟（造数据 → 探测 → 轮换）
└── tests/
    ├── conftest.py
    ├── test_organization.py
    ├── test_instance_crud.py
    ├── test_probe.py
    ├── test_credential.py
    ├── test_statistics.py
    └── test_middleware.py
```

## 5. 数据模型

### 5.1 Department 部门

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| name | CharField(64) | unique | 部门名 |
| code | CharField(32) | unique, db_index | 部门编码，如 `payment` |
| owner | CharField(64) | blank | 负责人 |
| is_active | BooleanField | default=True | 软删标记 |
| created_at / updated_at | DateTimeField | auto | |

### 5.2 Cluster 集群

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| name | CharField(64) | | 集群名 |
| code | CharField(64) | unique | 集群编码 |
| department | FK(Department) | `on_delete=PROTECT`, related_name=`clusters` | 归属部门 |
| engine | CharField(16) | choices: mysql / postgresql / redis / mongodb | 引擎类型 |
| env | CharField(8) | choices: dev / test / prod | 环境 |
| description | TextField | blank | |
| is_active | BooleanField | default=True | 软删标记 |
| created_at / updated_at | DateTimeField | auto | |

约束：`unique_together = (department, name)`。

### 5.3 DBInstance 实例

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| name | CharField(64) | | 实例名 |
| cluster | FK(Cluster) | `PROTECT`, related_name=`instances` | 归属集群 |
| host | CharField(128) | | 主机（IP 或域名） |
| port | PositiveIntegerField | 1–65535 校验 | 端口 |
| role | CharField(8) | choices: primary / replica | 主从 |
| status | CharField(16) | choices: unknown / online / offline, default=unknown | 最近一次探测结果回写 |
| is_active | BooleanField | default=True | |
| tags | JSONField | default=dict | 扩展标签 |
| created_at / updated_at | DateTimeField | auto | |

索引：`(cluster, is_active)`、`(host, port)` 联合唯一（同一主机端口不能重复登记）。

### 5.4 InstanceCredential 实例凭据

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| instance | FK(DBInstance) | `CASCADE`, related_name=`credentials` | |
| username | CharField(64) | | 账号 |
| password_cipher | TextField | | **Fernet 密文**，长度不可用 CharField 估 |
| version | PositiveIntegerField | default=1 | 第几次轮换 |
| is_active | BooleanField | default=True, db_index | 当前生效版本 |
| rotate_batch | CharField(32) | blank, db_index | 轮换批次窗口，供幂等判定 |
| rotated_at | DateTimeField | | 本次生效时间 |
| created_at | DateTimeField | auto_add | |

约束：`unique_together = (instance, version)`；同一实例 `is_active=True` 至多一条（由 Service 保证 + 部分唯一索引）。

### 5.5 ProbeRecord 探测记录（E2）

| 字段 | 类型 | 说明 |
|---|---|---|
| instance | FK | `CASCADE`, related_name=`probe_records` |
| reachable | BooleanField | TCP 是否连上 |
| latency_ms | FloatField / null | 建连耗时 |
| error | CharField(128) | 失败原因（timeout / refused / dns / other） |
| probed_at | DateTimeField | `db_index`，用于按时间窗统计 |

### 5.6 InstanceStatsDaily 每日统计（F5）

| 字段 | 类型 | 说明 |
|---|---|---|
| stat_date | DateField | `db_index` |
| department | FK(Department) | `PROTECT` |
| cluster | FK(Cluster) | `PROTECT` |
| instance_count | PositiveIntegerField | 该维度下有效实例数 |
| online_count | PositiveIntegerField | 其中 status=online 的数量 |
| created_at | DateTimeField | auto |

约束：`unique_together = (stat_date, department, cluster)` ← 幂等的落点。

## 6. 接口清单

统一返回：`{"code": 0, "message": "ok", "data": ...}`，失败时 `code` 非 0、HTTP 状态码对应。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET/POST | `/api/v1/departments/` | 列表 / 新建 |
| GET/PUT/PATCH/DELETE | `/api/v1/departments/{id}/` | 详情 / 改 / 删 |
| GET/POST | `/api/v1/clusters/` | 支持 `?department=&engine=&env=` |
| GET/PUT/PATCH/DELETE | `/api/v1/clusters/{id}/` | |
| GET/POST | `/api/v1/instances/` | 支持 `?cluster=&status=&role=` |
| GET/PUT/PATCH/DELETE | `/api/v1/instances/{id}/` | |
| POST | `/api/v1/instances/{id}/probe/` | F3，返回 reachable / latency_ms / error，并回写 status、落 ProbeRecord |
| GET | `/api/v1/instances/{id}/credentials/` | 凭据历史，密码只返回掩码 |
| POST | `/api/v1/instances/{id}/rotate/` | E5，手动轮换，返回新版本号 |
| GET | `/api/v1/statistics/daily/` | 支持 `?stat_date=&department=&cluster=` |
| GET | `/healthz` | 存活探针 |

删除语义：`DELETE` 一律**软删**（`is_active=False`），不做物理删除——资产台账不允许丢历史。`Project` 类外键用 `PROTECT` 拦住误删。

## 7. 定时任务

| 任务 | 调度 | 幂等策略 |
|---|---|---|
| `assets.rotate_credentials` | `crontab(minute=0, hour='*/12')` → 00:00 / 12:00 | 批次窗口 key = `floor(now / 12h)`；该实例本批次已轮换则跳过 |
| `statistics.aggregate_daily_stats` | `crontab(minute=0, hour=0)` → 每日 00:00 | `update_or_create(stat_date, department, cluster)` |
| `assets.purge_expired_probe_records` | `crontab(minute=30, hour=3)` → 每日 03:30 | 按 `probed_at` 删 90 天前记录（`PROBE_RECORD_RETENTION_DAYS` 可调） |

前两个任务都必须：单条失败不中断整体（逐条 try/except + 汇总日志）、返回处理条数便于观测。

### 7.1 密码生成

`secrets.token_urlsafe(24)`，长度 32 字符，含大小写与数字。不使用 `random`。

## 8. 加密方案

- 算法：Fernet（AES-128-CBC + HMAC-SHA256），自带完整性校验，密文被篡改会直接抛异常。
- 密钥：32 字节 urlsafe-base64，来自环境变量 `CREDENTIAL_ENCRYPTION_KEY`；**不进代码、不进仓库**。
- 启动时校验：密钥缺失或格式错误 → 启动即报错，不允许「先跑起来再说」。
- 生成密钥命令写进 README：`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`。
- 解密只发生在「手动查看凭据」这一条路径上，且**默认不返回明文**，需要显式传 `?reveal=1` 才解密（README 里写明这是简化，生产应加审计 + 二次鉴权）。

## 9. 中间件

`RequestTimingMiddleware`：

1. `time.perf_counter()` 记录进出时间；
2. 响应头写 `X-Request-Duration-Ms`；
3. 耗时 > `SLOW_REQUEST_MS`（默认 500）打 `warning` 日志，带 method / path / status；
4. 落 `RequestMetric` 表（path / method / status_code / duration_ms / created_at），由 `REQUEST_TIMING_PERSIST` 开关控制，测试里可关掉；
5. 数据库异常不得影响主请求——整段写库逻辑包 try/except。

位置：尽量靠外层（`MIDDLEWARE` 列表第一位），保证统计到的是完整链路。

## 10. 测试策略

| 文件 | 覆盖 |
|---|---|
| `test_organization.py` | 部门 CRUD、编码唯一、软删 |
| `test_instance_crud.py` | 三表关联校验、host+port 唯一、级联保护（有实例的集群不能删） |
| `test_probe.py` | mock socket 成功 / 超时 / 拒绝三态，回写 status，落 ProbeRecord |
| `test_credential.py` | 加密可逆、密文不含明文、轮换版本递增、旧版本失效、同批次幂等 |
| `test_statistics.py` | 分组正确、重复执行不产生重复行、空数据不报错 |
| `test_middleware.py` | 响应头存在、耗时字段为数字、慢请求告警触发 |

探测一律 mock，不发真实网络请求。

## 11. 运行方式

```
cp .env.example .env            # 填 CREDENTIAL_ENCRYPTION_KEY
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
celery -A config worker -l info          # Windows 加 --pool=solo
celery -A config beat -l info
pytest
```

## 12. 验收标准

- [ ] 五条 F 需求全部可演示，且能说清每一条对应哪个文件
- [ ] `pytest` 全绿
- [ ] `migrate` 在空库上一次通过
- [ ] 换机器只需改 `.env`，代码零改动
- [ ] 轮换任务连跑两次，凭据版本不重复递增
- [ ] 统计任务连跑两次，结果表行数不变
