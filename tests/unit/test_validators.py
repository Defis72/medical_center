"""Модульные тесты валидаторов: возраст 18+, телефон, алгоритм Луна.

Без БД: pytest-django запрещает обращение к базе в тестах без фикстуры `db`,
поэтому, если код случайно пойдёт в БД, тест упадёт. Текущая дата подменяется моком.
"""
import datetime
from unittest import mock

import pytest
from django.core.exceptions import ValidationError

from clinic.forms import luhn_valid
from clinic.models import calculate_age, phone_validator, validate_adult

pytestmark = pytest.mark.unit

TODAY = datetime.date(2026, 10, 25)


# ------------------------------------------------------------------ calculate_age

@pytest.mark.parametrize('birth, expected', [
    (datetime.date(2008, 10, 25), 18),   # день рождения сегодня — уже 18
    (datetime.date(2008, 10, 26), 17),   # день рождения завтра — ещё 17
    (datetime.date(2008, 10, 24), 18),   # вчера исполнилось 18
    (datetime.date(1990, 1, 1), 36),
    (datetime.date(2026, 10, 25), 0),    # родился сегодня
], ids=['birthday-today', 'birthday-tomorrow', 'birthday-yesterday', 'adult', 'newborn'])
def test_calculate_age_returns_full_years(birth, expected):
    # Arrange — данные в параметрах
    # Act
    age = calculate_age(birth, today=TODAY)
    # Assert
    assert age == expected


def test_calculate_age_for_leap_day_birth_counts_birthday_on_march_first():
    # Arrange
    birth = datetime.date(2008, 2, 29)
    # Act
    before, after = (calculate_age(birth, datetime.date(2026, 2, 28)),
                     calculate_age(birth, datetime.date(2026, 3, 1)))
    # Assert
    assert (before, after) == (17, 18)


# ------------------------------------------------------------------ validate_adult (мок текущей даты)

@pytest.fixture
def fixed_today():
    with mock.patch('clinic.models.timezone.localdate', return_value=TODAY) as m:
        yield m


@pytest.mark.parametrize('birth', [
    datetime.date(2008, 10, 25),     # ровно 18 — граница, допускается
    datetime.date(1950, 5, 5),
])
def test_validate_adult_accepts_18_and_older(fixed_today, birth):
    # Act / Assert: исключения нет
    validate_adult(birth)
    fixed_today.assert_called()


@pytest.mark.parametrize('birth, message', [
    (datetime.date(2008, 10, 26), 'старше 18'),        # 18 лет без одного дня
    (datetime.date(2015, 1, 1), 'старше 18'),
    (datetime.date(2026, 10, 26), 'в будущем'),        # дата в будущем
], ids=['one-day-short', 'child', 'future'])
def test_validate_adult_rejects_minors_and_future_dates(fixed_today, birth, message):
    # Act
    with pytest.raises(ValidationError) as exc:
        validate_adult(birth)
    # Assert
    assert message in exc.value.messages[0]


# ------------------------------------------------------------------ телефон

@pytest.mark.parametrize('phone', [
    '+375 (29) 123-45-67', '+375 (33) 000-00-00', '+375 (44) 999-99-99', '+375 (25) 111-22-33',
])
def test_phone_validator_accepts_belarus_format(phone):
    phone_validator(phone)


@pytest.mark.parametrize('phone', [
    '', '80291234567', '+375291234567', '+375 (29) 1234567', '+375 (2) 123-45-67',
    '+7 (29) 123-45-67', '+375 (29) 123-45-678', ' +375 (29) 123-45-67',
])
def test_phone_validator_rejects_other_formats(phone):
    with pytest.raises(ValidationError):
        phone_validator(phone)


# ------------------------------------------------------------------ алгоритм Луна

@pytest.mark.parametrize('number, expected', [
    ('4242424242424242', True),
    ('4111111111111111', True),
    ('5555555555554444', True),
    ('4242424242424241', False),
    ('1234567812345678', False),
    ('0000000000000000', True),     # формально корректен — граничный случай
])
def test_luhn_valid(number, expected):
    assert luhn_valid(number) is expected
