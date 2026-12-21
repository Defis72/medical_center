# Верификация требований

Цель: убедиться, что каждое требование из [`requirements.md`](requirements.md) **проверяемо**
(для него можно сформулировать однозначный способ проверки с ожидаемым результатом), и сверить
требования с работающим приложением. Расхождения зарегистрированы в [`../ISSUES.md`](../ISSUES.md).

## 1. Методы проверки

| Код | Метод | Как выполняется |
|---|---|---|
| **Т** | Тестирование (автотест) | pytest-тест из папки `tests/`; результат «прошёл / упал» однозначен |
| **Д** | Демонстрация | ручной сценарий в браузере на демо-данных (`python manage.py load_data`) с ожидаемым результатом |
| **И** | Инспекция | просмотр кода, конфигурации или документа по чек-листу |
| **А** | Анализ | расчёт/измерение по данным (метрики, логи, отчёт покрытия) |

## 2. Шаг 1 — переформулирование непроверяемых требований

При первом проходе часть требований была записана так, что способ проверки сформулировать нельзя
(нет измеримого критерия). Они переписаны; в спецификацию вошли уже исправленные формулировки.

| Было (черновик) | Почему непроверяемо | Стало |
|---|---|---|
| «Сайт должен работать быстро» | «быстро» не измеряется | **NFR-01**: ответ < 1 с в 90 % из 10 запросов на демо-данных |
| «Система должна быть безопасной» | нет критерия, что считать безопасностью | **NFR-02**: хэш паролей, CSRF (запрос без токена → 403), данные карты не хранятся в БД, серверная проверка доступа |
| «Интерфейс должен быть удобным» | субъективно | **NFR-08**: HTML5-ограничения в ключевых формах, ошибка рядом с полем, нет горизонтальной прокрутки при 360 px |
| «Система должна надёжно работать с внешними сервисами» | «надёжно» не определено | **NFR-03 / FR-21**: при таймауте, 4xx/5xx, некорректном JSON — ответ 200 с текстом ошибки, таймаут 5 с |
| «Код должен быть хорошо протестирован» | нет порога | **NFR-05**: покрытие ≥ 70 % строк, тесты проходят в случайном порядке |
| «Нельзя записаться на занятое время» | не сказано, что такое «занятое» (точное совпадение? пересечение?) | **FR-09**: пересечение с интервалом `[начало; начало+30 мин)` любой записи «Запланировано» |
| «Клиент может отменить запись» | не определено, какую и когда | **FR-11**: только свою, только `scheduled`, только до начала приёма; чужая → 404, GET → 405 |
| «Промокоды дают скидку» | нет правил расчёта и границ | **FR-14**: формула, округление ROUND_HALF_UP, процент 1…100, итог ≥ 0 |
| «Врач видит, сколько заработал» | непонятно, что считать заработком | **FR-17**: сумма стоимости услуг приёмов в статусе `completed` |
| «Только взрослые пользователи» | не указано, на какую дату и как считать | **FR-05**: полных 18 лет на сегодняшнюю дату; граница — день 18-летия включительно |
| «Система должна снизить нагрузку на регистратуру» (BR-1) | цель без меры | BR-1: ≥ 50 % записей создаются пациентами через сайт — проверка анализом данных `Appointment` |

## 3. Шаг 2 — способ проверки каждого требования и сверка с приложением

Сверка выполнена 25.10.2026: автотесты `pytest tests` + ручной прогон сценариев на демо-данных
(`load_data`, пользователи `pat_sokolov`, `doc_ivanov`, `admin`).
Результат: ✅ — соответствует, ❌ — расхождение (дефект), ⏳ — проверяется после внедрения.

### Бизнес-требования

| ID | Метод | Способ проверки | Результат |
|---|---|---|---|
| BR-1 | А | Через месяц после запуска: доля записей, созданных через `/appointment/create/` (по логам «Новая запись») от общего числа `Appointment` ≥ 50 % | ⏳ после внедрения |
| BR-2 | Т | `test_double_booking_same_slot_is_rejected`, `test_bug04_overlapping_slot_is_rejected` | ❌ BUG-04 (пересечения допускаются) |
| BR-3 | Т, Д | `test_full_purchase_with_promo`; демонстрация покупки | ✅ |
| BR-4 | Т, Д | `test_completed_visit_is_counted_as_sale_in_statistics`; открыть `/admin-panel/statistics/` | ✅ |
| BR-5 | Т | `test_registration_rejects_invalid_data[17-years]`, `test_card_data_is_not_stored`, `test_registration_creates_user_profile_patient_and_logs_in` (хэш) | ✅ |

