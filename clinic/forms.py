import re

from django import forms
from django.utils import timezone
from .models import Appointment, Review, Service, Department

PHONE_PATTERN = r'\+375 \(\d{2}\) \d{3}-\d{2}-\d{2}'


class AppointmentForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ['doctor', 'services', 'appointment_date', 'notes']
        widgets = {
            'appointment_date': forms.DateTimeInput(
                attrs={'type': 'datetime-local', 'class': 'form-control'},
                format='%Y-%m-%dT%H:%M'
            ),
            'notes': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'doctor': forms.Select(attrs={'class': 'form-select'}),
            'services': forms.CheckboxSelectMultiple(),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        self.fields['services'].queryset = Service.objects.filter(is_active=True)
        self.fields['appointment_date'].input_formats = ['%Y-%m-%dT%H:%M']
        # клиентская валидация: нельзя выбрать прошедшую дату
        self.fields['appointment_date'].widget.attrs['min'] = (
            timezone.localtime().strftime('%Y-%m-%dT%H:%M'))
        self.fields['appointment_date'].widget.attrs['required'] = 'required'
        self.fields['doctor'].widget.attrs['required'] = 'required'

    def clean_appointment_date(self):
        dt = self.cleaned_data.get('appointment_date')
        if dt and dt < timezone.now():
            raise forms.ValidationError('Дата записи не может быть в прошлом.')
        return dt

    def clean(self):
        cleaned = super().clean()
        doctor = cleaned.get('doctor')
        dt = cleaned.get('appointment_date')
        if doctor and dt:
            conflict = Appointment.objects.filter(
                doctor=doctor,
                appointment_date=dt,
                status='scheduled'
            )
            if self.instance.pk:
                conflict = conflict.exclude(pk=self.instance.pk)
            if conflict.exists():
                raise forms.ValidationError(
                    'На это время уже есть запись к данному врачу.'
                )
        return cleaned


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ['doctor', 'rating', 'text']
        widgets = {
            'doctor': forms.Select(attrs={'class': 'form-select'}),
            'rating': forms.Select(attrs={'class': 'form-select'}),
            'text': forms.Textarea(attrs={'rows': 4, 'class': 'form-control', 'minlength': 10,
                                           'required': 'required',
                                           'placeholder': 'Напишите ваш отзыв (не менее 10 символов)...'}),
        }

    def clean_text(self):
        text = self.cleaned_data.get('text', '').strip()
        if len(text) < 10:
            raise forms.ValidationError('Отзыв должен содержать не менее 10 символов.')
        return text


class ServiceFilterForm(forms.Form):
    SORT_CHOICES = [
        ('', 'Без сортировки'),
        ('name', 'Название А→Я'),
        ('-name', 'Название Я→А'),
        ('price', 'Цена ↑'),
        ('-price', 'Цена ↓'),
        ('duration_minutes', 'Длительность ↑'),
        ('category__name', 'Категория'),
    ]
    category = forms.IntegerField(required=False, widget=forms.HiddenInput())
    min_price = forms.DecimalField(
        required=False, min_value=0, label='Цена от',
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Мин. цена', 'min': 0, 'step': '0.01'})
    )
    max_price = forms.DecimalField(
        required=False, min_value=0, label='Цена до',
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Макс. цена', 'min': 0, 'step': '0.01'})
    )
    max_duration = forms.IntegerField(
        required=False, min_value=1, label='Длительность до (мин)',
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Макс. мин', 'min': 1})
    )
    search = forms.CharField(
        required=False, label='Поиск',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Название, описание, категория...'})
    )
    sort = forms.ChoiceField(
        required=False, choices=SORT_CHOICES, label='Сортировка',
        widget=forms.Select(attrs={'class': 'form-select'})
    )

    def clean(self):
        cleaned = super().clean()
        lo, hi = cleaned.get('min_price'), cleaned.get('max_price')
        if lo is not None and hi is not None and lo > hi:
            raise forms.ValidationError('Минимальная цена больше максимальной.')
        return cleaned


class DoctorFilterForm(forms.Form):
    SORT_CHOICES = [
        ('', 'Без сортировки'),
        ('user__last_name', 'ФИО А→Я'),
        ('-experience_years', 'Стаж ↓'),
        ('experience_years', 'Стаж ↑'),
        ('department__name', 'Отделение'),
    ]
    search = forms.CharField(
        required=False, label='Поиск',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'ФИО, отделение, специализация...'})
    )
    department = forms.ModelChoiceField(
        required=False, queryset=Department.objects.all(), empty_label='Все отделения', label='Отделение',
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    sort = forms.ChoiceField(
        required=False, choices=SORT_CHOICES, label='Сортировка',
        widget=forms.Select(attrs={'class': 'form-select'})
    )


def luhn_valid(number):
    """Проверка номера карты алгоритмом Луна."""
    digits = [int(c) for c in number][::-1]
    total = sum(digits[0::2]) + sum(sum(divmod(d * 2, 10)) for d in digits[1::2])
    return total % 10 == 0


class PromoApplyForm(forms.Form):
    code = forms.CharField(
        required=False, max_length=50, label='Промокод',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Введите промокод'}))


class PaymentForm(forms.Form):
    """Имитация оплаты картой. Данные карты нигде не сохраняются."""
    card_holder = forms.CharField(
        label='Имя на карте', max_length=60,
        widget=forms.TextInput(attrs={
            'class': 'form-control', 'placeholder': 'IVAN IVANOV', 'required': 'required',
            'pattern': r"[A-Za-z][A-Za-z '\-]{1,59}", 'title': 'Латинские буквы',
            'autocomplete': 'off'}))
    card_number = forms.CharField(
        label='Номер карты', max_length=23,
        widget=forms.TextInput(attrs={
            'class': 'form-control', 'placeholder': '4242 4242 4242 4242', 'required': 'required',
            'inputmode': 'numeric', 'pattern': r'[0-9 ]{16,23}', 'title': '16 цифр',
            'data-card-mask': '1', 'autocomplete': 'off'}))
    expiry = forms.CharField(
        label='Срок действия (ММ/ГГ)', max_length=5,
        widget=forms.TextInput(attrs={
            'class': 'form-control', 'placeholder': '12/30', 'required': 'required',
            'pattern': r'(0[1-9]|1[0-2])/[0-9]{2}', 'title': 'Формат ММ/ГГ',
            'data-expiry-mask': '1', 'autocomplete': 'off'}))
    cvc = forms.CharField(
        label='CVC/CVV', max_length=3, min_length=3,
        widget=forms.PasswordInput(attrs={
            'class': 'form-control', 'placeholder': '123', 'required': 'required',
            'inputmode': 'numeric', 'pattern': r'[0-9]{3}', 'title': '3 цифры',
            'autocomplete': 'off'}))

    def clean_card_holder(self):
        value = ' '.join(self.cleaned_data['card_holder'].split())
        if not re.fullmatch(r"[A-Za-z][A-Za-z '\-]+", value):
            raise forms.ValidationError('Имя на карте указывается латинскими буквами.')
        return value.upper()

    def clean_card_number(self):
        digits = re.sub(r'\s', '', self.cleaned_data['card_number'])
        if not re.fullmatch(r'\d{16}', digits):
            raise forms.ValidationError('Номер карты должен состоять из 16 цифр.')
        if not luhn_valid(digits):
            raise forms.ValidationError('Неверный номер карты.')
        return digits

    def clean_expiry(self):
        value = self.cleaned_data['expiry']
        match = re.fullmatch(r'(0[1-9]|1[0-2])/(\d{2})', value)
        if not match:
            raise forms.ValidationError('Укажите срок действия в формате ММ/ГГ.')
        month, year = int(match.group(1)), 2000 + int(match.group(2))
        today = timezone.localdate()
        if (year, month) < (today.year, today.month):
            raise forms.ValidationError('Срок действия карты истёк.')
        return value

    def clean_cvc(self):
        value = self.cleaned_data['cvc']
        if not re.fullmatch(r'\d{3}', value):
            raise forms.ValidationError('CVC состоит из 3 цифр.')
        return value
