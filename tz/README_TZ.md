# ТЗ: Система мониторинга состояния пациента

## Описание

Учебный прототип системы сбора и обработки телеметрии с датчиков. 
        Система считывает данные с аппаратных датчиков (STM32, MAX30102) и программного 
        симулятора, сохраняет их в базу данных, анализирует по заданным правилам и 
        формирует уведомления медицинскому персоналу при критических отклонениях.

## Предметная область

Здравоохранение, телемедицина, IoT в медицине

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
| **created_at** | `TIMESTAMPTZ` | - | false | Время добавления записи (по умолчанию now()) |

**Ограничения:**
Возраст ограничен диапазоном от 0 до 130 (CHECK).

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
| **acknowledged_at** | `TIMESTAMPTZ` | - | true | Время принятия врачом |
| **acknowledged_by** | `TEXT` | - | true | Кто именно принял алерт (ФИО или ID медсестры) |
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

Все таблицы (кроме patients) используют внешние ключи (FOREIGN KEY) с правилом ON DELETE CASCADE.
            Это гарантирует, что при удалении пациента автоматически удаляются его датчики, а при удалении датчика — все его показания, пороги и алерты.
            Использование типов BIGINT (int8) для ID обеспечивает достаточный запас для хранения временных рядов.

## Пользовательские роли

### Медицинская сестра (Пользователей: 1 (в рамках демонстрации))
**Ответственность:** Мониторинг дашборда, реагирование на первичные алерты, подтверждение (acknowledged) тревог через Telegram-бот.

### Врач (Пользователей: 1 (в рамках демонстрации))
**Ответственность:** Анализ истории показателей, закрытие (resolved) алертов после осмотра пациента, просмотр статистики.

### Администратор системы (Пользователей: 1)
**Ответственность:** Настройка порогов (thresholds), управление датчиками, очистка старых данных (retention policy).

## UI / API

- **UI:** Веб-дашборд (HTML + JS + Chart.js) с темной темой, автоматическим обновлением карточек показателей (polling каждые 2 сек) и графиков.
- **API:** REST API (Swagger UI). Эндпоинты: POST /api/readings, GET /api/patients/{id}/latest, POST /api/alerts/{id}/ack, POST /api/alerts/{id}/resolve, GET /api/stats/*.

## Технологии разработки

- **Язык программирования:** Python 3.12 (FastAPI, asyncpg, aiogram)
- **СУБД:** PostgreSQL 16 (Docker)

## Тестирование

Функциональное тестирование API через Swagger UI и Postman. 
        Нагрузочное тестирование генератором данных (simulator.py) с частотой 1 запрос/сек. 
        Проверка сценариев отказа (брадикардия, тахикардия, пауза, лихорадка).