### Пользовательские требования

| ID | Метод | Способ проверки | Результат |
|---|---|---|---|
| UR-1 | Т, Д | `test_catalog_filters_search_and_sorting` (12 наборов) + демонстрация поиска «процед» | ❌ BUG-10, BUG-12 (частично) |
| UR-2 | Т | `test_booking_creates_scheduled_appointment_visible_in_both_cabinets` | ❌ BUG-03, BUG-04, BUG-05, BUG-13 |
| UR-3 | Т | `test_scheduled_to_cancelled_by_patient`, `test_patient_cannot_cancel_someone_elses_appointment` | ❌ BUG-01, BUG-02 |
| UR-4 | Т | `test_full_purchase_with_promo`, `test_invalid_card_keeps_cart_and_creates_no_order` | ❌ BUG-09 |
| UR-5 | Т, Д | `test_access_control_by_role[doctor_cabinet-doctor]`, `test_patient_detail_open_for_doctor_only` | ❌ BUG-06 |
| UR-6 | Т | `test_scheduled_to_final_status_by_admin`, `test_reschedule_keeps_status_and_changes_date`, `test_admin_deletes_appointment` | ❌ BUG-11 |
| UR-7 | Т, Д | `test_completed_visit_is_counted_as_sale_in_statistics` | ✅ |
| UR-8 | Т | `tests/integration/test_external_api.py` (14 тестов) | ✅ |

### Функциональные требования

| ID | Метод | Способ проверки (ожидаемый результат) | Результат |
|---|---|---|---|
| FR-01 | Т | `test_catalog_filters_search_and_sorting[{'search': 'Скрытая'}]` → пусто; `test_services_api_returns_only_active_services_as_json` → count = 1 | ✅ |
| FR-02 | Т | `test_catalog_filters_search_and_sorting` (цены, граница «включительно», длительность), `test_catalog_filter_by_category`, `test_catalog_min_greater_than_max_shows_message`, `test_bug12_search_still_applies_when_price_range_invalid` | ❌ BUG-12 |
| FR-03 | Т | `test_search_filter_is_case_insensitive_for_cyrillic` (5 наборов, реальная БД) | ✅ |
| FR-04 | Т | `test_catalog_filters_search_and_sorting` (сортировки и `sort=hack`) | ✅ |
| FR-05 | Т | `test_registration_creates_user_profile_patient_and_logs_in`, `test_registration_rejects_invalid_data` (8 наборов), `test_registration_accepts_exactly_18_years`, `test_validate_adult_*` | ✅ |
| FR-06 | Т | `test_registration_rejects_invalid_data[pw-mismatch, pw-short]`, `test_bug07_weak_password_is_rejected`, `test_bug08_email_must_be_unique` | ❌ BUG-07, BUG-08 |
| FR-07 | Т | `test_access_control_by_role[appointment_create-guest]` → 302 на вход; `test_bug13_doctor_does_not_see_booking_form` | ❌ BUG-13 |
| FR-08 | Т | `test_booking_with_invalid_date_is_rejected` (4 набора), `test_booking_creates_scheduled_appointment_…` | ✅ |
| FR-09 | Т | `test_double_booking_same_slot_is_rejected`, `test_same_slot_is_free_again_after_cancellation`, `test_bug04_overlapping_slot_is_rejected` | ❌ BUG-04 |
| FR-10 | Т | `test_bug03_inactive_doctor_cannot_be_booked`, `test_bug05_booking_outside_working_hours_is_rejected` | ❌ BUG-03, BUG-05 |
| FR-11 | Т | `test_scheduled_to_cancelled_by_patient`, `test_patient_cannot_cancel_someone_elses_appointment` (404), `test_cancel_by_get_is_not_allowed` (405), `test_bug01_…`, `test_bug02_…` | ❌ BUG-01, BUG-02 |
| FR-12 | Т | `tests/scenario/test_appointment_lifecycle.py` (все переходы диаграммы), `test_bug11_completed_cannot_return_to_scheduled` | ❌ BUG-01, BUG-11 |
| FR-13 | Т | `test_full_purchase_with_promo`, `test_quantity_bounds_1_to_20`, `test_cannot_add_inactive_service`, `test_cannot_change_someone_elses_cart_item`, `test_cart_item_unique_per_user_and_service` | ✅ |
| FR-14 | Т | `test_cart_summary_calculates_subtotal_discount_total` (6 наборов, граница 1 % и 100 %), `test_promo_is_currently_valid` (6 наборов), `test_find_valid_promo_*`, `test_bug09_*` | ❌ BUG-09 |
| FR-15 | Т | `test_payment_form_*` (16 наборов), `test_full_purchase_with_promo`, `test_create_order_is_atomic_when_items_fail_to_save`, `test_checkout_with_empty_cart_redirects_to_cart`, `test_deleting_service_keeps_order_history` | ✅ |
| FR-16 | Т | `test_order_is_visible_only_to_owner_and_admin` | ✅ |
| FR-17 | Т | `test_access_control_by_role[doctor_cabinet-*]`, `test_bug06_doctor_income_counts_only_completed` | ❌ BUG-06 |
| FR-18 | Т | `test_access_control_by_role[admin_appointments-*]`, `test_non_admin_cannot_edit_or_delete`, `test_full_path_book_reschedule_complete` (отчёт по пациенту) | ✅ |
| FR-19 | Т, Д | `test_access_control_by_role[statistics-*]`, `test_completed_visit_is_counted_as_sale_in_statistics`; старые тесты `clinic/tests.py` (среднее, медиана, мода) | ✅ |
| FR-20 | Т | `test_access_control_by_role[api_services-guest]` → 401, `test_services_api_returns_only_active_services_as_json` | ✅ |
| FR-21 | Т | `test_weather_*`, `test_exchange_*` (unit — моки `requests.get`; integration — HTTP-заглушки `responses`), `test_without_api_keys_no_http_request_is_made`, `test_guest_is_redirected_to_login_before_any_http_call` | ✅ |
| FR-22 | Т | `test_bug10_inactive_objects_return_404` | ❌ BUG-10 |
| FR-23 | Т | `test_review_is_hidden_until_approved`, `test_review_text_shorter_than_10_chars_is_rejected` | ✅ |

