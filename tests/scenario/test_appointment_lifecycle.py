"""Сценарные тесты жизненного цикла «Записи на приём» (диаграмма docs/diagrams/state_appointment.png).

Каждый тест проходит цепочку HTTP-запросов, как пользователь в браузере:
    [*] → scheduled → completed | cancelled | no_show → [*]
    scheduled → scheduled (перенос), scheduled → [*] (удаление)
"""
import datetime

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from clinic.models import Appointment
from tests.conftest import as_form_value, future_slot

pytestmark = [pytest.mark.scenario, pytest.mark.django_db]


def admin_edit(admin_user, appt, **changes):
    """Администратор отправляет форму редактирования записи."""
    client = Client()
    client.force_login(admin_user)
    data = {'doctor': appt.doctor_id, 'appointment_date': as_form_value(appt.appointment_date),
            'status': appt.status, 'notes': appt.notes,
            'services': list(appt.services.values_list('pk', flat=True))}
    data.update(changes)
    return client.post(reverse('clinic:appointment_edit', args=[appt.pk]), data)


# ------------------------------------------------------------------ [*] → scheduled

def test_booking_creates_scheduled_appointment_visible_in_both_cabinets(book, patient, doctor, service,
                                                                        patient_client):
    # Arrange
    slot = future_slot(days=3, hour=11)
    # Act
    resp = book(slot, services=[service])
    # Assert
    assert resp.status_code == 302 and resp.url == reverse('clinic:client_cabinet')
    appt = Appointment.objects.get()
    assert (appt.status, appt.patient, appt.doctor) == ('scheduled', patient, doctor)
    assert appt.appointment_date == slot
    assert list(appt.services.all()) == [service]
    assert doctor in patient.doctors.all()
    assert appt in patient_client.get(reverse('clinic:client_cabinet')).context['upcoming']
    doctor_client = Client()
    doctor_client.force_login(doctor.user)
    assert appt in doctor_client.get(reverse('clinic:doctor_cabinet')).context['appointments']


# ------------------------------------------------------------------ scheduled → cancelled (клиент)

def test_scheduled_to_cancelled_by_patient(book, patient_client):
    # Arrange
    book()
    appt = Appointment.objects.get()
    # Act
    resp = patient_client.post(reverse('clinic:appointment_cancel', args=[appt.pk]))
    # Assert
    appt.refresh_from_db()
    assert resp.status_code == 302
    assert appt.status == 'cancelled'
    assert appt not in patient_client.get(reverse('clinic:client_cabinet')).context['upcoming']


# ------------------------------------------------------------------ scheduled → completed / no_show / cancelled (админ)

@pytest.mark.parametrize('final_status', ['completed', 'no_show', 'cancelled'])
def test_scheduled_to_final_status_by_admin(book, admin_user, final_status):
    # Arrange
    book()
    appt = Appointment.objects.get()
    # Act
    resp = admin_edit(admin_user, appt, status=final_status)
    # Assert
    assert resp.status_code == 302 and resp.url == reverse('clinic:admin_appointments')
    appt.refresh_from_db()
    assert appt.status == final_status


def test_completed_visit_is_counted_as_sale_in_statistics(book, admin_user, admin_client_, service, service_b):
    # Arrange
    book(services=[service, service_b])
    appt = Appointment.objects.get()
    # Act
    admin_edit(admin_user, appt, status='completed')
    stats = admin_client_.get(reverse('clinic:statistics')).context
    # Assert
    assert stats['sales_stats']['count'] == 1
    assert stats['sales_stats']['total'] == 65.5
    assert stats['most_profitable'].name == 'Диагностика'


# ------------------------------------------------------------------ scheduled → scheduled (перенос)

def test_reschedule_keeps_status_and_changes_date(book, admin_user):
    # Arrange
    book(future_slot(days=3, hour=10))
    appt = Appointment.objects.get()
    new_slot = future_slot(days=4, hour=15)
    # Act
    admin_edit(admin_user, appt, appointment_date=as_form_value(new_slot))
    # Assert
    appt.refresh_from_db()
    assert (appt.status, appt.appointment_date) == ('scheduled', new_slot)


# ------------------------------------------------------------------ scheduled → [*] (удаление)

