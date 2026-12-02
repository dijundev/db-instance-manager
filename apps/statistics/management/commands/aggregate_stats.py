"""手动补跑每日统计。

定时任务漏跑或需要回补历史某天时用，与 00:00 的 beat 任务共用同一套 Service。
"""

from datetime import date

from django.core.management.base import BaseCommand, CommandError

from apps.statistics.services import aggregate_daily_stats


class Command(BaseCommand):
    help = "按「部门 × 集群」汇总实例数量（幂等，可重复执行）"

    def add_arguments(self, parser):
        parser.add_argument("--date", default=None, help="统计日期 YYYY-MM-DD，默认今天")

    def handle(self, *args, **options):
        target = None
        if options["date"]:
            try:
                target = date.fromisoformat(options["date"])
            except ValueError as exc:
                raise CommandError(f"日期格式不对，应为 YYYY-MM-DD：{options['date']}") from exc

        written = aggregate_daily_stats(target)
        self.stdout.write(self.style.SUCCESS(f"stat_date={target or 'today'} rows={written}"))
