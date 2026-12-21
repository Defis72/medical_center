"""Тесты корзины, оплаты, заказов, главной страницы и демо-данных."""
import datetime
import tempfile
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from clinic.factories import make_doctor, make_patient, make_service
from clinic.forms import luhn_valid
from clinic.models import (Banner, CartItem, CompanyInfo, Order, Partner,
                           PromoCode)
from clinic.shop import cart_summary, create_order, find_valid_promo

CARD = {'card_holder': 'IVAN PETROV', 'card_number': '4242 4242 4242 4242',
        'expiry': '12/99', 'cvc': '123'}


class ShopBase(TestCase):
    def setUp(self):
        self.patient = make_patient('buyer')
        self.user = self.patient.user
        self.s1 = make_service('УЗИ', '40.00')
        self.s2 = make_service('ЭКГ', '20.00')
        self.client.login(username='buyer', password='pass12345')

    def add(self, service):
        return self.client.post(reverse('clinic:cart_add', args=[service.pk]))


class CartTests(ShopBase):
    def test_guest_redirected(self):
        self.client.logout()
        for name, args in [('cart', []), ('checkout', []), ('cart_add', [self.s1.pk])]:
            r = self.client.get(reverse(f'clinic:{name}', args=args))
            self.assertEqual(r.status_code, 302)
            self.assertIn('/accounts/login/', r.url)

    def test_add_increments_and_limits(self):
        self.add(self.s1)
        self.add(self.s1)
        item = CartItem.objects.get()
        self.assertEqual(item.quantity, 2)
        CartItem.objects.update(quantity=CartItem.MAX_QUANTITY)
        r = self.add(self.s1)
        self.assertRedirects(r, reverse('clinic:cart'))
        self.assertEqual(CartItem.objects.get().quantity, CartItem.MAX_QUANTITY)

    def test_add_inactive_service_404(self):
        s = make_service('Старая', '5.00', is_active=False)
        self.assertEqual(self.add(s).status_code, 404)

    def test_inc_dec_remove(self):
        self.add(self.s1)
        item = CartItem.objects.get()
        url = reverse('clinic:cart_update', args=[item.pk])
        self.client.post(url, {'action': 'inc'})
        item.refresh_from_db()
        self.assertEqual(item.quantity, 2)
        self.client.post(url, {'action': 'dec'})
        self.client.post(url, {'action': 'dec'})   # меньше 1 нельзя
        item.refresh_from_db()
        self.assertEqual(item.quantity, 1)
        CartItem.objects.update(quantity=CartItem.MAX_QUANTITY)
        self.client.post(url, {'action': 'inc'})
        item.refresh_from_db()
        self.assertEqual(item.quantity, CartItem.MAX_QUANTITY)
        self.client.post(reverse('clinic:cart_remove', args=[item.pk]))
        self.assertFalse(CartItem.objects.exists())

    def test_foreign_item_not_accessible(self):
        other = make_patient('other')
        item = CartItem.objects.create(user=other.user, service=self.s1)
        for name in ('cart_update', 'cart_remove'):
            r = self.client.post(reverse(f'clinic:{name}', args=[item.pk]), {'action': 'inc'})
            self.assertEqual(r.status_code, 404)

    def test_cart_page_shows_totals(self):
        self.add(self.s1)
        self.add(self.s2)
        r = self.client.get(reverse('clinic:cart'))
        self.assertContains(r, 'УЗИ')
        self.assertContains(r, 'Оплатить')
        self.assertEqual(r.context['summary'].subtotal, Decimal('60.00'))
        self.assertEqual(r.context['cart_count'], 2)

    def test_empty_cart_page(self):
        r = self.client.get(reverse('clinic:cart'))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context['summary'].items, [])

    def test_promo_apply_reset_invalid(self):
        today = timezone.localdate()
        PromoCode.objects.create(code='SALE10', discount_percent=10, is_active=True,
                                 valid_from=today - datetime.timedelta(days=1),
                                 valid_to=today + datetime.timedelta(days=5))
        PromoCode.objects.create(code='OLD5', discount_percent=5, is_active=True,
                                 valid_from=today - datetime.timedelta(days=9),
                                 valid_to=today - datetime.timedelta(days=1))
        self.add(self.s1)
        url = reverse('clinic:cart_promo')
        self.client.post(url, {'code': 'sale10'})
        r = self.client.get(reverse('clinic:cart'))
        self.assertEqual(r.context['summary'].discount, Decimal('4.00'))
        self.assertEqual(r.context['summary'].total, Decimal('36.00'))
        self.client.post(url, {'code': 'OLD5'})
        self.assertIsNone(self.client.get(reverse('clinic:cart')).context['summary'].promo)
        self.client.post(url, {'code': 'SALE10'})
        self.client.post(url, {'code': ''})
        self.assertIsNone(self.client.get(reverse('clinic:cart')).context['summary'].promo)
        self.assertIsNone(find_valid_promo(''))
        self.assertIsNone(find_valid_promo('NOPE'))