def test_admin_deletes_appointment(book, admin_client_):
    book()
    appt = Appointment.objects.get()
    resp = admin_client_.post(reverse('clinic:appointment_delete', args=[appt.pk]))
    assert resp.status_code == 302
    assert not Appointment.objects.exists()


# ------------------------------------------------------------------ полный путь: создать → перенести → завершить

def test_full_path_book_reschedule_complete(book, admin_user, admin_client_, patient_client, service):
    # Arrange / Act — шаг 1: запись
    book(future_slot(days=2, hour=9), services=[service])
    appt = Appointment.objects.get()
    # шаг 2: перенос
    admin_edit(admin_user, appt, appointment_date=as_form_value(future_slot(days=3, hour=12)))
    # шаг 3: приём состоялся
    appt.refresh_from_db()
    admin_edit(admin_user, appt, status='completed')
    # Assert
    appt.refresh_from_db()
    assert appt.status == 'completed'
    cabinet = patient_client.get(reverse('clinic:client_cabinet')).context
    assert appt in cabinet['past']
    assert cabinet['total_spent'] == service.price
    report = admin_client_.get(reverse('clinic:admin_appointments'),
                               {'patient_id': appt.patient_id}).context
    assert report['patient_total'] == service.price


# ------------------------------------------------------------------ запрещённые переходы и некорректный ввод

def test_double_booking_same_slot_is_rejected(book, other_patient, doctor):
    # Arrange
    slot = future_slot(days=3, hour=10)
    book(slot)
    other = Client()
    other.force_login(other_patient.user)
    # Act
    resp = other.post(reverse('clinic:appointment_create'),
                      {'doctor': doctor.pk, 'appointment_date': as_form_value(slot)})
    # Assert
    assert resp.status_code == 200
    assert 'уже есть запись' in resp.content.decode()
    assert Appointment.objects.count() == 1


def test_same_slot_is_free_again_after_cancellation(book, patient_client):
    slot = future_slot(days=3, hour=10)
    book(slot)
    patient_client.post(reverse('clinic:appointment_cancel', args=[Appointment.objects.get().pk]))
    resp = book(slot)
    assert resp.status_code == 302
    assert Appointment.objects.filter(status='scheduled').count() == 1


@pytest.mark.parametrize('value', [
    as_form_value(timezone.now() - datetime.timedelta(hours=1)),
    '2020-01-01T10:00',
    '31/12/2030 10:00',            # неверный формат
    '',
], ids=['hour-ago', 'long-ago', 'wrong-format', 'empty'])
def test_booking_with_invalid_date_is_rejected(patient_client, doctor, value):
    resp = patient_client.post(reverse('clinic:appointment_create'),
                               {'doctor': doctor.pk, 'appointment_date': value})
    assert resp.status_code == 200
    assert 'appointment_date' in resp.context['form'].errors
    assert not Appointment.objects.exists()


def test_booking_without_doctor_is_rejected(patient_client):
    resp = patient_client.post(reverse('clinic:appointment_create'),
                               {'appointment_date': as_form_value(future_slot())})
    assert 'doctor' in resp.context['form'].errors


def test_patient_cannot_cancel_someone_elses_appointment(book, other_patient):
    # Arrange
    book()
    appt = Appointment.objects.get()
    intruder = Client()
    intruder.force_login(other_patient.user)
    # Act
    resp = intruder.post(reverse('clinic:appointment_cancel', args=[appt.pk]))
    # Assert
    assert resp.status_code == 404
    appt.refresh_from_db()
    assert appt.status == 'scheduled'


def test_cancel_by_get_is_not_allowed(book, patient_client):
    book()
    appt = Appointment.objects.get()
    assert patient_client.get(reverse('clinic:appointment_cancel', args=[appt.pk])).status_code == 405
    appt.refresh_from_db()
    assert appt.status == 'scheduled'


@pytest.mark.parametrize('action', ['edit', 'delete'])
def test_non_admin_cannot_edit_or_delete(book, patient_client, action):
    book()
    appt = Appointment.objects.get()
    resp = patient_client.post(reverse(f'clinic:appointment_{action}', args=[appt.pk]), {'status': 'completed'})
    assert resp.status_code == 403
    appt.refresh_from_db()
    assert appt.status == 'scheduled'
