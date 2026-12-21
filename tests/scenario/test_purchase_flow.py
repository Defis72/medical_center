"""Сценарные тесты покупки (диаграмма docs/diagrams/state_order.png):
корзина пуста → заполнена → скидка применена → заказ оплачен.
"""
import datetime
from decimal import Decimal

import pytest
from django.test import Client
from django.urls import reverse

from clinic.models import CartItem, Order, PromoCode
from clinic.shop import PROMO_SESSION_KEY

pytestmark = [pytest.mark.scenario, pytest.mark.django_db]

CARD = {'card_holder': 'MARIA SIDOROVA', 'card_number': '4242 4242 4242 4242',
        'expiry': '12/39', 'cvc': '123'}


@pytest.fixture
def promo(db):
    today = datetime.date.today()
    return PromoCode.objects.create(code='AUTUMN10', discount_percent=10,
                                    valid_from=today - datetime.timedelta(days=3),
                                    valid_to=today + datetime.timedelta(days=3))


def add(client, service):
    return client.post(reverse('clinic:cart_add', args=[service.pk]))


def update(client, item, action):
    return client.post(reverse('clinic:cart_update', args=[item.pk]), {'action': action})


def test_full_purchase_with_promo(patient_client, patient, service, service_b, promo, money):
    # Arrange / Act — пустая → заполненная корзина
    add(patient_client, service)
    add(patient_client, service)                  # повторное добавление увеличивает количество
    add(patient_client, service_b)
    item = CartItem.objects.get(service=service)
    update(patient_client, item, 'inc')           # 3
    update(patient_client, item, 'dec')           # 2
    # заполненная → скидка применена
    patient_client.post(reverse('clinic:cart_promo'), {'code': 'autumn10'})
    cart = patient_client.get(reverse('clinic:cart')).context['summary']
    # скидка → оплачен
    resp = patient_client.post(reverse('clinic:checkout'), CARD)

    # Assert
    assert (cart.subtotal, cart.discount, cart.total) == (money('105.50'), money('10.55'), money('94.95'))
    order = Order.objects.get()
    assert resp.status_code == 302 and resp.url == reverse('clinic:order_detail', args=[order.pk])
    assert (order.status, order.total, order.promo_code) == ('paid', money('94.95'), 'AUTUMN10')
    assert order.items.count() == 2
    assert not CartItem.objects.filter(user=patient.user).exists()
    assert PROMO_SESSION_KEY not in patient_client.session
    page = patient_client.get(resp.url)
    assert page.status_code == 200 and '94,95' in page.content.decode()


def test_purchase_without_promo(patient_client, service):
    add(patient_client, service)
    patient_client.post(reverse('clinic:checkout'), CARD)
    order = Order.objects.get()
    assert (order.subtotal, order.total, order.discount_percent) == (Decimal('40.00'), Decimal('40.00'), 0)


def test_invalid_card_keeps_cart_and_creates_no_order(patient_client, service):
    # Arrange
    add(patient_client, service)
    # Act
    resp = patient_client.post(reverse('clinic:checkout'), {**CARD, 'card_number': '4242 4242 4242 4241'})
    # Assert
    assert resp.status_code == 200
    assert 'card_number' in resp.context['form'].errors
    assert Order.objects.count() == 0
    assert CartItem.objects.count() == 1


@pytest.mark.parametrize('method', ['get', 'post'])
def test_checkout_with_empty_cart_redirects_to_cart(patient_client, method):
    resp = getattr(patient_client, method)(reverse('clinic:checkout'), CARD if method == 'post' else None)
    assert resp.status_code == 302 and resp.url == reverse('clinic:cart')
    assert Order.objects.count() == 0


@pytest.mark.parametrize('code, message', [
    ('NOPE', 'недействителен'),
    ('OLD50', 'недействителен'),
    ('', 'сброшен'),
])
def test_invalid_or_empty_promo_gives_no_discount(patient_client, service, code, message):
    # Arrange
    PromoCode.objects.create(code='OLD50', discount_percent=50, valid_from=datetime.date(2020, 1, 1),
                             valid_to=datetime.date(2020, 2, 1))
    add(patient_client, service)
    # Act
    resp = patient_client.post(reverse('clinic:cart_promo'), {'code': code}, follow=True)
    # Assert
    assert message in resp.content.decode()
    assert resp.context['summary'].discount == 0


def test_quantity_bounds_1_to_20(patient_client, service):
    # Arrange
    add(patient_client, service)
    item = CartItem.objects.get()
    # Act — нельзя уменьшить ниже 1
    update(patient_client, item, 'dec')
    item.refresh_from_db()
    low = item.quantity
    # нельзя увеличить выше 20
    CartItem.objects.filter(pk=item.pk).update(quantity=20)
    resp = update(patient_client, item, 'inc')
    add(patient_client, service)
    item.refresh_from_db()
    # Assert
    assert low == 1
    assert item.quantity == 20
    assert resp.status_code == 302


def test_remove_last_item_returns_cart_to_empty_state(patient_client, service):
    add(patient_client, service)
    patient_client.post(reverse('clinic:cart_remove', args=[CartItem.objects.get().pk]))
    assert patient_client.get(reverse('clinic:cart')).context['summary'].count == 0


def test_cannot_add_inactive_service(patient_client, service):
    service.is_active = False
    service.save()
    assert add(patient_client, service).status_code == 404
    assert not CartItem.objects.exists()


def test_cannot_change_someone_elses_cart_item(patient_client, other_patient, service):
    foreign = CartItem.objects.create(user=other_patient.user, service=service)
    assert update(patient_client, foreign, 'inc').status_code == 404
    assert patient_client.post(reverse('clinic:cart_remove', args=[foreign.pk])).status_code == 404


def test_order_is_visible_only_to_owner_and_admin(patient_client, other_patient, admin_user, service):
    # Arrange
    add(patient_client, service)
    patient_client.post(reverse('clinic:checkout'), CARD)
    url = reverse('clinic:order_detail', args=[Order.objects.get().pk])
    stranger, admin = Client(), Client()
    stranger.force_login(other_patient.user)
    admin.force_login(admin_user)
    # Act / Assert
    assert stranger.get(url).status_code == 403
    assert admin.get(url).status_code == 200


def test_card_data_is_not_stored(patient_client, service):
    add(patient_client, service)
    patient_client.post(reverse('clinic:checkout'), CARD)
    stored = ' '.join(str(v) for v in Order.objects.values().get().values())
    assert '4242' not in stored and '123' not in stored.split()


def test_booking_and_payment_are_written_to_log(book, patient_client, service, caplog):
    # Act
    with caplog.at_level('INFO', logger='clinic'):
        book()
        add(patient_client, service)
        patient_client.post(reverse('clinic:checkout'), CARD)
    # Assert
    assert 'Новая запись' in caplog.text
    assert f'Оплачен заказ {Order.objects.get().pk}' in caplog.text
