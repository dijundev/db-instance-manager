# 数据库实例管理系统

企业内部数据库实例的集中管理后台。解决三件事：实例台账不清、凭据明文散落、容量与可达性没有历史数据。

功能范围与设计决策见 [`SPEC.md`](./SPEC.md)，本文件只讲怎么跑、怎么调。

## 技术栈

| 项 | 版本 | 说明 |
|---|---|---|
| Python | 3.11+ | 已在 3.13.12 验证 |
| Django | 5.2 LTS | |
| Django REST Framework | 3.16+ | |
| Celery / kombu / redis-py | 5.4.0 / 5.3.7 / 5.0.8 | **锁版本**，见下方「Redis 版本」 |
| 数据库 | SQLite（默认）/ MySQL 8.0 | 由 `DB_ENGINE` 切换 |
| 加密 | cryptography（Fernet） | AES-128-CBC + HMAC-SHA256 |

### Redis 版本

Celery 5.5 起，kombu 改用 `ZADD ... GT` 与 `ZRANGE ... BYSCORE`，这两个选项 Redis 6.2 才有。在 Redis 5.x 上启动 worker 会直接 `CRITICAL` 退出。

本项目把 `celery / kombu / redis` 锁在 5.4.0 / 5.3.7 / 5.0.8，**Redis 5.0 及以上都能跑**（已在 Windows 版 5.0.14 实测）。把 Redis 升到 6.2+ 后，可以解除 `requirements.txt` 顶部那三行锁定。

## 快速开始

```bash
# 1. 依赖
python -m venv .venv
.venv/Scripts/activate          # Windows；Linux/macOS 用 source .venv/bin/activate
pip install -r requirements.txt

# 2. 配置
cp .env.example .env
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# 把输出的 44 字符填进 .env 的 CREDENTIAL_ENCRYPTION_KEY

# 3. 建库
python manage.py migrate
python manage.py createsuperuser

# 4. 起服务
python manage.py runserver
```

另开终端起异步任务（Windows 必须加 `--pool=solo`，否则默认 prefork 起不来）：

```bash
celery -A config worker -l info --pool=solo
celery -A config beat -l info
```

访问：

- 接口根：<http://127.0.0.1:8000/api/v1/>
- 后台管理：<http://127.0.0.1:8000/admin/>
- 存活探针：<http://127.0.0.1:8000/healthz>

> 密钥缺失或格式不对时，**任何命令都会直接报错**——这是刻意的，避免带着坏密钥跑到第一次轮换才暴露。

## 接口

统一返回结构：

```json
{"code": 0, "message": "ok", "data": {}}
```

`code=0` 成功；失败时 `code` 取 HTTP 状态码 × 100（如 40400），并带可读的 `message`。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET / POST | `/api/v1/departments/` | 部门列表 / 新建 |
| GET / PUT / PATCH / DELETE | `/api/v1/departments/{id}/` | 详情 / 修改 / 删除（软删） |
| GET / POST | `/api/v1/clusters/` | 集群，支持 `?department= &engine= &env= &search=` |
| GET / PUT / PATCH / DELETE | `/api/v1/clusters/{id}/` | |
| GET / POST | `/api/v1/instances/` | 实例，支持 `?cluster= &status= &role= &department= &search=` |
| GET / PUT / PATCH / DELETE | `/api/v1/instances/{id}/` | |
| POST | `/api/v1/instances/{id}/probe/` | 探测 TCP 端口可达性 |
| GET | `/api/v1/instances/{id}/credentials/` | 凭据历史，密码默认掩码；`?reveal=1` 才解密 |
| POST | `/api/v1/instances/{id}/rotate/` | 手动轮换，传 `{"force": true}` 跳过批次判定 |
| GET | `/api/v1/statistics/daily/` | 每日统计，支持 `?stat_date= &department= &cluster=` |

所有列表接口统一分页：`?page=1&page_size=20`，返回 `count / page / page_size / next / previous / results`。

### 调一遍完整流程

