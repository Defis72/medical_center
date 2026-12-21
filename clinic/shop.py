"""Логика корзины: подсчёт суммы, промокод, оформление заказа."""
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction

from .models import CartItem, Order, OrderItem, PromoCode

PROMO_SESSION_KEY = 'cart_promo'
CENT = Decimal('0.01')


@dataclass
class CartSummary:
    items: list = field(default_factory=list)
    subtotal: Decimal = Decimal('0')
    promo: PromoCode = None
    discount: Decimal = Decimal('0')
    total: Decimal = Decimal('0')

    @property
    def count(self):
        return sum(i.quantity for i in self.items)


def find_valid_promo(code):
    """Возвращает действующий промокод по строке или None (регистр не важен)."""
    code = (code or '').strip()
    if not code:
        return None
    promo = PromoCode.objects.filter(code__iexact=code).first()
    return promo if promo and promo.is_currently_valid() else None


def cart_summary(user, promo_code=''):
    items = list(CartItem.objects.filter(user=user).select_related('service__category'))
    subtotal = sum((i.line_total for i in items), Decimal('0'))
    promo = find_valid_promo(promo_code) if items else None
    discount = Decimal('0')
    if promo:
        discount = (subtotal * promo.discount_percent / 100).quantize(CENT, ROUND_HALF_UP)
    return CartSummary(items, subtotal, promo, discount, subtotal - discount)


@transaction.atomic
def create_order(user, promo_code=''):
    """Превращает корзину в оплаченный заказ и очищает корзину. Возвращает Order или None."""
    summary = cart_summary(user, promo_code)
    if not summary.items:
        return None
    order = Order.objects.create(
        user=user,
        promo_code=summary.promo.code if summary.promo else '',
        discount_percent=summary.promo.discount_percent if summary.promo else 0,
        subtotal=summary.subtotal,
        total=summary.total,
    )
    OrderItem.objects.bulk_create([
        OrderItem(order=order, service=i.service, service_name=i.service.name,
                  price=i.service.price, quantity=i.quantity)
        for i in summary.items
    ])
    CartItem.objects.filter(user=user).delete()
    return order
