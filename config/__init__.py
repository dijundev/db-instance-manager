"""Django 项目包：确保 Celery 实例在 Django 启动时被加载。"""

from config.celery import app as celery_app

__all__ = ("celery_app",)
