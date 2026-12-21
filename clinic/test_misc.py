import datetime
import io

from django.contrib.admin.sites import site
from django.contrib.auth.models import AnonymousUser, User
from django.core.management import call_command
from django.template import Context, Template
from django.test import RequestFactory, TestCase
from django.utils import timezone

from clinic.context_processors import user_roles
from clinic.factories import make_doctor, make_patient
from clinic.models import Appointment, Doctor, Patient, UserProfile


class TemplateTagTests(TestCase):
    def render(self, tpl, **ctx):
        return Template('{% load tz_extras %}' + tpl).render(Context(ctx))

    def test_dual_dt_shows_user_tz_and_utc(self):
        value = datetime.datetime(2026, 1, 15, 12, 30, tzinfo=datetime.timezone.utc)
        out = self.render('{% dual_dt v %}', v=value, user_tz='Europe/Minsk')
        self.assertIn('15/01/2026 15:30', out)     # Минск UTC+3
        self.assertIn('15/01/2026 12:30', out)
        self.assertIn('Europe/Minsk', out)
        self.assertIn('UTC', out)

    def test_dual_dt_other_timezone_and_fallbacks(self):
        value = datetime.datetime(2026, 7, 1, 0, 0, tzinfo=datetime.timezone.utc)
        self.assertIn('01/07/2026 09:00', self.render('{% dual_dt v %}', v=value, user_tz='Asia/Tokyo'))
        self.assertIn('Europe/Minsk', self.render('{% dual_dt v %}', v=value, user_tz='Bad/Zone'))
        self.assertIn('Europe/Minsk', self.render('{% dual_dt v %}', v=value))
        self.assertEqual(self.render('{% dual_dt v %}', v=None), '—')
        naive = datetime.datetime(2026, 1, 1, 10, 0)
        self.assertIn('01/01/2026', self.render('{% dual_dt v %}', v=naive, user_tz='UTC'))

    def test_user_now_format(self):
        out = self.render('{% user_now %}', user_tz='Europe/Minsk')
        datetime.datetime.strptime(out, '%d/%m/%Y %H:%M:%S')

    def test_text_calendar_russian_with_today_mark(self):
        out = self.render('{% text_calendar %}', user_tz='Europe/Minsk')
        self.assertIn('Пн Вт Ср Чт Пт Сб Вс', out)
        self.assertIn('*', out)


class ContextProcessorTests(TestCase):
    def request(self, user):
        req = RequestFactory().get('/')
        req.user = user
        return req

    def test_anonymous(self):
        ctx = user_roles(self.request(AnonymousUser()))
        self.assertEqual((ctx['is_doctor'], ctx['user_profile'], ctx['user_tz']), (False, None, ''))

    def test_doctor_and_patient(self):
        doctor, patient = make_doctor(), make_patient()
        d_ctx = user_roles(self.request(doctor.user))
        self.assertTrue(d_ctx['is_doctor'])
        self.assertEqual(d_ctx['user_tz'], 'Europe/Minsk')
        self.assertFalse(user_roles(self.request(patient.user))['is_doctor'])

    def test_user_without_profile(self):
        ctx = user_roles(self.request(User.objects.create_user('np', password='x')))
        self.assertEqual((ctx['is_doctor'], ctx['user_profile']), (False, None))


class LoadDataCommandTests(TestCase):
    def test_load_data_is_idempotent_and_meets_demo_requirements(self):
        out = io.StringIO()
        call_command('load_data', stdout=out)
        counts = (Doctor.objects.count(), Patient.objects.count(), Appointment.objects.count())
        call_command('load_data', stdout=out)
        self.assertEqual(counts, (Doctor.objects.count(), Patient.objects.count(), Appointment.objects.count()))
        from clinic.models import Service, Glossary, Contact
        self.assertGreaterEqual(Service.objects.count(), 10)
        self.assertGreaterEqual(Patient.objects.count(), 10)
        self.assertGreaterEqual(Contact.objects.count(), 3)
        self.assertGreaterEqual(Glossary.objects.count(), 5)
        # все сотрудники и клиенты совершеннолетние
        for profile in UserProfile.objects.exclude(birth_date=None):
            self.assertTrue(profile.is_adult(), profile)
        for doctor in Doctor.objects.all():
            doctor.clean()


class AdminSiteTests(TestCase):
    def test_every_registered_model_changelist_and_add_page_opens(self):
        User.objects.create_superuser('root', password='pass12345')
        self.client.login(username='root', password='pass12345')
        call_command('load_data', stdout=io.StringIO())
        opened = 0
        for model, model_admin in site._registry.items():
            if model._meta.app_label != 'clinic':
                continue
            base = f'/admin/clinic/{model._meta.model_name}/'
            self.assertEqual(self.client.get(base).status_code, 200, base)
            self.assertEqual(self.client.get(base + 'add/').status_code, 200, base + 'add/')
            opened += 1
        self.assertGreaterEqual(opened, 15)

    def test_admin_custom_columns_and_dates_ddmmyyyy(self):
        User.objects.create_superuser('root', password='pass12345')
        self.client.login(username='root', password='pass12345')
        call_command('load_data', stdout=io.StringIO())
        html = self.client.get('/admin/clinic/promocode/').content.decode()
        self.assertIn('Действует', html)
        import re
        self.assertTrue(re.search(r'\d{2}/\d{2}/\d{4}', html))
        self.assertEqual(self.client.get('/admin/clinic/doctor/').status_code, 200)
        html = self.client.get('/admin/clinic/department/').content.decode()
        self.assertIn('Терапевтическое', html)

    def test_admin_helper_methods(self):
        from clinic.admin import (AppointmentAdmin, ContactAdmin, DoctorAdmin, PatientAdmin,
                                  PromoCodeAdmin, DepartmentAdmin, ServiceCategoryAdmin)
        from clinic.models import Appointment, Contact, Department, Doctor, Patient, PromoCode, ServiceCategory
        doctor, patient = make_doctor(), make_patient()
        self.assertEqual(DoctorAdmin(Doctor, site).photo_preview(doctor), '—')
        self.assertEqual(DoctorAdmin(Doctor, site).get_full_name(doctor), 'Иван Петров')
        self.assertEqual(PatientAdmin(Patient, site).get_age(patient), 30)
        self.assertEqual(DepartmentAdmin(Department, site).doctor_count(doctor.department), 1)
        self.assertEqual(ServiceCategoryAdmin(ServiceCategory, site).service_count(
            ServiceCategory.objects.create(name='Пустая')), 0)
        self.assertEqual(ContactAdmin(Contact, site).photo_preview(Contact(name='X')), '—')
        today = timezone.localdate()
        promo = PromoCode.objects.create(code='A', discount_percent=1, valid_from=today, valid_to=today)
        self.assertIn('Действует', PromoCodeAdmin(PromoCode, site).is_currently_valid_display(promo))
        from clinic.factories import make_appointment
        appt = make_appointment(patient, doctor)
        self.assertEqual(AppointmentAdmin(Appointment, site).get_total_cost(appt), '0 руб.')


class SettingsTests(TestCase):
    def test_log_level_comes_from_config(self):
        from django.conf import settings
        self.assertIn(settings.LOG_LEVEL, ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'))
        self.assertEqual(settings.LOGGING['loggers']['clinic']['level'], settings.LOG_LEVEL)

    def test_date_format_module(self):
        from django.utils import formats
        self.assertEqual(formats.get_format('DATE_FORMAT', lang='ru'), 'd/m/Y')
