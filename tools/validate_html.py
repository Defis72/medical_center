"""Сохраняет HTML всех страниц сайта и проверяет его валидатором W3C (Nu Html Checker, vnu.jar).

Запуск из корня проекта (нужны Java и vnu.jar):
    python tools/validate_html.py --vnu путь/к/vnu.jar
Без --vnu страницы только сохраняются в папку html_dump/ (можно проверить на https://validator.w3.org/#validate_by_upload).
Перед запуском: python manage.py migrate && python manage.py load_data
Отчёт выводится в консоль и сохраняется в html_dump/report.txt.
"""
import argparse
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'medical_center.settings')

import django  # noqa: E402

django.setup()
from django.contrib.auth.models import User  # noqa: E402
from django.test import Client  # noqa: E402
from django.test.utils import setup_test_environment  # noqa: E402
from django.urls import reverse  # noqa: E402

from clinic.models import CartItem, Doctor, Service  # noqa: E402

PUBLIC = ['clinic:home', 'clinic:service_list', 'clinic:doctor_list', 'clinic:promo_list', 'clinic:reviews',
          'clinic:html_demo', 'pages:about', 'pages:news', 'pages:glossary', 'pages:contacts', 'pages:privacy',
          'pages:vacancies', 'accounts:login', 'accounts:register']


def dump(client, name, url, out):
    response = client.get(url, follow=True)
    path = out / f'{name}.html'
    path.write_bytes(response.content)
    return path, response.status_code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--vnu', help='путь к vnu.jar')
    args = parser.parse_args()
    out = ROOT / 'html_dump'
    out.mkdir(exist_ok=True)
    setup_test_environment()
    files = []

    guest = Client()
    for name in PUBLIC:
        files.append(dump(guest, name.replace(':', '_'), reverse(name), out))
    service = Service.objects.filter(is_active=True).first()
    doctor = Doctor.objects.first()
    files.append(dump(guest, 'service_detail', reverse('clinic:service_detail', args=[service.pk]), out))
    files.append(dump(guest, 'doctor_detail', reverse('clinic:doctor_detail', args=[doctor.pk]), out))

    client = Client()
    client.login(username='pat_sokolov', password='patient123')
    CartItem.objects.get_or_create(user=User.objects.get(username='pat_sokolov'), service=service)
    for name in ['clinic:client_cabinet', 'clinic:cart', 'clinic:checkout', 'clinic:appointment_create',
                 'accounts:profile', 'clinic:review_create']:
        files.append(dump(client, name.replace(':', '_'), reverse(name), out))
    CartItem.objects.filter(user__username='pat_sokolov').delete()

    doc = Client()
    doc.login(username='doc_ivanov', password='doctor123')
    files.append(dump(doc, 'doctor_cabinet', reverse('clinic:doctor_cabinet'), out))

    admin = Client()
    admin.login(username='admin', password='admin123')
    for name in ['clinic:admin_appointments', 'clinic:statistics']:
        files.append(dump(admin, name.replace(':', '_'), reverse(name), out))

    for path, status in files:
        print(f'{status} {path.name}')
    if not args.vnu:
        print('HTML сохранён в', out)
        return
    result = subprocess.run(['java', '-jar', args.vnu] + [str(p) for p, _ in files],
                            capture_output=True, text=True)
    report = (result.stdout + result.stderr)
    (out / 'report.txt').write_text(report, encoding='utf-8')
    print(report if report.strip() else 'Ошибок и предупреждений нет.')


if __name__ == '__main__':
    main()
