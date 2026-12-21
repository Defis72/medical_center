
from django.core.exceptions import ValidationError
from django.db import models
from django.contrib.auth.models import User
from django.core.validators import RegexValidator
from django.utils import timezone
import pytz

phone_validator = RegexValidator(
    regex=r'^\+375 \(\d{2}\) \d{3}-\d{2}-\d{2}$',
    message='Формат: +375 (XX) XXX-XX-XX'
)

MIN_AGE = 18


def calculate_age(birth_date, today=None):
    """Полных лет на сегодняшнюю дату."""
    today = today or timezone.localdate()
    age = today.year - birth_date.year
    if (today.month, today.day) < (birth_date.month, birth_date.day):
        age -= 1
    return age


def validate_adult(birth_date):
    """Возрастное ограничение 18+ (клиенты и сотрудники)."""
    if birth_date > timezone.localdate():
        raise ValidationError('Дата рождения не может быть в будущем.')
    if calculate_age(birth_date) < MIN_AGE:
        raise ValidationError(f'Допускаются только лица старше {MIN_AGE} лет.')


class Department(models.Model):
    name = models.CharField('Название', max_length=200)
    description = models.TextField('Описание', blank=True)
    floor = models.PositiveIntegerField('Этаж', default=1)

    class Meta:
        verbose_name = 'Отделение'
        verbose_name_plural = 'Отделения'
        ordering = ['name']

    def __str__(self):
        return self.name


class Specialization(models.Model):
    name = models.CharField('Специализация', max_length=200)
    description = models.TextField('Описание', blank=True)

    class Meta:
        verbose_name = 'Специализация'
        verbose_name_plural = 'Специализации'
        ordering = ['name']

    def __str__(self):
        return self.name


class ServiceCategory(models.Model):
    name = models.CharField('Категория', max_length=200)
    description = models.TextField('Описание', blank=True)

    class Meta:
        verbose_name = 'Категория услуг'
        verbose_name_plural = 'Категории услуг'
        ordering = ['name']

    def __str__(self):
        return self.name


class Service(models.Model):
    category = models.ForeignKey(ServiceCategory, on_delete=models.CASCADE,
                                  verbose_name='Категория', related_name='services')
    name = models.CharField('Название услуги', max_length=300)
    description = models.TextField('Описание', blank=True)
    price = models.DecimalField('Цена (руб.)', max_digits=10, decimal_places=2)
    duration_minutes = models.PositiveIntegerField('Длительность (мин)', default=30)
    is_active = models.BooleanField('Активна', default=True)

    class Meta:
        verbose_name = 'Услуга'
        verbose_name_plural = 'Услуги'
        ordering = ['category', 'name']

    def __str__(self):
        return f'{self.name} ({self.price} руб.)'


class UserProfile(models.Model):
    ROLE_CLIENT = 'client'
    ROLE_DOCTOR = 'doctor'
    ROLE_ADMIN = 'admin'
    ROLE_CHOICES = [
        (ROLE_CLIENT, 'Клиент'),
        (ROLE_DOCTOR, 'Врач'),
        (ROLE_ADMIN, 'Администратор'),
    ]
    TIMEZONE_CHOICES = [(tz, tz) for tz in pytz.common_timezones]

    user = models.OneToOneField(User, on_delete=models.CASCADE,
                                 verbose_name='Пользователь', related_name='profile')
    role = models.CharField('Роль', max_length=20, choices=ROLE_CHOICES, default=ROLE_CLIENT)
    phone = models.CharField('Телефон', max_length=20, blank=True, validators=[phone_validator])
    birth_date = models.DateField('Дата рождения', null=True, blank=True)
    address = models.CharField('Адрес', max_length=300, blank=True)
    photo = models.ImageField('Фото', upload_to='profiles/', blank=True, null=True)
    user_timezone = models.CharField('Часовой пояс', max_length=50,
                                      choices=TIMEZONE_CHOICES, default='Europe/Minsk')

    class Meta:
        verbose_name = 'Профиль пользователя'
        verbose_name_plural = 'Профили пользователей'

    def __str__(self):
        return f'Профиль {self.user.get_full_name() or self.user.username}'

    def get_age(self):
        if self.birth_date:
            return calculate_age(self.birth_date)
        return None

    def is_adult(self):
        age = self.get_age()
        return age is not None and age >= MIN_AGE

    def clean(self):
        super().clean()
        if self.birth_date:
            try:
                validate_adult(self.birth_date)
            except ValidationError as e:
                raise ValidationError({'birth_date': e.messages})
        elif self.role == self.ROLE_DOCTOR:
            raise ValidationError({'birth_date': 'Для сотрудника дата рождения обязательна (18+).'})


