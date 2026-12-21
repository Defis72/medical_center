# Тестирование (лабораторная работа №2)

## Структура

```
tests/
├── conftest.py                      общие фикстуры: врач с расписанием, пациенты, админ,
│                                    клиенты по ролям, book() — запись через HTTP
├── unit/                            МОДУЛЬНЫЕ: без БД и сети, зависимости — unittest.mock
│   ├── test_validators.py           возраст 18+, телефон, алгоритм Луна (мок текущей даты)
│   ├── test_forms_unit.py           форма оплаты, фильтр каталога
│   ├── test_shop_unit.py            расчёт корзины, промокод, create_order (моки ORM)
│   ├── test_models_unit.py          методы моделей на несохранённых объектах
│   └── test_views_unit.py           погода/курсы (мок requests.get и render), поиск, теги
├── integration/                     ИНТЕГРАЦИОННЫЕ: реальная тестовая БД, HTTP-заглушки
│   ├── test_database.py             ограничения, каскады, транзакция заказа, поиск по кириллице
│   ├── test_external_api.py         OpenWeatherMap / ExchangeRate-API через `responses`
│   └── test_web_views.py            роли и доступ, каталог, регистрация, отзывы, CSRF, скорость
└── scenario/                        СЦЕНАРНЫЕ: цепочки запросов, переходы состояний
    ├── test_appointment_lifecycle.py  scheduled → completed / cancelled / no_show, перенос, удаление
    ├── test_purchase_flow.py          корзина → промокод → оплата → заказ
    └── test_known_defects.py          фиксаторы дефектов BUG-01…BUG-13 (xfail strict)
```

| Уровень | Маркер | Тестов | Что заменено |
|---|---|---|---|
| Модульные | `unit` | 121 | ORM, `requests.get`, `render`, `timezone.localdate` — моками; обращение к БД запрещено pytest-django |
| Интеграционные | `integration` | 108 | внешние HTTP-сервисы — заглушками `responses` на уровне HTTP; БД — настоящая (SQLite в памяти) |
| Сценарные | `scenario` | 35 + 18 xfail | ничего: полный стек Django через тестовый HTTP-клиент |

## Как выполнены требования задания

| Требование | Где |
|---|---|
| Arrange–Act–Assert, понятные имена | все тесты; блоки помечены комментариями `# Arrange / # Act / # Assert`; имя = «что проверяем + ожидаемый результат», напр. `test_invalid_card_keeps_cart_and_creates_no_order` |
| Параметризованные тесты | `@pytest.mark.parametrize` с `ids`: `test_calculate_age_returns_full_years`, `test_payment_form_rejects_invalid_input` (10 наборов), `test_cart_summary_calculates_subtotal_discount_total`, `test_access_control_by_role` (20 наборов), `test_catalog_filters_search_and_sorting` (12), `test_registration_rejects_invalid_data` (8)… |
| Негативные тесты | исключения: `pytest.raises(ValidationError / IntegrityError)`; некорректный ввод: карты, даты, телефоны, пароли, промокоды; граничные случаи: ровно 18 лет и 18 лет без дня, скидка 1 % и 100 %, количество 1 и 20, цена «от» = «до», последний день промокода, текущий месяц срока карты |
| Независимость | БД откатывается после каждого теста; у каждой роли свой `Client`; даты считаются от «сейчас» или подменяются моком; порядок перемешивает `pytest-randomly` (повторить порядок: `-p randomly --randomly-seed=42`, отключить: `-p no:randomly`) |
| Моки в юнит-тестах | `mock.patch.object(shop, 'CartItem' / 'PromoCode' / 'Order' / 'OrderItem')`, `mock.patch.object(views.requests, 'get')`, `mock.patch('clinic.models.timezone.localdate')`, проверки `assert_called_once_with`, `assert_not_called` |
| HTTP-заглушки в интеграционных | `@responses.activate` + `responses.get(URL, json=… / status=… / body=Exception)`, сверка query-параметров `matchers.query_param_matcher`, `len(responses.calls)` — незарегистрированный запрос валит тест |
| Сценарии переходов состояний | `test_appointment_lifecycle.py` (все стрелки диаграммы), `test_full_path_book_reschedule_complete` (создание → перенос → завершение → отчёты), `test_full_purchase_with_promo` |

## Запуск

```bash
pytest tests                                  # всё: 264 passed, 18 xfailed
pytest tests -m unit                          # только модульные
pytest tests -m "integration or scenario"
pytest tests -m defect -rx                    # список известных дефектов
pytest tests -k purchase -v                   # по части имени
pytest tests --cov --cov-report=term-missing  # покрытие с непокрытыми строками
pytest tests --cov --cov-report=html          # отчёт htmlcov/index.html
```

## Покрытие

Инструмент — **pytest-cov** (обёртка над coverage.py). Настройки в `.coveragerc`:
считается весь код приложения (`source = .`), **исключены** миграции, конфигурация
(`settings.py`, `wsgi.py`, `asgi.py`, `formats/`, `apps.py`), служебные/генерирующие скрипты
(`tools/`, `clinic/factories.py`, `manage.py`) и сами тесты. Порог `fail_under = 70` — при меньшем
покрытии команда завершится с ошибкой.

Результат нового набора: **95,7 %** (1481 оператор, не покрыто 63) — полный отчёт
в [`coverage_report.txt`](coverage_report.txt). Наименее покрыты `clinic/views.py` (≈ 94 %:
ветки фильтра врачей и обработки отсутствующего профиля) и `clinic/admin.py` (≈ 92 %).
