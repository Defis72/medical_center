# Медицинский центр «Здоровье»

Веб-приложение частного медицинского центра: каталог услуг и врачей, онлайн-запись на приём,
покупка услуг с промокодами, личные кабинеты клиента и врача, отчёты и статистика для администратора.

| | |
|---|---|
| **Назначение** | Перевести запись на приём и продажу услуг из телефона и регистратуры в онлайн, дать врачам расписание и список пациентов, а владельцу — отчёты о продажах |
| **Целевые пользователи** | **Гость**: смотрит услуги, врачей, новости, цены. **Клиент (пациент)**: записывается, отменяет запись, покупает услуги, оставляет отзывы. **Врач**: смотрит расписание, записавшихся пациентов, карты пациентов. **Администратор (владелец)**: управляет записями и справочниками, смотрит статистику |
| **Документация** | требования — [`docs/requirements.md`](docs/requirements.md), верификация — [`docs/verification.md`](docs/verification.md), дефекты — [`ISSUES.md`](ISSUES.md), диаграмма состояний — [`docs/state_diagram.md`](docs/state_diagram.md), тестирование — [`docs/testing.md`](docs/testing.md), **гайд по запуску и защите — [`docs/GUIDE.md`](docs/GUIDE.md)** |

## Стек технологий

| Слой | Технология |
|---|---|
| Язык | Python 3.12 (проверено также на 3.13) |
| Веб-фреймворк | Django 5.2 (MVT: модели, представления, шаблоны), Django Admin |
| СУБД | SQLite 3 — локально и в тестах; PostgreSQL 16 — в продакшене (`DATABASE_URL`, `dj-database-url`) |
| Фронтенд | HTML5-шаблоны Django, Bootstrap 5, Chart.js (диаграммы статистики), ванильный JS (маски ввода, валидация) |
| HTTP-клиент | `requests` (внешние API) |
| Конфигурация | `python-decouple` (`.env`), `pytz` (часовые пояса) |
| Статика | WhiteNoise |
| Тесты | pytest, pytest-django, pytest-cov, responses (HTTP-заглушки), pytest-randomly, unittest.mock |
| Развёртывание | Docker, docker-compose (web + PostgreSQL), Render.com (`render.yaml`), gunicorn |

## Архитектура

Классическое монолитное Django-приложение по схеме MVT. Запрос проходит цепочку middleware,
диспетчер URL передаёт его представлению (view) нужного приложения; представление работает с моделями
через ORM и формирует HTML по шаблону. Внешние API вызываются синхронно из представлений.

![Архитектура](docs/diagrams/architecture.png)

```mermaid
flowchart LR
    B[Браузер] -->|HTTP| MW[Middleware<br/>Session · CSRF · Auth · WhiteNoise]
    MW --> URL[medical_center/urls.py]
    URL --> C[clinic]
    URL --> A[accounts]
    URL --> P[pages]
    URL --> ADM[Django Admin]
    C & A & P --> T[templates/]
    C & A & P & ADM --> ORM[(ORM: clinic/models.py)]
    ORM --> DB[(SQLite / PostgreSQL)]
    C -->|requests, timeout 5 с| OWM[OpenWeatherMap API]
    C -->|requests, timeout 5 с| XR[ExchangeRate-API]
    C --> FS[[media/ · logs/]]
```

Исходники диаграмм (PlantUML) лежат в [`docs/diagrams/`](docs/diagrams/).

## Модули

| Модуль | Ответственность |
|---|---|
| `medical_center/` | Конфигурация проекта: `settings.py` (БД, логирование, часовой пояс, ключи API из `.env`), корневой `urls.py`, `wsgi.py`/`asgi.py`, формат дат DD/MM/YYYY (`formats/`) |
| `clinic/models.py` | Доменная модель: отделения, специализации, врачи, пациенты, профили, расписание, услуги и категории, **записи на приём**, диагнозы, отзывы, промокоды, корзина, заказы, контент сайта. Валидаторы: телефон `+375 (XX) XXX-XX-XX`, возраст 18+ |
| `clinic/views.py` | Главная, каталог услуг (поиск/фильтр/сортировка), врачи, кабинеты клиента и врача, запись и отмена, админ-панель записей, статистика, отзывы, внешние API (погода, курсы), JSON API `/api/services/` |
| `clinic/views_shop.py` + `clinic/shop.py` | Корзина, промокод, оплата (имитация), заказы. `shop.py` — чистая логика расчёта суммы и оформления заказа в транзакции |
| `clinic/forms.py` | Формы и серверная валидация: запись (дата не в прошлом, врач свободен), отзыв, фильтры, оплата (Луна, срок карты, CVC) |
| `clinic/search.py` | Регистронезависимый поиск по кириллице, одинаковый для SQLite и PostgreSQL |
| `clinic/admin.py` | Регистрация всех моделей в Django Admin: фильтры, поиск, inline-формы |
| `clinic/context_processors.py`, `templatetags/` | Общие данные шаблонов (роль, часовой пояс, корзина), вывод дат в поясе пользователя и UTC, текстовый календарь |
| `clinic/management/commands/load_data.py` | Загрузка демо-данных (врачи, клиенты, услуги, записи, контент) — идемпотентна |
| `accounts/` | Регистрация (создаёт `User` + `UserProfile` + `Patient`), вход/выход, редактирование профиля |
| `pages/` | Информационные страницы: о компании, новости, словарь (FAQ), контакты, политика, вакансии |
| `templates/`, `static/` | HTML-шаблоны, иконки, демо-медиа |
| `tests/` | Набор тестов лабораторной №2: `unit/`, `integration/`, `scenario/` (см. [`docs/testing.md`](docs/testing.md)) |
| `clinic/test_*.py`, `*/tests.py` | Ранее написанные тесты проекта (Django TestCase) |
| `tools/` | Служебные скрипты: валидация HTML, генерация демо-ассетов |

