"""测试环境配置。

- 内存 SQLite，跑完即弃
- 固定加密密钥，避免测试依赖本机 .env
- 任务同步执行（eager），不依赖 Redis
"""

from .base import *  # noqa: F401,F403

DEBUG = False
ALLOWED_HOSTS = ["*", "testserver"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
        "TEST": {"NAME": ":memory:"},
    }
}

# 仅用于测试的密钥，不要在任何真实环境使用
CREDENTIAL_ENCRYPTION_KEY = "ePVjMThI-yRjC7cIp3A6dW4hKNPA53Y7nz0uLqpNnwU="

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

# 中间件默认不落库，避免每个用例都写一条；test_middleware 里单独打开
REQUEST_TIMING_PERSIST = False

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
