from pathlib import Path

from app.core.config import get_settings


def prepare_broker_directories() -> None:
    base = Path(get_settings().celery_filesystem_dir)
    for folder in ("out", "processed", "control"):
        (base / folder).mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":
    prepare_broker_directories()
