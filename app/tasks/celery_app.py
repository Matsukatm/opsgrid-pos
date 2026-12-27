"""Celery worker and schedule. Run one beat process only."""
from celery import Celery

from app.core.app_config import config
from app.tasks import jobs

celery = Celery("pos", broker=config().redis_url)
celery.conf.update(timezone="UTC", task_ignore_result=True, task_acks_late=False,
                   beat_schedule={
                       "notifications": {"task": "pos.notifications", "schedule": 15.0},
                       "stale-sends": {"task": "pos.stale_sends", "schedule": 300.0},
                       "storage": {"task": "pos.storage", "schedule": 3600.0},
                       "reminders": {"task": "pos.reminders", "schedule": 3600.0},
                       "mpesa": {"task": "pos.mpesa", "schedule": 60.0},
                   })

celery.task(name="pos.notifications")(jobs.dispatch_notifications)
celery.task(name="pos.stale_sends")(jobs.recover_stale_sends)
celery.task(name="pos.storage")(jobs.run_storage)
celery.task(name="pos.reminders")(jobs.storage_reminders)
celery.task(name="pos.mpesa")(jobs.reconcile_mpesa)
