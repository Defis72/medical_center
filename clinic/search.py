"""Регистронезависимый поиск, одинаково работающий для кириллицы в SQLite и PostgreSQL.

Встроенные `icontains`/`lower()` в SQLite понимают регистр только у латиницы, поэтому запрос
«процед» не находил «Процедуры». Для SQLite при подключении регистрируется Python-функция
PY_LOWER; в PostgreSQL используется обычный LOWER.
"""
from django.db.models import CharField, Func, Q


class UnicodeLower(Func):
    function = 'LOWER'
    output_field = CharField()

    def as_sqlite(self, compiler, connection, **extra_context):
        return super().as_sql(compiler, connection, function='PY_LOWER', **extra_context)


def register_sqlite_functions(sender, connection, **kwargs):
    if connection.vendor == 'sqlite':
        connection.connection.create_function(
            'PY_LOWER', 1, lambda v: v.lower() if isinstance(v, str) else v, deterministic=True)


def search_filter(queryset, term, fields):
    """Оставляет записи, у которых хотя бы одно из полей содержит `term` (без учёта регистра)."""
    term = (term or '').strip().lower()
    if not term:
        return queryset
    aliases, condition = {}, Q()
    for i, field in enumerate(fields):
        alias = f'_search_{i}'
        aliases[alias] = UnicodeLower(field)
        condition |= Q(**{f'{alias}__contains': term})
    return queryset.alias(**aliases).filter(condition)
