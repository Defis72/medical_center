import asyncio
import datetime
import logging
from collections import OrderedDict
from statistics import mean, median, multimode

import requests
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Count, Prefetch, Q, Sum
from django.db.models.functions import TruncMonth
from django.http import HttpResponse, JsonResponse
from django.template.loader import render_to_string
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views import View
from django.views.generic import ListView, DetailView, UpdateView, DeleteView

from .forms import AppointmentForm, ReviewForm, ServiceFilterForm, DoctorFilterForm
from .search import search_filter
from .models import (Service, ServiceCategory, Doctor, Patient, Appointment,
                     PromoCode, Review, NewsArticle, Banner, Partner, Order)

logger = logging.getLogger('clinic')

PAID_STATUS = 'completed'          # «продажа» = состоявшийся приём
ACTIVE_STATUSES = ['scheduled', 'completed', 'no_show']


class HomeView(View):
    def get(self, request):
        context = {
            'services_count': Service.objects.filter(is_active=True).count(),
            'doctors_count': Doctor.objects.filter(is_active=True).count(),
            'latest_article': NewsArticle.objects.filter(is_active=True).first(),
            'news': NewsArticle.objects.filter(is_active=True)[:3],
            'reviews': Review.objects.filter(is_approved=True).select_related('author')[:3],
            'banners': Banner.objects.filter(is_active=True),
            'partners': Partner.objects.filter(is_active=True),
            'categories': ServiceCategory.objects.prefetch_related(
                Prefetch('services', queryset=Service.objects.filter(is_active=True))),
        }
        return render(request, 'clinic/home.html', context)


class ServiceListView(View):
    def get(self, request):
        form = ServiceFilterForm(request.GET)
        services = Service.objects.filter(is_active=True).select_related('category')
        categories = ServiceCategory.objects.all()

        if form.is_valid():
            cd = form.cleaned_data
            if cd.get('category'):
                services = services.filter(category_id=cd['category'])
            if cd.get('min_price') is not None:
                services = services.filter(price__gte=cd['min_price'])
            if cd.get('max_price') is not None:
                services = services.filter(price__lte=cd['max_price'])
            if cd.get('max_duration') is not None:
                services = services.filter(duration_minutes__lte=cd['max_duration'])
            services = search_filter(services, cd.get('search'),
                                     ['name', 'description', 'category__name'])
            if cd.get('sort'):
                services = services.order_by(cd['sort'], 'name')

        return render(request, 'clinic/service_list.html', {
            'services': services,
            'categories': categories,
            'form': form,
            'selected_category': request.GET.get('category', ''),
        })


class ServiceDetailView(DetailView):
    model = Service
    template_name = 'clinic/service_detail.html'
    context_object_name = 'service'


class DoctorListView(ListView):
    model = Doctor
    template_name = 'clinic/doctor_list.html'
    context_object_name = 'doctors'

    def get_queryset(self):
        qs = (Doctor.objects.filter(is_active=True)
              .select_related('department', 'user').prefetch_related('specializations'))
        self.form = DoctorFilterForm(self.request.GET)
        if self.form.is_valid():
            cd = self.form.cleaned_data
            if cd.get('search'):
                qs = search_filter(qs, cd['search'],
                                   ['user__first_name', 'user__last_name', 'department__name',
                                    'specializations__name', 'bio']).distinct()
            if cd.get('department'):
                qs = qs.filter(department_id=cd['department'])
            if cd.get('sort'):
                qs = qs.order_by(cd['sort'])
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form'] = self.form
        return ctx


class DoctorDetailView(DetailView):
    model = Doctor
    template_name = 'clinic/doctor_detail.html'
    context_object_name = 'doctor'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['schedules'] = self.object.schedules.all().order_by('weekday')
        ctx['reviews'] = self.object.reviews.filter(is_approved=True)
        return ctx


class ClientCabinetView(LoginRequiredMixin, View):
    def get(self, request):
        try:
            patient = request.user.patient_profile
        except Patient.DoesNotExist:
            messages.warning(request, 'Профиль пациента не найден.')
            return redirect('/')

        now = timezone.now()
        appointments = (patient.appointments.select_related('doctor__user')
                        .prefetch_related('services').order_by('appointment_date'))
        context = {
            'patient': patient,
            'appointments': appointments,
            'promos': [p for p in PromoCode.objects.all() if p.is_currently_valid()],
            'upcoming': appointments.filter(status='scheduled', appointment_date__gte=now),
            'past': appointments.filter(Q(status='completed') | Q(appointment_date__lt=now)),
            'orders': Order.objects.filter(user=request.user).prefetch_related('items'),
            'total_spent': sum(a.get_total_cost() for a in appointments if a.status == PAID_STATUS),
        }
        return render(request, 'clinic/client_cabinet.html', context)