### Нефункциональные требования

| ID | Метод | Способ проверки | Результат |
|---|---|---|---|
| NFR-01 | Т | `test_public_pages_respond_within_one_second` (3 страницы × 10 запросов, 90-й перцентиль) | ✅ |
| NFR-02 | Т, И | `test_post_forms_are_protected_by_csrf` (403), `test_card_data_is_not_stored`, проверка хэша в `test_registration_creates_…`; инспекция `MIDDLEWARE` (`CsrfViewMiddleware`) | ✅ (но см. BUG-07 — слабые пароли) |
| NFR-03 | Т | `test_weather_page_shows_error_when_api_fails` (401/404/500/503), `test_weather_page_survives_network_failure`, `test_weather_page_handles_malformed_json`, `test_exchange_page_reports_server_error`; инспекция `timeout=5` | ✅ |
| NFR-04 | Д, И | `docker compose up --build` → сайт на :8000 работает с PostgreSQL; инспекция `settings.py` (выбор БД по `DATABASE_URL`) | ✅ (проверено ранее на PostgreSQL 16) |
| NFR-05 | А | `pytest tests --cov` → 95,7 % ≥ 70 % ([`coverage_report.txt`](coverage_report.txt)); прогон с `-p randomly` при разных seed | ✅ |
| NFR-06 | Т, И | `test_booking_and_payment_are_written_to_log`, `test_weather_page_shows_error_when_api_fails` (caplog); инспекция `LOGGING` в `settings.py`; старый тест `test_log_level_comes_from_config` | ✅ |
| NFR-07 | Т | `test_dual_dt_formats_local_and_utc`, `test_resolve_tz_falls_back_to_minsk`; старый `test_date_format_module` | ✅ |
| NFR-08 | Т, Д | `test_forms_have_html5_constraints` (3 формы); демонстрация: DevTools → ширина 360 px, нет горизонтальной прокрутки | ✅ |

## 4. Итог сверки

* Требований всего: 5 BR + 8 UR + 23 FR + 8 NFR = **44**.
* Для всех 44 сформулирован способ проверки; 11 формулировок пришлось переписать (раздел 2).
* Полностью соответствуют приложению: **26**; расхождения: **17** требований (1 BR, 6 UR, 10 FR) → **13 дефектов**
  (`BUG-01` … `BUG-13` в [`ISSUES.md`](../ISSUES.md)); 1 бизнес-требование (BR-1) проверяется только после внедрения.
* Каждый дефект закреплён автотестом с маркером `xfail(strict=True)` в
  `tests/scenario/test_known_defects.py`: после исправления тест станет зелёным и маркер нужно снять.
