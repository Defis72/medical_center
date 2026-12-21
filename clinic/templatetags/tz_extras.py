"""Вывод дат в часовом поясе пользователя и в UTC (формат DD/MM/YYYY)."""
import calendar
import datetime

import pytz
from django import template
from django.utils import timezone
from django.utils.html import format_html

register = template.Library()
FMT = '%d/%m/%Y %H:%M'
DEFAULT_TZ = 'Europe/Minsk'


def resolve_tz(name):
    try:
        return pytz.timezone(name or DEFAULT_TZ)
    except pytz.UnknownTimeZoneError:
        return pytz.timezone(DEFAULT_TZ)


@register.simple_tag(takes_context=True)
def dual_dt(context, value):
    """«01/10/2026 21:16 (Europe/Minsk) · 01/10/2026 18:16 (UTC)»."""
    if not value:
        return '—'
    if timezone.is_naive(value):
        value = timezone.make_aware(value, pytz.utc)
    tz = resolve_tz(context.get('user_tz'))
    local = value.astimezone(tz).strftime(FMT)
    utc = value.astimezone(pytz.utc).strftime(FMT)
    return format_html('{} <small class="text-muted">({})</small> · {} <small class="text-muted">(UTC)</small>',
                       local, tz.zone, utc)


@register.simple_tag(takes_context=True)
def user_now(context):
    """Текущие дата и время в часовом поясе пользователя: DD/MM/YYYY HH:MM:SS."""
    tz = resolve_tz(context.get('user_tz'))
    return datetime.datetime.now(tz).strftime('%d/%m/%Y %H:%M:%S')


MONTHS_RU = ['Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь', 'Июль',
             'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь']


@register.simple_tag(takes_context=True)
def text_calendar(context):
    """Календарь текущего месяца в текстовом виде (по дате пользователя), на русском."""
    tz = resolve_tz(context.get('user_tz'))
    now = datetime.datetime.now(tz)
    lines = [f'{MONTHS_RU[now.month - 1]} {now.year}'.center(20).rstrip(),
             'Пн Вт Ср Чт Пт Сб Вс']
    for week in calendar.monthcalendar(now.year, now.month):
        cells = []
        for d in week:
            if not d:
                cells.append('   ')
            else:
                cells.append(f'{d:>2}' + ('*' if d == now.day else ' '))
        lines.append(''.join(cells).rstrip())
    lines.append('* — сегодня')
    return '\n'.join(lines)
