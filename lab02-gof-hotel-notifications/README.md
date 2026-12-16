# Лабораторна робота №2. Патерни проєктування GoF — Observer, Strategy, Factory Method

Дисципліна: «Програмна інженерія (Software Engineering)»
Варіант 1: сповіщення про бронювання в мережі готелів (`HotelBookingService`)
Мова: Python 3.10+

## Структура

```
.
├── legacy/
│   └── hotel_booking_service.py       вихідний код
├── hotel_notifications/
│   ├── models.py                      Guest, Booking
│   ├── service.py                     HotelBookingService (Subject)
│   ├── observers/
│   │   ├── base.py                    BookingObserver
│   │   ├── email.py                   EmailObserver
│   │   ├── sms.py                     SmsObserver
│   │   ├── analytics.py               AnalyticsObserver
│   │   └── push.py                    PushObserver (Завдання 4)
│   ├── strategies/
│   │   ├── base.py                    RetryStrategy
│   │   ├── exponential_backoff.py     ExponentialBackoffStrategy
│   │   ├── no_retry.py                NoRetryStrategy
│   │   └── fixed_delay.py             FixedDelayStrategy (Завдання 4)
│   └── sender_factory.py              SenderFactory (Завдання 4)
└── main.py
```

## Запуск

```bash
python3 main.py
```

---

## Завдання 1. Аналіз та Code Review

Вихідний код: [`legacy/hotel_booking_service.py`](legacy/hotel_booking_service.py).

| Принцип | Рядки | Порушення |
|---|---|---|
| **SRP** | 2–10 | `place_booking` одночасно зберігає бронювання (р. 3), надсилає Email (р. 5–6), надсилає SMS (р. 7–8) і пише аналітичний журнал (р. 10). У методу чотири причини для змін: логіка бронювання, канал Email, канал SMS, вимоги аналітиків. |
| **OCP** | 5–10 | Кожен новий канал (Push, Telegram) або новий отримувач події додається тільки новим `if` чи `print` у `place_booking`. Аналітику вже «додали окремим патчем прямо тут» (р. 10), тобто метод модифікують при кожній новій вимозі. |

Додатково в коді немає логіки повторних спроб, а помилка надсилання просто ігнорується. Якщо додати повтори прямо в `place_booking`, метод отримає ще одну відповідальність, а різна поведінка для Email і SMS дасть нові `if`.

### Обрані патерни

1. **Observer** — для розсилки. `HotelBookingService` стає Subject і тримає список підписників з одним інтерфейсом `BookingObserver`. Сервіс не знає, які канали існують, тому новий канал додається новим класом і підпискою, без зміни `place_booking`. Analytics теж стає звичайним підписником.
2. **Strategy** — для повторних спроб. Алгоритм повторів має кілька взаємозамінних версій: Email чекає й повторює з експоненційною затримкою, SMS не повторюється, бо кожна спроба коштує грошей. Кожен Observer отримує свою стратегію через конструктор.

Чому не інші патерни:
- **Facade** лише сховав би той самий жорсткий список каналів за одним методом. Додавання каналу все одно вимагало б правки фасаду.
- **Decorator** нашаровує поведінку, а тут потрібно саме *замінювати* алгоритм повторів для кожного каналу. Strategy робить це напряму і дозволяє підмінити алгоритм без зміни Observer'а.
- **Command** потрібен, коли запит треба відкласти в чергу чи скасувати, а в умові такої вимоги немає.
- **Factory Method** сам по собі не прибирає залежність сервісу від списку каналів. Тому він використаний лише допоміжно, у Завданні 4, для збирання Observer'ів.

## Завдання 2. Observer

- `HotelBookingService` ([`service.py`](hotel_notifications/service.py)) зберігає список `BookingObserver`. Метод `subscribe()` додає підписника, а `place_booking()` після збереження викликає `notify(booking)` для кожного з них. Перевірок типу каналу в сервісі немає.
- `EmailObserver`, `SmsObserver` і `AnalyticsObserver` — окремі класи, які реалізують інтерфейс `BookingObserver`.
- Підписка відбувається один раз при налаштуванні застосунку в `main.py`, а не всередині `place_booking`.

## Завдання 3. Strategy

