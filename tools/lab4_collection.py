"""Generate an importable Postman v2.1 collection for the local laboratory."""
import json
from pathlib import Path


OUT = Path(__file__).resolve().parents[1] / "docs/lab4-postman.json"
items = []


def request(name, path, status=200, *, fields=None, checks=()):
    post = fields is not None
    spec = {"method": "POST" if post else "GET", "url": "{{base_url}}" + path}
    if post:
        spec["body"] = {"mode": "urlencoded", "urlencoded": [
            {"key": key, "value": value} for key, value in
            {"csrfmiddlewaretoken": "{{csrf}}", **fields}.items()
        ]}
    items.append({"name": name, "request": spec, "event": [{
        "listen": "test",
        "script": {"type": "text/javascript", "exec": [
            f'pm.test("HTTP {status}", () => pm.response.to.have.status({status}));', *checks
        ]},
    }]})


def text_contains(value):
    return f"pm.test('Содержимое', () => pm.expect(pm.response.text()).to.include({json.dumps(value, ensure_ascii=False)}));"


def redirects(path):
    return f"pm.test('Переход', () => pm.expect(pm.response.headers.get('Location')).to.include('{path}'));"


csrf = (
    "const cookie = pm.cookies.get('csrftoken');",
    "pm.test('CSRF cookie получена', () => pm.expect(cookie).to.be.a('string').and.not.empty);",
    "if (cookie) pm.collectionVariables.set('csrf', cookie);",
)
login_path = "/accounts/login/"


def login(role):
    request("Открыть форму входа " + role, login_path, checks=csrf)
    request("Войти как " + role, login_path, 302,
            fields={"username": "{{" + role + "}}", "password": "{{password}}"},
            checks=(*csrf, "pm.test('Создана сессия', () => pm.expect(pm.cookies.get('sessionid')).to.be.a('string').and.not.empty);"))


def logout():
    request("Завершить сессию", "/accounts/logout/", 302, fields={})


request("Гость получает отказ JSON", "/api/services/", 401, checks=(
    "pm.test('Контракт ошибки', () => pm.expect(pm.response.json()).to.eql({detail: 'Authentication required'}));",
))
for path in ("/cabinet/", "/doctor/cabinet/", "/admin-panel/appointments/",
             "/admin-panel/statistics/", "/api/weather/", "/api/exchange/"):
    request("Прямой URL без входа " + path, path, 302, checks=(redirects(login_path),))
request("Неизвестная ручка API", "/api/unknown/", 404, checks=(
    r"pm.test('Нет внутренних сведений', () => pm.expect(pm.response.text()).not.to.match(/Traceback|\.py, line \d+|Using the URLconf|SELECT .* FROM/i));",
))
request("Главная", "/", checks=(text_contains("Здоровье"),))
request("Каталог, фильтр и поиск", "/services/?search={{suffix}}&min_price=40&max_price=40",
        checks=("pm.test('Найдена услуга стенда', () => pm.expect(pm.response.text()).to.include(pm.environment.get('service_name')));",))
request("Перевернутый диапазон", "/services/?min_price=100&max_price=1",
        checks=(text_contains("Минимальная цена больше максимальной"),))
request("Карточка услуги", "/services/{{service}}/", checks=(text_contains("40"),))
request("Несуществующая услуга", "/services/999999999/", 404)
request("Список врачей", "/doctors/", checks=(text_contains("Иван"),))
request("Карточка врача", "/doctors/{{doctor}}/", checks=(text_contains("Иван"),))
request("Промокоды", "/promos/", checks=(text_contains("Акции и промокоды"),))
request("Форма регистрации", "/accounts/register/", checks=csrf)
registration = {"username": "registered_{{suffix}}", "first_name": "Анна", "last_name": "Иванова",
                "email": "lab4-{{suffix}}@example.test", "birth_date": "1995-01-01",
                "password1": "{{password}}", "password2": "{{password}}"}
request("Регистрация с несовпадающими паролями", "/accounts/register/",
        fields={**registration, "password2": "Different567!"}, checks=(text_contains("не совпадают"),))
request("Регистрация", "/accounts/register/", 302, fields=registration, checks=csrf)
logout()
request("Форма входа", login_path, checks=csrf)
request("Вход с неверным паролем", login_path, fields={"username": "{{username}}", "password": "Wrong!"}, checks=(
    "pm.test('Сессия не выдана', () => pm.expect(pm.cookies.get('sessionid')).to.not.be.ok);",))
login("username")
request("Услуги в сессии", "/api/services/", checks=(
    "const payload = pm.response.json();",
    "pm.test('Количество совпало', () => pm.expect(payload.count).to.eql(payload.results.length));",
    "pm.test('Поля и значения услуги', () => pm.expect(payload.results.find(x => x.id === +pm.environment.get('service')))"
    ".to.eql({id: +pm.environment.get('service'), name: pm.environment.get('service_name'), category: 'Диагностика', price: '40.00', duration_minutes: 30}));",
    "pm.test('Скрытая услуга исключена', () => pm.expect(payload.results.some(x => x.id === +pm.environment.get('hidden_service'))).to.eql(false));",
))
request("Личный кабинет", "/cabinet/", checks=(text_contains("Личный кабинет"),))
request("Профиль", "/accounts/profile/", checks=(text_contains("Мой профиль"),))
request("Погода — демо", "/api/weather/?city=Минск", checks=(text_contains("Минск"), text_contains("демо-режим")))
request("Курсы — демо", "/api/exchange/", checks=(text_contains("USD"), text_contains("EUR"), text_contains("RUB")))
request("Форма записи", "/appointment/create/", checks=(text_contains("appointment_date"),))
booking = {"doctor": "{{doctor}}", "services": "{{service}}", "notes": "ЛР4 {{suffix}}", "appointment_date": "{{slot}}"}
request("Запись в прошлом", "/appointment/create/", fields={**booking, "appointment_date": "2000-01-01T10:00"},
        checks=(text_contains("Дата записи не может быть в прошлом"),))
