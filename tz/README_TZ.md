# ТЗ: Система мониторинга состояния пациента "Hospital"

## Описание

Учебный прототип системы сбора и обработки телеметрии с датчиков.
        Система считывает данные с аппаратных датчиков (STM32 + MAX30102)
        и программного симулятора, сохраняет их в базу данных PostgreSQL,
        анализирует по заданным порогам и при критических отклонениях
        формирует тревоги (алерты). Уведомления отправляются в Telegram-бот
        медсестре, привязанной к пациенту. Доступен веб-дашборд для
        мониторинга и администрирования.

## Предметная область

Здравоохранение, телемедицина, IoT в медицине

## Функциональные требования

- **FR-01** (high): Приём данных с датчиков через HTTP POST /api/readings (JSON с sensor_id и value).
- **FR-02** (high): Сохранение каждого показания в таблицу readings с временной меткой TIMESTAMPTZ.
- **FR-03** (high): Проверка значения по порогам (thresholds) и создание алерта при нарушении.
- **FR-04** (high): Поддержка задержки срабатывания (duration_sec): алерт создаётся только при устойчивом отклонении.
- **FR-05** (high): Дедупликация открытых алертов через partial unique index uq_alerts_open.
- **FR-06** (high): CRUD пациентов через веб-интерфейс: создание (с выбором датчиков, порогов и медсестры), просмотр списка, удаление (каскадное).
- **FR-07** (high): CRUD медсестёр через веб-интерфейс: создание, просмотр списка, удаление.
- **FR-08** (high): Регистрация медсестры в Telegram-боте через /start (выбор себя из списка), сохранение telegram_chat_id.
- **FR-09** (high): Привязка медсестры к пациенту при создании пациента. Маршрутизация уведомлений: алерт отправляется только привязанной медсестре.
- **FR-10** (medium): Отправка уведомления в Telegram с кнопками «Принять» и «Закрыть» при создании алерта.
- **FR-11** (medium): API для принятия (ack) и закрытия (resolve) алертов с записью в audit_log.
- **FR-12** (medium): Веб-дашборд пациента (Master-Detail): список пациентов → страница мониторинга конкретного пациента с автообновлением.
- **FR-13** (medium): Симулятор с периодической синхронизацией (каждые 10 сек): автоматически подхватывает новых пациентов и останавливает симуляцию удалённых.
- **FR-14** (low): Агрегированная статистика: средние по часам, время реакции на алерты, сравнение PPG и ЭКГ.
- **FR-15** (low): Очистка сырых данных старше 30 дней (retention policy) через функцию cleanup_old_readings.


## Нефункциональные требования

- **NFR-01** (medium): Время ответа API на POST /api/readings — не более 200 мс.
- **NFR-02** (high): Пул соединений к PostgreSQL: от 1 до 5 одновременных соединений (asyncpg connection pool).
- **NFR-03** (medium): Система выдерживает нагрузку симулятора с частотой 1 запрос в секунду без потери данных.
- **NFR-04** (high): Операции записи, затрагивающие несколько таблиц (readings + alerts, alerts + audit_log, patients + sensors + thresholds), выполняются в ACID-транзакциях.
- **NFR-05** (medium): При недоступности БД система возвращает HTTP 503 без раскрытия деталей ошибки (через глобальный обработчик PostgresError).
- **NFR-06** (medium): Устойчивость к удалению пациента: симулятор синхронизируется и не создаёт 404; дашборд корректно отображает «Пациент не найден».


## Ограничения

- Учебный прототип. Не является медицинским изделием.
- Не реализует функцию электрической стимуляции сердца (кардиостимулятор).
- Не хранит реальные персональные данные: поля ФИО заполняются тестовыми значениями.
- Не предназначен для использования на реальных пациентах без сертификации.
- Развёртывание только в локальной среде (Docker, localhost).
- Telegram-бот работает только при наличии токена в .env и сетевого доступа к api.telegram.org.


