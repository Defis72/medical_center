"""Модульные тесты представлений и утилит с подменой зависимостей.

* WeatherAPIView / ExchangeAPIView: `requests.get` и `render` заменены моками,
  поэтому нет ни сети, ни шаблонов, ни БД — проверяется только логика представления.
* search_filter, register_sqlite_functions, context processor, теги шаблонов.
"""
import datetime
from types import SimpleNamespace
from unittest import mock

import pytest
import requests
from django.test import RequestFactory

from clinic import search, views
from clinic.context_processors import user_roles
from clinic.templatetags import tz_extras

pytestmark = pytest.mark.unit

rf = RequestFactory()


def request_as_user(path='/', **params):
    request = rf.get(path, params)
    request.user = SimpleNamespace(is_authenticated=True, is_superuser=False, pk=1)
    return request


def response_mock(status=200, payload=None):
    return mock.Mock(status_code=status, **{'json.return_value': payload or {}})


WEATHER_JSON = {'name': 'Minsk', 'main': {'temp': 7.6, 'feels_like': 4.4, 'humidity': 81},
                'weather': [{'description': 'пасмурно'}], 'wind': {'speed': 3.2}}


@pytest.fixture
def render_mock():
    with mock.patch.object(views, 'render', return_value='rendered') as m:
        yield m


def context_of(render_mock):
    return render_mock.call_args.args[2]


# ------------------------------------------------------------------ погода

@pytest.mark.parametrize('key', ['', 'your_openweather_api_key_here'], ids=['empty', 'placeholder'])
def test_weather_without_key_uses_demo_data_and_no_http(settings, render_mock, key):
    # Arrange
    settings.OPENWEATHER_API_KEY = key
    with mock.patch.object(views.requests, 'get') as http_get:
        # Act
        views.WeatherAPIView.as_view()(request_as_user(city='Brest'))
    # Assert
    http_get.assert_not_called()
    ctx = context_of(render_mock)
    assert ctx['data']['city'] == 'Brest' and 'демо' in ctx['data']['description']
    assert ctx['error'] is None


def test_weather_with_key_parses_api_answer(settings, render_mock):
    # Arrange
    settings.OPENWEATHER_API_KEY = 'KEY'
    with mock.patch.object(views.requests, 'get', return_value=response_mock(200, WEATHER_JSON)) as http_get:
        # Act
        views.WeatherAPIView.as_view()(request_as_user(city='Minsk'))
    # Assert
    http_get.assert_called_once_with(
        'https://api.openweathermap.org/data/2.5/weather',
        params={'q': 'Minsk', 'appid': 'KEY', 'units': 'metric', 'lang': 'ru'}, timeout=5)
    assert context_of(render_mock)['data'] == {'city': 'Minsk', 'temp': 8, 'feels_like': 4,
                                               'description': 'пасмурно', 'humidity': 81, 'wind': 3.2}


@pytest.mark.parametrize('status', [401, 404, 429, 500])
def test_weather_api_error_status_is_shown_as_error(settings, render_mock, status):
    settings.OPENWEATHER_API_KEY = 'KEY'
    with mock.patch.object(views.requests, 'get', return_value=response_mock(status)):
        views.WeatherAPIView.as_view()(request_as_user())
    ctx = context_of(render_mock)
    assert ctx['error'] == f'Ошибка API: {status}' and ctx['data'] == {}


@pytest.mark.parametrize('exc', [requests.Timeout('timeout'), requests.ConnectionError('down'),
                                 KeyError('main')])
def test_weather_network_exception_does_not_crash(settings, render_mock, exc):
    settings.OPENWEATHER_API_KEY = 'KEY'
    with mock.patch.object(views.requests, 'get', side_effect=exc):
        result = views.WeatherAPIView.as_view()(request_as_user())
    assert result == 'rendered'
    assert context_of(render_mock)['error']


# ------------------------------------------------------------------ курсы валют

