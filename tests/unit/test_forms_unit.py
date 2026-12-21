"""Модульные тесты форм без обращения к БД: оплата картой и фильтр каталога."""
import datetime
from unittest import mock

import pytest

from clinic.forms import PaymentForm, ServiceFilterForm

pytestmark = pytest.mark.unit

VALID_CARD = {'card_holder': 'ivan  ivanov', 'card_number': '4242 4242 4242 4242',
              'expiry': '12/30', 'cvc': '123'}


@pytest.fixture(autouse=True)
def fixed_today():
    with mock.patch('clinic.forms.timezone.localdate', return_value=datetime.date(2026, 10, 25)):
        yield


def test_payment_form_valid_card_normalizes_fields():
    # Arrange
    form = PaymentForm(data=VALID_CARD)
    # Act
    ok = form.is_valid()
    # Assert
    assert ok, form.errors
    assert form.cleaned_data['card_holder'] == 'IVAN IVANOV'
    assert form.cleaned_data['card_number'] == '4242424242424242'


@pytest.mark.parametrize('expiry', ['10/26', '01/27', '12/99'], ids=['this-month', 'next-year', 'far'])
def test_payment_form_accepts_not_expired_card(expiry):
    form = PaymentForm(data={**VALID_CARD, 'expiry': expiry})
    assert form.is_valid(), form.errors


@pytest.mark.parametrize('field, value, error', [
    ('card_holder', 'Иван Иванов', 'латинскими'),
    ('card_holder', '1van', 'латинскими'),
    ('card_number', '4242 4242 4242 4241', 'Неверный номер'),
    ('card_number', '4242 4242 4242', '16 цифр'),
    ('card_number', '4242-4242-4242-4242', '16 цифр'),
    ('expiry', '09/26', 'истёк'),                       # прошлый месяц — граница
    ('expiry', '13/30', 'ММ/ГГ'),
    ('expiry', '1230', 'ММ/ГГ'),
    ('cvc', '12a', '3 цифр'),
    ('cvc', '12', 'не менее 3'),                       # min_length (сообщение Django)
], ids=['cyrillic-name', 'digit-name', 'luhn', 'short-number', 'dashes', 'expired',
        'bad-month', 'no-slash', 'cvc-letter', 'cvc-short'])
def test_payment_form_rejects_invalid_input(field, value, error):
    # Arrange
    form = PaymentForm(data={**VALID_CARD, field: value})
    # Act
    ok = form.is_valid()
    # Assert
    assert not ok
    assert field in form.errors
    assert error in ' '.join(form.errors[field])


@pytest.mark.parametrize('missing', ['card_holder', 'card_number', 'expiry', 'cvc'])
def test_payment_form_requires_every_field(missing):
    data = {k: v for k, v in VALID_CARD.items() if k != missing}
    form = PaymentForm(data=data)
    assert not form.is_valid()
    assert missing in form.errors


# ------------------------------------------------------------------ фильтр каталога

@pytest.mark.parametrize('data', [
    {},
    {'min_price': '0', 'max_price': '0'},           # граница: равные значения
    {'min_price': '10', 'max_price': '100', 'sort': '-price', 'search': 'узи'},
    {'max_duration': '1'},
])
def test_service_filter_form_accepts_valid_filters(data):
    assert ServiceFilterForm(data).is_valid()


@pytest.mark.parametrize('data, field', [
    ({'min_price': '100', 'max_price': '10'}, '__all__'),
    ({'min_price': '-1'}, 'min_price'),
    ({'max_duration': '0'}, 'max_duration'),
    ({'sort': 'password'}, 'sort'),
    ({'min_price': 'abc'}, 'min_price'),
])
def test_service_filter_form_rejects_invalid_filters(data, field):
    form = ServiceFilterForm(data)
    assert not form.is_valid()
    assert field in form.errors