class AppointmentCreateView(LoginRequiredMixin, View):
    def get(self, request):
        form = AppointmentForm(user=request.user)
        return render(request, 'clinic/appointment_form.html', {'form': form})

    def post(self, request):
        form = AppointmentForm(request.POST, user=request.user)
        if form.is_valid():
            try:
                patient = request.user.patient_profile
            except Patient.DoesNotExist:
                messages.error(request, 'Профиль пациента не найден.')
                return redirect('/')

            appointment = form.save(commit=False)
            appointment.patient = patient
            appointment.save()
            form.save_m2m()

            patient.doctors.add(appointment.doctor)
            logger.info('Новая запись: %s -> %s %s', patient, appointment.doctor, appointment.appointment_date)
            messages.success(request, 'Запись успешно создана!')
            return redirect('clinic:client_cabinet')
        return render(request, 'clinic/appointment_form.html', {'form': form})


class AppointmentCancelView(LoginRequiredMixin, View):
    def post(self, request, pk):
        try:
            patient = request.user.patient_profile
            appointment = get_object_or_404(Appointment, pk=pk, patient=patient)
            appointment.status = 'cancelled'
            appointment.save()
            logger.info('Отменена запись %s', pk)
            messages.success(request, 'Запись отменена.')
        except Patient.DoesNotExist:
            messages.error(request, 'Профиль пациента не найден.')
        return redirect('clinic:client_cabinet')


class DoctorCabinetView(LoginRequiredMixin, UserPassesTestMixin, View):
    def test_func(self):
        return hasattr(self.request.user, 'doctor_profile')

    def get(self, request):
        doctor = request.user.doctor_profile

        today = timezone.localdate()
        appointments = (doctor.appointments.select_related('patient__user')
                        .prefetch_related('services').order_by('appointment_date'))
        today_appointments = appointments.filter(appointment_date__date=today)

        patients_data = []
        for patient in doctor.patients.select_related('user'):
            total = patient.appointments.filter(doctor=doctor).aggregate(
                total=Sum('services__price'))['total'] or 0
            patients_data.append({'patient': patient, 'total': total})

        context = {
            'doctor': doctor,
            'schedules': doctor.schedules.order_by('weekday'),
            'appointments': appointments.filter(status='scheduled'),
            'today_appointments': today_appointments,
            'patients_data': patients_data,
            'total_income': sum(item['total'] for item in patients_data),
        }
        return render(request, 'clinic/doctor_cabinet.html', context)


class PatientDetailView(LoginRequiredMixin, UserPassesTestMixin, DetailView):
    model = Patient
    template_name = 'clinic/patient_detail.html'
    context_object_name = 'patient'

    def test_func(self):
        return hasattr(self.request.user, 'doctor_profile') or self.request.user.is_superuser

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['diagnoses'] = self.object.diagnoses.all()
        ctx['appointments'] = self.object.appointments.select_related('doctor__user').prefetch_related('services')
        return ctx


def _money(value):
    return round(float(value or 0), 2)


