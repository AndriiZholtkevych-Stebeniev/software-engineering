# Лабораторна робота №3. Clean Architecture та Hexagonal Architecture — Ports & Adapters

Дисципліна: «Програмна інженерія (Software Engineering)»
Варіант 1: бронювання номера в мережі готелів (`HotelBookingService`)
Мова: Python 3.10+

## Структура

```
.
├── legacy/
│   └── hotel_booking_service.py                  вихідний код
├── domain/
│   └── booking.py                                Booking (Entities / Domain)
├── application/
│   ├── ports.py                                  OrderRepositoryPort, NotificationPort
│   └── book_room.py                              BookRoomUseCase
├── adapters/
│   ├── persistence/
│   │   ├── sql_hotel_booking_repository.py       SqlHotelBookingRepository (psycopg2)
│   │   └── in_memory_hotel_booking_repository.py InMemoryHotelBookingRepository
│   └── notifications/
│       ├── retry_strategies.py                   RetryStrategy з Лабораторної №2
│       ├── email_observer.py                     EmailObserver
│       └── sms_observer.py                       SmsObserver
├── tests/
│   └── test_book_room_use_case.py
├── main.py                                       Composition Root
└── requirements.txt
```

## Запуск

Тест (без бази даних):

```bash
python3 -m unittest -v
```

`main.py` (потрібні запущений PostgreSQL з таблицею `bookings` і `psycopg2`):

```bash
pip install -r requirements.txt
python3 main.py
```

---

## Завдання 1. Аналіз шарів та порушень

Вихідний код: [`legacy/hotel_booking_service.py`](legacy/hotel_booking_service.py).

| Шар | Фрагмент `place_booking` | Рядки | Куди перенесено |
|---|---|---|---|
| **Entities / Domain** | Перевірка `booking.total <= 0`: бізнес-правило «бронювання не може мати суму ≤ 0» | 6–7 | `Booking.is_valid` у `domain/booking.py` |
| **Use Cases / Application** | Послідовність сценарію: перевірити бронювання, зберегти, сповістити гостя | 5–15 (порядок викликів) | `BookRoomUseCase.execute` у `application/book_room.py` |
| **Interface Adapters** | SQL-запит `INSERT INTO bookings ...` з параметрами; виклики `EmailObserver` і `SmsObserver` з Лабораторної №2 | 9–12, 14–15 | `SqlHotelBookingRepository`, `EmailObserver`, `SmsObserver` у `adapters/` |
| **Frameworks & Drivers** | psycopg2-з'єднання `db_connection`, створення `cursor()`, `commit()` | 2–3, 8, 13 | бібліотека psycopg2 і PostgreSQL, використовуються лише всередині `SqlHotelBookingRepository` |

### Яке правило залежностей порушено

Порушено **Dependency Rule**: залежності вихідного коду мають бути спрямовані лише всередину, від зовнішніх шарів до внутрішніх. У `HotelBookingService` бізнес-логіка бронювання (шар Use Cases) напряму працює з psycopg2-з'єднанням, курсором і SQL (шар Frameworks & Drivers). Отже, стрілка залежності спрямована назовні: внутрішній шар знає про зовнішній. Крім того, сервіс сам створює конкретні `EmailObserver` і `SmsObserver`.

Чому psycopg2 не повинен бути видимий з файлу з бізнес-логікою:
- Тест `place_booking` вимагає живої PostgreSQL, бо без неї неможливо навіть створити сервіс.
- Заміна Postgres на іншу базу вимагає правити SQL прямо у файлі з бізнес-правилами.
- Правило про суму бронювання переплетене з SQL в одному методі, тож будь-яка зміна інфраструктури зачіпає бізнес-логіку.

---

## Завдання 2. Чистий Domain-шар

`domain/booking.py` містить лише дані бронювання та бізнес-правило `is_valid` (`total > 0`). Файл не імпортує жодної технічної бібліотеки, а на початку стоїть докстрінг із гарантією «no external dependencies, under any circumstances».

## Завдання 3. Порти

`application/ports.py`:
- `OrderRepositoryPort` — абстрактний клас з методом `save(booking)` без реалізації.
- `NotificationPort` — абстрактний клас з методом `notify(booking)`.

Порти імпортують лише `abc` і `domain.booking`.

## Завдання 4. Адаптери та Use Case

- `SqlHotelBookingRepository` — **єдиний** файл у системі, що імпортує `psycopg2` і містить SQL.
- `EmailObserver` і `SmsObserver` (з Лабораторної №2, разом зі стратегіями повторів) формально реалізують `NotificationPort`.
- `BookRoomUseCase(repo: OrderRepositoryPort, notifiers: list[NotificationPort])` у методі `execute(booking)` працює тільки через порти. Він перевіряє `booking.is_valid`, зберігає бронювання і сповіщує всі notifier'и.
- `main.py` — Composition Root: створює `SqlHotelBookingRepository` і Observer'и та передає їх у `BookRoomUseCase` через конструктор.

## Завдання 5. Тестованість без бази даних

- `InMemoryHotelBookingRepository` — другий адаптер `OrderRepositoryPort`, який зберігає бронювання у списку.
- `tests/test_book_room_use_case.py` створює `BookRoomUseCase` з `InMemoryHotelBookingRepository` і `FakeNotifier`, викликає `execute` і перевіряє, що бронювання збережене і сповіщення надіслане. Тест не запускає Postgres, а код `BookRoomUseCase` при цьому не змінювався.

```
$ python3 -m unittest -v
test_booking_is_saved_and_guest_notified_without_database ... ok

----------------------------------------------------------------------
Ran 1 test in 0.000s

OK
```

### Архітектурна діаграма (Ports & Adapters)

```mermaid
flowchart LR
    subgraph Adapters["Adapters — зовнішній шар"]
        SQL["SqlHotelBookingRepository<br/>(psycopg2 / PostgreSQL)"]
        MEM["InMemoryHotelBookingRepository"]
        EMAIL["EmailObserver"]
        SMS["SmsObserver"]
    end
    subgraph Application["Application — Use Cases + Ports"]
        UC["BookRoomUseCase"]
        RP[["OrderRepositoryPort"]]
        NP[["NotificationPort"]]
        subgraph Domain["Domain — ядро"]
            B["Booking"]
        end
    end
    SQL -->|implements| RP
    MEM -->|implements| RP
    EMAIL -->|implements| NP
    SMS -->|implements| NP
    UC --> RP
    UC --> NP
    UC --> B
    RP --> B
    NP --> B
```

Усі стрілки залежностей спрямовані всередину: адаптери залежать від портів, порти й use case залежать від Domain, а Domain не залежить ні від чого.


