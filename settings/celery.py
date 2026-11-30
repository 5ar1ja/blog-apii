"""Celery application configured from the selected Django environment."""

import os
from pathlib import Path

from celery import Celery
from decouple import Config, RepositoryEnv, config


env_file = Path(__file__).resolve().parent / ".env"
env_config = Config(RepositoryEnv(str(env_file))) if env_file.exists() else config
env_id = env_config("BLOG_ENV_ID", default="local")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", f"settings.env.{env_id}")

app = Celery("settings")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
