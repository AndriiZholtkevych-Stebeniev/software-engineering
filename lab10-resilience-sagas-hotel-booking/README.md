# Лабораторна робота №10. Відмовостійкість та розподілені транзакції: Resilience Patterns та Saga

Варіант 1: мережа готелів. Система складається з BookingService (оркестратор), PaymentService, RoomInventoryService, HousekeepingService і NotificationService.

Три інциденти, які треба закрити:
- **RoomInventoryService завис на 40 секунд** через GC-паузу. BookingService не мав timeout, тому всі його потоки чекали відповіді, і сервіс перестав відповідати навіть на запити, що не стосуються номерів.
- **Подвійна оплата бронювання.** Перший `POST /payment` списав гроші, але відповідь загубилася. Мобільний застосунок повторив запит, і PaymentService списав гроші вдруге.
- **Оплата пройшла, а номер уже зайнято.** RoomInventoryService відмовив після списання коштів, і бронювання назавжди зависло в статусі `processing`.

Механізми, які закривають ці інциденти:

| Інцидент | Механізм | Де в роботі |
|---|---|---|
| Зависання RoomInventoryService | Timeout, Circuit Breaker, Bulkhead | Завдання 1, 3, 4 |
| Подвійна оплата | Idempotency-Key, retry лише з тим самим ключем | Завдання 1, 2, 4 |
| Оплата пройшла, номер зайнято | Saga з компенсацією Refund | Завдання 6 |

## Структура репозиторію

```
lab10-resilience-sagas-hotel-booking/
├── resilience/
│   ├── errors.py
│   ├── retry.py
│   ├── circuit_breaker.py
│   └── bulkhead.py
├── payment/
│   └── payment_service.py
├── housekeeping/
│   └── service.py
├── demo_retry.py
├── tests/
│   ├── test_circuit_breaker.py
│   ├── test_bulkhead.py
│   └── test_idempotency.py
└── docs/
    └── resilience_map.png
```

Запуск (Python 3.10+, лише стандартна бібліотека):

```bash
python3 demo_retry.py
```

```bash
python3 -m unittest -v
```

## Завдання 1. Карта відмовостійкості

![Карта відмовостійкості](docs/resilience_map.png)

```mermaid
flowchart LR
    APP["Мобільний застосунок гостя"]
    subgraph BS["BookingService (оркестратор саги)"]
        PP["pool payment, 40<br/>CB-payment 5 / 30 с"]
        PC["pool compensation, 5<br/>CB-payment"]
        PI["pool room-inventory, 15<br/>CB-inventory 5 / 15 с"]
        PH["pool housekeeping, 5<br/>CB-housekeeping 5 / 10 с"]
        PN["pool notification, 5<br/>CB-notification 10 / 60 с"]
    end
    PAY["PaymentService<br/>pool bank, 30<br/>CB-bank 3 / 60 с"]
    INV["RoomInventoryService"]
    HK["HousekeepingService"]
    NT["NotificationService"]
    BANK["Платіжний шлюз банку"]
    APP -->|"1. POST /api/v1/bookings, T 2000 мс, retry 3 з тим самим ключем"| PP
    PP -->|"4. POST /payment, T 3000 мс, retry 2 лише з ключем"| PAY
    PC -->|"5. POST /refunds, T 3000 мс, retry до успіху"| PAY
    PI -->|"2. GET availability, T 250 мс, retry 3"| INV
    PI -->|"3. POST reservations, T 400 мс, retry 3"| INV
    PH -->|"7. GET readiness, T 150 мс, retry 2"| HK
    PN -->|"8. POST notifications, T 500 мс, retry 5"| NT
    PAY -->|"6. charge / refund, T 2500 мс, без retry"| BANK
```

Значення p99 узято з очікуваних показників моніторингу кожної залежності. Пікове навантаження прийнято як 40 бронювань на секунду (новорічний розпродаж).

### Таблиця викликів

