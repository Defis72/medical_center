from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone
from decimal import Decimal
import datetime

from .models import (Service, ServiceCategory, Doctor, Patient, Appointment,
                     PromoCode, UserProfile, Department)
from .forms import ReviewForm


class ServiceModelTest(TestCase):
    def setUp(self):
        self.category = ServiceCategory.objects.create(name='Терапия')
        self.service = Service.objects.create(
            category=self.category,
            name='Осмотр терапевта',
            price=Decimal('25.00'),
            duration_minutes=30,
            is_active=True
        )

    def test_service_str(self):
        self.assertIn('Осмотр терапевта', str(self.service))

    def test_service_price(self):
        self.assertEqual(self.service.price, Decimal('25.00'))

    def test_service_category(self):
        self.assertEqual(self.service.category, self.category)

    def test_inactive_service(self):
        s = Service.objects.create(
            category=self.category, name='Тест', price=10, is_active=False
        )
        active = Service.objects.filter(is_active=True)
        self.assertNotIn(s, active)


class AppointmentModelTest(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name='Терапия', floor=1)
        u1 = User.objects.create_user('doc1', password='pass')
        u1.first_name, u1.last_name = 'Иван', 'Петров'
        u1.save()
        self.doctor = Doctor.objects.create(user=u1, department=self.dept)

        u2 = User.objects.create_user('pat1', password='pass')
        self.patient = Patient.objects.create(user=u2)

        self.cat = ServiceCategory.objects.create(name='Кат')
        self.service = Service.objects.create(
            category=self.cat, name='УЗИ', price=Decimal('40.00')
        )
        self.appointment = Appointment.objects.create(
            patient=self.patient,
            doctor=self.doctor,
            appointment_date=timezone.now() + datetime.timedelta(days=1),
            status='scheduled'
        )
        self.appointment.services.add(self.service)

    def test_appointment_total_cost(self):
        self.assertEqual(self.appointment.get_total_cost(), Decimal('40.00'))

    def test_appointment_str(self):
        self.assertIn('Иван Петров', str(self.appointment))

    def test_appointment_status(self):
        self.assertEqual(self.appointment.status, 'scheduled')


class ViewsAccessTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user('testuser', password='testpass123')
        self.superuser = User.objects.create_superuser('admin', password='adminpass123')

        dept = Department.objects.create(name='Хирургия', floor=2)
        doc_user = User.objects.create_user('docuser', password='pass')
        self.doctor = Doctor.objects.create(user=doc_user, department=dept, is_active=True)

    def test_home_view(self):
        resp = self.client.get(reverse('clinic:home'))
        self.assertEqual(resp.status_code, 200)

    def test_service_list_view(self):
        resp = self.client.get(reverse('clinic:service_list'))
        self.assertEqual(resp.status_code, 200)

    def test_doctor_list_view(self):
        resp = self.client.get(reverse('clinic:doctor_list'))
        self.assertEqual(resp.status_code, 200)

    def test_promo_list_view(self):
        resp = self.client.get(reverse('clinic:promo_list'))
        self.assertEqual(resp.status_code, 200)

    def test_reviews_view(self):
        resp = self.client.get(reverse('clinic:reviews'))
        self.assertEqual(resp.status_code, 200)

    def test_cabinet_requires_login(self):
        resp = self.client.get(reverse('clinic:client_cabinet'))
        self.assertRedirects(resp, '/accounts/login/?next=/cabinet/')

    def test_statistics_requires_superuser(self):
        self.client.login(username='testuser', password='testpass123')
        resp = self.client.get(reverse('clinic:statistics'))
        self.assertEqual(resp.status_code, 403)

    def test_statistics_superuser_access(self):
        self.client.login(username='admin', password='adminpass123')
        resp = self.client.get(reverse('clinic:statistics'))
        self.assertEqual(resp.status_code, 200)

    def test_doctor_detail_view(self):
        resp = self.client.get(reverse('clinic:doctor_detail', kwargs={'pk': self.doctor.pk}))
        self.assertEqual(resp.status_code, 200)


class ServiceSearchTest(TestCase):
    def setUp(self):
        cat = ServiceCategory.objects.create(name='Диагностика')
        Service.objects.create(category=cat, name='МРТ мозга', price=150, is_active=True)
        Service.objects.create(category=cat, name='Рентген', price=50, is_active=True)
        Service.objects.create(category=cat, name='КТ', price=200, is_active=False)

    def test_search_by_name(self):
        resp = self.client.get(reverse('clinic:service_list'), {'search': 'МРТ'})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'МРТ')
        self.assertNotContains(resp, 'Рентген')

    def test_filter_by_price(self):
        resp = self.client.get(reverse('clinic:service_list'), {'max_price': '100'})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Рентген')
        self.assertNotContains(resp, 'МРТ мозга')

    def test_inactive_not_shown(self):
        resp = self.client.get(reverse('clinic:service_list'))
        self.assertNotContains(resp, 'КТ')


class PromoCodeTest(TestCase):
    def setUp(self):
        today = timezone.now().date()
        self.promo_valid = PromoCode.objects.create(
            code='SAVE10',
            discount_percent=10,
            valid_from=today - datetime.timedelta(days=5),
            valid_to=today + datetime.timedelta(days=5),
            is_active=True
        )
        self.promo_expired = PromoCode.objects.create(
            code='OLD20',
            discount_percent=20,
            valid_from=today - datetime.timedelta(days=30),
            valid_to=today - datetime.timedelta(days=1),
            is_active=True
        )

    def test_valid_promo(self):
        self.assertTrue(self.promo_valid.is_currently_valid())

    def test_expired_promo(self):
        self.assertFalse(self.promo_expired.is_currently_valid())

    def test_promo_str(self):
        self.assertIn('SAVE10', str(self.promo_valid))


class PhoneValidatorTest(TestCase):
    def test_valid_phone(self):
        from .models import phone_validator
        # should not raise
        phone_validator('+375 (29) 123-45-67')

    def test_invalid_phone(self):
        from django.core.exceptions import ValidationError
        from .models import phone_validator
        with self.assertRaises(ValidationError):
            phone_validator('80291234567')


class ReviewFormTest(TestCase):
    def setUp(self):
        dept = Department.objects.create(name='Тест', floor=1)
        u = User.objects.create_user('doctest', password='pass')
        self.doctor = Doctor.objects.create(user=u, department=dept)

    def test_valid_review(self):
        form = ReviewForm(data={
            'doctor': self.doctor.pk,
            'rating': 5,
            'text': 'Отличный врач, очень помог!'
        })
        self.assertTrue(form.is_valid())

    def test_short_review(self):
        form = ReviewForm(data={
            'doctor': self.doctor.pk,
            'rating': 4,
            'text': 'Хорошо'
        })
        self.assertFalse(form.is_valid())
        self.assertIn('text', form.errors)


class UserProfileTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('profiletest', password='pass')
        self.profile = UserProfile.objects.create(
            user=self.user,
            birth_date=datetime.date(1990, 6, 15),
            role='client'
        )

    def test_is_adult(self):
        self.assertTrue(self.profile.is_adult())

    def test_get_age(self):
        age = self.profile.get_age()
        self.assertGreater(age, 30)

    def test_profile_str(self):
        self.assertIn('profiletest', str(self.profile))