class CheckoutTests(ShopBase):
    def test_empty_cart_redirects(self):
        r = self.client.get(reverse('clinic:checkout'))
        self.assertRedirects(r, reverse('clinic:cart'))

    def test_get_form(self):
        self.add(self.s1)
        r = self.client.get(reverse('clinic:checkout'))
        self.assertContains(r, 'card_number')

    def test_invalid_card_rejected(self):
        self.add(self.s1)
        for bad in [{'card_number': '4242 4242 4242 4241'}, {'card_number': '123'},
                    {'expiry': '01/20'}, {'expiry': '13/30'}, {'cvc': '12'},
                    {'card_holder': 'Иван'}]:
            r = self.client.post(reverse('clinic:checkout'), {**CARD, **bad})
            self.assertEqual(r.status_code, 200, bad)
            self.assertTrue(r.context['form'].errors, bad)
        self.assertFalse(Order.objects.exists())
        self.assertTrue(CartItem.objects.exists())

    def test_successful_payment_creates_order(self):
        today = timezone.localdate()
        PromoCode.objects.create(code='SALE10', discount_percent=10, is_active=True,
                                 valid_from=today, valid_to=today + datetime.timedelta(days=3))
        self.add(self.s1)
        self.add(self.s1)
        self.add(self.s2)
        self.client.post(reverse('clinic:cart_promo'), {'code': 'SALE10'})
        r = self.client.post(reverse('clinic:checkout'), CARD)
        order = Order.objects.get()
        self.assertRedirects(r, reverse('clinic:order_detail', args=[order.pk]))
        self.assertEqual(order.subtotal, Decimal('100.00'))
        self.assertEqual(order.total, Decimal('90.00'))
        self.assertEqual(order.discount_amount, Decimal('10.00'))
        self.assertEqual(order.items.count(), 2)
        self.assertEqual(sum(i.line_total for i in order.items.all()), Decimal('100.00'))
        self.assertFalse(CartItem.objects.exists())
        self.assertNotIn('cart_promo', self.client.session)
        page = self.client.get(reverse('clinic:order_detail', args=[order.pk]))
        self.assertContains(page, 'УЗИ')
        # номер карты нигде не сохраняется
        self.assertNotContains(page, '4242')

    def test_order_access_control(self):
        self.add(self.s1)
        self.client.post(reverse('clinic:checkout'), CARD)
        order = Order.objects.get()
        url = reverse('clinic:order_detail', args=[order.pk])
        make_patient('stranger')
        self.client.login(username='stranger', password='pass12345')
        self.assertEqual(self.client.get(url).status_code, 403)
        User.objects.create_superuser('boss', password='pass12345')
        self.client.login(username='boss', password='pass12345')
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_cabinet_shows_orders(self):
        self.add(self.s1)
        self.client.post(reverse('clinic:checkout'), CARD)
        r = self.client.get(reverse('clinic:client_cabinet'))
        self.assertContains(r, 'Мои покупки')
        self.assertContains(r, 'Заказ №')

    def test_create_order_empty_returns_none(self):
        self.assertIsNone(create_order(self.user))
        self.assertEqual(cart_summary(self.user, 'X').count, 0)


