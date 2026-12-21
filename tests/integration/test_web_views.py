"""Интеграционные тесты HTTP-слоя: URL → представление → форма → ORM → шаблон."""
import datetime
import time

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from clinic.factories import make_category, make_service
from clinic.models import Patient, Review, UserProfile

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


# ------------------------------------------------------------------ разграничение доступа по ролям

@pytest.mark.parametrize('url_name, role, expected', [
    ('clinic:home', 'guest', 200),
    ('clinic:service_list', 'guest', 200),
    ('clinic:doctor_list', 'guest', 200),
    ('clinic:client_cabinet', 'guest', 302),
    ('clinic:client_cabinet', 'patient', 200),
    ('clinic:appointment_create', 'guest', 302),
    ('clinic:cart', 'guest', 302),
    ('clinic:cart', 'patient', 200),
    ('clinic:doctor_cabinet', 'patient', 403),
    ('clinic:doctor_cabinet', 'doctor', 200),
    ('clinic:statistics', 'guest', 302),
    ('clinic:statistics', 'patient', 403),
    ('clinic:statistics', 'doctor', 403),
    ('clinic:statistics', 'admin', 200),
    ('clinic:admin_appointments', 'doctor', 403),
    ('clinic:admin_appointments', 'admin', 200),
    ('clinic:api_services', 'guest', 401),
    ('clinic:api_services', 'patient', 200),
    ('accounts:profile', 'guest', 302),
    ('accounts:profile', 'doctor', 200),
])
def test_access_control_by_role(client_for, url_name, role, expected):
    # Arrange
    client = client_for(role)
    # Act
    resp = client.get(reverse(url_name))
    # Assert
    assert resp.status_code == expected
    if expected == 302:
        assert resp.url.startswith('/accounts/login/')


def test_patient_detail_open_for_doctor_only(client_for, patient):
    url = reverse('clinic:patient_detail', args=[patient.pk])
    assert client_for('doctor').get(url).status_code == 200


def test_patient_detail_forbidden_for_patient(client_for, other_patient):
    url = reverse('clinic:patient_detail', args=[other_patient.pk])
    assert client_for('patient').get(url).status_code == 403


def test_services_api_returns_only_active_services_as_json(patient_client, service):
    # Arrange
    make_service('Архивная', '1', service.category, is_active=False)
    # Act
    data = patient_client.get(reverse('clinic:api_services')).json()
    # Assert
    assert data['count'] == 1
    assert data['results'][0] == {'id': service.pk, 'name': service.name, 'category': 'Диагностика',
                                  'price': '40.00', 'duration_minutes': 30}


def test_unknown_numeric_id_gives_404_and_regex_url_rejects_letters(client, db):
    assert client.get('/services/999999/').status_code == 404
    assert client.get('/services/abc/').status_code == 404


# ------------------------------------------------------------------ каталог: поиск, фильтры, сортировка

@pytest.fixture
def catalog(db):
    diag, proc = make_category('Диагностика'), make_category('Процедуры')
    make_service('МРТ головного мозга', '150', diag, duration_minutes=60)
    make_service('Рентген', '50', diag, duration_minutes=20)
    make_service('Капельница', '25', proc, duration_minutes=90)
    make_service('Скрытая услуга', '10', proc, is_active=False)
    return {'diag': diag, 'proc': proc}


def names(client, **params):
    resp = client.get(reverse('clinic:service_list'), params)
    assert resp.status_code == 200
    return [s.name for s in resp.context['services']]


@pytest.mark.parametrize('params, expected', [
    ({}, ['МРТ головного мозга', 'Рентген', 'Капельница']),           # категория, затем название
    ({'sort': 'price'}, ['Капельница', 'Рентген', 'МРТ головного мозга']),
    ({'sort': '-price'}, ['МРТ головного мозга', 'Рентген', 'Капельница']),
    ({'sort': 'duration_minutes'}, ['Рентген', 'МРТ головного мозга', 'Капельница']),
    ({'min_price': '50'}, ['МРТ головного мозга', 'Рентген']),
    ({'max_price': '50', 'sort': 'name'}, ['Капельница', 'Рентген']),
    ({'min_price': '50', 'max_price': '50'}, ['Рентген']),           # граница: включительно
    ({'max_duration': '20'}, ['Рентген']),
    ({'search': 'мрт'}, ['МРТ головного мозга']),
    ({'search': 'ПРОЦЕД'}, ['Капельница']),
    ({'search': 'Скрытая'}, []),                                       # неактивные не видны
    ({'sort': 'hack'}, ['МРТ головного мозга', 'Рентген', 'Капельница']),  # неверная сортировка игнорируется
], ids=lambda v: str(v))
def test_catalog_filters_search_and_sorting(client, catalog, params, expected):
    assert names(client, **params) == expected