class StatisticsView(LoginRequiredMixin, UserPassesTestMixin, View):
    """Статистика для владельца (superuser)."""

    def test_func(self):
        return self.request.user.is_superuser

    def get(self, request):
        # --- Продажи = состоявшиеся приёмы, сумма = стоимость их услуг
        sales = [float(a.get_total_cost()) for a in
                 Appointment.objects.filter(status=PAID_STATUS).prefetch_related('services')]
        sales_stats = None
        if sales:
            modes = multimode(sales)
            sales_stats = {
                'count': len(sales),
                'total': _money(sum(sales)),
                'mean': _money(mean(sales)),
                'median': _money(median(sales)),
                'mode': (', '.join(f'{_money(m):g}'.replace('.', ',') + ' руб.' for m in modes)
                         if len(modes) < len(set(sales)) else 'нет повторов'),
            }

        # --- Возраст клиентов
        ages = [a for a in (p.get_age() for p in Patient.objects.select_related('user__profile')) if a is not None]
        age_stats = {'mean': round(mean(ages), 1), 'median': median(ages),
                     'min': min(ages), 'max': max(ages)} if ages else None

        # --- Клиенты по алфавиту + сумма
        clients = (Patient.objects.select_related('user')
                   .annotate(total=Sum('appointments__services__price',
                                       filter=Q(appointments__status=PAID_STATUS)),
                             visits=Count('appointments', filter=Q(appointments__status=PAID_STATUS),
                                          distinct=True))
                   .order_by('user__last_name', 'user__first_name'))

        # --- Категории услуг: популярность и доход
        categories = list(ServiceCategory.objects.annotate(
            orders=Count('services__appointments',
                         filter=Q(services__appointments__status__in=ACTIVE_STATUSES)),
            revenue=Sum('services__price', filter=Q(services__appointments__status=PAID_STATUS)),
        ).order_by('name'))
        most_popular = max(categories, key=lambda c: c.orders, default=None)
        most_profitable = max(categories, key=lambda c: c.revenue or 0, default=None)
        if most_popular and most_popular.orders == 0:
            most_popular = None
        if most_profitable and not most_profitable.revenue:
            most_profitable = None

        # --- Данные для диаграмм
        status_labels = dict(Appointment.STATUS_CHOICES)
        status_rows = Appointment.objects.values('status').annotate(count=Count('id')).order_by('status')

        doctor_revenue = []
        for doctor in Doctor.objects.filter(is_active=True):
            revenue = Appointment.objects.filter(doctor=doctor, status=PAID_STATUS).aggregate(
                total=Sum('services__price'))['total'] or 0
            if revenue > 0:
                doctor_revenue.append({'doctor': doctor.get_full_name(), 'revenue': _money(revenue)})

        monthly_rows = (Appointment.objects.annotate(month=TruncMonth('appointment_date'))
                        .values('month').annotate(count=Count('id')).order_by('month'))

        chart_data = {
            'status': {'labels': [status_labels.get(r['status'], r['status']) for r in status_rows],
                       'values': [r['count'] for r in status_rows]},
            'doctors': {'labels': [d['doctor'] for d in doctor_revenue],
                        'values': [d['revenue'] for d in doctor_revenue]},
            'categories': {'labels': [c.name for c in categories],
                           'values': [_money(c.revenue) for c in categories]},
            'monthly': {'labels': [r['month'].strftime('%m/%Y') for r in monthly_rows if r['month']],
                        'values': [r['count'] for r in monthly_rows if r['month']]},
        }

        context = {
            'sales_stats': sales_stats,
            'age_stats': age_stats,
            'clients': clients,
            'categories': categories,
            'most_popular': most_popular,
            'most_profitable': most_profitable,
            'chart_data': chart_data,
            'total_appointments': Appointment.objects.count(),
            'total_patients': Patient.objects.count(),
            'total_doctors': Doctor.objects.filter(is_active=True).count(),
        }
        return render(request, 'clinic/statistics.html', context)


