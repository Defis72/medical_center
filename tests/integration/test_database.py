"""Интеграционные тесты взаимодействия с БД (реальная тестовая БД SQLite / PostgreSQL)."""
import datetime
from decimal import Decimal
from unittest import mock

import pytest
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from clinic import shop
from clinic.factories import make_appointment, make_category, make_service
from clinic.models import (Appointment, CartItem, Doctor, Glossary, Order, OrderItem, Patient,
                           PromoCode, Schedule, Service, UserProfile)
from clinic.search import search_filter

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


# ------------------------------------------------------------------ ограничения целостности

def test_schedule_one_row_per_doctor_and_weekday(doctor):
    # Arrange: фикстура doctor уже содержит расписание на понедельник
    # Act / Assert
    with pytest.raises(IntegrityError), transaction.atomic():
        Schedule.objects.create(doctor=doctor, weekday=0, start_time=datetime.time(8),
                                end_time=datetime.time(12))


def test_cart_item_unique_per_user_and_service(patient, service):
    CartItem.objects.create(user=patient.user, service=service)
    with pytest.raises(IntegrityError), transaction.atomic():
        CartItem.objects.create(user=patient.user, service=service)


def test_glossary_term_is_unique(db):
    Glossary.objects.create(term='МРТ', definition='Магнитно-резонансная томография')
    with pytest.raises(IntegrityError), transaction.atomic():
        Glossary.objects.create(term='МРТ', definition='дубль')


def test_deleting_user_cascades_to_patient_and_appointments(patient, doctor):
    # Arrange
    make_appointment(patient, doctor)
    # Act
    patient.user.delete()
    # Assert
    assert not Patient.objects.exists()
    assert not Appointment.objects.exists()
    assert Doctor.objects.filter(pk=doctor.pk).exists()


def test_deleting_service_keeps_order_history(patient, service):
    # Arrange
    order = Order.objects.create(user=patient.user, subtotal=40, total=40)
    OrderItem.objects.create(order=order, service=service, service_name=service.name,
                             price=service.price, quantity=1)
    # Act
    service.delete()
    # Assert
    item = order.items.get()
    assert item.service is None and item.service_name == 'УЗИ брюшной полости'


def test_appointments_ordered_by_date_and_m2m_services_cost(patient, doctor, service, service_b):
    # Arrange
    late = make_appointment(patient, doctor, days=5, services=[service])
    early = make_appointment(patient, doctor, days=2, services=[service, service_b])
    # Act
    ordered = list(Appointment.objects.all())
    # Assert
    assert ordered == [early, late]
    assert early.get_total_cost() == Decimal('65.50')


# ------------------------------------------------------------------ валидация моделей с БД

def test_doctor_clean_requires_adult_profile(db):
    # Arrange
    user = User.objects.create_user('young_doc', password='x')
    UserProfile.objects.create(user=user, role='doctor',
                               birth_date=datetime.date.today() - datetime.timedelta(days=365 * 17))
    # Act / Assert
    with pytest.raises(ValidationError, match='старше 18'):
        Doctor(user=user).clean()


def test_doctor_clean_without_profile_fails(db):
    user = User.objects.create_user('no_profile', password='x')
    with pytest.raises(ValidationError, match='дата рождения'):
        Doctor(user=user).clean()


def test_promo_full_clean_rejects_reversed_period(db):
    promo = PromoCode(code='BAD', discount_percent=10, valid_from=datetime.date(2026, 5, 2),
                      valid_to=datetime.date(2026, 5, 1))
    with pytest.raises(ValidationError):
        promo.full_clean()


# ------------------------------------------------------------------ поиск по кириллице в SQL

@pytest.mark.parametrize('term, expected', [
    ('процед', ['Капельница']),           # по названию категории, нижний регистр
    ('ПРОЦЕДУРЫ', ['Капельница']),        # верхний регистр кириллицы
    ('узи', ['УЗИ сердца']),
    ('сердц', ['УЗИ сердца']),            # по описанию
    ('нет-такого', []),
])
def test_search_filter_is_case_insensitive_for_cyrillic(db, term, expected):
    # Arrange
    make_service('УЗИ сердца', '60', make_category('Диагностика'), description='Эхо сердца')
    make_service('Капельница', '25', make_category('Процедуры'))
    # Act
    found = search_filter(Service.objects.all(), term, ['name', 'description', 'category__name'])
    # Assert
    assert sorted(s.name for s in found) == expected


# ------------------------------------------------------------------ оформление заказа (транзакция)

@pytest.fixture
def filled_cart(patient, service, service_b):
    CartItem.objects.create(user=patient.user, service=service, quantity=2)
    CartItem.objects.create(user=patient.user, service=service_b, quantity=1)
    return patient.user


@pytest.fixture
def autumn_promo(db):
    today = datetime.date.today()
    return PromoCode.objects.create(code='AUTUMN10', discount_percent=10,
                                    valid_from=today - datetime.timedelta(days=1),
                                    valid_to=today + datetime.timedelta(days=1))


def test_create_order_persists_order_items_and_empties_cart(filled_cart, autumn_promo):
    # Act
    order = shop.create_order(filled_cart, 'autumn10')
    # Assert
    order.refresh_from_db()
    assert (order.subtotal, order.total, order.promo_code, order.status) == (
        Decimal('105.50'), Decimal('94.95'), 'AUTUMN10', 'paid')
    assert sorted((i.service_name, i.quantity) for i in order.items.all()) == [
        ('УЗИ брюшной полости', 2), ('ЭКГ', 1)]
    assert not CartItem.objects.filter(user=filled_cart).exists()


def test_create_order_is_atomic_when_items_fail_to_save(filled_cart):
    # Arrange: сбой при сохранении позиций заказа
    with mock.patch.object(OrderItem.objects, 'bulk_create', side_effect=IntegrityError('boom')):
        # Act
        with pytest.raises(IntegrityError):
            shop.create_order(filled_cart)
    # Assert: заказ не создан, корзина не тронута
    assert Order.objects.count() == 0
    assert CartItem.objects.filter(user=filled_cart).count() == 2


def test_create_order_for_empty_cart_returns_none(patient):
    assert shop.create_order(patient.user) is None
    assert Order.objects.count() == 0


def test_expired_promo_is_not_applied(filled_cart):
    PromoCode.objects.create(code='OLD', discount_percent=50, valid_from=datetime.date(2020, 1, 1),
                             valid_to=datetime.date(2020, 12, 31))
    summary = shop.cart_summary(filled_cart, 'OLD')
    assert summary.promo is None and summary.total == Decimal('105.50')


# ------------------------------------------------------------------ команда загрузки демо-данных

def test_load_data_command_fills_database_and_is_idempotent(db, settings, tmp_path):
    # Arrange: медиафайлы копируются во временную папку
    settings.MEDIA_ROOT = tmp_path
    from django.core.management import call_command
    # Act
    call_command('load_data', verbosity=0)
    call_command('load_data', verbosity=0)
    # Assert
    assert Service.objects.count() >= 10
    assert Patient.objects.count() >= 10
    assert Doctor.objects.count() == 4
    assert User.objects.filter(username='doc_ivanov').count() == 1