| № | Виклик | Операція | p99 | Timeout | Retry | Circuit Breaker | Пул |
|---|---|---|---|---|---|---|---|
| 1 | Мобільний застосунок → BookingService | `POST /api/v1/bookings` з `Idempotency-Key` | 150 мс | 2000 мс | Так: 3 спроби з тим самим ключем, base 0.5 с, max 4 с | — (на клієнті) | — |
| 2 | BookingService → RoomInventoryService | `GET /v1/availability` (тариф і наявність) | 80 мс | 250 мс | Так: 3 спроби, base 50 мс, max 200 мс | CB-inventory: 5 / 15 с | room-inventory, 15 |
| 3 | BookingService → RoomInventoryService | `POST /v1/reservations` (Reserve за `booking_id`) | 120 мс | 400 мс | Так: 3 спроби, base 50 мс, max 200 мс | CB-inventory | room-inventory, 15 |
| 4 | BookingService → PaymentService | `POST /payment` (Charge, `Idempotency-Key: {booking_id}:charge`) | 1500 мс | 3000 мс | Так, але **лише з тим самим ключем**: 2 спроби, base 0.5 с, max 2 с | CB-payment: 5 / 30 с | payment, 40 |
| 5 | BookingService → PaymentService | `POST /refunds` (Refund, `Idempotency-Key: {booking_id}:refund`) | 1500 мс | 3000 мс | Так: до успіху у фоновому воркері саги, base 1 с, max 60 с | CB-payment | compensation, 5 |
| 6 | PaymentService → платіжний шлюз банку | charge / refund з ключем ідемпотентності банку | 1200 мс | 2500 мс | Ні: повтор робить BookingService (виклики 4 і 5) з тим самим ключем | CB-bank: 3 / 60 с | bank, 30 (у PaymentService) |
| 7 | BookingService → HousekeepingService | `GET /v1/rooms/{n}/readiness` (під час заселення) | 40 мс | 150 мс | Так: 2 спроби, base 25 мс, max 50 мс | CB-housekeeping: 5 / 10 с | housekeeping, 5 |
| 8 | BookingService → NotificationService | `POST /v1/notifications` з outbox-воркера, ключ `notification_id` | 100 мс | 500 мс | Так: 5 спроб, base 1 с, max 30 с, поза запитом гостя | CB-notification: 10 / 60 с | notification, 5 |

Retry у колонці означає максимальну кількість спроб разом із першою. Затримки між спробами рахуються за формулою `min(base * 2^attempt, max)` з full jitter (Завдання 2).

Кожен виклик обгорнуто в такому порядку: bulkhead-пул → retry → circuit breaker → timeout → HTTP-запит. Retry бачить і помилку timeout, і відмову breaker'а. Але `CircuitOpenError` не є `TransientError`, тому розімкнений breaker одразу зупиняє повтори.

### 1. Timeout

Timeout дорівнює приблизно 2–3 × p99 залежності. Так звичайний «хвіст» розподілу (1% найповільніших відповідей) не обривається, а аномалія на зразок 40-секундної GC-паузи обривається вже за 250 мс замість того, щоб тримати потік.

Обмеження на кожен timeout:
- Він не повинен перевищувати timeout того, хто викликає. Наприклад, PaymentService чекає банк 2500 мс, а BookingService чекає PaymentService 3000 мс. Інакше BookingService здасться раніше, ніж PaymentService отримає відповідь банку.
- Виклики 2 і 3 мають найкоротші timeout серед викликів до складу номерів, бо RoomInventoryService відповідає з бази й кешу за десятки мілісекунд. Будь-яке очікування довше за 250–400 мс означає збій, а не повільну відповідь.

### 2. Retry