class AppointmentListAdminView(LoginRequiredMixin, UserPassesTestMixin, View):
    """Записи по возрастанию дат с группировкой по пациентам + отчёты по врачам."""

    def test_func(self):
        return self.request.user.is_superuser

    @staticmethod
    def _int_or_none(value):
        return int(value) if value and value.isdigit() else None

    def get(self, request):
        date_from = parse_date(request.GET.get('date_from', '') or '')
        date_to = parse_date(request.GET.get('date_to', '') or '')
        patient_id = self._int_or_none(request.GET.get('patient_id'))
        doctor_id = self._int_or_none(request.GET.get('doctor_id'))

        period = Appointment.objects.all()
        if date_from:
            period = period.filter(appointment_date__date__gte=date_from)
        if date_to:
            period = period.filter(appointment_date__date__lte=date_to)

        appointments = period
        if patient_id:
            appointments = appointments.filter(patient_id=patient_id)
        if doctor_id:
            appointments = appointments.filter(doctor_id=doctor_id)
        appointments = (appointments.select_related('patient__user', 'doctor__user')
                        .prefetch_related('services').order_by('appointment_date'))
        appointments_list = list(appointments)

        grouped = OrderedDict()
        for a in appointments_list:
            grouped.setdefault(str(a.patient), []).append(a)

        # Стоимость посещений пациента за период с группировкой по врачам
        patient_doctor_costs, patient_total = [], 0
        if patient_id:
            get_object_or_404(Patient, pk=patient_id)
            patient_doctor_costs = list(
                period.filter(patient_id=patient_id).order_by()
                .values('doctor__user__last_name', 'doctor__user__first_name')
                .annotate(total=Sum('services__price'))
                .order_by('doctor__user__last_name'))
            patient_total = sum(r['total'] or 0 for r in patient_doctor_costs)

        # Пациенты врача на выбранную дату/период и все пациенты врача
        selected_doctor_obj, doctor_period_patients, doctor_all_patients = None, [], []
        if doctor_id:
            selected_doctor_obj = get_object_or_404(Doctor, pk=doctor_id)
            doctor_period_patients = list(Patient.objects.filter(
                pk__in=period.filter(doctor_id=doctor_id).values('patient_id')
            ).select_related('user'))
            doctor_all_patients = list(selected_doctor_obj.patients.select_related('user'))

        context = {
            'grouped': grouped,
            'appointments': appointments_list,
            'patients': Patient.objects.select_related('user'),
            'doctors': Doctor.objects.select_related('user'),
            'patient_doctor_costs': patient_doctor_costs,
            'patient_total': patient_total,
            'selected_doctor_obj': selected_doctor_obj,
            'doctor_period_patients': doctor_period_patients,
            'doctor_all_patients': doctor_all_patients,
            'date_from': date_from.isoformat() if date_from else '',
            'date_to': date_to.isoformat() if date_to else '',
            'selected_patient': str(patient_id or ''),
            'selected_doctor': str(doctor_id or ''),
        }
        return render(request, 'clinic/admin_appointment_list.html', context)


class AppointmentUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Appointment
    fields = ['doctor', 'services', 'appointment_date', 'status', 'notes']
    template_name = 'clinic/appointment_form.html'
    success_url = reverse_lazy('clinic:admin_appointments')

    def test_func(self):
        return self.request.user.is_superuser

    def get_form(self, form_class=None):
        from django import forms
        form = super().get_form(form_class)
        form.fields['appointment_date'].widget = forms.DateTimeInput(
            attrs={'type': 'datetime-local', 'class': 'form-control'},
            format='%Y-%m-%dT%H:%M'
        )
        form.fields['appointment_date'].input_formats = ['%Y-%m-%dT%H:%M']
        return form


class AppointmentDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Appointment
    template_name = 'clinic/appointment_confirm_delete.html'
    success_url = reverse_lazy('clinic:admin_appointments')

    def test_func(self):
        return self.request.user.is_superuser


class PromoListView(View):
    """Промокоды: действующие и архив."""

    def get(self, request):
        promos = list(PromoCode.objects.all())
        active = [p for p in promos if p.is_currently_valid()]
        archive = [p for p in promos if not p.is_currently_valid()]
        return render(request, 'clinic/promo_list.html', {'active': active, 'archive': archive})


class ReviewListView(View):
    def get(self, request):
        reviews = Review.objects.filter(is_approved=True).select_related('author', 'doctor__user')
        sort = request.GET.get('sort', '-created_at')
        if sort in ('-created_at', 'created_at', '-rating', 'rating'):
            reviews = reviews.order_by(sort)
        return render(request, 'clinic/review_list.html', {'reviews': reviews, 'sort': sort})


class ReviewCreateView(LoginRequiredMixin, View):
    def get(self, request):
        form = ReviewForm()
        return render(request, 'clinic/review_form.html', {'form': form})

    def post(self, request):
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.author = request.user
            review.save()
            logger.info('Новый отзыв от %s', request.user)
            messages.success(request, 'Спасибо за отзыв! Он будет опубликован после проверки.')
            return redirect('clinic:reviews')
        return render(request, 'clinic/review_form.html', {'form': form})


# ---------------------------------------------------------------- API (только для авторизованных)

