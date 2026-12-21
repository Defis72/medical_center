"""Вспомогательные функции для тестов (создание тестовых объектов)."""
import datetime
from decimal import Decimal

from django.contrib.auth.models import User
from django.utils import timezone

from clinic.models import (Appointment, Department, Doctor, Patient, Service,
                           ServiceCategory, Specialization, UserProfile)


def years_ago(n):
    today = timezone.localdate()
    try:
        return today.replace(year=today.year - n)
    except ValueError:
        return today.replace(year=today.year - n, day=28)


def make_category(name='Диагностика'):
    return ServiceCategory.objects.get_or_create(name=name)[0]


def make_service(name='УЗИ', price='40.00', category=None, **kw):
    return Service.objects.create(category=category or make_category(), name=name,
                                  price=Decimal(price), **kw)


def make_doctor(username='doc', first='Иван', last='Петров', age=40):
    dept = Department.objects.get_or_create(name='Терапия', defaults={'floor': 1})[0]
    user = User.objects.create_user(username, password='pass12345', first_name=first, last_name=last)
    UserProfile.objects.create(user=user, role='doctor', birth_date=years_ago(age))
    doctor = Doctor.objects.create(user=user, department=dept, is_active=True, experience_years=10)
    doctor.specializations.add(Specialization.objects.get_or_create(name='Терапия')[0])
    return doctor


def make_patient(username='pat', first='Мария', last='Сидорова', age=30):
    user = User.objects.create_user(username, password='pass12345', first_name=first, last_name=last)
    UserProfile.objects.create(user=user, role='client', birth_date=years_ago(age))
    return Patient.objects.create(user=user)


def make_appointment(patient, doctor, days=1, status='scheduled', services=(), hours=0):
    appt = Appointment.objects.create(
        patient=patient, doctor=doctor, status=status,
        appointment_date=timezone.now() + datetime.timedelta(days=days, hours=hours))
    for s in services:
        appt.services.add(s)
    patient.doctors.add(doctor)
    return appt
