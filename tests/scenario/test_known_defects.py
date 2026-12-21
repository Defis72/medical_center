"""Тесты-фиксаторы дефектов из ISSUES.md.

Каждый тест описывает ОЖИДАЕМОЕ (по требованиям) поведение и сейчас падает, поэтому помечен
`xfail(strict=True)`. Когда дефект исправят, тест начнёт проходить, strict-режим превратит это
в ошибку «XPASS» — и маркер нужно будет снять. Так список дефектов всегда синхронизирован с кодом.
"""
import datetime

import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone

from clinic.factories import make_appointment
from clinic.forms import AppointmentForm
from clinic.models import Appointment, CartItem, PromoCode
from clinic.shop import cart_summary
from tests.conftest import as_form_value, future_slot

pytestmark = [pytest.mark.scenario, pytest.mark.defect, pytest.mark.django_db]


def bug(issue_id, text):
    return pytest.mark.xfail(strict=True, reason=f'{issue_id}: {text} (см. ISSUES.md)')


@bug('BUG-01', 'можно отменить запись в конечном состоянии')
@pytest.mark.parametrize('final_status', ['completed', 'no_show'])
def test_bug01_final_state_cannot_be_cancelled(patient_client, patient, doctor, final_status):
    appt = make_appointment(patient, doctor, days=-1, status=final_status)
    patient_client.post(reverse('clinic:appointment_cancel', args=[appt.pk]))
    appt.refresh_from_db()
    assert appt.status == final_status


@bug('BUG-02', 'можно отменить запись, время которой уже прошло')
def test_bug02_past_scheduled_appointment_cannot_be_cancelled(patient_client, patient, doctor):
    appt = make_appointment(patient, doctor, days=-2)
    patient_client.post(reverse('clinic:appointment_cancel', args=[appt.pk]))
    appt.refresh_from_db()
    assert appt.status == 'scheduled'


@bug('BUG-03', 'можно записаться к неактивному врачу')
def test_bug03_inactive_doctor_cannot_be_booked(patient, doctor):
    doctor.is_active = False
    doctor.save()
    form = AppointmentForm({'doctor': doctor.pk, 'appointment_date': as_form_value(future_slot())},
                           user=patient.user)
    assert not form.is_valid()


@bug('BUG-04', 'проверяется только точное совпадение времени, пересечения не учитываются')
def test_bug04_overlapping_slot_is_rejected(book, doctor):
    slot = future_slot(days=3, hour=10)
    book(slot)
    resp = book(slot + datetime.timedelta(minutes=15))
    assert Appointment.objects.count() == 1 and resp.status_code == 200


@bug('BUG-05', 'запись не сверяется с расписанием врача')
def test_bug05_booking_outside_working_hours_is_rejected(book):
    night = future_slot(days=3, hour=3)                 # врач работает 09:00–17:00
    resp = book(night)
    assert resp.status_code == 200 and not Appointment.objects.exists()


@bug('BUG-06', 'в кабинете врача сумма включает незавершённые и отменённые приёмы')
def test_bug06_doctor_income_counts_only_completed(doctor_client, patient, doctor, service):
    make_appointment(patient, doctor, days=-3, status='completed', services=[service])
    make_appointment(patient, doctor, days=2, status='scheduled', services=[service])
    make_appointment(patient, doctor, days=4, status='cancelled', services=[service])
    ctx = doctor_client.get(reverse('clinic:doctor_cabinet')).context
    assert ctx['total_income'] == service.price


REG = {'username': 'u1', 'first_name': 'А', 'last_name': 'Б', 'email': 'same@test.by',
       'birth_date': '1990-01-01', 'phone': ''}


@bug('BUG-07', 'при регистрации не применяются AUTH_PASSWORD_VALIDATORS')
@pytest.mark.parametrize('password', ['12345678', 'password', 'qwertyui'])
def test_bug07_weak_password_is_rejected(client, db, password):
    client.post(reverse('accounts:register'), {**REG, 'password1': password, 'password2': password})
    assert not User.objects.filter(username='u1').exists()


@bug('BUG-08', 'можно зарегистрировать два аккаунта на один email')
def test_bug08_email_must_be_unique(client, db):
    User.objects.create_user('first', email='same@test.by', password='x')
    client.post(reverse('accounts:register'), {**REG, 'password1': 'Str0ngPass!', 'password2': 'Str0ngPass!'})
    assert User.objects.filter(email__iexact='same@test.by').count() == 1


@bug('BUG-09', 'скидка промокода не ограничена 100 %, итог становится отрицательным')
def test_bug09_promo_discount_cannot_exceed_100_percent(patient, service):
    from django.core.exceptions import ValidationError
    today = timezone.localdate()
    promo = PromoCode(code='MEGA', discount_percent=150, valid_from=today, valid_to=today)
    with pytest.raises(ValidationError):
        promo.full_clean()


@bug('BUG-09', 'итог заказа отрицательный при скидке > 100 %')
def test_bug09_cart_total_is_never_negative(patient, service):
    today = timezone.localdate()
    PromoCode.objects.create(code='MEGA', discount_percent=150, valid_from=today, valid_to=today)
    CartItem.objects.create(user=patient.user, service=service)
    assert cart_summary(patient.user, 'MEGA').total >= 0


@bug('BUG-10', 'неактивные услуги и врачи открываются по прямой ссылке')
@pytest.mark.parametrize('kind', ['service', 'doctor'])
def test_bug10_inactive_objects_return_404(client, service, doctor, kind):
    obj = service if kind == 'service' else doctor
    type(obj).objects.filter(pk=obj.pk).update(is_active=False)
    assert client.get(reverse(f'clinic:{kind}_detail', args=[obj.pk])).status_code == 404


@bug('BUG-11', 'администратор может вернуть завершённую запись в «Запланировано»')
def test_bug11_completed_cannot_return_to_scheduled(admin_client_, patient, doctor):
    appt = make_appointment(patient, doctor, days=-1, status='completed')
    admin_client_.post(reverse('clinic:appointment_edit', args=[appt.pk]), {
        'doctor': doctor.pk, 'appointment_date': as_form_value(appt.appointment_date),
        'status': 'scheduled', 'notes': ''})
    appt.refresh_from_db()
    assert appt.status == 'completed'


@bug('BUG-12', 'при ошибке диапазона цен игнорируются все остальные фильтры')
def test_bug12_search_still_applies_when_price_range_invalid(client, service, service_b):
    resp = client.get(reverse('clinic:service_list'), {'min_price': '100', 'max_price': '1', 'search': 'ЭКГ'})
    assert [s.name for s in resp.context['services']] == ['ЭКГ']


@bug('BUG-13', 'форма записи открывается пользователю без профиля пациента')
def test_bug13_doctor_does_not_see_booking_form(doctor_client):
    resp = doctor_client.get(reverse('clinic:appointment_create'))
    assert resp.status_code in (302, 403)
