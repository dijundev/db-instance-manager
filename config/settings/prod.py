"""生产环境配置。

只做与开发环境不同的项，其余继承 base。所有安全项都从环境变量读取，
未配置时按最保守的值处理。
"""

import os

from .base import *  # noqa: F401,F403

DEBUG = False

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    raise RuntimeError("生产环境必须显式设置 DJANGO_SECRET_KEY")

ALLOWED_HOSTS = [h for h in os.getenv("DJANGO_ALLOWED_HOSTS", "").split(",") if h.strip()]
if not ALLOWED_HOSTS:
    raise RuntimeError("生产环境必须设置 DJANGO_ALLOWED_HOSTS")

# 由 Nginx 终止 TLS 时打开，Django 侧据此判断原始协议
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = os.getenv("DJANGO_SECURE_SSL_REDIRECT", "1") == "1"
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_CONTENT_TYPE_NOSNIFF = True

LOGGING["root"]["level"] = os.getenv("DJANGO_LOG_LEVEL", "WARNING")  # noqa: F405
