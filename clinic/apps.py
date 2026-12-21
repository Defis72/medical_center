from django.apps import AppConfig
from django.db.backends.signals import connection_created


class ClinicConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'clinic'
    verbose_name = 'Медицинский центр'

    def ready(self):
        from .search import register_sqlite_functions
        connection_created.connect(register_sqlite_functions)
