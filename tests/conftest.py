"""Общие фикстуры тестов.

Каждый тест получает свои объекты: БД очищается после каждого теста (транзакция pytest-django
откатывается), поэтому тесты не зависят друг от друга и от порядка запуска
(порядок перемешивается плагином pytest-randomly при каждом прогоне).
"""
import datetime
from decimal import Decimal

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from clinic.factories import make_category, make_doctor, make_patient, make_service
from clinic.models import Schedule

PASSWORD = 'pass12345'
DT_FORMAT = '%Y-%m-%dT%H:%M'          # формат поля datetime-local в форме записи


# ----------------------------------------------------------------- вспомогательные функции

def future_slot(days=7, hour=10, minute=0):
    """Локальное время приёма через `days` дней в рабочий день (пн–пт) в hour:minute."""
    dt = timezone.localtime() + datetime.timedelta(days=days)
    while dt.weekday() > 4:                       # переносим с выходных на понедельник
        dt += datetime.timedelta(days=1)
    return dt.replace(hour=hour, minute=minute, second=0, microsecond=0)


def as_form_value(dt):
    return timezone.localtime(dt).strftime(DT_FORMAT)


# ----------------------------------------------------------------- данные предметной области

@pytest.fixture
def category(db):
    return make_category('Диагностика')


@pytest.fixture
def service(category):
    return make_service('УЗИ брюшной полости', '40.00', category, duration_minutes=30)


@pytest.fixture
def service_b(category):
    return make_service('ЭКГ', '25.50', category, duration_minutes=20)


@pytest.fixture
def doctor(db):
    """Активный врач, работает пн–пт 09:00–17:00."""
    doc = make_doctor('doc_test', 'Иван', 'Петров')
    for weekday in range(5):
        Schedule.objects.create(doctor=doc, weekday=weekday,
                                start_time=datetime.time(9), end_time=datetime.time(17), cabinet='101')
    return doc


@pytest.fixture
def patient(db):
    return make_patient('pat_test', 'Мария', 'Сидорова')


@pytest.fixture
def other_patient(db):
    return make_patient('pat_other', 'Олег', 'Иванов')


@pytest.fixture
def admin_user(db):
    return User.objects.create_superuser('admin_test', 'admin@test.by', PASSWORD)


# ----------------------------------------------------------------- HTTP-клиенты по ролям

# У каждой роли свой экземпляр Client (свои cookie), поэтому в одном тесте можно
# одновременно действовать от имени пациента, врача и администратора.

def _logged_in(user):
    c = Client()
    c.force_login(user)
    return c


@pytest.fixture
def patient_client(patient):
    return _logged_in(patient.user)


@pytest.fixture
def doctor_client(doctor):
    return _logged_in(doctor.user)


@pytest.fixture
def admin_client_(admin_user):
    return _logged_in(admin_user)


@pytest.fixture
def client_for(db, client, patient, doctor, admin_user):
    """Фабрика: client_for('guest' | 'patient' | 'doctor' | 'admin') -> залогиненный клиент."""
    users = {'patient': patient.user, 'doctor': doctor.user, 'admin': admin_user}

    def _make(role):
        if role != 'guest':
            client.force_login(users[role])
        return client
    return _make


@pytest.fixture
def book(patient_client, doctor):
    """Записывает пациента через HTTP (как в браузере). Возвращает ответ."""
    def _book(dt=None, services=(), doctor_obj=None):
        dt = dt or future_slot()
        data = {'doctor': (doctor_obj or doctor).pk, 'appointment_date': as_form_value(dt), 'notes': ''}
        if services:
            data['services'] = [s.pk for s in services]
        return patient_client.post(reverse('clinic:appointment_create'), data)
    return _book


@pytest.fixture
def money():
    return lambda value: Decimal(str(value)).quantize(Decimal('0.01'))