## Данные

### Таблица: `patients`

| Колонка | Тип | Ключ | Nullable | Описание |
| :--- | :--- | :--- | :--- | :--- |
| **id** | `BIGINT (int8)` | PK | false | Уникальный идентификатор пациента (GENERATED ALWAYS AS IDENTITY) |
| **code** | `TEXT` | UNIQUE | false | Уникальный строковый код (например, P-001) |
| **last_name** | `TEXT` | - | true | Фамилия пациента |
| **first_name** | `TEXT` | - | true | Имя пациента |
| **middle_name** | `TEXT` | - | true | Отчество пациента |
| **age** | `SMALLINT (int2)` | - | true | Возраст пациента (0-130) |
| **bed** | `TEXT` | - | true | Номер койки/палаты |
| **notes** | `TEXT` | - | true | Дополнительные заметки о пациенте |
| **nurse_id** | `BIGINT (int8)` | FK | true | Привязанная медсестра (ссылка на nurses(id), ON DELETE SET NULL) |
| **created_at** | `TIMESTAMPTZ` | - | false | Время добавления записи (по умолчанию now()) |

**Ограничения:**
Возраст ограничен диапазоном от 0 до 130 (CHECK).

---

### Таблица: `nurses`

| Колонка | Тип | Ключ | Nullable | Описание |
| :--- | :--- | :--- | :--- | :--- |
| **id** | `BIGINT (int8)` | PK | false | Уникальный идентификатор медсестры (GENERATED ALWAYS AS IDENTITY) |
| **full_name** | `TEXT` | - | false | ФИО медсестры |
| **telegram_chat_id** | `BIGINT (int8)` | UNIQUE | true | Telegram chat_id (заполняется после /start в боте) |
| **created_at** | `TIMESTAMPTZ` | - | false | Время добавления записи |

---

### Таблица: `sensors`

| Колонка | Тип | Ключ | Nullable | Описание |
| :--- | :--- | :--- | :--- | :--- |
| **id** | `BIGINT (int8)` | PK | false | Уникальный идентификатор датчика (GENERATED ALWAYS AS IDENTITY) |
| **patient_id** | `BIGINT (int8)` | FK | false | Ссылка на patients(id) |
| **type** | `TEXT` | - | false | Тип датчика: heart_rate_ppg, spo2, heart_rate_ecg, temperature |
| **unit** | `TEXT` | - | false | Единица измерения (bpm, %, °C) |
| **status** | `TEXT` | - | false | Статус активности: active, inactive (по умолчанию active) |
| **created_at** | `TIMESTAMPTZ` | - | false | Время регистрации датчика |

**Индексы:**
- `idx_sensors_patient ON sensors(patient_id)`

**Ограничения:**
ON DELETE CASCADE (при удалении пациента удаляются его датчики).

---

### Таблица: `readings`

| Колонка | Тип | Ключ | Nullable | Описание |
| :--- | :--- | :--- | :--- | :--- |
| **id** | `BIGINT (int8)` | PK | false | Уникальный идентификатор измерения (GENERATED ALWAYS AS IDENTITY) |
| **sensor_id** | `BIGINT (int8)` | FK | false | Ссылка на sensors(id) |
| **ts** | `TIMESTAMPTZ` | - | false | Временная метка измерения (по умолчанию now()) |
| **value** | `NUMERIC` | - | false | Числовое значение показателя |

**Индексы:**
- `idx_readings_sensor_ts ON readings(sensor_id, ts DESC)`

**Ограничения:**
ON DELETE CASCADE. Индекс необходим для быстрого поиска последних показаний (DISTINCT ON).

---

### Таблица: `thresholds`