Retry має сенс лише для тимчасових збоїв: timeout, розрив з'єднання, `503`. Він **безглуздий** або **небезпечний** у таких випадках:
- **`POST /payment` без `Idempotency-Key` — небезпечний.** Саме так стався інцидент 2: повтор після загубленої відповіді списав гроші вдруге. Тому виклик 4 повторюється лише з тим самим ключем, і PaymentService повертає збережений результат (Завдання 4).
- **Бізнес-відмови 4xx — безглуздий.** `409 RoomUnavailable`, `402` (картку відхилено) і `422` (невалідні дані) не зміняться від повтору. Тому в коді ретраїться лише `TransientError`.
- **Retry на кількох рівнях одночасно — небезпечний.** PaymentService не повторює виклик банку (виклик 6), бо повтори множаться: 2 спроби BookingService × 3 спроби PaymentService дали б 6 запитів до банку на одне бронювання. Окрім того, повтори всередині не вмістилися б у 3000 мс, які чекає BookingService.
- **Retry при розімкненому breaker — безглуздий.** Залежність свідомо не викликається, тож повтор лише чекатиме марно.
- **Компенсація (виклик 5) — навпаки, повторюється до успіху.** Сага не може «відмовитися» від повернення грошей (Завдання 6).

### 3. Circuit Breaker

На кожну залежність свій breaker з власним станом і порогами:

| Breaker | Де стоїть | failure_threshold | recovery_timeout | Чому такі значення |
|---|---|---|---|---|
| CB-inventory | BookingService → RoomInventoryService | 5 | 15 с | GC-паузи і перезапуски подів тривають секунди, тож пробний виклик через 15 с встигає помітити відновлення |
| CB-payment | BookingService → PaymentService | 5 | 30 с | Збої PaymentService частіше означають проблеми банку, а вони тривають довше |
| CB-bank | PaymentService → шлюз банку | 3 | 60 с | Зовнішня система, яку ми не контролюємо; кожен зайвий запит під час збою — гроші й ризик блокування з боку банку |
| CB-housekeeping | BookingService → HousekeepingService | 5 | 10 с | Некритичний виклик; поки breaker розімкнено, працівник рецепції перевіряє готовність номера вручну |
| CB-notification | BookingService → NotificationService | 10 | 60 с | Виклик іде з фонового воркера, тож запізнення листа на хвилину непомітне, а поріг вищий, щоб поодинокі збої email-провайдера не зупиняли всі сповіщення |

**Чому CB-payment не повинен ділити стан із CB-inventory.** Breaker вимірює здоров'я **однієї** залежності. Якщо зробити спільний лічильник, то в інциденті 1 п'ять timeout'ів RoomInventoryService розімкнули б breaker і для PaymentService. Тоді BookingService почав би одразу відхиляти оплати, хоча PaymentService і банк працюють.

Гірше того, через цей самий breaker ішли б і компенсації `Refund`. Тобто через проблеми зі складом номерів система не змогла б навіть повернути гостям гроші. І навпаки: збій банку зупинив би перевірку наявності номерів, хоча вона з банком ніяк не пов'язана. У залежностей різні профілі відмов, різний p99 і різна ціна помилки, тому їм потрібні різні пороги, а отже й окремі стани.

### 4. Bulkhead

Розмір пулу оцінюється за законом Літтла: потрібна кількість потоків ≈ потік запитів × час відповіді.

| Пул | Виклики | Потоки | Розрахунок і обґрунтування |
|---|---|---|---|
| payment | 4 | 40 | 40 бронювань/с × медіана 0.6 с ≈ 24, плюс запас на хвіст до p99 |
| compensation | 5 | 5 | Повернення коштів рідкісні; окремий пул потрібен, щоб насичений оплатами пул payment не заблокував повернення грошей |
| room-inventory | 2, 3 | 15 | 40 бронювань/с × 2 виклики × 0.12 с ≈ 10, плюс запас |
| housekeeping | 7 | 5 | Заселень набагато менше, ніж бронювань; виклик короткий |
| notification | 8 | 5 | Фоновий воркер outbox, не впливає на час відповіді гостю |
| bank (у PaymentService) | 6 | 30 | Ізолює виклики банку від обробки внутрішніх запитів самого PaymentService |

**Найризикованіша залежність — PaymentService (разом із банком за ним).** Чому саме вона:
- у неї найбільший p99 (1.5 с) і найменш передбачувана затримка, бо за нею зовнішній банк, який ми не контролюємо;
- кожен потік чекає на неї в 10–20 разів довше, ніж на RoomInventoryService;
- через неї проходять гроші.

