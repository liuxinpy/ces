from django.apps import AppConfig
from django.db.models.signals import post_migrate

class ScriptManagerConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'script_manager'

    def ready(self):
        from django_celery_beat.models import CrontabSchedule, PeriodicTask
        post_migrate.connect(self.create_periodic_task, sender=self)

    def create_periodic_task(self, **kwargs):
        from django_celery_beat.models import CrontabSchedule, PeriodicTask
        schedule, created = CrontabSchedule.objects.get_or_create(
            minute='*/10',
            hour='*',
            day_of_week='*',
            day_of_month='*',
            month_of_year='*'
        )

        PeriodicTask.objects.get_or_create(
            crontab=schedule,
            name='check-pending-tasks',
            task='script_manager.tasks.check_pending_tasks',
            defaults={'enabled': True}
        )
