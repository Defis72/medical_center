"""Параметризованные тесты в стиле pytest (pytest.mark.parametrize)."""
import pytest
from django.core.exceptions import ValidationError

from clinic.models import phone_validator


@pytest.mark.parametrize('phone', [
    '+375 (29) 123-45-67',
    '+375 (33) 000-00-00',
    '+375 (44) 999-99-99',
    '+375 (25) 111-22-33',
])
def test_valid_phones(phone):
    phone_validator(phone)


@pytest.mark.parametrize('phone', [
    '80291234567',
    '+375291234567',
    '+375 (29) 1234567',
    '+375 (2) 123-45-67',
    '+7 (29) 123-45-67',
    '',
])
def test_invalid_phones(phone):
    with pytest.raises(ValidationError):
        phone_validator(phone)
