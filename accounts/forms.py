from django import forms
from django.contrib.auth.models import User
from django.utils import timezone
from clinic.models import UserProfile, phone_validator, validate_adult
from clinic.forms import PHONE_PATTERN


class RegisterForm(forms.ModelForm):
    password1 = forms.CharField(
        label='Пароль',
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'minlength': 8, 'required': 'required'}),
        min_length=8
    )
    password2 = forms.CharField(
        label='Подтверждение пароля',
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'minlength': 8, 'required': 'required',
                                          'data-match': 'id_password1'})
    )
    birth_date = forms.DateField(
        label='Дата рождения',
        widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'class': 'form-control', 'required': 'required'})
    )
    phone = forms.CharField(
        label='Телефон',
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': '+375 (XX) XXX-XX-XX',
            'pattern': PHONE_PATTERN,
            'title': 'Формат: +375 (XX) XXX-XX-XX',
            'data-phone-mask': '1',
        }),
        validators=[phone_validator]
    )

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control', 'required': 'required'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'required': 'required'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control', 'required': 'required'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'required': 'required'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ('first_name', 'last_name', 'email'):
            self.fields[name].required = True
        # клиентская валидация 18+: максимальная дата — 18 лет назад
        today = timezone.localdate()
        try:
            limit = today.replace(year=today.year - 18)
        except ValueError:  # 29 февраля
            limit = today.replace(year=today.year - 18, day=28)
        self.fields['birth_date'].widget.attrs['max'] = limit.isoformat()

    def clean_birth_date(self):
        bd = self.cleaned_data.get('birth_date')
        if bd:
            try:
                validate_adult(bd)
            except forms.ValidationError as e:
                raise forms.ValidationError(
                    'Регистрация доступна только для лиц старше 18 лет.'
                    if 'старше' in e.messages[0] else e.messages[0])
        return bd

    def clean_password2(self):
        p1 = self.cleaned_data.get('password1')
        p2 = self.cleaned_data.get('password2')
        if p1 and p2 and p1 != p2:
            raise forms.ValidationError('Пароли не совпадают.')
        return p2

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password1'])
        if commit:
            user.save()
        return user


class ProfileEditForm(forms.ModelForm):
    first_name = forms.CharField(
        label='Имя', required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    last_name = forms.CharField(
        label='Фамилия', required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    email = forms.EmailField(
        label='Email', required=False,
        widget=forms.EmailInput(attrs={'class': 'form-control'})
    )

    class Meta:
        model = UserProfile
        fields = ['phone', 'birth_date', 'address', 'photo', 'user_timezone']
        widgets = {
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+375 (XX) XXX-XX-XX',
                                            'pattern': PHONE_PATTERN, 'title': 'Формат: +375 (XX) XXX-XX-XX',
                                            'data-phone-mask': '1'}),
            'birth_date': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'class': 'form-control'}),
            'address': forms.TextInput(attrs={'class': 'form-control'}),
            'user_timezone': forms.Select(attrs={'class': 'form-select'}),
        }
