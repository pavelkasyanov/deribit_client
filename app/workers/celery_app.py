from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "deribit_prices",
    broker="filesystem://",
)
celery_app.conf.update(
    broker_transport_options={
        "data_folder_in": f"{settings.celery_filesystem_dir}/out",
        "data_folder_out": f"{settings.celery_filesystem_dir}/out",
        "processed_folder": f"{settings.celery_filesystem_dir}/processed",
        "control_folder": f"{settings.celery_filesystem_dir}/control",
    },
    beat_schedule={
        "collect-index-prices-every-minute": {
            "task": "app.workers.tasks.collect_index_prices",
            "schedule": settings.price_collection_interval_seconds,
            "options": {"expires": settings.price_collection_interval_seconds},
        }
    },
    timezone="UTC",
    task_serializer="json",
    accept_content=["json"],
    task_ignore_result=True,
    beat_schedule_filename=f"{settings.celery_filesystem_dir}/celerybeat-schedule",
    task_soft_time_limit=settings.celery_task_soft_time_limit_seconds,
    task_time_limit=settings.celery_task_time_limit_seconds,
)
celery_app.autodiscover_tasks(["app.workers"])
