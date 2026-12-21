import datetime
from unittest import mock

import requests
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from clinic.factories import (make_appointment, make_category, make_doctor, make_patient,
                              make_service)
from clinic.forms import AppointmentForm, ServiceFilterForm
from clinic.models import (Appointment, Department, NewsArticle, PromoCode, Review)


def login(client, user, password='pass12345'):
    assert client.login(username=user.username, password=password)


class ServiceListTests(TestCase):
    def setUp(self):
        diag, proc = make_category('Диагностика'), make_category('Процедуры')
        make_service('МРТ мозга', '150', diag, duration_minutes=60)
        make_service('Рентген', '50', diag, duration_minutes=20)
        make_service('Капельница', '25', proc, duration_minutes=90)
        make_service('Скрытая', '10', proc, is_active=False)

    def names(self, **params):
        resp = self.client.get(reverse('clinic:service_list'), params)
        self.assertEqual(resp.status_code, 200)
        return [s.name for s in resp.context['services']]

    def test_sorting(self):
        self.assertEqual(self.names(sort='price'), ['Капельница', 'Рентген', 'МРТ мозга'])
        self.assertEqual(self.names(sort='-price'), ['МРТ мозга', 'Рентген', 'Капельница'])
        self.assertEqual(self.names(sort='-name')[0], 'Рентген')

    def test_filters(self):
        self.assertEqual(self.names(min_price='30'), ['МРТ мозга', 'Рентген'])
        self.assertEqual(self.names(max_duration='30'), ['Рентген'])
        cat = make_category('Процедуры')
        self.assertEqual(self.names(category=cat.pk), ['Капельница'])

    def test_search_by_category_name(self):
        self.assertEqual(self.names(search='процед'), ['Капельница'])

    def test_min_greater_than_max_gives_error(self):
        resp = self.client.get(reverse('clinic:service_list'), {'min_price': '100', 'max_price': '10'})
        self.assertContains(resp, 'Минимальная цена больше максимальной')

    def test_invalid_sort_ignored(self):
        resp = self.client.get(reverse('clinic:service_list'), {'sort': 'hack'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.context['services']), 3)

    def test_form_validation(self):
        self.assertFalse(ServiceFilterForm({'min_price': '9', 'max_price': '1'}).is_valid())
        self.assertTrue(ServiceFilterForm({'min_price': '1', 'max_price': '9'}).is_valid())

    def test_service_detail_regex_url(self):
        svc = make_service('Деталь', '5')
        self.assertEqual(reverse('clinic:service_detail', kwargs={'pk': svc.pk}), f'/services/{svc.pk}/')
        self.assertEqual(self.client.get(f'/services/{svc.pk}/').status_code, 200)
        self.assertEqual(self.client.get('/services/abc/').status_code, 404)


class DoctorListTests(TestCase):
    def setUp(self):
        self.d1 = make_doctor('d1', 'Иван', 'Иванов')
        self.d2 = make_doctor('d2', 'Анна', 'Сидорова')
        self.d2.experience_years = 20
        self.d2.department = Department.objects.create(name='Неврология')
        self.d2.save()

    def get(self, **params):
        resp = self.client.get(reverse('clinic:doctor_list'), params)
        self.assertEqual(resp.status_code, 200)
        return [d.pk for d in resp.context['doctors']]

    def test_search_and_filter_and_sort(self):
        self.assertEqual(set(self.get()), {self.d1.pk, self.d2.pk})
        self.assertEqual(self.get(search='сидор'), [self.d2.pk])
        self.assertEqual(self.get(department=self.d2.department.pk), [self.d2.pk])
        self.assertEqual(self.get(sort='-experience_years'), [self.d2.pk, self.d1.pk])

    def test_detail_page(self):
        self.assertEqual(self.client.get(f'/doctors/{self.d1.pk}/').status_code, 200)