```bash
# 建部门
curl -X POST http://127.0.0.1:8000/api/v1/departments/ \
  -H "Content-Type: application/json" \
  -d '{"name":"支付中心","code":"payment","owner":"张三"}'

# 建集群
curl -X POST http://127.0.0.1:8000/api/v1/clusters/ \
  -H "Content-Type: application/json" \
  -d '{"name":"支付主集群","code":"payment-core","department":1,"engine":"mysql","env":"prod"}'

# 建实例（落库时会自动生成 v1 凭据）
curl -X POST http://127.0.0.1:8000/api/v1/instances/ \
  -H "Content-Type: application/json" \
  -d '{"name":"pay-mysql-01","cluster":1,"host":"127.0.0.1","port":3306}'

# 探测
curl -X POST http://127.0.0.1:8000/api/v1/instances/1/probe/

# 手动轮换
curl -X POST http://127.0.0.1:8000/api/v1/instances/1/rotate/ \
  -H "Content-Type: application/json" -d '{"force":true}'

# 查看凭据（掩码 / 明文）
curl "http://127.0.0.1:8000/api/v1/instances/1/credentials/"
curl "http://127.0.0.1:8000/api/v1/instances/1/credentials/?reveal=1"
```

也可以一次性跑冒烟脚本（需先起 runserver）：

```bash
python tools/smoke.py http://127.0.0.1:8000
```

## 定时任务

| 任务 | 调度 | 幂等 |
|---|---|---|
| `assets.rotate_credentials` | 每 12 小时（00:00 / 12:00） | 批次号 = 时间窗口，同批次重复执行只 skipped |
| `statistics.aggregate_daily_stats` | 每日 00:00 | `update_or_create(日期, 部门, 集群)` |
| `assets.purge_expired_probe_records` | 每日 03:30 | 删除 90 天前探测记录 |

手动补跑：

```bash
python manage.py rotate_credentials            # 立即轮换一轮
python manage.py aggregate_stats               # 统计今天
python manage.py aggregate_stats --date 2026-12-01
```

调度表集中在 `config/celery.py` 的 `beat_schedule`，不散落在各 app。

## 关键设计

**凭据版本化，不覆盖旧值。** 每次轮换插入一条新 `version`，旧记录置 `is_active=False`。删历史就无法回答「上个月这个实例用的哪个密码」。同一实例任何时刻至多一条生效，靠事务内先失效再插入保证。

**轮换按批次幂等。** `rotate_batch` 存的是「当前时间戳 / 轮换间隔」的整数。Celery 会重投任务，同一批次重复执行只会计入 `skipped`，不会连轮两次。

**密码用 `secrets` 生成，落库即密文。** 明文只在内存里存在一瞬间；`password_cipher` 是 `TextField`，因为 Fernet token 比明文长得多，`CharField(64)` 会溢出。

**探测必须有超时。** `socket.create_connection(..., timeout=2)`。不设超时的话，一个不可达的实例能把 worker 进程一直卡住。

**统计写结果表，不实时算。** 每天 00:00 落一次快照，查询走 `InstanceStatsDaily`。实时算不出「上个月有多少实例」。

**删除一律软删。** 资产台账不允许丢历史。部门下有启用中的集群、集群下有启用中的实例时，停用会被 409 拦住。

## 测试

```bash
pytest
```

48 个用例，覆盖：部门 CRUD 与软删、实例唯一约束与状态只读、探测四态（成功/超时/拒绝/DNS）、加密可逆与防篡改、轮换版本递增与批次幂等、统计分组与重跑幂等、中间件耗时与慢请求告警。

探测全部 mock socket，测试不依赖当前机器能否连外网。

## 目录

```
config/          设置（base/dev/test/prod）、Celery、路由
apps/common/     加密、统一返回、异常处理、分页、耗时中间件
apps/organization/  部门
apps/assets/     集群 / 实例 / 凭据 / 探测记录 + 轮换与探测 Service
apps/statistics/ 每日统计
tests/           pytest
tools/smoke.py   端到端冒烟
```

分层约定：View 只取参和组装响应，业务规则全在 `services/`，Celery 任务复用同一套 Service。

## 已知边界

- **没有鉴权。** 接口默认开放，鉴权预留位在 `config/settings/base.py` 的 `REST_FRAMEWORK` 注释里。
- **轮换不真改目标库密码。** 只负责生成、加密、记录。真正执行 `ALTER USER` 需要各类型数据库的驱动与账号权限，超出本系统范围。
- **`?reveal=1` 直接返明文。** 生产环境应加审计日志 + 二次鉴权，这里是刻意的简化并已在代码注释中标明。
