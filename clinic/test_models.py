import datetime
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from clinic.factories import (make_appointment, make_doctor, make_patient,
                              make_service, years_ago)
from clinic.models import (CompanyInfo, Contact, Department, Diagnosis, Glossary,
                           NewsArticle, PromoCode, Review, Schedule, Specialization,
                           UserProfile, Vacancy, calculate_age, validate_adult)


class AgeTests(TestCase):
    def test_calculate_age_before_and_after_birthday(self):
        today = datetime.date(2026, 6, 15)
        self.assertEqual(calculate_age(datetime.date(2000, 6, 15), today), 26)
        self.assertEqual(calculate_age(datetime.date(2000, 6, 16), today), 25)

    def test_validate_adult(self):
        validate_adult(years_ago(18))
        with self.assertRaises(ValidationError):
            validate_adult(years_ago(17))
        with self.assertRaises(ValidationError):
            validate_adult(timezone.localdate() + datetime.timedelta(days=1))

    def test_profile_clean_rejects_minor(self):
        user = User.objects.create_user('kid', password='x')
        profile = UserProfile(user=user, birth_date=years_ago(10))
        with self.assertRaises(ValidationError) as ctx:
            profile.clean()
        self.assertIn('birth_date', ctx.exception.message_dict)

    def test_doctor_profile_requires_birth_date(self):
        user = User.objects.create_user('docnodate', password='x')
        with self.assertRaises(ValidationError):
            UserProfile(user=user, role='doctor').clean()
        UserProfile(user=user, role='client').clean()  # клиенту дата не обязательна

    def test_doctor_clean_requires_adult_profile(self):
        user = User.objects.create_user('young', password='x')
        UserProfile.objects.create(user=user, role='doctor', birth_date=years_ago(17))
        dept = Department.objects.create(name='Т')
        with self.assertRaises(ValidationError):
            Doctor_clean(user, dept)
        user2 = User.objects.create_user('nopro', password='x')
        with self.assertRaises(ValidationError):
            Doctor_clean(user2, dept)

    def test_doctor_clean_ok_and_ages(self):
        doctor = make_doctor(age=45)
        doctor.clean()
        self.assertEqual(doctor.get_age(), 45)
        patient = make_patient(age=33)
        self.assertEqual(patient.get_age(), 33)
        self.assertTrue(patient.user.profile.is_adult())

    def test_age_none_without_birth_date(self):
        user = User.objects.create_user('nb', password='x')
        from clinic.models import Patient
        p = Patient.objects.create(user=user)
        self.assertIsNone(p.get_age())
        self.assertIsNone(UserProfile.objects.create(user=User.objects.create_user('nb2')).get_age())

    def test_contact_birth_date_validator(self):
        c = Contact(name='X', birth_date=years_ago(16))
        with self.assertRaises(ValidationError) as ctx:
            c.full_clean()
        self.assertIn('birth_date', ctx.exception.message_dict)


def Doctor_clean(user, dept):
    from clinic.models import Doctor
    return Doctor(user=user, department=dept).clean()


class ModelStrTests(TestCase):
    def test_str_methods(self):
        doctor, patient = make_doctor(), make_patient()
        service = make_service('Рентген', '30')
        appt = make_appointment(patient, doctor, services=[service])
        dept = doctor.department
        spec = Specialization.objects.first()
        diag = Diagnosis.objects.create(patient=patient, doctor=doctor, icd_code='I10', name='Гипертония')
        sch = Schedule.objects.create(doctor=doctor, weekday=1, start_time='08:00', end_time='16:00')
        review = Review.objects.create(author=patient.user, rating=5, text='Отлично, спасибо!')
        for obj in (doctor, patient, service, appt, dept, spec, diag, sch, review,
                    service.category, patient.user.profile,
                    NewsArticle.objects.create(title='Н', content='т'),
                    Glossary.objects.create(term='Т', definition='о'),
                    Vacancy.objects.create(title='В', description='о'),
                    CompanyInfo.objects.create(name='К', address='а', phone='+375 (17) 111-11-11',
                                               email='a@b.by', working_hours='9'),
                    Contact.objects.create(name='Кон'),
                    PromoCode.objects.create(code='C1', discount_percent=5,
                                             valid_from=timezone.localdate(), valid_to=timezone.localdate())):
            self.assertTrue(str(obj))
        self.assertIn('/', str(appt))  # формат даты DD/MM/YYYY
        self.assertEqual(doctor.get_full_name(), 'Иван Петров')


class AppointmentModelExtraTests(TestCase):
    def test_total_cost_and_updated_at(self):
        doctor, patient = make_doctor(), make_patient()
        appt = make_appointment(patient, doctor, services=[make_service('A', '10'), make_service('B', '15.5')])
        self.assertEqual(appt.get_total_cost(), Decimal('25.5'))
        created, first_update = appt.created_at, appt.updated_at
        appt.status = 'completed'
        appt.save()
        appt.refresh_from_db()
        self.assertEqual(appt.created_at, created)
        self.assertGreaterEqual(appt.updated_at, first_update)

    def test_schedule_unique_per_weekday(self):
        doctor = make_doctor()
        Schedule.objects.create(doctor=doctor, weekday=0, start_time='08:00', end_time='12:00')
        with self.assertRaises(Exception):
            Schedule.objects.create(doctor=doctor, weekday=0, start_time='13:00', end_time='17:00')


class PromoTests(TestCase):
    def test_clean_rejects_reversed_dates(self):
        today = timezone.localdate()
        promo = PromoCode(code='BAD', discount_percent=5, valid_from=today,
                          valid_to=today - datetime.timedelta(days=1))
        with self.assertRaises(ValidationError):
            promo.clean()

    def test_inactive_promo_not_valid(self):
        today = timezone.localdate()
        promo = PromoCode.objects.create(code='OFF', discount_percent=5, is_active=False,
                                         valid_from=today, valid_to=today)
        self.assertFalse(promo.is_currently_valid())