Тому в неї найбільший власний пул. Головне ж те, що він ізольований: якщо банк сповільниться, зайняті будуть лише 40 потоків пулу payment. Пул room-inventory, перевірка готовності номерів і HTTP-обробники самого BookingService лишаться вільними. Саме цього бракувало в інциденті 1, коли один повільний сервіс з'їв усі потоки.

## Завдання 2. Retry з exponential backoff і full jitter

Реалізація — [resilience/retry.py](resilience/retry.py), функція `call_with_retry(fn, max_attempts, base_delay, max_delay)`:
- повторюється лише `TransientError`, будь-який інший виняток проходить одразу;
- верхня межа затримки — `min(base_delay * 2 ** attempt, max_delay)`;
- фактична затримка — `random.uniform(0, cap)` (full jitter).

[demo_retry.py](demo_retry.py) імітує RoomInventoryService, який падає перші 4 рази і відновлюється на 5-й спробі. Скрипт проганяє сценарій двічі, щоб було видно, що затримки випадкові, а не фіксовані. Окремо він показує, що нетимчасова помилка не ретраїться.

## Завдання 3. Circuit Breaker як стейт-машина

Реалізація — [resilience/circuit_breaker.py](resilience/circuit_breaker.py), клас `CircuitBreaker(failure_threshold, recovery_timeout)` з методом `call(fn)` і явними станами `CLOSED`, `OPEN`, `HALF_OPEN`:
- **Closed → Open** після `failure_threshold` **послідовних** невдач. Успіх скидає лічильник.
- **Open:** кожен виклик миттєво отримує `CircuitOpenError`, а залежність не викликається.
- **Open → Half-Open** автоматично, коли з моменту розмикання минув `recovery_timeout`. Пропускається рівно один пробний виклик; інші виклики, поки він виконується, отримують `CircuitOpenError`.
- **Half-Open → Closed** при успіху пробного виклику, **Half-Open → Open** при невдачі. Таймер розмикання запускається заново, а `failure_count` знову рахується з нуля.

Невдачею вважається лише `TransientError`. Бізнес-помилка, наприклад «номер уже зайнято», означає, що залежність відповіла, тобто вона жива, тому така помилка скидає лічильник.

Тести — [tests/test_circuit_breaker.py](tests/test_circuit_breaker.py). Вони проганяють усі чотири переходи з фейковим годинником і перевіряють лічильником викликів мок-залежності, що в стані Open вона не викликається.

## Завдання 4. Bulkhead та Idempotency

**Bulkhead** — [resilience/bulkhead.py](resilience/bulkhead.py): клас `Bulkhead` над окремим `ThreadPoolExecutor`. Тест [tests/test_bulkhead.py](tests/test_bulkhead.py) створює пули `payment` і `room-inventory` по 2 потоки:
1. «Підвішує» обидва потоки пулу payment, і третій платіж стоїть у черзі.
2. Перевіряє, що виклик через пул payment обривається за timeout.
3. Перевіряє, що запит через пул room-inventory у той самий момент виконується менш ніж за 0.2 с.

**Idempotency** — [payment/payment_service.py](payment/payment_service.py): метод `PaymentService.post_payment(headers, body)` імітує `POST /payment`:
- без заголовка `Idempotency-Key` повертає `400`;
- для нового ключа викликає платіжний шлюз і зберігає відповідь;
- для вже відомого ключа повертає збережену відповідь, не викликаючи шлюз.

Для кожного ключа є окреме блокування, тож два одночасні запити з одним ключем не спишуть гроші двічі, а запити з різними ключами не чекають один одного.

Тест [tests/test_idempotency.py](tests/test_idempotency.py) перевіряє лічильником викликів шлюзу, що два запити з однаковим ключем (і десять одночасних) дають рівно одне списання.

## Завдання 5. Health checks та graceful shutdown (HousekeepingService)

Реалізація — [housekeeping/service.py](housekeeping/service.py): HTTP-обробник на `http.server` зі стандартної бібліотеки.

HousekeepingService має дві частини:
- **HTTP-ендпоінт** `GET /v1/rooms/{n}/readiness`, який викликає BookingService (виклик 7);
- **фоновий воркер**, що читає події бронювань і планує прибирання.