- Інтерфейс `RetryStrategy` має метод `send(sender, booking)`, де `sender` — функція фактичного надсилання.
- `ExponentialBackoffStrategy` (для Email) повторює спробу при `ConnectionError` з паузами `base_delay * 2^n`.
- `NoRetryStrategy` (для SMS) робить одну спробу.
- `EmailObserver` і `SmsObserver` отримують стратегію через конструктор і надсилають тільки через `self._retry_strategy.send(self._send, booking)`.

## Завдання 4. Розширення без зміни існуючого коду

Додано три **нові** файли:

| Що | Файл |
|---|---|
| `PushObserver` | `hotel_notifications/observers/push.py` |
| `FixedDelayStrategy` | `hotel_notifications/strategies/fixed_delay.py` |
| `SenderFactory` | `hotel_notifications/sender_factory.py` |

`SenderFactory.create(channel)` за рядком `"email"`, `"sms"` чи `"push"` повертає готовий Observer з правильною стратегією: Email з `ExponentialBackoffStrategy`, SMS з `NoRetryStrategy`, Push з `FixedDelayStrategy`.

Підключення в `main.py`:

```python
booking_service = HotelBookingService()
for channel in ("email", "sms", "push"):
    booking_service.subscribe(SenderFactory.create(channel))
booking_service.subscribe(AnalyticsObserver())
```

Результат запуску:

```
Saving booking B-001...
Sending EMAIL to olena@example.com: booking B-001 confirmed
Sending SMS to +380501112233: booking B-001 confirmed
Sending PUSH to Olena Kovalenko: booking B-001 confirmed
[ANALYTICS] booking B-001 placed, total=3600.00
```

### Чому не довелося правити файли Завдань 2–3

- `HotelBookingService` залежить тільки від абстракції `BookingObserver` і працює зі списком підписників. Для нього `PushObserver` — ще один `BookingObserver`, тому `service.py` не змінюється.
- Observer'и залежать тільки від абстракції `RetryStrategy` і отримують конкретну стратегію ззовні. `FixedDelayStrategy` реалізує той самий інтерфейс, тож жоден Observer про неї не знає.
- Кожен клас лежить в окремому файлі, а `__init__.py` пакетів порожні. Тому нові класи додаються новими файлами без реєстрації в наявних модулях.
- Знання про те, яка стратегія відповідає якому каналу, винесено в окремий новий модуль `SenderFactory`. Збирання об'єктів відбувається в `main.py`.

Отже, нова поведінка додається тільки новим кодом, що відповідає OCP.

---

## Завдання 5. UML-діаграма класів

```mermaid
classDiagram
    direction TB

    class HotelBookingService {
        -observers: list~BookingObserver~
        +subscribe(observer) None
        +place_booking(booking) None
        -_notify(booking) None
    }

    class BookingObserver {
        <<interface>>
        +notify(booking) None
    }
    class EmailObserver {
        -retry_strategy: RetryStrategy
        +notify(booking) None
    }
    class SmsObserver {
        -retry_strategy: RetryStrategy
        +notify(booking) None
    }
    class PushObserver {
        -retry_strategy: RetryStrategy
        +notify(booking) None
    }
    class AnalyticsObserver {
        +notify(booking) None
    }

    class RetryStrategy {
        <<interface>>
        +send(sender, booking) None
    }
    class ExponentialBackoffStrategy {
        -max_attempts: int
        -base_delay: float
        +send(sender, booking) None
    }
    class NoRetryStrategy {
        +send(sender, booking) None
    }
    class FixedDelayStrategy {
        -max_attempts: int
        -delay: float
        +send(sender, booking) None
    }

    class SenderFactory {
        +create(channel) BookingObserver
    }

    HotelBookingService o-- "0..*" BookingObserver : observers

    BookingObserver <|.. EmailObserver
    BookingObserver <|.. SmsObserver
    BookingObserver <|.. PushObserver
    BookingObserver <|.. AnalyticsObserver

    EmailObserver *-- RetryStrategy
    SmsObserver *-- RetryStrategy
    PushObserver *-- RetryStrategy

    RetryStrategy <|.. ExponentialBackoffStrategy
    RetryStrategy <|.. NoRetryStrategy
    RetryStrategy <|.. FixedDelayStrategy

    SenderFactory ..> BookingObserver : creates
```

`PushObserver`, `FixedDelayStrategy` і `SenderFactory` — класи, додані в Завданні 4.
