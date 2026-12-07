from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "deribit_prices",
    broker="filesystem://",
    backend="rpc://",
)
celery_app.conf.update(
    broker_transport_options={
        "data_folder_in": "/var/run/celery/out",
        "data_folder_out": "/var/run/celery/out",
        "data_folder_processed": "/var/run/celery/processed",
    },
    beat_schedule={
        "collect-index-prices-every-minute": {
            "task": "app.workers.tasks.collect_index_prices",
            "schedule": settings.price_collection_interval_seconds,
        }
    },
    timezone="UTC",
    task_serializer="json",
    accept_content=["json"],
    task_soft_time_limit=settings.celery_task_soft_time_limit_seconds,
    task_time_limit=settings.celery_task_time_limit_seconds,
)
celery_app.autodiscover_tasks(["app.workers"])