| Колонка | Тип | Ключ | Nullable | Описание |
| :--- | :--- | :--- | :--- | :--- |
| **id** | `BIGINT (int8)` | PK | false | Уникальный идентификатор порога (GENERATED ALWAYS AS IDENTITY) |
| **sensor_id** | `BIGINT (int8)` | FK | false | Ссылка на sensors(id) |
| **min_value** | `NUMERIC` | - | true | Нижняя граница нормы |
| **max_value** | `NUMERIC` | - | true | Верхняя граница нормы |
| **level** | `TEXT` | - | false | Уровень тревоги: warning, critical |
| **duration_sec** | `INT (int4)` | - | false | Время (в секундах), которое должно держаться отклонение (по умолчанию 0) |
| **created_at** | `TIMESTAMPTZ` | - | false | Время создания порога |

**Индексы:**
- `idx_thresholds_sensor ON thresholds(sensor_id)`

**Ограничения:**
CHECK (min_value IS NOT NULL OR max_value IS NOT NULL). ON DELETE CASCADE.

---

### Таблица: `alerts`

| Колонка | Тип | Ключ | Nullable | Описание |
| :--- | :--- | :--- | :--- | :--- |
| **id** | `BIGINT (int8)` | PK | false | Уникальный идентификатор алерта (GENERATED ALWAYS AS IDENTITY) |
| **patient_id** | `BIGINT (int8)` | FK | false | Ссылка на patients(id) |
| **sensor_id** | `BIGINT (int8)` | FK | false | Ссылка на sensors(id) |
| **reading_id** | `BIGINT (int8)` | FK | true | Ссылка на readings(id), вызвавшее тревогу |
| **level** | `TEXT` | - | false | Уровень: warning, critical |
| **message** | `TEXT` | - | false | Текст сообщения для врача |
| **status** | `TEXT` | - | false | Статус: new, acknowledged, resolved (по умолчанию new) |
| **created_at** | `TIMESTAMPTZ` | - | false | Время создания |
| **acknowledged_at** | `TIMESTAMPTZ` | - | true | Время принятия медсестрой |
| **acknowledged_by** | `TEXT` | - | true | Кто именно принял алерт |
| **resolved_at** | `TIMESTAMPTZ` | - | true | Время закрытия |

**Индексы:**
- `idx_alerts_status_created ON alerts(status, created_at DESC)`
- `uq_alerts_open ON alerts(sensor_id, level) WHERE status IN ('new','acknowledged')`

**Ограничения:**
CHECK (level IN ('warning','critical')).
                CHECK (status IN ('new','acknowledged','resolved')).
                Частичный уникальный индекс uq_alerts_open запрещает дублирование открытых алертов по одному датчику.

---

### Таблица: `audit_log`

| Колонка | Тип | Ключ | Nullable | Описание |
| :--- | :--- | :--- | :--- | :--- |
| **id** | `BIGINT (int8)` | PK | false | Уникальный идентификатор записи (GENERATED ALWAYS AS IDENTITY) |
| **actor** | `TEXT` | - | true | Кто выполнил действие (врач, система) |
| **action** | `TEXT` | - | false | Действие (ack, resolve) |
| **entity** | `TEXT` | - | false | Сущность (alert) |
| **entity_id** | `BIGINT (int8)` | - | true | ID сущности |
| **ts** | `TIMESTAMPTZ` | - | false | Время действия |

**Индексы:**
- `idx_audit_ts ON audit_log(ts DESC)`

---

### Общие ограничения целостности

Все таблицы (кроме patients и nurses) используют внешние ключи (FOREIGN KEY) с правилом ON DELETE CASCADE.
            При удалении пациента автоматически удаляются его датчики, показания, пороги и алерты.
            При удалении медсестры поле patients.nurse_id становится NULL (ON DELETE SET NULL).
            Использование типов BIGINT (int8) для ID обеспечивает достаточный запас для временных рядов.

## Пользовательские роли

### Медицинская сестра (Пользователей: от 1 до N (привязывается к пациентам))
**Ответственность:** Регистрация в Telegram-боте через /start. Получение уведомлений о пациентах, к которым привязана. Подтверждение (acknowledged) тревог через бота или дашборд.