class ShopUnitTests(TestCase):
    def test_luhn(self):
        self.assertTrue(luhn_valid('4242424242424242'))
        self.assertFalse(luhn_valid('4242424242424243'))

    def test_str_methods(self):
        user = make_patient('u1').user
        s = make_service('A', '1.00')
        item = CartItem.objects.create(user=user, service=s, quantity=3)
        self.assertEqual(item.line_total, Decimal('3.00'))
        self.assertTrue(str(item))
        self.assertTrue(str(Banner(title='b')))
        self.assertTrue(str(Partner(name='p')))


class ServicePagesTests(ShopBase):
    def test_detail_has_add_to_cart(self):
        r = self.client.get(reverse('clinic:service_detail', args=[self.s1.pk]))
        self.assertContains(r, 'Добавить в корзину')

    def test_detail_guest_gets_login_link(self):
        self.client.logout()
        r = self.client.get(reverse('clinic:service_detail', args=[self.s1.pk]))
        self.assertContains(r, '/accounts/login/?next=')


class HomeAndPagesTests(TestCase):
    def test_home_blocks(self):
        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp):
            call_command('load_data', verbosity=0)
            r = self.client.get(reverse('clinic:home'))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.context['banners']), 3)
        self.assertEqual(len(r.context['partners']), 6)
        self.assertContains(r, 'Каталог услуг')
        self.assertContains(r, 'Наши партнёры')
        self.assertContains(r, 'target="_blank"')
        self.assertContains(r, 'carousel-item')
        self.assertContains(r, 'Читать далее')

    def test_home_without_data(self):
        self.assertEqual(self.client.get(reverse('clinic:home')).status_code, 200)

    def test_about_video_certificate(self):
        company = CompanyInfo.objects.create(
            name='МЦ', address='a', phone='+375 (17) 123-45-67', email='a@b.by',
            working_hours='24/7', certificate='СЕРТИФИКАТ № 1')
        r = self.client.get(reverse('pages:about'))
        self.assertContains(r, 'СЕРТИФИКАТ № 1')
        company.video_url = 'https://youtu.be/abc123?t=5'
        company.save()
        self.assertContains(self.client.get(reverse('pages:about')),
                            'youtube.com/embed/abc123')
        company.video_url = 'https://example.com/video'
        company.save()
        self.assertContains(self.client.get(reverse('pages:about')), 'example.com/video')
        company.video = 'company/promo.mp4'
        company.save()
        self.assertContains(self.client.get(reverse('pages:about')), '<video')

    def test_privacy(self):
        r = self.client.get(reverse('pages:privacy'))
        self.assertContains(r, 'врачебн')

    def test_reviews_show_login(self):
        from clinic.models import Review
        patient = make_patient('loginname', first='Мария', last='Сидорова')
        doctor = make_doctor('docx')
        Review.objects.create(author=patient.user, doctor=doctor, rating=5,
                              text='Очень хороший приём, всё понравилось', is_approved=True)
        for name in ('clinic:reviews', 'clinic:home'):
            self.assertContains(self.client.get(reverse(name)), 'loginname')


class LoadDataMediaTests(TestCase):
    def test_media_copied_and_restored(self):
        from pathlib import Path
        from clinic.models import Doctor
        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp):
            call_command('load_data', verbosity=0)
            doc = Doctor.objects.get(user__username='doc_ivanov')
            self.assertTrue(doc.photo)
            photo = Path(tmp, doc.photo.name)
            self.assertTrue(photo.exists())
            company = CompanyInfo.objects.get()
            self.assertTrue(company.logo and company.video and company.certificate)
            photo.unlink()
            call_command('load_data', verbosity=0)   # файл восстановлен
            self.assertTrue(photo.exists())
            self.assertEqual(Banner.objects.count(), 3)
            self.assertEqual(Partner.objects.count(), 6)