class WeatherAPIView(LoginRequiredMixin, View):
    """Сторонний API: погода (OpenWeatherMap)."""

    def get(self, request):
        city = request.GET.get('city', 'Minsk')
        api_key = settings.OPENWEATHER_API_KEY
        data, error = {}, None

        if api_key and api_key != 'your_openweather_api_key_here':
            try:
                resp = requests.get(
                    'https://api.openweathermap.org/data/2.5/weather',
                    params={'q': city, 'appid': api_key, 'units': 'metric', 'lang': 'ru'},
                    timeout=5)
                if resp.status_code == 200:
                    raw = resp.json()
                    data = {
                        'city': raw['name'],
                        'temp': round(raw['main']['temp']),
                        'feels_like': round(raw['main']['feels_like']),
                        'description': raw['weather'][0]['description'],
                        'humidity': raw['main']['humidity'],
                        'wind': raw['wind']['speed'],
                    }
                else:
                    error = f'Ошибка API: {resp.status_code}'
                    logger.warning('Weather API вернул %s', resp.status_code)
            except Exception as e:
                error = str(e)
                logger.exception('Weather API error')
        else:
            data = {'city': city, 'temp': 18, 'feels_like': 16,
                    'description': 'облачно (демо-режим: ключ API не задан)',
                    'humidity': 65, 'wind': 3.5}

        return render(request, 'clinic/weather.html', {'data': data, 'city': city, 'error': error})


class ExchangeAPIView(LoginRequiredMixin, View):
    """Сторонний API: курсы валют (ExchangeRate-API)."""

    def get(self, request):
        api_key = settings.EXCHANGERATE_API_KEY
        rates, error = {}, None

        if api_key and api_key != 'your_exchangerate_api_key_here':
            try:
                resp = requests.get(f'https://v6.exchangerate-api.com/v6/{api_key}/latest/BYN', timeout=5)
                if resp.status_code == 200:
                    all_rates = resp.json().get('conversion_rates', {})
                    rates = {k: all_rates[k] for k in ['USD', 'EUR', 'RUB'] if k in all_rates}
                else:
                    error = f'Ошибка API: {resp.status_code}'
                    logger.warning('Exchange API вернул %s', resp.status_code)
            except Exception as e:
                error = str(e)
                logger.exception('Exchange API error')
        else:
            rates = {'USD': 0.31, 'EUR': 0.29, 'RUB': 28.5}

        return render(request, 'clinic/exchange.html', {'rates': rates, 'error': error})


class ServiceJSONAPIView(View):
    """Собственный JSON API проекта: 401 для неавторизованных запросов."""

    def get(self, request):
        if not request.user.is_authenticated:
            logger.warning('Неавторизованный запрос к API: %s', request.path)
            return JsonResponse({'detail': 'Authentication required'}, status=401)
        data = [{'id': s.pk, 'name': s.name, 'category': s.category.name,
                 'price': str(s.price), 'duration_minutes': s.duration_minutes}
                for s in Service.objects.filter(is_active=True).select_related('category')]
        return JsonResponse({'count': len(data), 'results': data})


def html_demo_view(request):
    """Справочная страница: примеры HTML-элементов, форм, таблиц и медиа (лабораторная по вёрстке)."""
    from . import lorem
    today = timezone.localdate()
    try:
        adult_limit = today.replace(year=today.year - 18)
    except ValueError:      # 29 февраля
        adult_limit = today.replace(year=today.year - 18, day=28)
    submitted = None
    if request.GET.get('demo_form'):
        submitted = [(k, ', '.join(request.GET.getlist(k))) for k in request.GET if k != 'demo_form']
    return render(request, 'clinic/html_demo.html', {
        'today': today,
        'adult_limit': adult_limit,
        'lorem_title': lorem.title(7),
        'lorem_paragraphs': lorem.paragraphs(2, seed=11),
        'lorem_items': [lorem.title(30 + i, 2) for i in range(4)],
        'submitted': submitted,
    })


async def async_demo_view(request):
    """Демонстрация asyncio (страница без CSS-оформления)."""
    results = []

    async def job(name, delay):
        await asyncio.sleep(delay)
        results.append(f'{name}: выполнена за {delay} с')
        return name

    started = datetime.datetime.now()
    await asyncio.gather(job('Задача 1 (проверка БД)', 0.3),
                         job('Задача 2 (загрузка данных)', 0.2),
                         job('Задача 3 (уведомления)', 0.1))
    elapsed = (datetime.datetime.now() - started).total_seconds()
    # без request: контекстные процессоры обращаются к БД, а в async-контексте это запрещено
    html = render_to_string('clinic/async_demo.html', {
        'results': results,
        'elapsed': round(elapsed, 2),
        'sequential': 0.6,
    })
    return HttpResponse(html)
