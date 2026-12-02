from django.apps import AppConfig


class CommonConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.common"
    verbose_name = "公共组件"

    def ready(self) -> None:
        # 启动自检：密钥不合法就不要进入运行状态
        from apps.common import crypto

        crypto.validate_key()