class Doctor(models.Model):
    CATEGORY_CHOICES = [
        ('first', 'Первая категория'),
        ('second', 'Вторая категория'),
        ('highest', 'Высшая категория'),
        ('none', 'Без категории'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE,
                                 verbose_name='Пользователь', related_name='doctor_profile')
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True,
                                    verbose_name='Отделение', related_name='doctors')
    specializations = models.ManyToManyField(Specialization, verbose_name='Специализации',
                                              related_name='doctors', blank=True)
    category = models.CharField('Категория', max_length=20, choices=CATEGORY_CHOICES, default='none')
    experience_years = models.PositiveIntegerField('Стаж (лет)', default=0)
    bio = models.TextField('Биография', blank=True)
    photo = models.ImageField('Фото', upload_to='doctors/', blank=True, null=True)
    phone = models.CharField('Телефон', max_length=20, blank=True, validators=[phone_validator])
    email = models.EmailField('Email', blank=True)
    is_active = models.BooleanField('Активен', default=True)

    class Meta:
        verbose_name = 'Врач'
        verbose_name_plural = 'Врачи'
        ordering = ['user__last_name', 'user__first_name']

    def __str__(self):
        return f'Др. {self.user.get_full_name() or self.user.username}'

    def get_full_name(self):
        return self.user.get_full_name() or self.user.username

    def get_age(self):
        profile = getattr(self.user, 'profile', None)
        if profile and profile.birth_date:
            return calculate_age(profile.birth_date)
        return None

    def clean(self):
        super().clean()
        profile = getattr(self.user, 'profile', None) if self.user_id else None
        if profile is None or not profile.birth_date:
            raise ValidationError('У пользователя-врача должна быть указана дата рождения в профиле (18+).')
        if not profile.is_adult():
            raise ValidationError(f'Врач должен быть старше {MIN_AGE} лет.')


class Patient(models.Model):
    BLOOD_TYPE_CHOICES = [
        ('O+', 'O(I)+'), ('O-', 'O(I)-'),
        ('A+', 'A(II)+'), ('A-', 'A(II)-'),
        ('B+', 'B(III)+'), ('B-', 'B(III)-'),
        ('AB+', 'AB(IV)+'), ('AB-', 'AB(IV)-'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE,
                                 verbose_name='Пользователь', related_name='patient_profile')
    doctors = models.ManyToManyField(Doctor, verbose_name='Врачи', related_name='patients', blank=True)
    blood_type = models.CharField('Группа крови', max_length=5,
                                   choices=BLOOD_TYPE_CHOICES, blank=True)
    allergies = models.TextField('Аллергии', blank=True)
    notes = models.TextField('Примечания', blank=True)

    class Meta:
        verbose_name = 'Пациент'
        verbose_name_plural = 'Пациенты'
        ordering = ['user__last_name', 'user__first_name']

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    def get_age(self):
        profile = getattr(self.user, 'profile', None)
        if profile and profile.birth_date:
            return calculate_age(profile.birth_date)
        return None


class Diagnosis(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE,
                                 verbose_name='Пациент', related_name='diagnoses')
    doctor = models.ForeignKey(Doctor, on_delete=models.SET_NULL, null=True,
                                verbose_name='Врач', related_name='diagnoses')
    icd_code = models.CharField('Код МКБ-10', max_length=10, blank=True)
    name = models.CharField('Диагноз', max_length=300)
    description = models.TextField('Описание', blank=True)
    date_diagnosed = models.DateField('Дата постановки', default=timezone.now)
    is_active = models.BooleanField('Активный', default=True)

    class Meta:
        verbose_name = 'Диагноз'
        verbose_name_plural = 'Диагнозы'
        ordering = ['-date_diagnosed']

    def __str__(self):
        return f'{self.icd_code} {self.name}'


class Schedule(models.Model):
    WEEKDAY_CHOICES = [
        (0, 'Понедельник'), (1, 'Вторник'), (2, 'Среда'),
        (3, 'Четверг'), (4, 'Пятница'), (5, 'Суббота'), (6, 'Воскресенье'),
    ]

    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE,
                                verbose_name='Врач', related_name='schedules')
    weekday = models.IntegerField('День недели', choices=WEEKDAY_CHOICES)
    start_time = models.TimeField('Начало')
    end_time = models.TimeField('Конец')
    cabinet = models.CharField('Кабинет', max_length=20, blank=True)

    class Meta:
        verbose_name = 'Расписание'
        verbose_name_plural = 'Расписание'
        ordering = ['doctor', 'weekday']
        unique_together = [['doctor', 'weekday']]

    def __str__(self):
        return f'{self.doctor} — {self.get_weekday_display()} {self.start_time}-{self.end_time}'


