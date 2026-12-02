"""手动触发凭据轮换。

与 12 小时定时任务走同一套 Service，方便排障时不必等下一个周期。
"""

from django.core.management.base import BaseCommand

from apps.assets.services.credential import rotate_all_credentials


class Command(BaseCommand):
    help = "轮换全部有效实例的凭据（幂等，同批次重复执行会跳过）"

    def add_arguments(self, parser):
        parser.add_argument("--batch", default=None, help="指定批次号，默认取当前时间窗口")

    def handle(self, *args, **options):
        stats = rotate_all_credentials(batch=options["batch"])
        self.stdout.write(
            self.style.SUCCESS(
                "batch={batch} rotated={rotated} skipped={skipped} failed={failed}".format(**stats)
            )
        )
