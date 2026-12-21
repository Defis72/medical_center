"""Модульные тесты методов моделей на несохранённых объектах (без БД)."""
import datetime
from decimal import Decimal
from unittest import mock

import pytest
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

from clinic.models import (Appointment, CartItem, CompanyInfo, Order, OrderItem, PromoCode,
                           Service, UserProfile)

pytestmark = pytest.mark.unit

TODAY = datetime.date(2026, 10, 25)


def promo(active=True, start=-5, end=5, percent=10):
    return PromoCode(code='P', discount_percent=percent, is_active=active,
                     valid_from=TODAY + datetime.timedelta(days=start),
                     valid_to=TODAY + datetime.timedelta(days=end))


@pytest.mark.parametrize('kwargs, expected', [
    ({}, True),
    ({'start': 0}, True),                 # первый день действия
    ({'end': 0}, True),                   # последний день действия
    ({'start': 1}, False),                # ещё не начался
    ({'end': -1}, False),                 # истёк вчера
    ({'active': False}, False),           # выключен вручную
], ids=['inside', 'first-day', 'last-day', 'not-started', 'expired', 'inactive'])
def test_promo_is_currently_valid(kwargs, expected):
    # Arrange
    code = promo(**kwargs)
    with mock.patch('clinic.models.timezone.localdate', return_value=TODAY):
        # Act
        result = code.is_currently_valid()
    # Assert
    assert result is expected


def test_promo_clean_rejects_end_before_start():
    with pytest.raises(ValidationError) as exc:
        promo(start=0, end=-1).clean()
    assert 'valid_to' in exc.value.message_dict


def test_promo_clean_accepts_single_day_period():
    promo(start=0, end=0).clean()


@pytest.mark.parametrize('url, expected', [
    ('https://www.youtube.com/watch?v=abc123&t=10', 'https://www.youtube.com/embed/abc123'),
    ('https://youtu.be/xyz789?si=q', 'https://www.youtube.com/embed/xyz789'),
    ('https://vimeo.com/1', None),
    ('', None),
    ('https://youtu.be/', None),
])
def test_company_video_embed_url(url, expected):
    assert CompanyInfo(video_url=url).video_embed_url() == expected


def test_company_history_items_splits_year_and_text_and_skips_blank_lines():
    info = CompanyInfo(history='2005 — Открытие\n\n  2015 — Новый корпус \nбез года')
    assert info.history_items() == [('2005', 'Открытие'), ('2015', 'Новый корпус'), ('', 'без года')]


def test_line_totals_and_discount_amount():
    # Arrange
    svc = Service(name='УЗИ', price=Decimal('40.00'))
    cart = CartItem(service=svc, quantity=3)
    item = OrderItem(service_name='УЗИ', price=Decimal('40.00'), quantity=2)
    order = Order(subtotal=Decimal('100.00'), total=Decimal('90.00'))
    # Act / Assert
    assert cart.line_total == Decimal('120.00')
    assert item.line_total == Decimal('80.00')
    assert order.discount_amount == Decimal('10.00')
    assert str(item) == 'УЗИ × 2'


def test_appointment_total_cost_sums_service_prices():
    # Arrange: менеджер M2M подменён моком
    appt = Appointment()
    services = [Service(price=Decimal('40.00')), Service(price=Decimal('25.50'))]
    with mock.patch.object(Appointment, 'services') as manager:
        manager.all.return_value = services
        # Act
        total = appt.get_total_cost()
    # Assert
    assert total == Decimal('65.50')


def test_appointment_total_cost_without_services_is_zero():
    with mock.patch.object(Appointment, 'services') as manager:
        manager.all.return_value = []
        assert Appointment().get_total_cost() == 0


@pytest.mark.parametrize('role, birth, field_error', [
    (UserProfile.ROLE_DOCTOR, None, True),                         # врачу дата обязательна
    (UserProfile.ROLE_CLIENT, datetime.date(2015, 1, 1), True),    # ребёнок
    (UserProfile.ROLE_CLIENT, None, False),                        # клиенту можно не указывать
    (UserProfile.ROLE_DOCTOR, datetime.date(1980, 1, 1), False),
])
def test_user_profile_clean(role, birth, field_error):
    profile = UserProfile(user=User(username='x'), role=role, birth_date=birth)
    with mock.patch('clinic.models.timezone.localdate', return_value=TODAY):
        if field_error:
            with pytest.raises(ValidationError) as exc:
                profile.clean()
            assert 'birth_date' in exc.value.message_dict
        else:
            profile.clean()


def test_user_profile_age_helpers():
    profile = UserProfile(user=User(username='x'), birth_date=datetime.date(2000, 10, 26))
    with mock.patch('clinic.models.timezone.localdate', return_value=TODAY):
        assert profile.get_age() == 25
        assert profile.is_adult() is True
    assert UserProfile(user=User(username='y')).is_adult() is False