class Appointment(models.Model):
    STATUS_CHOICES = [
        ('scheduled', 'Запланировано'),
        ('completed', 'Завершено'),
        ('cancelled', 'Отменено'),
        ('no_show', 'Не явился'),
    ]

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE,
                                 verbose_name='Пациент', related_name='appointments')
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE,
                                verbose_name='Врач', related_name='appointments')
    services = models.ManyToManyField(Service, verbose_name='Услуги',
                                       related_name='appointments', blank=True)
    appointment_date = models.DateTimeField('Дата и время')
    status = models.CharField('Статус', max_length=20,
                               choices=STATUS_CHOICES, default='scheduled')
    notes = models.TextField('Примечания', blank=True)
    created_at = models.DateTimeField('Создано', auto_now_add=True)
    updated_at = models.DateTimeField('Изменено', auto_now=True)

    class Meta:
        verbose_name = 'Запись на приём'
        verbose_name_plural = 'Записи на приём'
        ordering = ['appointment_date']

    def __str__(self):
        return f'{self.patient} → {self.doctor} {self.appointment_date.strftime("%d/%m/%Y %H:%M")}'

    def get_total_cost(self):
        return sum(s.price for s in self.services.all())


class NewsArticle(models.Model):
    title = models.CharField('Заголовок', max_length=300)
    summary = models.CharField('Краткое содержание (одно предложение)', max_length=300, blank=True)
    content = models.TextField('Содержание')
    published_at = models.DateTimeField('Дата публикации', auto_now_add=True)
    updated_at = models.DateTimeField('Изменено', auto_now=True)
    is_active = models.BooleanField('Активна', default=True)
    image = models.ImageField('Изображение', upload_to='news/', blank=True, null=True)

    class Meta:
        verbose_name = 'Новость'
        verbose_name_plural = 'Новости'
        ordering = ['-published_at']

    def __str__(self):
        return self.title


class Glossary(models.Model):
    term = models.CharField('Вопрос / термин', max_length=200, unique=True)
    definition = models.TextField('Ответ / определение')
    created_at = models.DateField('Дата добавления', default=timezone.localdate)

    class Meta:
        verbose_name = 'Термин'
        verbose_name_plural = 'Глоссарий'
        ordering = ['term']

    def __str__(self):
        return self.term


class Vacancy(models.Model):
    title = models.CharField('Должность', max_length=200)
    description = models.TextField('Описание')
    requirements = models.TextField('Требования', blank=True)
    salary = models.CharField('Зарплата', max_length=100, blank=True)
    is_active = models.BooleanField('Активна', default=True)
    created_at = models.DateField('Дата добавления', auto_now_add=True)

    class Meta:
        verbose_name = 'Вакансия'
        verbose_name_plural = 'Вакансии'
        ordering = ['-created_at']

    def __str__(self):
        return self.title


