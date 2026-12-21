"""Defensive checks against synthetic data on the isolated test database."""
import pytest
from django.test import Client
from django.urls import path

from clinic.factories import make_doctor, make_patient


pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def simulated_failure(request):
    raise RuntimeError("LAB4_INTERNAL_MARKER /private/example.py SELECT sample FROM records")


urlpatterns = [path("lab4-test-error/", simulated_failure)]


def test_lab4_production_error_is_generic_but_logged(settings, caplog):
    settings.DEBUG = False
    settings.ROOT_URLCONF = __name__
    client = Client(raise_request_exception=False)

    result = client.get("/lab4-test-error/")

    assert result.status_code == 500
    for value in ("LAB4_INTERNAL_MARKER", "/private/example.py", "SELECT sample", "Traceback"):
        assert value not in result.content.decode()
    assert any(record.name == "django.request" and record.levelname == "ERROR"
               for record in caplog.records)


@pytest.mark.xfail(strict=True, reason="SEC-01: карточка пациента доступна невзаимосвязанному врачу")
def test_lab4_unrelated_doctor_cannot_view_patient_card(doctor_client, doctor, patient):
    patient.doctors.add(doctor)
    unrelated_patient = make_patient("lab4_unrelated")
    unrelated_doctor = make_doctor("lab4_other_doctor")
    unrelated_patient.doctors.add(unrelated_doctor)
    assert doctor_client.get(f"/doctor/patient/{patient.pk}/").status_code == 200

    response = doctor_client.get(f"/doctor/patient/{unrelated_patient.pk}/")

    assert response.status_code in (403, 404)