## Точки интеграции

Материалы новых лабораторных: [ЛР3 — план и протокол тестирования](docs/lab3.md),
[ЛР4 — браузеры, API и безопасность](docs/lab4.md),
[ЛР5 — нагрузка, линтер и трассируемость](docs/lab5.md).

| Точка | Что и как | Где в коде |
|---|---|---|
| **БД** | Django ORM. SQLite-файл `db.sqlite3` локально; PostgreSQL по переменной `DATABASE_URL`. Миграции в `*/migrations/`. Для SQLite регистрируется функция `PY_LOWER` (поиск по кириллице) | `settings.py`, `clinic/models.py`, `clinic/search.py`, `clinic/apps.py` |
| **OpenWeatherMap** | `GET https://api.openweathermap.org/data/2.5/weather?q=<город>&appid=<ключ>&units=metric&lang=ru`, таймаут 5 с. Без ключа — демо-данные | `WeatherAPIView` в `clinic/views.py`, ключ `OPENWEATHER_API_KEY` |
| **ExchangeRate-API** | `GET https://v6.exchangerate-api.com/v6/<ключ>/latest/BYN`, таймаут 5 с, берутся USD/EUR/RUB | `ExchangeAPIView`, ключ `EXCHANGERATE_API_KEY` |
| **Собственный JSON API** | `GET /api/services/` — список активных услуг; 401 без входа | `ServiceJSONAPIView` |
| **Файловая система** | `media/` — загруженные фото врачей, новостей, баннеры, видео (`ImageField`/`FileField`); `seed_media/` → `media/` при `load_data`; `logs/django.log` — журнал; `staticfiles/` — собранная статика | `settings.py` (`MEDIA_ROOT`, `LOGGING`), `load_data.py` |
| **Переменные окружения** | `.env`: `SECRET_KEY`, `DEBUG`, `LOG_LEVEL`, `DATABASE_URL`, ключи API, `ALLOWED_HOSTS` | `.env.example` |
| **CDN** | Bootstrap, Bootstrap Icons, Chart.js подключаются в `templates/base.html` | шаблоны |

## Сборка и запуск

Подробная пошаговая инструкция с типичными ошибками — в [`docs/GUIDE.md`](docs/GUIDE.md).

### Windows (самый простой путь)

Установите Python 3.12 (галочка *Add Python to PATH*) и дважды щёлкните `start_windows.bat` —
он создаст окружение, установит зависимости, применит миграции, загрузит демо-данные, создаст
администратора `admin` / `admin123` и запустит сервер на <http://127.0.0.1:8000>.

### Вручную (Windows / Linux / macOS)

```bash
python -m venv venv
# Windows: venv\Scripts\activate      Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env            # Linux/macOS: cp .env.example .env
python manage.py migrate
python manage.py load_data
python manage.py createsuperuser  # например admin / admin123
python manage.py runserver
```

### Docker (PostgreSQL)

```bash
docker compose up --build         # сайт: http://localhost:8000, админ: admin / admin12345
```

### Тесты и покрытие

```bash
pytest tests                                  # новый набор: unit + integration + scenario
pytest tests -m unit                          # только модульные (или integration / scenario / defect)
pytest tests --cov --cov-report=term-missing  # покрытие (порог 70 % задан в .coveragerc)
pytest tests --cov --cov-report=html          # HTML-отчёт в htmlcov/index.html
pytest                                        # все тесты проекта, включая старые
```

Текущий результат: **264 passed, 18 xfailed** (xfail — тесты-фиксаторы дефектов из `ISSUES.md`),
покрытие **95,7 %** — отчёт в [`docs/coverage_report.txt`](docs/coverage_report.txt).

## Демо-учётные записи

| Роль | Логин | Пароль |
|---|---|---|
| Администратор | `admin` | `admin123` (Docker: `admin12345`) |
| Врач | `doc_ivanov`, `doc_petrov`, `doc_sidorova`, `doc_kozlov` | `doctor123` |
| Клиент | `pat_sokolov`, `pat_novikova`, `pat_fedorov` и др. (11 шт.) | `patient123` |

Описание страниц, соответствие требованиям прошлой лабораторной и инструкции по деплою на Render
сохранены в [`docs/LAB5_NOTES.md`](docs/LAB5_NOTES.md).