class PromoAndReviewTests(TestCase):
    def test_promo_split_active_archive(self):
        today = timezone.localdate()
        PromoCode.objects.create(code='LIVE', discount_percent=10,
                                 valid_from=today - datetime.timedelta(days=1), valid_to=today + datetime.timedelta(days=5))
        PromoCode.objects.create(code='OLD', discount_percent=5,
                                 valid_from=today - datetime.timedelta(days=20), valid_to=today - datetime.timedelta(days=2))
        PromoCode.objects.create(code='OFF', discount_percent=5, is_active=False,
                                 valid_from=today, valid_to=today + datetime.timedelta(days=2))
        resp = self.client.get(reverse('clinic:promo_list'))
        self.assertEqual([p.code for p in resp.context['active']], ['LIVE'])
        self.assertEqual({p.code for p in resp.context['archive']}, {'OLD', 'OFF'})
        self.assertContains(resp, 'Архив')

    def test_review_button_for_guest_leads_to_login(self):
        resp = self.client.get(reverse('clinic:reviews'))
        self.assertContains(resp, reverse('clinic:review_create'))
        resp = self.client.get(reverse('clinic:review_create'))
        self.assertEqual(resp.status_code, 302)
        self.assertIn('/accounts/login/', resp['Location'])

    def test_review_create_and_moderation(self):
        patient = make_patient()
        doctor = make_doctor()
        login(self.client, patient.user)
        self.assertEqual(self.client.get(reverse('clinic:review_create')).status_code, 200)
        bad = self.client.post(reverse('clinic:review_create'), {'rating': 5, 'text': 'коротко'})
        self.assertContains(bad, 'не менее 10 символов')
        ok = self.client.post(reverse('clinic:review_create'),
                              {'doctor': doctor.pk, 'rating': 4, 'text': 'Очень хороший приём, спасибо.'})
        self.assertRedirects(ok, reverse('clinic:reviews'))
        review = Review.objects.get()
        self.assertFalse(review.is_approved)
        self.assertNotContains(self.client.get(reverse('clinic:reviews')), 'Очень хороший приём')
        review.is_approved = True
        review.save()
        self.assertContains(self.client.get(reverse('clinic:reviews')), 'Очень хороший приём')

    def test_review_sorting(self):
        patient = make_patient()
        for rating, text in ((2, 'плохо плохо плохо'), (5, 'отлично отлично')):
            Review.objects.create(author=patient.user, rating=rating, text=text, is_approved=True)
        resp = self.client.get(reverse('clinic:reviews'), {'sort': '-rating'})
        self.assertEqual([r.rating for r in resp.context['reviews']], [5, 2])
        resp = self.client.get(reverse('clinic:reviews'), {'sort': 'evil'})
        self.assertEqual(resp.status_code, 200)

    def test_home_shows_latest_article_calendar_and_date(self):
        NewsArticle.objects.create(title='Старая', content='1')
        NewsArticle.objects.create(title='Самая свежая', summary='Кратко о новом.', content='2')
        resp = self.client.get(reverse('clinic:home'))
        self.assertEqual(resp.context['latest_article'].title, 'Самая свежая')
        self.assertContains(resp, 'Кратко о новом.')
        self.assertContains(resp, 'Пн Вт Ср Чт Пт Сб Вс')
        self.assertContains(resp, timezone.localdate().strftime('%Y'))


