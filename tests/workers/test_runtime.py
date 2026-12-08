from app.core.config import Settings
from app.workers import runtime


def test_broker_directories_are_created_idempotently(tmp_path, monkeypatch):
    base = tmp_path / "broker"
    settings = Settings(_env_file=None, celery_filesystem_dir=str(base))
    monkeypatch.setattr(runtime, "get_settings", lambda: settings)

    runtime.prepare_broker_directories()
    runtime.prepare_broker_directories()

    assert all((base / name).is_dir() for name in ("out", "processed", "control"))
