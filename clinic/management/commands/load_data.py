"""Management command: заполнение базы тестовыми данными для варианта 15 - Медицинский центр"""
import datetime
import shutil
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from clinic.models import (Department, Specialization, ServiceCategory, Service,
                            UserProfile, Doctor, Patient, Diagnosis, Schedule,
                            Appointment, NewsArticle, Glossary, Vacancy,
                            Review, PromoCode, CompanyInfo, Contact,
                            Banner, Partner)


SEED_MEDIA = Path(settings.BASE_DIR) / 'seed_media'


def seed_file(relpath):
    """Копирует файл из seed_media/ в MEDIA_ROOT (если его там нет) и возвращает относительный путь."""
    src = SEED_MEDIA / relpath
    dst = Path(settings.MEDIA_ROOT) / relpath
    if src.exists() and not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    return relpath if src.exists() else None


def attach(obj, field, relpath):
    """Привязывает демо-файл к полю модели, если поле пустое или файл пропал с диска."""
    current = getattr(obj, field)
    if current and Path(settings.MEDIA_ROOT, current.name).exists():
        return False
    name = seed_file(relpath)
    if not name:
        return False
    setattr(obj, field, name)
    obj.save(update_fields=[field])
    return True


class Command(BaseCommand):
    help = 'Загружает тестовые данные для медицинского центра'

    def handle(self, *args, **options):
        self.stdout.write('Загрузка данных...')

        # Departments
        dept_therapy = Department.objects.get_or_create(name='Терапевтическое отделение', defaults={'floor': 1})[0]
        dept_surgery = Department.objects.get_or_create(name='Хирургическое отделение', defaults={'floor': 2})[0]
        dept_neuro = Department.objects.get_or_create(name='Неврологическое отделение', defaults={'floor': 3})[0]
        dept_cardio = Department.objects.get_or_create(name='Кардиологическое отделение', defaults={'floor': 2})[0]

        # Specializations
        sp_therapy = Specialization.objects.get_or_create(name='Терапия')[0]
        sp_surgery = Specialization.objects.get_or_create(name='Хирургия')[0]
        sp_neuro = Specialization.objects.get_or_create(name='Неврология')[0]
        sp_cardio = Specialization.objects.get_or_create(name='Кардиология')[0]
        Specialization.objects.get_or_create(name='Педиатрия')

        # Service categories
        cat_diag = ServiceCategory.objects.get_or_create(name='Диагностика', defaults={'description': 'Лабораторные и инструментальные исследования'})[0]
        cat_consult = ServiceCategory.objects.get_or_create(name='Консультации', defaults={'description': 'Приём специалистов'})[0]
        cat_procedure = ServiceCategory.objects.get_or_create(name='Процедуры', defaults={'description': 'Лечебные процедуры'})[0]

        # Services
        services_data = [
            (cat_consult, 'Приём терапевта', 25.00, 30),
            (cat_consult, 'Приём хирурга', 35.00, 45),
            (cat_consult, 'Приём невролога', 40.00, 45),
            (cat_consult, 'Приём кардиолога', 45.00, 60),
            (cat_diag, 'Общий анализ крови', 10.00, 15),
            (cat_diag, 'ЭКГ', 20.00, 20),
            (cat_diag, 'УЗИ органов брюшной полости', 50.00, 40),
            (cat_diag, 'МРТ головного мозга', 150.00, 60),
            (cat_diag, 'Рентген грудной клетки', 30.00, 20),
            (cat_procedure, 'Внутримышечная инъекция', 5.00, 10),
            (cat_procedure, 'Капельница', 25.00, 90),
            (cat_procedure, 'Перевязка', 15.00, 20),
        ]
        services = []
        for cat, name, price, dur in services_data:
            s = Service.objects.get_or_create(name=name, defaults={
                'category': cat, 'price': price, 'duration_minutes': dur, 'is_active': True
            })[0]
            services.append(s)

        # Doctors
        doctors_data = [
            ('doc_ivanov', 'Иван', 'Иванов', dept_therapy, 'highest', 15, [sp_therapy], '1978-05-14'),
            ('doc_petrov', 'Пётр', 'Петров', dept_surgery, 'first', 8, [sp_surgery], '1985-09-02'),
            ('doc_sidorova', 'Анна', 'Сидорова', dept_neuro, 'second', 5, [sp_neuro], '1990-02-27'),
            ('doc_kozlov', 'Сергей', 'Козлов', dept_cardio, 'highest', 20, [sp_cardio], '1972-11-30'),
        ]
        doctors = []
        for uname, fname, lname, dept, cat, exp, specs, bdate in doctors_data:
            u, created = User.objects.get_or_create(username=uname, defaults={
                'first_name': fname, 'last_name': lname, 'email': f'{uname}@clinic.by'
            })
            if created:
                u.set_password('doctor123')
                u.save()
            if not hasattr(u, 'profile'):
                UserProfile.objects.create(user=u, role='doctor',
                                           birth_date=datetime.date.fromisoformat(bdate))
            doc, _ = Doctor.objects.get_or_create(user=u, defaults={
                'department': dept, 'category': cat,
                'experience_years': exp, 'is_active': True,
                'phone': '+375 (29) 111-11-11',
                'bio': f'Опытный специалист, стаж {exp} лет.'
            })
            doc.specializations.set(specs)
            attach(doc, 'photo', f'doctors/{uname}.png')
            doctors.append(doc)

            # Schedules
            for day in range(5):  # Mon-Fri
                Schedule.objects.get_or_create(
                    doctor=doc, weekday=day,
                    defaults={'start_time': '08:00', 'end_time': '16:00', 'cabinet': f'{day+101}'}
                )

        # Patients
        patients_data = [
            ('pat_sokolov', 'Михаил', 'Соколов', '1985-03-12', 'A+'),
            ('pat_novikova', 'Елена', 'Новикова', '1992-07-25', 'O-'),
            ('pat_fedorov', 'Алексей', 'Фёдоров', '1978-11-08', 'B+'),
            ('pat_morozova', 'Наталья', 'Морозова', '1995-04-17', 'AB+'),
            ('pat_volkov', 'Дмитрий', 'Волков', '1988-09-30', 'A-'),
            ('pat_zaitseva', 'Ольга', 'Зайцева', '2000-01-22', 'O+'),
            ('pat_pavlov', 'Николай', 'Павлов', '1970-06-14', 'B-'),
            ('pat_semyonova', 'Светлана', 'Семёнова', '1983-12-03', 'AB-'),
            ('pat_golubev', 'Андрей', 'Голубев', '1997-08-19', 'A+'),
            ('pat_vinogradova', 'Ирина', 'Виноградова', '1975-05-28', 'O+'),
            ('pat_kuznetsov', 'Валерий', 'Кузнецов', '1965-10-11', 'B+'),
        ]
        patients = []
        for uname, fname, lname, bdate, blood in patients_data:
            u, created = User.objects.get_or_create(username=uname, defaults={
                'first_name': fname, 'last_name': lname
            })
            if created:
                u.set_password('patient123')
                u.save()
            if not hasattr(u, 'profile'):
                UserProfile.objects.create(
                    user=u, role='client',
                    birth_date=datetime.date.fromisoformat(bdate)
                )
            pat, _ = Patient.objects.get_or_create(user=u, defaults={'blood_type': blood})
            patients.append(pat)

        # Appointments
        now = timezone.now()
        appointments_data = [
            (patients[0], doctors[0], now + datetime.timedelta(days=1, hours=9), 'scheduled', [0, 4]),
            (patients[1], doctors[0], now + datetime.timedelta(days=2, hours=10), 'scheduled', [0]),
            (patients[2], doctors[1], now + datetime.timedelta(days=1, hours=11), 'scheduled', [1, 11]),
            (patients[3], doctors[2], now - datetime.timedelta(days=3, hours=9), 'completed', [2, 5]),
            (patients[4], doctors[3], now - datetime.timedelta(days=5, hours=14), 'completed', [3, 5]),
            (patients[5], doctors[0], now - datetime.timedelta(days=1, hours=10), 'completed', [0, 4]),
            (patients[6], doctors[1], now + datetime.timedelta(days=3, hours=9), 'scheduled', [1]),
            (patients[7], doctors[2], now - datetime.timedelta(days=7, hours=11), 'completed', [2, 7]),
            (patients[8], doctors[3], now + datetime.timedelta(days=4, hours=15), 'scheduled', [3]),
            (patients[9], doctors[0], now - datetime.timedelta(days=10, hours=9), 'completed', [0, 4, 8]),
            (patients[10], doctors[1], now + datetime.timedelta(days=5, hours=10), 'scheduled', [1, 11]),
            (patients[0], doctors[3], now - datetime.timedelta(days=2, hours=12), 'completed', [3, 5]),
        ]
        # даты зависят от текущего момента, поэтому создаём записи только в пустой таблице
        if not Appointment.objects.exists():
            for pat, doc, dt, status, service_idxs in appointments_data:
                appt = Appointment.objects.create(
                    patient=pat, doctor=doc, appointment_date=dt, status=status
                )
                for idx in service_idxs:
                    appt.services.add(services[idx])
                pat.doctors.add(doc)

        # Diagnoses
        if not Diagnosis.objects.exists():
            Diagnosis.objects.create(
                patient=patients[0], doctor=doctors[0],
                icd_code='J06.9', name='ОРВИ', is_active=False,
                date_diagnosed=now.date() - datetime.timedelta(days=30)
            )
            Diagnosis.objects.create(
                patient=patients[4], doctor=doctors[3],
                icd_code='I10', name='Гипертоническая болезнь', is_active=True,
                date_diagnosed=now.date() - datetime.timedelta(days=365)
            )
            Diagnosis.objects.create(
                patient=patients[6], doctor=doctors[0],
                icd_code='K29.5', name='Хронический гастрит', is_active=True,
                date_diagnosed=now.date() - datetime.timedelta(days=180)
            )

        # Promo codes
        today = timezone.now().date()
        promos = [
            ('WELCOME15', 15, today - datetime.timedelta(days=10), today + datetime.timedelta(days=20)),
            ('SUMMER10', 10, today - datetime.timedelta(days=5), today + datetime.timedelta(days=10)),
            ('VIP20', 20, today - datetime.timedelta(days=1), today + datetime.timedelta(days=30)),
            ('EXPIRED5', 5, today - datetime.timedelta(days=60), today - datetime.timedelta(days=1)),
        ]
        for code, disc, vf, vt in promos:
            PromoCode.objects.get_or_create(code=code, defaults={
                'discount_percent': disc, 'valid_from': vf, 'valid_to': vt, 'is_active': True
            })

        # News
        if not NewsArticle.objects.exists():
            NewsArticle.objects.create(
                title='Открытие нового кардиологического центра',
                summary='Новый кардиологический центр принимает пациентов ежедневно с 8:00 до 20:00.',
                content='Рады сообщить об открытии современного кардиологического центра. Оснащённый новейшим оборудованием, центр принимает пациентов с 8:00 до 20:00.',
                is_active=True
            )
            NewsArticle.objects.create(
                title='Акция: бесплатное ЭКГ в течение месяца',
                summary='Для всех желающих старше 40 лет ЭКГ в этом месяце бесплатно.',
                content='В рамках программы профилактики сердечно-сосудистых заболеваний проводим бесплатное ЭКГ для всех желающих старше 40 лет.',
                is_active=True
            )
            NewsArticle.objects.create(
                title='Вакцинация от гриппа началась',
                summary='Сезонная вакцинация от гриппа доступна во всех отделениях центра.',
                content='Сезонная вакцинация от гриппа доступна во всех наших отделениях. Рекомендуем не откладывать!',
                is_active=True
            )

        # Glossary
        terms = [
            ('Анамнез', 'Совокупность сведений о развитии болезни, условиях жизни и истории болезни пациента.'),
            ('Диагноз', 'Медицинское заключение о характере заболевания и состоянии здоровья.'),
            ('Аускультация', 'Метод исследования внутренних органов путём выслушивания звуков.'),
            ('Пальпация', 'Метод врачебного исследования путём ощупывания тела.'),
            ('МКБ-10', 'Международная классификация болезней 10-го пересмотра.'),
            ('Как записаться на приём?', 'Зарегистрируйтесь на сайте и выберите врача и услуги в личном кабинете.'),
            ('Можно ли отменить запись?', 'Да, запись можно отменить в личном кабинете до начала приёма.'),
            ('Как получить скидку?', 'Используйте действующий промокод из раздела «Акции».'),
        ]
        for i, (term, defn) in enumerate(terms):
            Glossary.objects.get_or_create(term=term, defaults={
                'definition': defn,
                'created_at': timezone.localdate() - datetime.timedelta(days=i * 9 + 2),
            })

        # Vacancies
        if not Vacancy.objects.exists():
            Vacancy.objects.create(
                title='Врач-терапевт', salary='2500–3500 BYN',
                description='Требуется врач-терапевт для амбулаторного приёма.',
                requirements='Высшее медицинское образование, стаж от 3 лет.', is_active=True
            )
            Vacancy.objects.create(
                title='Медицинская сестра', salary='1200–1800 BYN',
                description='Требуется медицинская сестра в терапевтическое отделение.',
                requirements='Среднее медицинское образование.', is_active=True
            )

        # Reviews
        if not Review.objects.exists():
            review_user = patients[1].user
            Review.objects.create(
                author=review_user, doctor=doctors[0], rating=5,
                text='Отличный врач, внимательный и профессиональный. Поставил точный диагноз с первого раза!',
                is_approved=True
            )
            Review.objects.create(
                author=patients[2].user, doctor=doctors[1], rating=4,
                text='Хороший специалист, операция прошла успешно. Рекомендую.',
                is_approved=True
            )

        # Company info
        CompanyInfo.objects.get_or_create(name='Медицинский центр "Здоровье"', defaults={
            'address': 'г. Минск, ул. Ленина, 1',
            'phone': '+375 (17) 123-45-67',
            'email': 'info@zdorovie.by',
            'working_hours': 'Пн-Пт 8:00-20:00, Сб 9:00-15:00',
            'description': 'Современный медицинский центр с опытными специалистами.',
            'history': '2005 — открытие первого отделения\n2012 — запуск диагностического центра\n'
                       '2018 — открытие кардиологического отделения\n2024 — запуск онлайн-записи',
            'requisites': 'ООО «Здоровье», УНП 123456789, р/с BY00 XXXX 0000 0000 0000 0000',
        })

        # Contacts
        if not Contact.objects.exists():
            staff = [
                ('Смирнов Владимир Петрович', 'Главный врач',
                 'Руководит работой центра, принимает обращения пациентов.', '1968-04-03',
                 '+375 (17) 123-45-00', 'chief@zdorovie.by', dept_therapy),
                ('Орлова Мария Сергеевна', 'Старший администратор',
                 'Запись на приём, консультации по услугам и ценам.', '1989-08-21',
                 '+375 (17) 123-45-01', 'reception@zdorovie.by', None),
                ('Лебедев Павел Игоревич', 'Заведующий хирургическим отделением',
                 'Организация хирургической помощи и плановых операций.', '1975-01-15',
                 '+375 (17) 123-45-02', 'surgery@zdorovie.by', dept_surgery),
            ]
            for name, pos, descr, bd, phone, email, dept in staff:
                Contact.objects.create(
                    name=name, position=pos, description=descr,
                    birth_date=datetime.date.fromisoformat(bd),
                    phone=phone, email=email, department=dept)

        self.seed_media_objects()
        self.stdout.write(self.style.SUCCESS('Данные успешно загружены!'))
        self.stdout.write(f'  Врачи: {Doctor.objects.count()}')
        self.stdout.write(f'  Пациенты: {Patient.objects.count()}')
        self.stdout.write(f'  Услуги: {Service.objects.count()}')
        self.stdout.write(f'  Записи: {Appointment.objects.count()}')

    def seed_media_objects(self):
        """Картинки, баннеры, партнёры, видео, сертификат и демо-покупки."""
        slugs = ['cardio', 'ecg', 'vaccine']
        for article, slug in zip(NewsArticle.objects.order_by('id')[:3], slugs):
            attach(article, 'image', f'news/{slug}.jpg')

        for contact, slug in zip(Contact.objects.order_by('id')[:3], ['smirnov', 'orlova', 'lebedev']):
            attach(contact, 'photo', f'contacts/{slug}.png')

        company = CompanyInfo.objects.first()
        if company:
            attach(company, 'logo', 'company/logo.png')
            attach(company, 'video', 'company/promo.mp4')
            if company.video_url == 'https://www.youtube.com/':
                company.video_url = ''
                company.save(update_fields=['video_url'])
            if not company.certificate:
                company.certificate = (
                    'СЕРТИФИКАТ СООТВЕТСТВИЯ № BY/112 03.01 0000123\n'
                    'Выдан: Медицинскому центру «Здоровье»\n'
                    'Подтверждает соответствие оказываемых медицинских услуг требованиям '
                    'стандартов качества и безопасности.\n'
                    'Дата выдачи: 15.03.2024. Действителен до: 15.03.2027.\n'
                    'Орган по сертификации: Национальный центр оценки качества медицинских услуг.'
                )
                company.save(update_fields=['certificate'])

        banners = [
            ('Современная диагностика', 'banners/banner1.jpg', '/services/'),
            ('Запишитесь к врачу онлайн', 'banners/banner2.jpg', '/accounts/register/'),
            ('Промокоды и скидки до 20%', 'banners/banner3.jpg', '/promos/'),
        ]
        for i, (title, path, link) in enumerate(banners):
            banner, _ = Banner.objects.get_or_create(title=title, defaults={
                'image': seed_file(path) or '', 'link': link, 'order': i})
            attach(banner, 'image', path)

        partners = [
            ('МедФарм', 'medpharm', 'https://example.com/medpharm'),
            ('БелЛаб', 'bellab', 'https://example.com/bellab'),
            ('ЗдравТех', 'zdravtech', 'https://example.com/zdravtech'),
            ('ФармаЛайн', 'pharmaline', 'https://example.com/pharmaline'),
            ('АкваМед', 'aquamed', 'https://example.com/aquamed'),
            ('ДиагПлюс', 'diagplus', 'https://example.com/diagplus'),
        ]
        for i, (name, slug, url) in enumerate(partners):
            partner, _ = Partner.objects.get_or_create(name=name, defaults={
                'logo': seed_file(f'partners/{slug}.png') or '', 'website': url, 'order': i})
            attach(partner, 'logo', f'partners/{slug}.png')