### /health/live і /health/ready

| Ендпоінт | Що перевіряє | Відповідь «ні» | Наслідок |
|---|---|---|---|
| `/health/live` | Лише стан самого процесу: чи оновлював воркер свій heartbeat за останні 30 с. Сам факт, що HTTP-потік відповів, означає, що процес не завис | `503` | Kubernetes вбиває і перезапускає под |
| `/health/ready` | Чи може под **зараз** обслуговувати запити: прогріто кеш стану номерів, база відповідає на `ping`, з'єднання з брокером подій активне, сервіс не завершує роботу | `503` | Балансувальник перестає надсилати запити на под, але процес живе далі |

**Чому так.** Liveness відповідає на питання, чи допоможе перезапуск. Якщо воркер завис у дедлоку, перезапуск допоможе. Якщо ж недоступна база, перезапуск не допоможе: якби liveness перевіряв базу, то при її збої Kubernetes одночасно перезапускав би **всі** поди HousekeepingService, і після повернення бази сервіс ще й лежав би, поки вони піднімаються.

Тому залежності перевіряє лише readiness: под тимчасово виводиться з балансування і сам повертається, коли база знову доступна. Readiness також повертає `503` під час старту (поки кеш не прогріто) і під час завершення роботи.

### Graceful shutdown

Метод `shutdown` виконує чотири кроки:

1. **SIGTERM.** Обробник сигналу в `run()` лише встановлює подію `sigterm`, а основний потік, що її чекає, запускає `service.shutdown(server)`.
2. **Дерегістрація.** `_ready = False`, тож `/health/ready` починає повертати `503`. Сервіс чекає `deregistration_delay` (5 с), поки балансувальник помітить це і перестане надсилати новий трафік. Запити, що надійдуть за цей час, ще обслуговуються.
3. **Очікування in-flight запитів.** `server.shutdown()` перестає приймати нові з'єднання. Далі сервіс чекає, поки лічильник `_in_flight` стане нулем (не довше за `drain_timeout`), зупиняє воркер і чекає, поки той закомітить поточну подію.
4. **Закриття ресурсів.** Закриваються споживач подій, з'єднання з базою і HTTP-сокет, процес завершується.

**Що буде, якщо переплутати кроки 2 і 3.** Сервіс спершу чекатиме завершення поточних запитів, а readiness і далі повертатиме `200`. Балансувальник продовжить надсилати на под нові запити: або лічильник `_in_flight` ніколи не стане нулем, і Kubernetes уб'є под через SIGKILL посеред обробки, або под перестане приймати з'єднання, і нові запити отримають помилку з'єднання. В обох випадках гості бачать помилки на кожному деплої, хоча жоден сервіс насправді не впав.

## Завдання 6. Повна Saga «гість бронює номер» (orchestration)

Учасники:
- **BookingService** — оркестратор. Він зберігає стан саги в таблиці `saga_instances` у тій самій базі, що й `bookings`.
- **PaymentService.**
- **RoomInventoryService.**

Кожен крок — локальна ACID-транзакція в одній базі одного сервісу. Команди передаються HTTP-викликами 3–5 з Завдання 1, а відповіді оркестратор записує в журнал саги як події.

Гість бачить чотири статуси бронювання: `PENDING`, `PROCESSING`, `CONFIRMED`, `CANCELLED`.

