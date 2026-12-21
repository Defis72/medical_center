"""Keep the disposable performance run separate from project database, media and logs."""

import os
from pathlib import Path

from medical_center.settings import DATABASES, LOGGING
from medical_center.settings import *  # noqa: F403 - Django needs inherited settings.


RUN_DIR = Path(os.environ["LAB5_RUN_DIR"]).resolve()
database = DATABASES["default"]
if database["ENGINE"] != "django.db.backends.sqlite3" or (
    Path(database["NAME"]).resolve() != RUN_DIR / "clinic.sqlite3"
):
    raise ValueError("Lab 5 requires DATABASE_URL pointing to LAB5_RUN_DIR/clinic.sqlite3.")

MEDIA_ROOT = RUN_DIR / "media"
LOGGING["handlers"]["file"]["filename"] = RUN_DIR / "django.log"