class Review(models.Model):
    author = models.ForeignKey(User, on_delete=models.CASCADE,
                                verbose_name='Автор', related_name='reviews')
    doctor = models.ForeignKey(Doctor, on_delete=models.SET_NULL, null=True, blank=True,
                                verbose_name='Врач', related_name='reviews')
    rating = models.IntegerField('Оценка', choices=[(i, i) for i in range(1, 6)], default=5)
    text = models.TextField('Отзыв')
    created_at = models.DateTimeField('Дата', auto_now_add=True)
    is_approved = models.BooleanField('Одобрен', default=False)

    class Meta:
        verbose_name = 'Отзыв'
        verbose_name_plural = 'Отзывы'
        ordering = ['-created_at']

    def __str__(self):
        return f'Отзыв от {self.author.get_full_name() or self.author.username}'


class PromoCode(models.Model):
    code = models.CharField('Промокод', max_length=50, unique=True)
    discount_percent = models.PositiveIntegerField('Скидка (%)')
    description = models.TextField('Описание', blank=True)
    valid_from = models.DateField('Действует с')
    valid_to = models.DateField('Действует до')
    is_active = models.BooleanField('Активен', default=True)

    class Meta:
        verbose_name = 'Промокод'
        verbose_name_plural = 'Промокоды'
        ordering = ['-valid_to']

    def __str__(self):
        return f'{self.code} ({self.discount_percent}%)'

    def is_currently_valid(self):
        today = timezone.localdate()
        return self.is_active and self.valid_from <= today <= self.valid_to

    def clean(self):
        super().clean()
        if self.valid_from and self.valid_to and self.valid_to < self.valid_from:
            raise ValidationError({'valid_to': 'Дата окончания раньше даты начала.'})


class CompanyInfo(models.Model):
    name = models.CharField('Название', max_length=200)
    address = models.CharField('Адрес', max_length=300)
    phone = models.CharField('Телефон', max_length=20, validators=[phone_validator])
    email = models.EmailField('Email')
    working_hours = models.CharField('Часы работы', max_length=200)
    description = models.TextField('О нас', blank=True)
    logo = models.ImageField('Логотип', upload_to='company/', blank=True, null=True)
    video = models.FileField('Видео (файл)', upload_to='company/', blank=True, null=True)
    video_url = models.URLField('Ссылка на видео (YouTube и т.п.)', blank=True)
    certificate = models.TextField('Сертификат (текст)', blank=True)
    history = models.TextField('История по годам', blank=True,
                               help_text='Каждая строка: «2005 — событие»')
    requisites = models.TextField('Реквизиты', blank=True)
    updated_at = models.DateTimeField('Изменено', auto_now=True)

    def video_embed_url(self):
        """Адрес для <iframe>, если указана ссылка на YouTube; иначе None."""
        url = (self.video_url or '').strip()
        for marker in ('youtube.com/watch?v=', 'youtu.be/'):
            if marker in url:
                video_id = url.split(marker, 1)[1].split('&')[0].split('?')[0]
                return f'https://www.youtube.com/embed/{video_id}' if video_id else None
        return None

    def history_items(self):
        """Строки истории -> список (год, текст) для шаблона."""
        items = []
        for line in self.history.splitlines():
            line = line.strip()
            if not line:
                continue
            year, sep, text = line.partition('—')
            items.append((year.strip(), text.strip()) if sep else ('', line))
        return items

    class Meta:
        verbose_name = 'Информация о компании'
        verbose_name_plural = 'Информация о компании'

    def __str__(self):
        return self.name