def test_exchange_with_key_keeps_only_needed_currencies(settings, render_mock):
    settings.EXCHANGERATE_API_KEY = 'XKEY'
    payload = {'conversion_rates': {'USD': 0.3, 'EUR': 0.28, 'RUB': 27.9, 'PLN': 1.2}}
    with mock.patch.object(views.requests, 'get', return_value=response_mock(200, payload)) as http_get:
        views.ExchangeAPIView.as_view()(request_as_user())
    http_get.assert_called_once_with('https://v6.exchangerate-api.com/v6/XKEY/latest/BYN', timeout=5)
    assert context_of(render_mock)['rates'] == {'USD': 0.3, 'EUR': 0.28, 'RUB': 27.9}


@pytest.mark.parametrize('http_result, error_part', [
    ({'return_value': response_mock(503)}, 'Ошибка API: 503'),
    ({'side_effect': requests.Timeout('read timeout')}, 'read timeout'),
])
def test_exchange_failures_are_reported(settings, render_mock, http_result, error_part):
    settings.EXCHANGERATE_API_KEY = 'XKEY'
    with mock.patch.object(views.requests, 'get', **http_result):
        views.ExchangeAPIView.as_view()(request_as_user())
    assert error_part in context_of(render_mock)['error']


def test_exchange_without_key_returns_demo_rates(settings, render_mock):
    settings.EXCHANGERATE_API_KEY = ''
    views.ExchangeAPIView.as_view()(request_as_user())
    assert set(context_of(render_mock)['rates']) == {'USD', 'EUR', 'RUB'}


# ------------------------------------------------------------------ поиск

@pytest.mark.parametrize('term', ['', '   ', None])
def test_search_filter_blank_term_returns_queryset_untouched(term):
    qs = mock.Mock()
    assert search.search_filter(qs, term, ['name']) is qs
    qs.alias.assert_not_called()


def test_search_filter_builds_alias_per_field_and_lowercases_term():
    # Arrange
    qs = mock.Mock()
    # Act
    search.search_filter(qs, '  ПРОЦЕД ', ['name', 'category__name'])
    # Assert
    aliases = qs.alias.call_args.kwargs
    assert set(aliases) == {'_search_0', '_search_1'}
    condition = qs.alias.return_value.filter.call_args.args[0]
    assert ('_search_0__contains', 'процед') in condition.children


@pytest.mark.parametrize('vendor, registered', [('sqlite', True), ('postgresql', False)])
def test_register_sqlite_functions_only_for_sqlite(vendor, registered):
    conn = mock.Mock(vendor=vendor)
    search.register_sqlite_functions(sender=None, connection=conn)
    assert conn.connection.create_function.called is registered
    if registered:
        lower = conn.connection.create_function.call_args.args[2]
        assert (lower('ПрОцЕдУрЫ'), lower(None)) == ('процедуры', None)


# ------------------------------------------------------------------ context processor

def test_user_roles_for_guest_has_defaults():
    request = rf.get('/')
    request.user = SimpleNamespace(is_authenticated=False)
    with mock.patch('clinic.context_processors.CompanyInfo') as company:
        company.objects.first.return_value = 'COMPANY'
        ctx = user_roles(request)
    assert ctx == {'is_doctor': False, 'user_profile': None, 'user_tz': '', 'cart_count': 0,
                   'company': 'COMPANY'}


# ------------------------------------------------------------------ теги шаблонов

@pytest.mark.parametrize('name, expected', [
    ('Europe/Moscow', 'Europe/Moscow'), ('', 'Europe/Minsk'), (None, 'Europe/Minsk'),
    ('Mars/Olympus', 'Europe/Minsk'),
])
def test_resolve_tz_falls_back_to_minsk(name, expected):
    assert tz_extras.resolve_tz(name).zone == expected


def test_dual_dt_formats_local_and_utc():
    value = datetime.datetime(2026, 10, 1, 18, 16, tzinfo=datetime.timezone.utc)
    html = tz_extras.dual_dt({'user_tz': 'Europe/Minsk'}, value)
    assert '01/10/2026 21:16' in html and '01/10/2026 18:16' in html


def test_dual_dt_empty_value_is_dash():
    assert tz_extras.dual_dt({}, None) == '—'