def test_catalog_filter_by_category(client, catalog):
    assert names(client, category=catalog['proc'].pk) == ['Капельница']


def test_catalog_min_greater_than_max_shows_message(client, catalog):
    resp = client.get(reverse('clinic:service_list'), {'min_price': '100', 'max_price': '10'})
    assert 'Минимальная цена больше максимальной' in resp.content.decode()


# ------------------------------------------------------------------ регистрация

VALID_REGISTRATION = {
    'username': 'new_client', 'first_name': 'Анна', 'last_name': 'Лебедева', 'email': 'anna@test.by',
    'password1': 'Str0ngPass!', 'password2': 'Str0ngPass!', 'birth_date': '1995-04-12',
    'phone': '+375 (29) 555-12-34',
}


def test_registration_creates_user_profile_patient_and_logs_in(client, db):
    # Act
    resp = client.post(reverse('accounts:register'), VALID_REGISTRATION)
    # Assert
    assert resp.status_code == 302 and resp.url == reverse('clinic:home')
    user = User.objects.get(username='new_client')
    assert user.check_password('Str0ngPass!')
    assert not user.password.startswith('Str0ng')              # хранится хэш, не открытый текст
    assert UserProfile.objects.get(user=user).role == 'client'
    assert Patient.objects.filter(user=user).exists()
    assert client.get(reverse('clinic:client_cabinet')).status_code == 200


def eighteen_years_ago(days_offset=0):
    today = datetime.date.today()
    try:
        d = today.replace(year=today.year - 18)
    except ValueError:
        d = today.replace(year=today.year - 18, day=28)
    return (d + datetime.timedelta(days=days_offset)).isoformat()


@pytest.mark.parametrize('changes, field', [
    ({'birth_date': eighteen_years_ago(+1)}, 'birth_date'),      # 18 лет без одного дня
    ({'birth_date': '2099-01-01'}, 'birth_date'),
    ({'password2': 'Other123!'}, 'password2'),
    ({'password1': 'Ab1!', 'password2': 'Ab1!'}, 'password1'),    # короче 8 символов
    ({'phone': '80291234567'}, 'phone'),
    ({'email': ''}, 'email'),
    ({'email': 'not-an-email'}, 'email'),
    ({'first_name': ''}, 'first_name'),
], ids=['17-years', 'future-birth', 'pw-mismatch', 'pw-short', 'bad-phone', 'no-email',
        'bad-email', 'no-first-name'])
def test_registration_rejects_invalid_data(client, db, changes, field):
    # Arrange
    data = {**VALID_REGISTRATION, **changes}
    # Act
    resp = client.post(reverse('accounts:register'), data)
    # Assert
    assert resp.status_code == 200
    assert field in resp.context['form'].errors
    assert not User.objects.filter(username='new_client').exists()


def test_registration_accepts_exactly_18_years(client, db):
    resp = client.post(reverse('accounts:register'), {**VALID_REGISTRATION, 'birth_date': eighteen_years_ago()})
    assert resp.status_code == 302


def test_registration_rejects_duplicate_username(client, patient):
    resp = client.post(reverse('accounts:register'), {**VALID_REGISTRATION, 'username': patient.user.username})
    assert 'username' in resp.context['form'].errors


def test_profile_update_changes_user_and_profile(patient_client, patient):
    resp = patient_client.post(reverse('accounts:profile'), {
        'first_name': 'Мария', 'last_name': 'Новая', 'email': 'm@test.by',
        'phone': '+375 (33) 111-22-33', 'birth_date': '1990-01-01', 'address': 'Минск',
        'user_timezone': 'Europe/Moscow'})
    assert resp.status_code == 302
    patient.user.refresh_from_db()
    assert patient.user.last_name == 'Новая'
    assert patient.user.profile.user_timezone == 'Europe/Moscow'


