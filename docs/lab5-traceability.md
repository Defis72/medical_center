# ЛР5. Матрица трассируемости

Источник идентификаторов — [SRS ЛР1](requirements.md). Столбцы показывают свидетельства по ЛР2–5. Для ЛР2 даны имена или префиксы проверок из [набора pytest](../tests/), для ЛР3 — [кейсы TC](lab3.md#тест-кейсы), для ЛР4 — группы прогонов из [отчёта](lab4.md), для ЛР5 — [измерения и аудит](lab5.md). Дефекты BUG-01–13 описаны в [реестре](../ISSUES.md), SEC-01 и UI-01 — в [ЛР4](lab4.md).

«Есть» означает наличие хотя бы одного выполненного кейса, который проверяет критерий требования непосредственно или через его исполняемый сценарий. Проваленный кейс даёт покрытие, но не подтверждает соответствие. «Частично» означает, что для отдельной обязательной среды или эксплуатационного критерия нет подтверждённого прогона. Проверки, которые косвенно относятся к требованию, указаны в строках с соответствующей оговоркой.

## Бизнес-цели и варианты использования

| ID | Критерий | ЛР2, проверка | ЛР3–5, свидетельство | Покрытие | Дефекты |
|---|---|---|---|---|---|
| BR-1 | ≥50% записей онлайн в первый месяц | — | Предусмотрен анализ после внедрения, фактической метрики нет | **Нет** | — |
| BR-2 | Ноль пересекающихся записей | `test_double_booking_same_slot_is_rejected`, `test_bug04_*` | TC-11, TC-12 | Есть | BUG-04 |
| BR-3 | Онлайн-покупка с промокодом | `test_full_purchase_with_promo` | TC-22, Postman «Оплата» | Есть | BUG-09 |
| BR-4 | Отчёт о продажах и выручке | `test_completed_visit_is_counted_as_sale_in_statistics` | TC-29, Postman «Статистика после завершения» | Есть | — |
| BR-5 | 18+, хэш паролей, отсутствие карточных данных | `test_registration_rejects_invalid_data`, `test_card_data_is_not_stored` | TC-04, TC-05 | Есть | — |
| UR-1 | Каталог, фильтры, карточка | `test_catalog_filters_search_and_sorting` | TC-01–03, TC-33, Postman «Каталог», UI «Поиск» | Есть | BUG-10, BUG-12 |
| UR-2 | Запись на приём | `test_booking_creates_scheduled_appointment_visible_in_both_cabinets` | TC-08–14, Postman «Запись на приём», UI «Запись» | Есть | **BUG-03, BUG-04, BUG-05, BUG-13** |
| UR-3 | Отмена своей будущей записи | `test_scheduled_to_cancelled_by_patient`, `test_patient_cannot_cancel_someone_elses_appointment` | TC-12, TC-15–17, Postman «Отмена», UI «Отмена» | Есть | BUG-01, BUG-02 |
| UR-4 | Корзина → промокод → оплата | `test_full_purchase_with_promo`, `test_invalid_card_keeps_cart_and_creates_no_order` | TC-22–26, Postman «Корзина» и «Оплата» | Есть | BUG-09 |
| UR-5 | Врач видит расписание и своих пациентов | `test_patient_detail_open_for_doctor_only`, `test_access_control_by_role` | TC-08, TC-27–28, Postman «Кабинет врача», SEC-01 | Есть | BUG-06, SEC-01 |
| UR-6 | Администратор управляет записями | `test_full_path_book_reschedule_complete`, `test_admin_deletes_appointment` | TC-18–21, TC-28, Postman «Перенос», «Завершение», «Удаление» | Есть | BUG-11 |
| UR-7 | Администратор видит статистику | `test_completed_visit_is_counted_as_sale_in_statistics` | TC-28–29, Postman «Статистика после завершения» | Есть | — |
| UR-8 | Погода и курсы для вошедших | `test_external_api.py` | TC-31–32, Postman «Погода — демо», «Курсы — демо» | Есть | — |

## Функциональные требования

| ID | Критерий | ЛР2, проверка | ЛР3–5, свидетельство | Покрытие | Дефекты |
|---|---|---|---|---|---|
| FR-01 | Активные услуги в списках | `test_catalog_filters_search_and_sorting`, `test_services_api_returns_only_active_services_as_json` | TC-01, TC-30, Postman «Услуги в сессии» | Есть | — |
| FR-02 | Фильтры и обратный диапазон | `test_catalog_min_greater_than_max_shows_message`, `test_bug12_*` | TC-02–03, Postman «Перевернутый диапазон» | Есть | BUG-12 |
| FR-03 | Поиск по кириллице | `test_search_filter_is_case_insensitive_for_cyrillic` | TC-01, UI «Поиск» | Есть | — |
| FR-04 | Валидная и неизвестная сортировка | `test_catalog_filters_search_and_sorting` | TC-01, нагрузочный GET с `sort=price` как трафик | Есть | — |
| FR-05 | Взрослый клиент, поля и профиль | `test_registration_*`, `test_validate_adult_*` | TC-04–05, Postman «Регистрация» | Есть | — |
| FR-06 | Уникальный email, сильный пароль | `test_registration_rejects_invalid_data`, `test_bug07_*`, `test_bug08_*` | TC-04–07, Postman «Регистрация с несовпадающими паролями» | Есть | **BUG-07, BUG-08** |
| FR-07 | Форма записи только пациенту | `test_access_control_by_role`, `test_bug13_*` | TC-08–09, TC-28, UI «Вход → запись» | Есть | BUG-13 |
| FR-08 | Будущая дата и статус scheduled | `test_booking_with_invalid_date_is_rejected`, `test_booking_creates_scheduled_*` | TC-08, TC-10, Postman «Запись в прошлом» | Есть | — |
| FR-09 | Непересекающиеся слоты | `test_double_booking_same_slot_is_rejected`, `test_bug04_*` | TC-11–12 | Есть | BUG-04 |
| FR-10 | Активный врач и рабочее время | `test_booking_creates_scheduled_*`, `test_bug03_*`, `test_bug05_*` | TC-08, TC-13–14 | Есть | **BUG-03, BUG-05** |
| FR-11 | Отмена владельцем будущего scheduled | `test_patient_cannot_cancel_someone_elses_appointment`, `test_bug01_*`, `test_bug02_*` | TC-12, TC-15–17, Postman «Своя/чужая запись» | Есть | **BUG-01, BUG-02** |
| FR-12 | Переходы из scheduled | `test_scheduled_to_final_status_by_admin`, `test_bug01_*`, `test_bug11_*` | TC-16, TC-18–20, Postman «Перенос», «Завершение» | Есть | **BUG-01, BUG-11** |
| FR-13 | Корзина, количество и владелец | `test_quantity_bounds_1_to_20`, `test_cannot_change_someone_elses_cart_item` | TC-22–23, Postman «Корзина» | Есть | — |
| FR-14 | Действующая скидка и её границы | `test_cart_summary_calculates_subtotal_discount_total`, `test_bug09_*` | TC-22, TC-24, Postman «Оплата со скидкой» | Есть | BUG-09 |
| FR-15 | Валидация и атомарность оплаты | `test_payment_form_*`, `test_create_order_is_atomic_when_items_fail_to_save` | TC-22, TC-25, Postman «Успешная оплата» и «Неверная карта» | Есть | — |
| FR-16 | Заказ для владельца и админа | `test_order_is_visible_only_to_owner_and_admin` | TC-26, Postman «Заказ» | Есть | — |
| FR-17 | Кабинет врача и сумма завершённых | `test_access_control_by_role`, `test_bug06_*` | TC-08, TC-27–28, Postman «Кабинет врача», SEC-01 через UR-5 | Есть | **BUG-06, SEC-01** |
| FR-18 | Управление записями только админом | `test_non_admin_cannot_edit_or_delete`, `test_full_path_book_reschedule_complete` | TC-18–19, TC-21, TC-28, Postman «Список записей», «Удаление» | Есть | — |
| FR-19 | Статистика и роль администратора | `test_completed_visit_is_counted_as_sale_in_statistics`, `test_access_control_by_role` | TC-28–29, Postman «Статистика» | Есть | — |
| FR-20 | JSON услуг и 401 без сессии | `test_services_api_returns_only_active_services_as_json` | TC-28, TC-30, Postman «Гость получает отказ JSON» и «Услуги в сессии» | Есть | — |
| FR-21 | HTTP-ответы погоды и валют, демо и ошибки | `test_external_api.py`, `test_views_unit.py` (погода и курсы) | TC-31–32, Postman «Погода — демо» и «Курсы — демо» | Есть | — |
| FR-22 | Карточки скрытых объектов дают 404 | `test_bug10_inactive_objects_return_404` | TC-33 | Есть | BUG-10 |
| FR-23 | Модерация и минимальная длина | `test_review_is_hidden_until_approved`, `test_review_text_shorter_than_10_chars_is_rejected` | TC-34–35, Postman «Отправить отзыв», «Отзыв скрыт до проверки» | Есть | — |

## Нефункциональные требования

| ID | Критерий | ЛР2, проверка | ЛР3–5, свидетельство | Покрытие | Дефекты |
|---|---|---|---|---|---|
| NFR-01 | p90 <1 с на трёх публичных страницах | `test_public_pages_respond_within_one_second` | PERF-01–04, Locust | Есть | — |
| NFR-02 | Пароли, CSRF, карты и доступ | `test_post_forms_are_protected_by_csrf`, `test_card_data_is_not_stored`, `test_access_control_by_role` | TC-04, TC-26, TC-28, проверки ролей и раскрытия ошибок ЛР4 | Есть | **BUG-07, SEC-01** |
| NFR-03 | Ошибки API обработаны, таймаут 5 с | `test_weather_page_survives_network_failure`, `test_weather_page_handles_malformed_json`, `test_exchange_page_reports_server_error` | TC-32 | Есть | — |
| NFR-04 | SQLite, PostgreSQL 16 и запуск Compose | SQLite во всех тестах БД, историческая инспекция в ЛР1 | ЛР3–5 на SQLite, в текущих артефактах нет отдельного воспроизводимого прогона PostgreSQL/Compose | **Частично** | — |
| NFR-05 | ≥70% строк, независимый порядок | `pytest tests --cov`, pytest-randomly | Перемешанный регрессионный прогон, отчёт coverage и Ruff ЛР5 | Есть | — |
| NFR-06 | Логирование действий и ошибок | `test_booking_and_payment_are_written_to_log`, `test_weather_page_shows_error_when_api_fails` | Протокол безопасности ЛР4 | Есть | — |
| NFR-07 | Русский интерфейс, форматы дат, локальный пояс и UTC | `test_dual_dt_formats_local_and_utc`, `test_resolve_tz_falls_back_to_minsk`, `test_date_format_module` | Скриншоты кабинета после записи | Есть | — |
| NFR-08 | Валидация HTML5, мобильная ширина | `test_forms_have_html5_constraints` | Браузеры 360 px, UI-01 | Есть | UI-01 |

## Покрытие, пробелы и риски

Покрытие ЛР3 по прямым связям TC → FR = **23 / 23 = 100%** (в том числе M: 19/19). Для всей матрицы: **42 / 44 = 95,5%** требований имеют текущее подтверждение выполненным кейсом по принятому правилу, включая негативные результаты. По группам BR 4/5, UR 8/8, FR 23/23, NFR 7/8. С учётом частичной проверки NFR-04 связь с выполненной проверкой есть у 43/44 (97,7%).

**BR-1** остаётся без выполненного теста: нужны данные первого месяца эксплуатации и надёжный признак канала записи. **NFR-04** требует отдельной проверки Compose/PostgreSQL 16. В ЛР1 отмечен прошлый запуск, но актуальный прогон с выводом команд отсутствует в артефактах.

По числу уникальных дефектов лидирует **UR-2 (4)**. Среди FR по два у **FR-06, FR-10, FR-11, FR-12 и FR-17**, у **NFR-02** тоже два. Дополнительно **FR-14** при одном дефекте имеет критический финансовый эффект (отрицательный итог). BUG-01 учитывается для двух требований, но представляет один дефект. SEC-01 отнесён к FR-17 через «своих пациентов» в UR-5. Лимит стресс-прогона не отнесён к дефектам NFR-01, поскольку ЛР1 задаёт последовательные измерения и не нормирует сотни пользователей.

## Тесты без прямой связи с SRS

Сверены функциональные кейсы ЛР3, набор `tests/` из ЛР2, сценарии Postman/Playwright и тесты ЛР5. Для прежних регрессионных тестов однотипные случаи объединены по файлам и назначению. Техническая полезность сама по себе не создаёт связь с SRS.

| Тест или группа | Что проверяет | Вывод |
|---|---|---|
| `test_profile_update_changes_user_and_profile`, Postman «Профиль» | Просмотр и редактирование профиля | SRS описывает создание профиля, для редактирования нужно отдельное FR |
| `test_public_information_pages_open_for_guest`, `test_news_detail_shows_only_active_article`, `test_glossary_term_is_unique`, `test_company_video_embed_url`, `test_company_history_items_splits_year_and_text_and_skips_blank_lines`, `pages/tests.py` | Контентные страницы, новости, словарь, данные компании | Нужна отдельная группа требований к публичному контенту |
| `test_reviews_sorting` | Сортировка отзывов | FR-23 задаёт отправку и модерацию, правило сортировки отсутствует |
| `test_unknown_numeric_id_gives_404_and_regex_url_rejects_letters`, Postman «Неизвестная ручка API» и «Несуществующая услуга» | Некорректный маршрут или ID | FR-22 относится к существующим неактивным объектам, общий контракт 404 отдельно не задан |
| `test_deleting_user_cascades_to_patient_and_appointments` | Каскадное удаление профиля и записей | Требования к удалению аккаунта и сроку хранения отсутствуют |
| `test_load_data_command_fills_database_and_is_idempotent`, `test_load_data_is_idempotent_and_meets_demo_requirements` | Наполнение стенда и идемпотентность | Техническая проверка воспроизводимости, оставить отдельно |
| `test_user_roles_for_guest_has_defaults`, `test_anonymous`, `test_user_without_profile` в `clinic/test_misc.py` | Значения контекста шаблона для ролей без профиля | Внутренний контракт шаблона; оставить как регрессию |
| Проверки вспомогательных ORM-моделей и форматов отображения без пользовательского критерия: например `test_doctor_clean_without_profile_fails`, `test_dual_dt_empty_value_is_dash`, `test_admin_helper_methods` | Инварианты модели и формат значения по умолчанию | Технические регрессии, часть поведения шире формулировок SRS |
| `clinic/test_html.py` | SEO, landmarks, статика и HTML-демо | HTML-демо вне SRS, требования к метаданным и семантике можно вести отдельно |
| Playwright «Favicon», «Реакция при наведении», «Мобильное меню», «Ссылки, кнопки, логотип» | Самостоятельные критерии UI из ЛР4 | Оставить, они заданы ЛР4. Прямых требований ЛР1 к этим элементам нет |
| PERF-03 и PERF-04 в части предела нагрузки и восстановления | Поведение за пределами NFR-01 | Задано ЛР5. Можно добавить эксплуатационный критерий в SRS после выбора профиля нагрузки |

Проверки неизменности данных карты, бизнес-правил корзины, ролевого доступа, UTC и ошибок внешних сервисов связаны с исходными требованиями через схожие кейсы в таблицах. Ruff — статическая проверка кода, упомянутая рядом с NFR-05 как дополнительное свидетельство сопровождения. Она не заменяет измерение покрытия.