class Contact(models.Model):
    name = models.CharField('Имя', max_length=200)
    position = models.CharField('Должность', max_length=200, blank=True)
    description = models.TextField('Описание выполняемых работ', blank=True)
    photo = models.ImageField('Фото', upload_to='contacts/', blank=True, null=True)
    birth_date = models.DateField('Дата рождения', null=True, blank=True,
                                  validators=[validate_adult])
    phone = models.CharField('Телефон', max_length=20, blank=True, validators=[phone_validator])
    email = models.EmailField('Email', blank=True)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True,
                                    verbose_name='Отделение')

    class Meta:
        verbose_name = 'Контакт'
        verbose_name_plural = 'Контакты'
        ordering = ['name']

    def __str__(self):
        return self.name


class Banner(models.Model):
    """Рекламный баннер на главной странице."""
    title = models.CharField('Заголовок', max_length=200)
    image = models.ImageField('Изображение', upload_to='banners/')
    link = models.CharField('Ссылка при клике', max_length=300, blank=True,
                            help_text='Например: /services/ или https://example.com')
    order = models.PositiveIntegerField('Порядок', default=0)
    is_active = models.BooleanField('Показывать', default=True)

    class Meta:
        verbose_name = 'Баннер'
        verbose_name_plural = 'Баннеры'
        ordering = ['order', 'id']

    def __str__(self):
        return self.title


class Partner(models.Model):
    """Компания-партнёр (логотип со ссылкой на сайт)."""
    name = models.CharField('Название', max_length=200)
    logo = models.ImageField('Логотип', upload_to='partners/')
    website = models.URLField('Сайт компании')
    order = models.PositiveIntegerField('Порядок', default=0)
    is_active = models.BooleanField('Показывать', default=True)

    class Meta:
        verbose_name = 'Партнёр'
        verbose_name_plural = 'Партнёры'
        ordering = ['order', 'name']

    def __str__(self):
        return self.name


class CartItem(models.Model):
    """Позиция в корзине пользователя."""
    MAX_QUANTITY = 20

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='cart_items',
                             verbose_name='Пользователь')
    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name='cart_items',
                                verbose_name='Услуга')
    quantity = models.PositiveIntegerField('Количество', default=1)
    added_at = models.DateTimeField('Добавлено', auto_now_add=True)

    class Meta:
        verbose_name = 'Позиция корзины'
        verbose_name_plural = 'Корзины'
        unique_together = [['user', 'service']]
        ordering = ['added_at']

    def __str__(self):
        return f'{self.user} · {self.service.name} × {self.quantity}'

    @property
    def line_total(self):
        return self.service.price * self.quantity


class Order(models.Model):
    """Оплаченный заказ услуг (продажа)."""
    STATUS_PAID = 'paid'
    STATUS_CHOICES = [(STATUS_PAID, 'Оплачен')]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders',
                             verbose_name='Покупатель')
    created_at = models.DateTimeField('Оформлен', auto_now_add=True)
    updated_at = models.DateTimeField('Изменён', auto_now=True)
    status = models.CharField('Статус', max_length=20, choices=STATUS_CHOICES, default=STATUS_PAID)
    promo_code = models.CharField('Промокод', max_length=50, blank=True)
    discount_percent = models.PositiveIntegerField('Скидка (%)', default=0)
    subtotal = models.DecimalField('Сумма без скидки', max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField('Итого к оплате', max_digits=10, decimal_places=2, default=0)

    class Meta:
        verbose_name = 'Заказ'
        verbose_name_plural = 'Заказы'
        ordering = ['-created_at']

    def __str__(self):
        return f'Заказ №{self.pk} · {self.user} · {self.total} руб.'

    @property
    def discount_amount(self):
        return self.subtotal - self.total


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items', verbose_name='Заказ')
    service = models.ForeignKey(Service, on_delete=models.SET_NULL, null=True, blank=True,
                                verbose_name='Услуга')
    service_name = models.CharField('Название на момент покупки', max_length=300)
    price = models.DecimalField('Цена', max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField('Количество', default=1)

    class Meta:
        verbose_name = 'Позиция заказа'
        verbose_name_plural = 'Позиции заказа'

    def __str__(self):
        return f'{self.service_name} × {self.quantity}'

    @property
    def line_total(self):
        return self.price * self.quantity