```mermaid
sequenceDiagram
    participant G as Гість
    participant B as BookingService (оркестратор)
    participant P as PaymentService
    participant R as RoomInventoryService
    participant N as NotificationService
    G->>B: POST /api/v1/bookings (Idempotency-Key)
    B->>B: COMMIT bookings PENDING, saga CHARGE_PAYMENT
    B-->>G: 202 Accepted
    B->>P: Charge(booking_id, amount)
    P->>P: COMMIT payments CAPTURED
    P-->>B: PaymentCompleted(payment_id)
    B->>B: COMMIT bookings PROCESSING, saga RESERVE_ROOM
    B->>R: Reserve(booking_id, hotel, room_type, dates)
    alt номер вільний
        R->>R: COMMIT room_reservations
        R-->>B: RoomReserved(room_id)
        B->>B: COMMIT bookings CONFIRMED, saga COMPLETED, outbox
        B->>N: booking.confirmed
    else номер уже зайнято
        R->>R: локальна транзакція відхилена обмеженням EXCLUDE
        R-->>B: RoomUnavailable (409)
        B->>B: COMMIT saga COMPENSATING
        B->>P: Refund(payment_id, amount)
        P->>P: COMMIT refunds REFUNDED
        P-->>B: RefundCompleted(refund_id)
        B->>B: COMMIT bookings CANCELLED, saga COMPENSATED, outbox
        B->>N: booking.cancelled (кошти повернено)
    end
```

### 1. Щасливий шлях

| Крок | Хто виконує | Локальний ACID COMMIT | Команда / подія | Статус бронювання |
|---|---|---|---|---|
| 1 | BookingService | `INSERT bookings (status = 'PENDING', total_uah = тариф × ночі)` і `INSERT saga_instances (step = 'CHARGE_PAYMENT')` в одній транзакції; гість отримує `202 Accepted` і `Location: /api/v1/bookings/9981` | Вхідний запит гостя `POST /api/v1/bookings` | PENDING |
| 2 | BookingService → PaymentService | — | Команда `Charge(booking_id = 9981, amount_uah = 4500)`, `Idempotency-Key: 9981:charge` | PENDING |
| 3 | PaymentService | `INSERT payments (booking_id, status = 'CAPTURED', transaction_id)` разом із записом ключа ідемпотентності | Подія `PaymentCompleted(payment_id)` | PENDING |
| 4 | BookingService | `UPDATE bookings SET status = 'PROCESSING', payment_id = ...` і `UPDATE saga_instances SET step = 'RESERVE_ROOM'` | — | PROCESSING |
| 5 | BookingService → RoomInventoryService | — | Команда `Reserve(booking_id = 9981, hotel_id, room_type, check_in, check_out)` | PROCESSING |
| 6 | RoomInventoryService | `INSERT room_reservations (booking_id, room_id = 412, period)`; обмеження `EXCLUDE` гарантує, що періоди бронювань одного номера не перетинаються | Подія `RoomReserved(room_id = 412)` | PROCESSING |
| 7 | BookingService | `UPDATE bookings SET status = 'CONFIRMED', room_id = 412`, `UPDATE saga_instances SET step = 'COMPLETED'`, `INSERT outbox (booking.confirmed)` | — | CONFIRMED |
| 8 | BookingService → NotificationService | — | Outbox-воркер надсилає `booking.confirmed`; гість отримує push і лист «Бронювання підтверджено», а `GET /api/v1/bookings/9981` повертає `CONFIRMED` | CONFIRMED |

Перед кожною командою оркестратор фіксує в `saga_instances`, на якому кроці перебуває сага. Якщо BookingService упаде посеред саги, після перезапуску фоновий воркер прочитає незавершені саги і повторить поточну команду. Повтор безпечний, бо команди ідемпотентні за ключами `9981:charge` і `booking_id`. Саме тому бронювання більше не може назавжди зависнути в статусі `PROCESSING`, як в інциденті 3.

### 2. Сценарій відмови: номер зайняли після оплати

Кроки 1–5 ті самі. На кроці 3 PaymentService уже закомітив списання 4500 грн у своїй базі.

