from django.contrib import admin
from django.utils.html import format_html
from .models import (Department, Specialization, ServiceCategory, Service,
                     UserProfile, Doctor, Patient, Diagnosis, Schedule,
                     Appointment, NewsArticle, Glossary, Vacancy, Review,
                     PromoCode, CompanyInfo, Contact, Banner, Partner,
                     CartItem, Order, OrderItem)


class ServiceInline(admin.TabularInline):
    model = Service
    extra = 1
    fields = ['name', 'price', 'duration_minutes', 'is_active']


class ScheduleInline(admin.TabularInline):
    model = Schedule
    extra = 1


class DiagnosisInline(admin.TabularInline):
    model = Diagnosis
    extra = 0
    fields = ['icd_code', 'name', 'date_diagnosed', 'is_active']


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ['name', 'floor', 'doctor_count']
    search_fields = ['name']

    def doctor_count(self, obj):
        return obj.doctors.filter(is_active=True).count()
    doctor_count.short_description = 'Врачей'


@admin.register(Specialization)
class SpecializationAdmin(admin.ModelAdmin):
    list_display = ['name']
    search_fields = ['name']


@admin.register(ServiceCategory)
class ServiceCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'service_count']
    inlines = [ServiceInline]

    def service_count(self, obj):
        return obj.services.filter(is_active=True).count()
    service_count.short_description = 'Услуг'


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'price', 'duration_minutes', 'is_active']
    list_filter = ['category', 'is_active']
    list_editable = ['price', 'is_active']
    search_fields = ['name', 'description']
    list_per_page = 20


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'role', 'phone', 'birth_date', 'user_timezone']
    list_filter = ['role', 'user_timezone']
    search_fields = ['user__username', 'user__first_name', 'user__last_name']


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ['get_full_name', 'department', 'category', 'experience_years',
                    'phone', 'is_active', 'photo_preview']
    list_filter = ['department', 'category', 'is_active', 'specializations']
    list_editable = ['is_active']
    search_fields = ['user__first_name', 'user__last_name', 'email']
    filter_horizontal = ['specializations']
    inlines = [ScheduleInline]

    def get_full_name(self, obj):
        return obj.get_full_name()
    get_full_name.short_description = 'ФИО'

    def photo_preview(self, obj):
        if obj.photo:
            return format_html('<img src="{}" width="40" height="40" style="border-radius:50%">', obj.photo.url)
        return '—'
    photo_preview.short_description = 'Фото'


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ['__str__', 'blood_type', 'get_age']
    list_filter = ['blood_type']
    search_fields = ['user__first_name', 'user__last_name']
    filter_horizontal = ['doctors']
    inlines = [DiagnosisInline]

    def get_age(self, obj):
        return obj.get_age()
    get_age.short_description = 'Возраст'


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ['patient', 'doctor', 'appointment_date', 'status', 'get_total_cost',
                    'created_at', 'updated_at']
    list_filter = ['status', 'doctor', 'appointment_date']
    list_editable = ['status']
    search_fields = ['patient__user__last_name', 'doctor__user__last_name']
    readonly_fields = ['created_at', 'updated_at']
    filter_horizontal = ['services']
    date_hierarchy = 'appointment_date'
    ordering = ['appointment_date']

    def get_total_cost(self, obj):
        return f'{obj.get_total_cost()} руб.'
    get_total_cost.short_description = 'Сумма'


@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    list_display = ['code', 'discount_percent', 'valid_from', 'valid_to',
                    'is_active', 'is_currently_valid_display']
    list_editable = ['is_active']
    list_filter = ['is_active', 'valid_to']
    search_fields = ['code', 'description']

    def is_currently_valid_display(self, obj):
        valid = obj.is_currently_valid()
        return format_html(
            '<span style="color:{}">{}</span>',
            'green' if valid else 'red',
            '✓ Действует' if valid else '✗ Не действует'
        )
    is_currently_valid_display.short_description = 'Статус'


@admin.register(NewsArticle)
class NewsArticleAdmin(admin.ModelAdmin):
    list_display = ['title', 'summary', 'published_at', 'updated_at', 'is_active']
    list_editable = ['is_active']
    list_filter = ['is_active']
    search_fields = ['title', 'summary', 'content']
    readonly_fields = ['published_at', 'updated_at']


@admin.register(Glossary)
class GlossaryAdmin(admin.ModelAdmin):
    list_display = ['term', 'created_at']
    list_filter = ['created_at']
    search_fields = ['term', 'definition']


@admin.register(Vacancy)
class VacancyAdmin(admin.ModelAdmin):
    list_display = ['title', 'salary', 'is_active', 'created_at']
    list_editable = ['is_active']
    list_filter = ['is_active']
    search_fields = ['title', 'description']


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['author', 'doctor', 'rating', 'created_at', 'is_approved']
    list_editable = ['is_approved']
    list_filter = ['is_approved', 'rating', 'doctor']


@admin.register(CompanyInfo)
class CompanyInfoAdmin(admin.ModelAdmin):
    list_display = ['name', 'phone', 'email', 'updated_at']
    readonly_fields = ['updated_at']


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ['name', 'position', 'phone', 'email', 'department', 'photo_preview']
    list_filter = ['department']
    search_fields = ['name', 'position', 'description']

    def photo_preview(self, obj):
        if obj.photo:
            return format_html('<img src="{}" width="40" height="40" style="border-radius:50%">', obj.photo.url)
        return '—'
    photo_preview.short_description = 'Фото'


@admin.register(Diagnosis)
class DiagnosisAdmin(admin.ModelAdmin):
    list_display = ['patient', 'doctor', 'icd_code', 'name', 'date_diagnosed', 'is_active']
    list_filter = ['is_active', 'doctor']
    search_fields = ['name', 'icd_code', 'patient__user__last_name']


@admin.register(Schedule)
class ScheduleAdmin(admin.ModelAdmin):
    list_display = ['doctor', 'weekday', 'start_time', 'end_time', 'cabinet']
    list_filter = ['doctor', 'weekday']


@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
    list_display = ['title', 'order', 'is_active']
    list_editable = ['order', 'is_active']


@admin.register(Partner)
class PartnerAdmin(admin.ModelAdmin):
    list_display = ['name', 'website', 'order', 'is_active']
    list_editable = ['order', 'is_active']
    search_fields = ['name']


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'status', 'promo_code', 'total', 'created_at']
    list_filter = ['status', 'created_at']
    search_fields = ['user__username']
    readonly_fields = ['created_at', 'updated_at']
    inlines = [OrderItemInline]


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ['user', 'service', 'quantity', 'added_at']
    list_filter = ['service']
