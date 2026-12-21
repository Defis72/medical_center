"""Корзина, оплата и заказы."""
import logging

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from .forms import PaymentForm, PromoApplyForm
from .models import CartItem, Order, Service
from .shop import PROMO_SESSION_KEY, cart_summary, create_order, find_valid_promo

logger = logging.getLogger('clinic')


class CartView(LoginRequiredMixin, View):
    """Страница корзины: список, «+/−», «Удалить», промокод, «Оплатить»."""

    def get(self, request):
        summary = cart_summary(request.user, request.session.get(PROMO_SESSION_KEY, ''))
        return render(request, 'clinic/cart.html', {
            'summary': summary,
            'promo_form': PromoApplyForm(initial={'code': request.session.get(PROMO_SESSION_KEY, '')}),
        })


class CartAddView(LoginRequiredMixin, View):
    def post(self, request, pk):
        service = get_object_or_404(Service, pk=pk, is_active=True)
        item, created = CartItem.objects.get_or_create(user=request.user, service=service)
        if not created:
            if item.quantity >= CartItem.MAX_QUANTITY:
                messages.warning(request, f'Максимум {CartItem.MAX_QUANTITY} шт. одной услуги.')
                return redirect('clinic:cart')
            item.quantity = F('quantity') + 1
            item.save(update_fields=['quantity'])
        logger.info('Корзина %s: добавлена услуга %s', request.user, service.pk)
        messages.success(request, f'«{service.name}» добавлена в корзину.')
        return redirect('clinic:cart')


class CartUpdateView(LoginRequiredMixin, View):
    """Увеличить / уменьшить количество (action = inc | dec)."""

    def post(self, request, pk):
        item = get_object_or_404(CartItem, pk=pk, user=request.user)
        action = request.POST.get('action')
        if action == 'inc' and item.quantity < CartItem.MAX_QUANTITY:
            item.quantity += 1
            item.save(update_fields=['quantity'])
        elif action == 'dec' and item.quantity > 1:
            item.quantity -= 1
            item.save(update_fields=['quantity'])
        elif action == 'inc':
            messages.warning(request, f'Максимум {CartItem.MAX_QUANTITY} шт. одной услуги.')
        return redirect('clinic:cart')


class CartRemoveView(LoginRequiredMixin, View):
    def post(self, request, pk):
        item = get_object_or_404(CartItem, pk=pk, user=request.user)
        name = item.service.name
        item.delete()
        messages.info(request, f'«{name}» удалена из корзины.')
        return redirect('clinic:cart')


class CartPromoView(LoginRequiredMixin, View):
    def post(self, request):
        code = (request.POST.get('code') or '').strip()
        if not code:
            request.session.pop(PROMO_SESSION_KEY, None)
            messages.info(request, 'Промокод сброшен.')
        elif find_valid_promo(code):
            request.session[PROMO_SESSION_KEY] = code
            messages.success(request, f'Промокод {code.upper()} применён.')
        else:
            request.session.pop(PROMO_SESSION_KEY, None)
            messages.error(request, 'Промокод недействителен или срок его действия истёк.')
        return redirect('clinic:cart')


class CheckoutView(LoginRequiredMixin, View):
    """Страница оплаты (имитация, данные карты не сохраняются)."""

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            promo = request.session.get(PROMO_SESSION_KEY, '')
            self.summary = cart_summary(request.user, promo)
            if not self.summary.items:
                messages.warning(request, 'Корзина пуста.')
                return redirect('clinic:cart')
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        return render(request, 'clinic/checkout.html', {'summary': self.summary, 'form': PaymentForm()})

    def post(self, request):
        form = PaymentForm(request.POST)
        if not form.is_valid():
            return render(request, 'clinic/checkout.html', {'summary': self.summary, 'form': form})
        order = create_order(request.user, request.session.get(PROMO_SESSION_KEY, ''))
        request.session.pop(PROMO_SESSION_KEY, None)
        logger.info('Оплачен заказ %s пользователя %s на сумму %s', order.pk, request.user, order.total)
        messages.success(request, f'Оплата прошла успешно. Заказ №{order.pk} оформлен.')
        return redirect('clinic:order_detail', pk=order.pk)


class OrderDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        order = get_object_or_404(Order.objects.prefetch_related('items'), pk=pk)
        if order.user_id != request.user.pk and not request.user.is_superuser:
            raise PermissionDenied
        return render(request, 'clinic/order_detail.html', {'order': order})