# ------------------------------------------------------------------ отзывы

def test_review_is_hidden_until_approved(patient_client, doctor):
    # Act
    patient_client.post(reverse('clinic:review_create'),
                        {'doctor': doctor.pk, 'rating': 5, 'text': 'Отличный врач, всё объяснил.'})
    hidden = patient_client.get(reverse('clinic:reviews')).context['reviews']
    Review.objects.update(is_approved=True)
    shown = patient_client.get(reverse('clinic:reviews')).context['reviews']
    # Assert
    assert len(hidden) == 0 and len(shown) == 1


@pytest.mark.parametrize('text', ['', 'коротко', '         a'])
def test_review_text_shorter_than_10_chars_is_rejected(patient_client, text):
    resp = patient_client.post(reverse('clinic:review_create'), {'rating': 4, 'text': text})
    assert resp.status_code == 200 and 'text' in resp.context['form'].errors
    assert not Review.objects.exists()


# ------------------------------------------------------------------ нефункциональные: CSRF, скорость

def test_post_forms_are_protected_by_csrf(patient, service):
    # Arrange: клиент, который проверяет CSRF как настоящий браузер
    csrf_client = Client(enforce_csrf_checks=True)
    csrf_client.force_login(patient.user)
    # Act
    resp = csrf_client.post(reverse('clinic:cart_add', args=[service.pk]))
    # Assert
    assert resp.status_code == 403


@pytest.mark.parametrize('url_name', ['clinic:home', 'clinic:service_list', 'clinic:doctor_list'])
def test_public_pages_respond_within_one_second(client, catalog, url_name):
    client.get(reverse(url_name))                       # прогрев
    durations = []
    for _ in range(10):
        started = time.perf_counter()
        assert client.get(reverse(url_name)).status_code == 200
        durations.append(time.perf_counter() - started)
    assert sorted(durations)[8] < 1.0                   # 90-й перцентиль < 1 с


# ------------------------------------------------------------------ информационные страницы (данные из БД)

@pytest.mark.parametrize('url_name', ['pages:about', 'pages:news', 'pages:glossary', 'pages:contacts',
                                      'pages:privacy', 'pages:vacancies', 'clinic:promo_list',
                                      'clinic:reviews', 'clinic:html_demo', 'clinic:async_demo'])
def test_public_information_pages_open_for_guest(client, db, url_name):
    assert client.get(reverse(url_name)).status_code == 200


def test_news_detail_shows_only_active_article(client, db):
    from clinic.models import NewsArticle
    shown = NewsArticle.objects.create(title='Открыт кабинет МРТ', content='Текст', summary='Кратко')
    hidden = NewsArticle.objects.create(title='Черновик', content='Текст', is_active=False)
    assert client.get(reverse('pages:news_detail', args=[shown.pk])).status_code == 200
    assert client.get(reverse('pages:news_detail', args=[hidden.pk])).status_code == 404


@pytest.mark.parametrize('sort, first_rating', [('-rating', 5), ('rating', 2), ('evil', 5)])
def test_reviews_sorting(client, patient, sort, first_rating):
    for rating in (2, 5):
        Review.objects.create(author=patient.user, rating=rating, text='Нормальный отзыв', is_approved=True)
    reviews = client.get(reverse('clinic:reviews'), {'sort': sort}).context['reviews']
    assert reviews[0].rating == first_rating


# ------------------------------------------------------------------ NFR-08: клиентская валидация HTML5

@pytest.mark.parametrize('url_name, fragments', [
    ('accounts:register', ['required', 'pattern="\\+375', 'type="date"', 'max="', 'minlength="8"']),
    ('clinic:appointment_create', ['type="datetime-local"', 'min="', 'required']),
    ('clinic:review_create', ['minlength="10"', 'required']),
])
def test_forms_have_html5_constraints(client_for, url_name, fragments):
    client = client_for('guest' if url_name == 'accounts:register' else 'patient')
    html = client.get(reverse(url_name)).content.decode()
    for fragment in fragments:
        assert fragment in html