request("Запись на приём", "/appointment/create/", 302, fields=booking, checks=(redirects("/cabinet/"),))
request("Чужая запись не отменяется", "/appointment/{{other_appointment}}/cancel/", 404, fields={})
request("Своя запись отменяется", "/appointment/{{appointment}}/cancel/", 302, fields={},
        checks=(redirects("/cabinet/"),))
request("Неадмину нельзя открыть статистику", "/admin-panel/statistics/", 403)
request("Корзина", "/cart/", checks=(text_contains("Корзина заказа"),))
request("Добавить активную услугу", "/cart/add/{{service}}/", 302, fields={})
request("Отклонить неактивную услугу", "/cart/add/{{hidden_service}}/", 404, fields={})
request("Уменьшить количество", "/cart/update/{{item}}/", 302, fields={"action": "dec"})
request("Чужая позиция не меняется", "/cart/update/{{other_item}}/", 404, fields={"action": "inc"})
request("Удалить позицию", "/cart/remove/{{item}}/", 302, fields={})
request("Добавить перед оплатой", "/cart/add/{{service}}/", 302, fields={})
request("Применить промокод в нижнем регистре", "/cart/promo/", 302, fields={"code": "{{promo}}"})
request("Оплата со скидкой", "/cart/checkout/", checks=(text_contains("card_holder"), text_contains("36,00")))
card = {"card_holder": "ANNA IVANOVA", "card_number": "4111111111111111", "expiry": "{{expiry}}", "cvc": "123"}
request("Отклонить неверную карту", "/cart/checkout/",
        fields={**card, "card_number": "4111111111111112"}, checks=(text_contains("card_number"),))
request("Успешная оплата", "/cart/checkout/", 302, fields=card, checks=(
    "const location = pm.response.headers.get('Location') || '';",
    "pm.test('Выдан новый заказ', () => pm.expect(location).to.match(/^\\/orders\\/\\d+\\/$/));",
    "if (location) pm.collectionVariables.set('order_path', location);",
))
request("Заказ виден владельцу", "{{order_path}}", checks=(text_contains("Оплачено"), text_contains("36,00")))
request("Пустая корзина после оплаты", "/cart/", checks=(text_contains("Корзина пуста"),))
request("Отзывы", "/reviews/", checks=(text_contains("Отзывы"),))
request("Форма отзыва", "/reviews/add/", checks=(text_contains("rating"),))
review = {"doctor": "{{doctor}}", "rating": "5", "text": "Отзыв на модерации {{suffix}}"}
request("Короткий отзыв", "/reviews/add/", fields={**review, "text": "Кратко"},
        checks=(text_contains("не менее 10 символов"),))
request("Отправить отзыв", "/reviews/add/", 302, fields=review, checks=(redirects("/reviews/"),))
request("Отзыв скрыт до проверки", "/reviews/", checks=(
    "pm.test('Текст скрыт', () => pm.expect(pm.response.text()).not.to.include('Отзыв на модерации ' + pm.environment.get('suffix')));",
))
logout()
login("doctor_username")
request("Кабинет врача", "/doctor/cabinet/", checks=(text_contains("Кабинет врача"),))
request("Карта своего пациента", "/doctor/patient/{{patient}}/", checks=(text_contains("Сидорова"),))
request("Чужой заказ запрещён", "{{order_path}}", 403)
logout()
login("admin_username")
request("Администратор видит заказ", "{{order_path}}", checks=(text_contains("Оплачено"),))
request("Список записей", "/admin-panel/appointments/?doctor={{doctor}}", checks=(text_contains("Сидорова"),))
edit = "/admin-panel/appointment/{{other_appointment}}/edit/"
request("Форма управления записью", edit, checks=(text_contains("appointment_date"),))
request("Перенос администратором", edit, 302,
        fields={**booking, "appointment_date": "{{new_slot}}", "status": "scheduled"},
        checks=(redirects("/admin-panel/appointments/"),))
request("Завершение администратором", edit, 302,
        fields={**booking, "appointment_date": "{{new_slot}}", "status": "completed"})
request("Статистика после завершения", "/admin-panel/statistics/", checks=(text_contains("Статистика"), text_contains("40")))
request("Форма удаления", "/admin-panel/appointment/{{other_appointment}}/delete/", checks=(text_contains("Удалить"),))
request("Удаление администратором", "/admin-panel/appointment/{{other_appointment}}/delete/", 302, fields={})
request("Удалённая запись недоступна", edit, 404)
logout()

OUT.write_text(json.dumps({
    "info": {"name": "Медицинский центр — ЛР4",
             "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"},
    "variable": [{"key": "base_url", "value": "http://127.0.0.1:8044"},
                 {"key": "csrf", "value": ""}, {"key": "order_path", "value": ""}],
    "item": items,
}, indent=2, ensure_ascii=False) + "\n")