### Врач (Пользователей: 1 (в рамках демонстрации))
**Ответственность:** Анализ истории показателей на дашборде, закрытие (resolved) алертов после осмотра, просмотр статистики.

### Администратор системы (Пользователей: 1)
**Ответственность:** Добавление и удаление пациентов, добавление и удаление медсестёр, привязка медсестры к пациенту, настройка порогов и датчиков, очистка старых данных.

## UI / API

- **UI:** Веб-интерфейс (HTML + JS + Chart.js, тёмная тема).
            Главная страница / — Master: список пациентов, форма создания пациента (датчики, пороги с дефолтами, выбор медсестры), блок медсестёр (CRUD).
            Страница /dashboard/{patient_id} — Detail: прикроватный монитор (4 карточки, 2 графика, панель алертов с кнопками ack/resolve), polling каждые 2–5 сек.
            Обработка 404 при удалённом пациенте: показывается «Пациент не найден (удалён)».
- **API:** REST API (Swagger UI по /docs).
            Эндпоинты:
            POST /api/readings, GET /api/patients/{id}/latest, GET /api/health;
            GET /api/patients, POST /api/patients, DELETE /api/patients/{id}, GET /api/patients/{id}/sensors;
            GET /api/nurses, POST /api/nurses, DELETE /api/nurses/{id}, POST /api/nurses/{id}/register;
            GET /api/alerts, POST /api/alerts/{id}/ack, POST /api/alerts/{id}/resolve;
            GET /api/stats/hourly, GET /api/stats/alerts/reaction, GET /api/stats/compare-hr.

## Технологии разработки

- **Язык программирования:** Python 3.12
- **СУБД:** PostgreSQL 16 (Docker, порт 5433)
- **Библиотеки:** FastAPI, uvicorn, asyncpg, pydantic, pydantic-settings, jinja2, httpx, aiogram, Chart.js (CDN)


## Тестирование

### Ручные сценарии

| ID | Название | Команда/Действие | Ожидаемый результат |
| :--- | :--- | :--- | :--- |
| T-01 | Штатная работа | `python simulator.py --scenario normal` | Данные пишутся в БД, алерты не создаются. |
| T-02 | Брадикардия | `python simulator.py --scenario bradycardia --duration 30` | Пульс < 50. Создаётся один алерт critical. Уведомление уходит привязанной медсестре в Telegram. |
| T-03 | Дедупликация алертов | `Повторный запуск T-02 без закрытия прошлого алерта` | Новый алерт не создаётся (partial unique index uq_alerts_open). |
| T-04 | Пауза в ритме | `python simulator.py --scenario pause --duration 10` | Значение в БД = 0.0, создаётся критический алерт. |
| T-05 | Лихорадка | `python simulator.py --scenario fever --duration 30` | Температура > 38.5. Warning (при удержании 10 мин) или critical (> 39.0). |
| T-06 | Жизненный цикл алерта | `Нажать «Принять» и «Закрыть» в Telegram-боте или на дашборде` | Статус меняется на acknowledged, затем resolved. Время фиксируется в alerts и audit_log. |
| T-07 | Удаление пациента | `Нажать «Удалить» на главной странице` | Пациент и все его датчики/показания/алерты удаляются каскадно. Симулятор через ≤10 сек останавливает задачи. 404-ошибок нет. |
| T-08 | Регистрация медсестры в боте | `В Telegram: /start → выбрать себя из списка` | telegram_chat_id сохраняется в таблице nurses. Медсестра начинает получать уведомления. |
| T-09 | Маршрутизация уведомлений | `Создать пациента с привязанной медсестрой vs без` | С привязкой — уведомление приходит только этой медсестре. Без привязки — уведомление не отправляется, но алерт виден в БД и на дашборде. |


### Автоматические тесты

Нагрузочное тестирование выполняется симулятором с частотой 1 запрос/сек.