| Крок | Хто виконує | Локальна дія | Команда / подія | Статус бронювання |
|---|---|---|---|---|
| 6′ | RoomInventoryService | `INSERT room_reservations` порушує обмеження `EXCLUDE`, бо останній вільний номер цього типу секунду тому забронював інший гість. **Власна** транзакція RoomInventoryService відкочується, і в його базі нічого не записано | Подія `RoomUnavailable` (`409`) | PROCESSING |
| 7′ | BookingService | `UPDATE saga_instances SET step = 'COMPENSATING', failure_reason = 'ROOM_UNAVAILABLE'` | — | PROCESSING |
| 8′ | BookingService → PaymentService | — | **Компенсуюча команда `Refund(payment_id, amount_uah = 4500)`**, `Idempotency-Key: 9981:refund` | PROCESSING |
| 9′ | PaymentService | `INSERT refunds (payment_id, amount_uah, status = 'REFUNDED', bank_refund_id)` після виклику refund у банку. Запис `payments` **не видаляється і не змінюється**: в історії лишаються і списання, і повернення | Подія `RefundCompleted(refund_id)` | PROCESSING |
| 10′ | BookingService | `UPDATE bookings SET status = 'CANCELLED', cancel_reason = 'ROOM_UNAVAILABLE', refund_id = ...`, `UPDATE saga_instances SET step = 'COMPENSATED'`, `INSERT outbox (booking.cancelled)` | — | CANCELLED |
| 11′ | BookingService → NotificationService | — | Outbox-воркер надсилає `booking.cancelled` | CANCELLED |

**Порядок компенсації — зворотний до порядку виконаних кроків.** Завершено було два кроки: створення бронювання (1) і списання коштів (3). Крок 6 не виконався, тож компенсувати його нічого.

Компенсації йдуть так:
- спочатку **Refund** компенсує списання (8′–9′);
- потім **скасування бронювання** компенсує його створення (10′).

**Чому Refund, а не відкат.** Списання в PaymentService уже закомічене в іншій базі, а гроші вже пішли через банк. Жодна транзакція BookingService не може його відкотити. Тому `Refund` — окрема бізнес-операція з власним записом у таблиці `refunds`, власною транзакцією в банку і власним ключем ідемпотентності. Відкат (rollback) у цьому сценарії стався лише один раз — локальна транзакція RoomInventoryService на кроці 6′, яка так і не закомітилася.

**Якщо PaymentService недоступний під час компенсації.** Сага лишається в `COMPENSATING`, а воркер повторює `Refund` з backoff до успіху (виклик 5). Повтор безпечний завдяки ключу `9981:refund`, а відмовитися від компенсації сага не може. Якщо сага перебуває в `COMPENSATING` довше за годину, черговий адміністратор отримує сповіщення.

**Як і коли гість дізнається про результат.** Між кроками 1 і 10′ минають секунди, і весь цей час застосунок чесно показує «Обробляється» (`PROCESSING`). Одразу після кроку 10′:
- `GET /api/v1/bookings/9981`, який застосунок періодично опитує, повертає `CANCELLED` з причиною `ROOM_UNAVAILABLE` та сумою і статусом повернення;
- після кроку 11′ гість отримує push і лист: «На жаль, номер на ці дати щойно забронював інший гість. 4500 грн повернено на картку *1234, зарахування займе 3–5 банківських днів».

### 3. Чому orchestration, а не choreography

Щасливий шлях саги має 8 кроків, а гілка компенсації додає ще 6, тож процес уже вийшов за межу «2–3 кроки», до якої лекція радить choreography. Головна вимога після інциденту 3 — централізована видимість статусу: підтримці й гостю потрібна одна відповідь на питання «що з бронюванням 9981», і її дає рядок `saga_instances` в оркестраторі, тоді як у choreography цей стан розкиданий по журналах трьох сервісів. Логіка компенсації, тобто що саме і в якому порядку повертати, зосереджена в BookingService, а при хореографії кожен сервіс мав би сам здогадатися, на які події відмови реагувати, і саме таку пропущену гілку ми бачили в інциденті 3. PaymentService і RoomInventoryService належать різним командам (лабораторна 8), і з оркестратором вони лише виконують команди `Charge`, `Refund` і `Reserve`, нічого не знаючи про процес бронювання та один про одного. Процес ще змінюватиметься, наприклад з'явиться передоплата для частини тарифів чи трансфер з аеропорту, і в orchestration така зміна лишається в одному класі, а не в підписках кількох сервісів. Ціна цього вибору — оркестратор стає кандидатом у єдину точку відмови. Тому стан саги зберігається в базі разом із бронюванням, а BookingService працює кількома репліками, які після збою дочитують незавершені саги.
