"""Модульные тесты логики корзины (clinic/shop.py).

Все зависимости от ORM (PromoCode.objects, CartItem.objects, Order.objects, OrderItem.objects)
заменены моками — тесты проверяют только расчёт и порядок вызовов, БД не используется.
"""
from decimal import Decimal
from types import SimpleNamespace
from unittest import mock

import pytest

from clinic import shop

pytestmark = pytest.mark.unit


def cart_line(price, qty, name='Услуга'):
    svc = SimpleNamespace(name=name, price=Decimal(price))
    return SimpleNamespace(service=svc, quantity=qty, line_total=Decimal(price) * qty)


# ------------------------------------------------------------------ find_valid_promo

@pytest.mark.parametrize('code', ['', '   ', None])
def test_find_valid_promo_blank_code_returns_none_without_query(code):
    # Arrange
    with mock.patch.object(shop, 'PromoCode') as promo_model:
        # Act
        result = shop.find_valid_promo(code)
    # Assert
    assert result is None
    promo_model.objects.filter.assert_not_called()


@pytest.mark.parametrize('is_valid, expected_found', [(True, True), (False, False)])
def test_find_valid_promo_checks_validity_and_ignores_case(is_valid, expected_found):
    # Arrange
    promo = mock.Mock(**{'is_currently_valid.return_value': is_valid})
    with mock.patch.object(shop, 'PromoCode') as promo_model:
        promo_model.objects.filter.return_value.first.return_value = promo
        # Act
        result = shop.find_valid_promo('  autumn10 ')
    # Assert
    promo_model.objects.filter.assert_called_once_with(code__iexact='autumn10')
    assert (result is promo) is expected_found


def test_find_valid_promo_unknown_code_returns_none():
    with mock.patch.object(shop, 'PromoCode') as promo_model:
        promo_model.objects.filter.return_value.first.return_value = None
        assert shop.find_valid_promo('NOPE') is None


# ------------------------------------------------------------------ cart_summary

@pytest.mark.parametrize('lines, percent, subtotal, discount, total', [
    ([('40.00', 1)], None, '40.00', '0', '40.00'),
    ([('40.00', 2), ('25.50', 1)], None, '105.50', '0', '105.50'),
    ([('40.00', 2), ('25.50', 1)], 10, '105.50', '10.55', '94.95'),
    ([('0.05', 1)], 50, '0.05', '0.03', '0.02'),        # округление ROUND_HALF_UP
    ([('99.99', 3)], 100, '299.97', '299.97', '0.00'),  # граница 100 %
    ([('10.00', 1)], 1, '10.00', '0.10', '9.90'),       # граница 1 %
])
def test_cart_summary_calculates_subtotal_discount_total(lines, percent, subtotal, discount, total):
    # Arrange
    items = [cart_line(p, q) for p, q in lines]
    promo = mock.Mock(discount_percent=percent) if percent else None
    with mock.patch.object(shop, 'CartItem') as cart_model, \
            mock.patch.object(shop, 'find_valid_promo', return_value=promo):
        cart_model.objects.filter.return_value.select_related.return_value = items
        # Act
        summary = shop.cart_summary(user='u', promo_code='ANY')
    # Assert
    assert summary.subtotal == Decimal(subtotal)
    assert summary.discount == Decimal(discount)
    assert summary.total == Decimal(total)
    assert summary.count == sum(q for _, q in lines)


def test_cart_summary_empty_cart_does_not_look_up_promo():
    with mock.patch.object(shop, 'CartItem') as cart_model, \
            mock.patch.object(shop, 'find_valid_promo') as find_promo:
        cart_model.objects.filter.return_value.select_related.return_value = []
        summary = shop.cart_summary('u', 'AUTUMN10')
    find_promo.assert_not_called()
    assert (summary.total, summary.count, summary.promo) == (Decimal('0'), 0, None)


# ------------------------------------------------------------------ create_order
# create_order обёрнут в transaction.atomic; в модульном тесте вызываем исходную функцию
# (__wrapped__), чтобы не открывать транзакцию в БД. Атомарность проверяется интеграционным тестом.

create_order_logic = shop.create_order.__wrapped__


def test_create_order_with_empty_cart_returns_none_and_creates_nothing():
    # Arrange
    empty = shop.CartSummary()
    with mock.patch.object(shop, 'cart_summary', return_value=empty), \
            mock.patch.object(shop, 'Order') as order_model, \
            mock.patch.object(shop, 'CartItem') as cart_model:
        # Act
        result = create_order_logic('user')
    # Assert
    assert result is None
    order_model.objects.create.assert_not_called()
    cart_model.objects.filter.assert_not_called()


@pytest.mark.parametrize('promo', [None, mock.Mock(code='AUTUMN10', discount_percent=10)],
                         ids=['no-promo', 'with-promo'])
def test_create_order_saves_snapshot_of_items_and_clears_cart(promo):
    # Arrange
    items = [cart_line('40.00', 2, 'УЗИ'), cart_line('25.50', 1, 'ЭКГ')]
    summary = shop.CartSummary(items, Decimal('105.50'), promo,
                               Decimal('10.55') if promo else Decimal('0'),
                               Decimal('94.95') if promo else Decimal('105.50'))
    with mock.patch.object(shop, 'cart_summary', return_value=summary), \
            mock.patch.object(shop, 'Order') as order_model, \
            mock.patch.object(shop, 'OrderItem') as item_model, \
            mock.patch.object(shop, 'CartItem') as cart_model:
        # Act
        order = create_order_logic('user', 'AUTUMN10')
    # Assert
    assert order is order_model.objects.create.return_value
    order_model.objects.create.assert_called_once_with(
        user='user', promo_code='AUTUMN10' if promo else '',
        discount_percent=10 if promo else 0,
        subtotal=Decimal('105.50'), total=summary.total)
    created_items = item_model.objects.bulk_create.call_args.args[0]
    assert len(created_items) == 2
    assert item_model.call_args_list[0].kwargs == {
        'order': order, 'service': items[0].service, 'service_name': 'УЗИ',
        'price': Decimal('40.00'), 'quantity': 2}
    cart_model.objects.filter.assert_called_once_with(user='user')
    cart_model.objects.filter.return_value.delete.assert_called_once_with()