class AppointmentFlowTests(TestCase):
    def setUp(self):
        self.doctor = make_doctor()
        self.patient = make_patient()
        self.service = make_service('Консультация', '30')
        login(self.client, self.patient.user)

    def future(self, days=3):
        return (timezone.localtime() + datetime.timedelta(days=days)).strftime('%Y-%m-%dT%H:%M')

    def test_create_page_has_min_attribute(self):
        resp = self.client.get(reverse('clinic:appointment_create'))
        self.assertContains(resp, 'min="')

    def test_create_ok_links_doctor(self):
        resp = self.client.post(reverse('clinic:appointment_create'), {
            'doctor': self.doctor.pk, 'services': [self.service.pk],
            'appointment_date': self.future(), 'notes': ''})
        self.assertRedirects(resp, reverse('clinic:client_cabinet'))
        appt = Appointment.objects.get()
        self.assertEqual(appt.patient, self.patient)
        self.assertIn(self.doctor, self.patient.doctors.all())

    def test_create_in_past_rejected(self):
        past = (timezone.localtime() - datetime.timedelta(days=1)).strftime('%Y-%m-%dT%H:%M')
        resp = self.client.post(reverse('clinic:appointment_create'),
                                {'doctor': self.doctor.pk, 'appointment_date': past})
        self.assertContains(resp, 'не может быть в прошлом')
        self.assertFalse(Appointment.objects.exists())

    def test_double_booking_rejected(self):
        when = self.future()
        data = {'doctor': self.doctor.pk, 'appointment_date': when}
        self.client.post(reverse('clinic:appointment_create'), data)
        other = make_patient('pat2', 'Олег', 'Другой')
        self.client.logout()
        login(self.client, other.user)
        resp = self.client.post(reverse('clinic:appointment_create'), data)
        self.assertContains(resp, 'уже есть запись')
        self.assertEqual(Appointment.objects.count(), 1)

    def test_form_excludes_inactive_services(self):
        make_service('Скрытая услуга', '5', is_active=False)
        form = AppointmentForm(user=self.patient.user)
        self.assertNotIn('Скрытая услуга', [s.name for s in form.fields['services'].queryset])

    def test_user_without_patient_profile(self):
        u = User.objects.create_user('nopatient', password='pass12345')
        self.client.logout()
        login(self.client, u)
        self.assertEqual(self.client.get(reverse('clinic:client_cabinet')).status_code, 302)
        resp = self.client.post(reverse('clinic:appointment_create'), {
            'doctor': self.doctor.pk, 'appointment_date': self.future()})
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(self.client.post(reverse('clinic:appointment_cancel', kwargs={'pk': 1})).status_code, 302)

    def test_cabinet_cancel(self):
        appt = make_appointment(self.patient, self.doctor, services=[self.service])
        resp = self.client.get(reverse('clinic:client_cabinet'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, '(UTC)')          # дата и в поясе пользователя, и в UTC
        self.assertContains(resp, 'Europe/Minsk')
        self.client.post(reverse('clinic:appointment_cancel', kwargs={'pk': appt.pk}))
        appt.refresh_from_db()
        self.assertEqual(appt.status, 'cancelled')

    def test_cannot_cancel_foreign_appointment(self):
        other = make_patient('pat3', 'Чужой', 'Пациент')
        appt = make_appointment(other, self.doctor)
        resp = self.client.post(reverse('clinic:appointment_cancel', kwargs={'pk': appt.pk}))
        self.assertEqual(resp.status_code, 404)

    def test_cabinet_shows_only_valid_promos_and_total(self):
        today = timezone.localdate()
        PromoCode.objects.create(code='GOODONE', discount_percent=10, valid_from=today, valid_to=today)
        PromoCode.objects.create(code='STALEONE', discount_percent=10,
                                 valid_from=today - datetime.timedelta(days=9), valid_to=today - datetime.timedelta(days=1))
        make_appointment(self.patient, self.doctor, days=-2, status='completed', services=[self.service])
        resp = self.client.get(reverse('clinic:client_cabinet'))
        self.assertContains(resp, 'GOODONE')
        self.assertNotContains(resp, 'STALEONE')
        self.assertEqual(resp.context['total_spent'], 30)


class DoctorCabinetTests(TestCase):
    def setUp(self):
        self.doctor = make_doctor()
        self.p1, self.p2 = make_patient('p1', 'Анна', 'А'), make_patient('p2', 'Борис', 'Б')
        self.svc = make_service('Услуга', '20')
        make_appointment(self.p1, self.doctor, days=1, services=[self.svc])
        make_appointment(self.p2, self.doctor, days=-1, status='completed', services=[self.svc, self.svc])
        from clinic.models import Schedule
        Schedule.objects.create(doctor=self.doctor, weekday=0, start_time='08:00', end_time='14:00', cabinet='101')

    def test_doctor_sees_cabinet_with_schedule_and_patients(self):
        login(self.client, self.doctor.user)
        resp = self.client.get(reverse('clinic:doctor_cabinet'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Моё расписание')
        self.assertContains(resp, 'Понедельник')
        self.assertEqual(len(resp.context['patients_data']), 2)
        self.assertEqual(len(resp.context['appointments']), 1)
        self.assertEqual(resp.context['total_income'], 20 + 20)

    def test_patient_cannot_open_doctor_cabinet_or_card(self):
        login(self.client, self.p1.user)
        self.assertEqual(self.client.get(reverse('clinic:doctor_cabinet')).status_code, 403)
        self.assertEqual(self.client.get(reverse('clinic:patient_detail', kwargs={'pk': self.p1.pk})).status_code, 403)

    def test_doctor_opens_patient_card(self):
        login(self.client, self.doctor.user)
        resp = self.client.get(reverse('clinic:patient_detail', kwargs={'pk': self.p1.pk}))
        self.assertEqual(resp.status_code, 200)

    def test_navbar_for_doctor(self):
        login(self.client, self.doctor.user)
        self.assertContains(self.client.get('/'), 'Мой кабинет (врач)')


class StatisticsTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('boss', password='pass12345')

    def test_empty_database(self):
        login(self.client, self.admin)
        resp = self.client.get(reverse('clinic:statistics'))
        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(resp.context['sales_stats'])
        self.assertIsNone(resp.context['age_stats'])
        self.assertIsNone(resp.context['most_popular'])

    def test_statistics_values(self):
        doctor = make_doctor()
        a, b, c = (make_patient('a', 'Анна', 'Авдеева', 20), make_patient('b', 'Борис', 'Борисов', 30),
                   make_patient('c', 'Вера', 'Власова', 40))
        cheap, dear = make_service('Дешёвая', '10', make_category('Кат1')), make_service('Дорогая', '100', make_category('Кат2'))
        make_appointment(a, doctor, days=-1, status='completed', services=[cheap])
        make_appointment(b, doctor, days=-2, status='completed', services=[cheap])
        make_appointment(c, doctor, days=-3, status='completed', services=[dear])
        make_appointment(c, doctor, days=2, status='cancelled', services=[dear])
        login(self.client, self.admin)
        resp = self.client.get(reverse('clinic:statistics'))
        s = resp.context['sales_stats']
        self.assertEqual((s['count'], s['total'], s['median']), (3, 120.0, 10.0))
        self.assertAlmostEqual(s['mean'], 40.0)
        self.assertIn('10', s['mode'])                      # мода = 10
        self.assertEqual(resp.context['age_stats']['median'], 30)
        self.assertEqual(resp.context['age_stats']['mean'], 30.0)
        self.assertEqual(resp.context['most_profitable'].name, 'Кат2')
        self.assertEqual(resp.context['most_popular'].name, 'Кат1')   # 2 заказа против 1 (отменённый не считается)
        names = [str(p) for p in resp.context['clients']]
        self.assertEqual(names, sorted(names, key=lambda n: n.split()[1]))  # по фамилии
        self.assertContains(resp, 'chart-data')

    def test_no_repeats_mode(self):
        doctor, patient = make_doctor(), make_patient()
        for i, price in enumerate(('10', '20')):
            make_appointment(patient, doctor, days=-i - 1, status='completed',
                             services=[make_service(f'S{i}', price)])
        login(self.client, self.admin)
        self.assertEqual(self.client.get(reverse('clinic:statistics')).context['sales_stats']['mode'], 'нет повторов')


class AdminAppointmentsTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('boss', password='pass12345')
        self.d1, self.d2 = make_doctor('d1', 'Иван', 'Иванов'), make_doctor('d2', 'Пётр', 'Петров')
        self.p1, self.p2 = make_patient('p1', 'Анна', 'Первая'), make_patient('p2', 'Борис', 'Второй')
        self.svc = make_service('Услуга', '50')
        self.a1 = make_appointment(self.p1, self.d1, days=5, services=[self.svc])
        self.a2 = make_appointment(self.p1, self.d2, days=1, services=[self.svc])
        self.a3 = make_appointment(self.p2, self.d1, days=3, services=[self.svc])
        login(self.client, self.admin)
        self.url = reverse('clinic:admin_appointments')

    def test_requires_superuser(self):
        self.client.logout()
        login(self.client, self.p1.user)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_grouped_by_patient_sorted_by_date(self):
        resp = self.client.get(self.url)
        grouped = resp.context['grouped']
        self.assertEqual(len(grouped), 2)
        dates = [a.appointment_date for a in grouped[str(self.p1)]]
        self.assertEqual(dates, sorted(dates))

    def test_patient_costs_by_doctor_for_period(self):
        resp = self.client.get(self.url, {'patient_id': self.p1.pk})
        costs = {r['doctor__user__last_name']: r['total'] for r in resp.context['patient_doctor_costs']}
        self.assertEqual(costs, {'Иванов': 50, 'Петров': 50})
        self.assertEqual(resp.context['patient_total'], 100)
        # период, в который попадает только запись к Петрову (через 1 день)
        d = timezone.localtime(self.a2.appointment_date).date().isoformat()
        resp = self.client.get(self.url, {'patient_id': self.p1.pk, 'date_from': d, 'date_to': d})
        self.assertEqual(resp.context['patient_total'], 50)

    def test_doctor_patients_for_date_and_all(self):
        d = timezone.localtime(self.a3.appointment_date).date().isoformat()
        resp = self.client.get(self.url, {'doctor_id': self.d1.pk, 'date_from': d, 'date_to': d})
        self.assertEqual([p.pk for p in resp.context['doctor_period_patients']], [self.p2.pk])
        self.assertEqual({p.pk for p in resp.context['doctor_all_patients']}, {self.p1.pk, self.p2.pk})

    def test_garbage_parameters_do_not_crash(self):
        resp = self.client.get(self.url, {'patient_id': 'abc', 'doctor_id': '1;drop', 'date_from': 'zzz'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.client.get(self.url, {'patient_id': 99999}).status_code, 404)
        self.assertEqual(self.client.get(self.url, {'doctor_id': 99999}).status_code, 404)

    def test_edit_and_delete(self):
        edit = reverse('clinic:appointment_edit', kwargs={'pk': self.a1.pk})
        self.assertEqual(self.client.get(edit).status_code, 200)
        when = (timezone.localtime() + datetime.timedelta(days=9)).strftime('%Y-%m-%dT%H:%M')
        resp = self.client.post(edit, {'doctor': self.d2.pk, 'services': [self.svc.pk],
                                       'appointment_date': when, 'status': 'completed', 'notes': 'ok'})
        self.assertRedirects(resp, self.url)
        self.a1.refresh_from_db()
        self.assertEqual((self.a1.status, self.a1.doctor), ('completed', self.d2))
        delete = reverse('clinic:appointment_delete', kwargs={'pk': self.a1.pk})
        self.assertEqual(self.client.get(delete).status_code, 200)
        self.client.post(delete)
        self.assertFalse(Appointment.objects.filter(pk=self.a1.pk).exists())


class ApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('apiuser', password='pass12345')

    def test_external_api_pages_require_login(self):
        for name in ('weather', 'exchange'):
            resp = self.client.get(reverse(f'clinic:{name}'))
            self.assertEqual(resp.status_code, 302, name)
            self.assertIn('/accounts/login/', resp['Location'])

    def test_json_api_unauthorized_and_authorized(self):
        make_service('Услуга API', '12.50')
        resp = self.client.get(reverse('clinic:api_services'))
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.json(), {'detail': 'Authentication required'})
        login(self.client, self.user)
        resp = self.client.get(reverse('clinic:api_services'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['count'], 1)
        self.assertEqual(resp.json()['results'][0]['price'], '12.50')

    @override_settings(OPENWEATHER_API_KEY='')
    def test_weather_demo_mode(self):
        login(self.client, self.user)
        resp = self.client.get(reverse('clinic:weather'), {'city': 'Brest'})
        self.assertContains(resp, 'Brest')
        self.assertContains(resp, 'демо')

    @override_settings(OPENWEATHER_API_KEY='realkey')
    def test_weather_real_success(self):
        login(self.client, self.user)
        payload = {'name': 'Minsk', 'main': {'temp': 12.4, 'feels_like': 10.2, 'humidity': 70},
                   'weather': [{'description': 'ясно'}], 'wind': {'speed': 2.5}}
        with mock.patch('clinic.views.requests.get') as get:
            get.return_value = mock.Mock(status_code=200, json=lambda: payload)
            resp = self.client.get(reverse('clinic:weather'))
        self.assertEqual(resp.context['data']['temp'], 12)
        self.assertContains(resp, 'Ясно')

    @override_settings(OPENWEATHER_API_KEY='realkey')
    def test_weather_http_error_and_exception(self):
        login(self.client, self.user)
        with mock.patch('clinic.views.requests.get') as get:
            get.return_value = mock.Mock(status_code=401)
            self.assertIn('401', self.client.get(reverse('clinic:weather')).context['error'])
            get.side_effect = requests.ConnectionError('нет сети')
            self.assertIn('нет сети', self.client.get(reverse('clinic:weather')).context['error'])

    @override_settings(EXCHANGERATE_API_KEY='')
    def test_exchange_demo_mode(self):
        login(self.client, self.user)
        self.assertEqual(set(self.client.get(reverse('clinic:exchange')).context['rates']), {'USD', 'EUR', 'RUB'})

    @override_settings(EXCHANGERATE_API_KEY='realkey')
    def test_exchange_real_and_errors(self):
        login(self.client, self.user)
        with mock.patch('clinic.views.requests.get') as get:
            get.return_value = mock.Mock(status_code=200, json=lambda: {
                'conversion_rates': {'USD': 0.3, 'EUR': 0.28, 'RUB': 27.0, 'PLN': 1.2}})
            self.assertEqual(self.client.get(reverse('clinic:exchange')).context['rates']['EUR'], 0.28)
            get.return_value = mock.Mock(status_code=500)
            self.assertIn('500', self.client.get(reverse('clinic:exchange')).context['error'])
            get.side_effect = requests.Timeout('timeout')
            self.assertIn('timeout', self.client.get(reverse('clinic:exchange')).context['error'])

    def test_async_page_has_no_css(self):
        resp = self.client.get(reverse('clinic:async_demo'))
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, 'bootstrap')
        self.assertNotContains(resp, '<style')
        self.assertContains(resp, 'asyncio.gather')
