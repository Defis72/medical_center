"""Create synthetic fixture data on the disposable Lab 4 SQLite server."""
import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path
from uuid import uuid4


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "medical_center.settings")

import django
from django.conf import settings


PASSWORD = "Lab4-demo-579!"


def seed(mode):
    from django.contrib.auth.models import User
    from django.utils import timezone
    from clinic.factories import make_appointment, make_category, make_doctor, make_patient, make_service
    from clinic.models import CartItem, CompanyInfo, PromoCode, Schedule

    suffix = uuid4().hex[:10]
    username = f"lab4_{suffix}"
    patient = make_patient(username)
    patient.user.set_password(PASSWORD)
    patient.user.save(update_fields=["password"])
    service = make_service(f"ЛР4 {suffix}", duration_minutes=30)
    if mode == "search":
        category = make_category(f"Контрольная группа {suffix}")
        service.category = category
        service.save(update_fields=["category"])
        make_service("Я", category=category)
        make_service("Очень длинное название услуги " * 6, category=category)
        long_service = make_service("Д" * 150, category=category)
        for index in range(30):
            make_service(f"Контрольная услуга {index:02}", category=category)
        CompanyInfo.objects.get_or_create(name="МЦ Здоровье", defaults={"logo": "company/logo.png"})
        return {"service_name": service.name, "service": service.pk, "suffix": suffix,
                "category": category.pk, "long_service": long_service.pk}

    doctor = make_doctor(f"doctor_{suffix}")
    for day in range(5):
        Schedule.objects.create(doctor=doctor, weekday=day, start_time=dt.time(9),
                                end_time=dt.time(17), cabinet="101")
    slot = (timezone.localtime() + dt.timedelta(days=7)).replace(hour=10, minute=0)
    while slot.weekday() > 4:
        slot += dt.timedelta(days=1)
    data = {"username": username, "password": PASSWORD, "doctor": doctor.pk,
            "service": service.pk, "service_name": service.name, "suffix": suffix,
            "slot": slot.strftime("%Y-%m-%dT%H:%M")}
    if mode == "api":
        outsider = make_patient(f"other_{suffix}")
        doctor.user.set_password(PASSWORD)
        doctor.user.save(update_fields=["password"])
        admin = User.objects.create_superuser(f"admin_{suffix}", password=PASSWORD)
        hidden = make_service(f"Скрытая {suffix}", is_active=False, duration_minutes=30)
        appointment = make_appointment(patient, doctor, services=[service])
        other_appointment = make_appointment(outsider, doctor, days=2, services=[service])
        unrelated_doctor = make_doctor(f"unrelated_{suffix}")
        item = CartItem.objects.create(user=patient.user, service=service)
        other_item = CartItem.objects.create(user=outsider.user, service=service)
        today = timezone.localdate()
        promo = PromoCode.objects.create(code=f"L4{suffix}", discount_percent=10,
                                        valid_from=today, valid_to=today + dt.timedelta(days=1))
        data.update(doctor_username=doctor.user.username, admin_username=admin.username,
                    patient=patient.pk, unrelated_patient=outsider.pk, hidden_service=hidden.pk,
                    appointment=appointment.pk, other_appointment=other_appointment.pk,
                    item=item.pk, other_item=other_item.pk, promo=promo.code.lower(),
                    unrelated_doctor=unrelated_doctor.pk,
                    new_slot=(slot + dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M"),
                    expiry=today.strftime("%m/%y"))
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["search", "booking", "api"])
    parser.add_argument("--postman-env", type=Path)
    args = parser.parse_args()
    db = settings.DATABASES["default"]
    if db["ENGINE"] != "django.db.backends.sqlite3" or not Path(db["NAME"]).name.startswith("med-lab4-"):
        parser.error("Use a disposable SQLite database named med-lab4-*.sqlite3.")
    django.setup()
    data = seed(args.mode)
    if args.postman_env:
        args.postman_env.write_text(json.dumps({
            "name": "ЛР4 — локальные синтетические данные",
            "values": [{"key": key, "value": str(value), "enabled": True}
                       for key, value in data.items()],
        }, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(data, ensure_ascii=False))
