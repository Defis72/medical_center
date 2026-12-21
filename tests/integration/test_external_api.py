"""Интеграционные тесты взаимодействия с внешними сервисами.

Запросы перехватываются на уровне HTTP библиотекой `responses`: настоящий `requests` формирует
URL, параметры и заголовки, но в сеть ничего не уходит — ответ отдаёт заглушка.
Любой незарегистрированный запрос заставит тест упасть (ConnectionError), что гарантирует
отсутствие реальных сетевых вызовов.
"""
import logging

import pytest
import requests
import responses
from django.urls import reverse
from responses import matchers

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

WEATHER_URL = 'https://api.openweathermap.org/data/2.5/weather'
EXCHANGE_URL = 'https://v6.exchangerate-api.com/v6/XKEY/latest/BYN'
WEATHER_JSON = {'name': 'Minsk', 'main': {'temp': 7.6, 'feels_like': 4.4, 'humidity': 81},
                'weather': [{'description': 'пасмурно'}], 'wind': {'speed': 3.2}}


@pytest.fixture
def api_keys(settings):
    settings.OPENWEATHER_API_KEY = 'WKEY'
    settings.EXCHANGERATE_API_KEY = 'XKEY'


@responses.activate
def test_weather_page_sends_expected_query_and_renders_answer(api_keys, patient_client):
    # Arrange
    responses.get(WEATHER_URL, json=WEATHER_JSON, match=[matchers.query_param_matcher(
        {'q': 'Minsk', 'appid': 'WKEY', 'units': 'metric', 'lang': 'ru'})])
    # Act
    resp = patient_client.get(reverse('clinic:weather'), {'city': 'Minsk'})
    # Assert
    assert resp.status_code == 200
    assert len(responses.calls) == 1
    assert resp.context['data']['temp'] == 8
    assert 'Пасмурно' in resp.content.decode()      # шаблон делает первую букву заглавной


@responses.activate
@pytest.mark.parametrize('status', [401, 404, 500, 503])
def test_weather_page_shows_error_when_api_fails(api_keys, patient_client, caplog, status):
    # Arrange
    responses.get(WEATHER_URL, status=status, json={'message': 'error'})
    # Act
    with caplog.at_level(logging.WARNING, logger='clinic'):
        resp = patient_client.get(reverse('clinic:weather'))
    # Assert: пользователь видит понятную ошибку, а не 500
    assert resp.status_code == 200
    assert f'Ошибка API: {status}' in resp.content.decode()
    assert f'Weather API вернул {status}' in caplog.text


@responses.activate
@pytest.mark.parametrize('failure', [requests.ConnectTimeout('connect timeout'),
                                     requests.ConnectionError('connection refused')])
def test_weather_page_survives_network_failure(api_keys, patient_client, failure):
    responses.get(WEATHER_URL, body=failure)
    resp = patient_client.get(reverse('clinic:weather'))
    assert resp.status_code == 200
    assert resp.context['error']


@responses.activate
def test_weather_page_handles_malformed_json(api_keys, patient_client):
    responses.get(WEATHER_URL, json={'unexpected': True})
    resp = patient_client.get(reverse('clinic:weather'))
    assert resp.status_code == 200 and resp.context['error']


@responses.activate
def test_exchange_page_shows_byn_rates(api_keys, patient_client):
    # Arrange
    responses.get(EXCHANGE_URL, json={'result': 'success',
                                      'conversion_rates': {'BYN': 1, 'USD': 0.3, 'EUR': 0.28, 'RUB': 27.9}})
    # Act
    resp = patient_client.get(reverse('clinic:exchange'))
    # Assert
    assert resp.context['rates'] == {'USD': 0.3, 'EUR': 0.28, 'RUB': 27.9}
    assert responses.calls[0].request.url == EXCHANGE_URL


@responses.activate
def test_exchange_page_reports_server_error(api_keys, patient_client):
    responses.get(EXCHANGE_URL, status=500)
    resp = patient_client.get(reverse('clinic:exchange'))
    assert resp.status_code == 200
    assert 'Ошибка API: 500' in resp.content.decode()


@responses.activate
@pytest.mark.parametrize('url_name', ['clinic:weather', 'clinic:exchange'])
def test_without_api_keys_no_http_request_is_made(settings, patient_client, url_name):
    # Arrange
    settings.OPENWEATHER_API_KEY = settings.EXCHANGERATE_API_KEY = ''
    # Act
    resp = patient_client.get(reverse(url_name))
    # Assert: демо-данные, ни одного обращения к сети
    assert resp.status_code == 200
    assert len(responses.calls) == 0


@responses.activate
@pytest.mark.parametrize('url_name', ['clinic:weather', 'clinic:exchange'])
def test_guest_is_redirected_to_login_before_any_http_call(api_keys, client, url_name):
    resp = client.get(reverse(url_name))
    assert resp.status_code == 302 and '/accounts/login/' in resp.url
    assert len(responses.calls) == 0
