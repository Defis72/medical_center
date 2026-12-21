import datetime

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from clinic.models import Patient, UserProfile


def years_ago(n):
    today = timezone.localdate()
    try:
        return today.replace(year=today.year - n)
    except ValueError:
        return today.replace(year=today.year - n, day=28)


def register_data(**over):
    data = {
        'username': 'newuser', 'first_name': 'Иван', 'last_name': 'Тестов',
        'email': 'ivan@test.by', 'password1': 'StrongPass123', 'password2': 'StrongPass123',
        'birth_date': years_ago(30).isoformat(), 'phone': '+375 (29) 123-45-67',
    }
    data.update(over)
    return data


class RegisterTests(TestCase):
    def test_register_page(self):
        resp = self.client.get(reverse('accounts:register'))
        self.assertEqual(resp.status_code, 200)
        # клиентская валидация: max даты рождения = 18 лет назад, pattern телефона
        self.assertContains(resp, 'max="%s"' % years_ago(18).isoformat())
        self.assertContains(resp, 'pattern=')

    def test_register_success_creates_profile_and_patient(self):
        resp = self.client.post(reverse('accounts:register'), register_data())
        self.assertRedirects(resp, reverse('clinic:home'))
        user = User.objects.get(username='newuser')
        self.assertEqual(user.profile.role, 'client')
        self.assertTrue(Patient.objects.filter(user=user).exists())
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    def test_register_under_18_rejected(self):
        resp = self.client.post(reverse('accounts:register'),
                                register_data(birth_date=years_ago(17).isoformat()))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'старше 18')
        self.assertFalse(User.objects.filter(username='newuser').exists())

    def test_register_exactly_18_allowed(self):
        resp = self.client.post(reverse('accounts:register'),
                                register_data(birth_date=years_ago(18).isoformat()))
        self.assertEqual(resp.status_code, 302)

    def test_register_future_birth_date_rejected(self):
        future = (timezone.localdate() + datetime.timedelta(days=5)).isoformat()
        resp = self.client.post(reverse('accounts:register'), register_data(birth_date=future))
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username='newuser').exists())

    def test_register_bad_phone_rejected(self):
        resp = self.client.post(reverse('accounts:register'), register_data(phone='80291234567'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, '+375 (XX) XXX-XX-XX')

    def test_register_password_mismatch(self):
        resp = self.client.post(reverse('accounts:register'), register_data(password2='Other12345'))
        self.assertContains(resp, 'Пароли не совпадают')

    def test_authenticated_user_redirected_from_register(self):
        User.objects.create_user('u1', password='pass12345')
        self.client.login(username='u1', password='pass12345')
        self.assertEqual(self.client.get(reverse('accounts:register')).status_code, 302)


class LoginProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('client1', password='pass12345', first_name='Анна')
        UserProfile.objects.create(user=self.user, birth_date=years_ago(25))

    def test_login_logout(self):
        resp = self.client.post(reverse('accounts:login'), {'username': 'client1', 'password': 'pass12345'})
        self.assertEqual(resp.status_code, 302)
        resp = self.client.post(reverse('accounts:logout'))
        self.assertEqual(resp.status_code, 302)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_login_page_has_required_fields(self):
        self.assertContains(self.client.get(reverse('accounts:login')), 'required')

    def test_profile_requires_login(self):
        resp = self.client.get(reverse('accounts:profile'))
        self.assertEqual(resp.status_code, 302)
        self.assertIn('/accounts/login/', resp['Location'])

    def test_profile_get_and_update(self):
        self.client.login(username='client1', password='pass12345')
        self.assertEqual(self.client.get(reverse('accounts:profile')).status_code, 200)
        resp = self.client.post(reverse('accounts:profile'), {
            'first_name': 'Мария', 'last_name': 'Новая', 'email': 'm@test.by',
            'phone': '+375 (33) 111-22-33', 'birth_date': years_ago(40).isoformat(),
            'address': 'Минск', 'user_timezone': 'Europe/Warsaw',
        })
        self.assertRedirects(resp, reverse('accounts:profile'))
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'Мария')
        self.assertEqual(self.user.profile.user_timezone, 'Europe/Warsaw')

    def test_profile_rejects_minor_birth_date(self):
        self.client.login(username='client1', password='pass12345')
        resp = self.client.post(reverse('accounts:profile'), {
            'first_name': 'А', 'last_name': 'Б', 'email': '', 'phone': '',
            'birth_date': years_ago(15).isoformat(), 'address': '', 'user_timezone': 'Europe/Minsk',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'старше 18')

    def test_profile_created_for_user_without_profile(self):
        u = User.objects.create_user('noprofile', password='pass12345')
        self.client.login(username='noprofile', password='pass12345')
        self.assertEqual(self.client.get(reverse('accounts:profile')).status_code, 200)
        self.assertTrue(UserProfile.objects.filter(user=u).exists())
