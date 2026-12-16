# Лабораторна робота №1. Архітектурний рефакторинг та застосування принципів SOLID

Дисципліна: «Програмна інженерія (Software Engineering)»
Варіант 1: система бронювання мережі готелів (`HotelBookingProcessor`)
Мова: Python 3.10+ (без сторонніх залежностей)

## Структура репозиторію

```
.
├── legacy/
│   └── hotel_booking_processor.py   вихідний код (God Object) для аналізу
├── hotel_booking/
│   ├── models.py                    Booking, Room
│   ├── interfaces.py                абстракції: DiscountStrategy, PaymentProcessor, BookingRepository, Notifier
│   ├── service.py                   HotelBookingService (залежить тільки від абстракцій)
│   ├── discounts.py                 StandardDiscount, VipDiscount
│   ├── payments.py                  CreditCardPaymentProcessor, CryptoPaymentProcessor
│   ├── repositories.py              MySQLBookingRepository
│   ├── notifiers.py                 EmailNotifier
│   └── extensions/                  Завдання 3: нові модулі без зміни існуючих
│       ├── corporate_discount.py    CorporateDiscount (30%)
│       ├── paypal_payment.py        PayPalPaymentProcessor
│       └── sms_notifier.py          SmsNotifier
└── main.py                          Composition Root
```

## Запуск

```bash
python3 main.py
```

---

## Завдання 1. Аналіз та Code Review

Вихідний код: [`legacy/hotel_booking_processor.py`](legacy/hotel_booking_processor.py). Номери рядків нижче відповідають цьому файлу.

`HotelBookingProcessor.process_booking` — типовий God Object: один метод на 20 рядків виконує п'ять різних обов'язків і напряму знає про конкретні платіжні системи, MySQL та Email.

| Принцип | Де порушено | Суть порушення | Чому це проблема |
|---|---|---|---|
| **S** — Single Responsibility | весь метод `process_booking` (р. 2–21) | Метод одночасно: валідує бронювання (р. 3–4), рахує знижку (р. 6–10) і суму (р. 12), проводить оплату (р. 14–17), зберігає в БД (р. 19), надсилає Email (р. 21). | Клас має щонайменше п'ять причин для змін і п'ятьох «власників»: відділ продажів (знижки), фінанси (оплата), DBA (сховище), маркетинг (повідомлення). Будь-яка правка в одній частині ризикує зламати іншу, а метод неможливо перевикористати частково (наприклад, лише порахувати ціну). |
| **O** — Open/Closed | р. 7–10 (знижки), р. 14–17 (оплата), р. 21 (канал повідомлення) | Нові типи гостей і способи оплати додаються тільки через новий `elif` у вже працюючому методі. Заміна Email на SMS — це редагування того самого методу. | Кожне бізнес-розширення (Corporate, PayPal, SMS) вимагає змінювати й заново тестувати весь клас. `if/elif` росте з кожним новим варіантом, і ризик регресії зростає разом з ним. |
| **L** — Liskov Substitution | прямого порушення немає | У коді немає ієрархії наслідування, тож нема підкласів, які могли б порушити контракт батька. | Водночас немає й спільних контрактів, тому підстановка в принципі неможлива: поліморфізм замінено рядковими порівняннями (`payment_type == "CreditCard"`). У новій архітектурі всі реалізації повністю виконують контракт свого інтерфейсу (без `NotImplementedError`), щоб LSP дотримувався. |
| **I** — Interface Segregation | формально не порушено | Інтерфейсів у коді немає взагалі. | Якщо «в лоб» виділити з цього класу один інтерфейс `IBookingProcessor` з методами `calculate/pay/save/notify`, вийде fat interface: SMS-сервісу довелося б реалізовувати `pay`, а репозиторію — `notify`. Тому в рефакторингу кожна залежність має власний вузький інтерфейс з одним методом. |
| **D** — Dependency Inversion | р. 14–17 (Stripe/Coinbase), р. 19 (MySQL), р. 21 (Email) | Модуль верхнього рівня (бізнес-процес бронювання) напряму залежить від деталей нижнього рівня: конкретних платіжних систем, СУБД і каналу зв'язку. | Неможливо протестувати бізнес-логіку без реальної БД, платіжного шлюзу і пошти. Заміна MySQL на PostgreSQL чи Stripe на іншого провайдера вимагає змін у бізнес-коді. |

---

## Завдання 2. Рефакторинг

Основні рішення:

1. **Абстракції** (`hotel_booking/interfaces.py`): `DiscountStrategy`, `PaymentProcessor`, `BookingRepository`, `Notifier`. Кожна має один метод (ISP) і позначена `@abstractmethod`, тож Python не дасть створити неповну реалізацію.
2. **Стратегії знижок** (`discounts.py`): базовий `PercentageDiscount` і підкласи `StandardDiscount` (5%) та `VipDiscount` (20%), які лише перевизначають `rate`.
3. **`HotelBookingService`** (`service.py`) отримує всі залежності через конструктор (Dependency Injection):
   - `discounts: Mapping[str, DiscountStrategy]` — тип гостя → стратегія;
   - `payment_processors: Mapping[str, PaymentProcessor]` — спосіб оплати → процесор;
   - `repository: BookingRepository`;
   - `notifier: Notifier`.

   `service.py` імпортує **тільки** абстракції з `interfaces.py`. Жодного `MySQL...()`, `Email...()` чи імпорту конкретного класу всередині сервісу немає.
4. **Composition Root** (`main.py`) — єдине місце, де створюються конкретні об'єкти та збирається граф залежностей.

Поведінка збережена: VIP — 20%, Standard — 5%, невідомий тип гостя — без знижки (як і в `discount = 0` в оригіналі).

## Завдання 3. Розширення (перевірка OCP)

Додано три **нові** файли в `hotel_booking/extensions/`. Жоден існуючий клас не змінювався:

| Вимога | Новий клас | Як реалізовано |
|---|---|---|
| Тип гостя Corporate, знижка 30% | `CorporateDiscount` | підклас `PercentageDiscount` з `rate = 0.3` |
| Оплата PayPal | `PayPalPaymentProcessor` | реалізація `PaymentProcessor` |
| SMS замість Email | `SmsNotifier` | реалізація `Notifier`, бере `booking.guest_phone` |

Підключення відбувається тільки в Composition Root (`main.py`, функція `build_extended_service`):

```python
HotelBookingService(
    discounts={
        "VIP": VipDiscount(),
        "Standard": StandardDiscount(),
        "Corporate": CorporateDiscount(),
    },
    payment_processors={
        "CreditCard": CreditCardPaymentProcessor(),
        "Crypto": CryptoPaymentProcessor(),
        "PayPal": PayPalPaymentProcessor(),
    },
    repository=MySQLBookingRepository(),
    notifier=SmsNotifier(),
)
```

Результат запуску `python3 main.py`:

```
=== Base configuration: Email notifications ===

Booking B-001 (VIP, CreditCard)
Processing credit card payment for 2880.00
Saving booking B-001 to MySQL Database...
Sending Email to olena@example.com: Your booking is confirmed.
Total charged: 2880.00

Booking B-002 (Standard, Crypto)
Processing crypto payment for 1710.00
Saving booking B-002 to MySQL Database...
Sending Email to ivan@example.com: Your booking is confirmed.
Total charged: 1710.00

=== Extended configuration: Corporate + PayPal + SMS ===

Booking B-003 (Corporate, PayPal)
Processing PayPal payment for 8400.00
Saving booking B-003 to MySQL Database...
Sending SMS to +380931112244: Your booking is confirmed.
Total charged: 8400.00
```

---

## Завдання 4. UML-діаграма класів

```mermaid
classDiagram
    direction TB

    class HotelBookingService {
        -discounts: Mapping~str, DiscountStrategy~
        -payment_processors: Mapping~str, PaymentProcessor~
        -repository: BookingRepository
        -notifier: Notifier
        +process_booking(booking, payment_type) float
        +calculate_total(booking) float
    }

    class DiscountStrategy {
        <<interface>>
        +apply(amount) float
    }
    class PaymentProcessor {
        <<interface>>
        +pay(amount) None
    }
    class BookingRepository {
        <<interface>>
        +save(booking) None
    }
    class Notifier {
        <<interface>>
        +notify(booking, message) None
    }

    class PercentageDiscount {
        +rate: float
        +apply(amount) float
    }
    class StandardDiscount {
        +rate = 0.05
    }
    class VipDiscount {
        +rate = 0.2
    }
    class CorporateDiscount {
        +rate = 0.3
    }

    class CreditCardPaymentProcessor {
        +pay(amount) None
    }
    class CryptoPaymentProcessor {
        +pay(amount) None
    }
    class PayPalPaymentProcessor {
        +pay(amount) None
    }

    class MySQLBookingRepository {
        +save(booking) None
    }

    class EmailNotifier {
        +notify(booking, message) None
    }
    class SmsNotifier {
        +notify(booking, message) None
    }

    class Booking {
        +id: str
        +guest_type: str
        +guest_email: str
        +guest_phone: str
        +nights: int
        +rooms: list~Room~
        +subtotal() float
    }
    class Room {
        +number: str
        +price_per_night: float
    }

    HotelBookingService ..> DiscountStrategy : uses
    HotelBookingService ..> PaymentProcessor : uses
    HotelBookingService ..> BookingRepository : uses
    HotelBookingService ..> Notifier : uses
    HotelBookingService ..> Booking : processes

    DiscountStrategy <|.. PercentageDiscount
    PercentageDiscount <|-- StandardDiscount
    PercentageDiscount <|-- VipDiscount
    PercentageDiscount <|-- CorporateDiscount

    PaymentProcessor <|.. CreditCardPaymentProcessor
    PaymentProcessor <|.. CryptoPaymentProcessor
    PaymentProcessor <|.. PayPalPaymentProcessor

    BookingRepository <|.. MySQLBookingRepository

    Notifier <|.. EmailNotifier
    Notifier <|.. SmsNotifier

    Booking "1" *-- "1..*" Room
```

Позначення: пунктир з порожнім трикутником — реалізація інтерфейсу (Realization); суцільна лінія з трикутником — наслідування; пунктирна стрілка — залежність (Dependency). `CorporateDiscount`, `PayPalPaymentProcessor` і `SmsNotifier` — класи, додані в Завданні 3.

Зображення діаграми: [`docs/uml_class_diagram.png`](docs/uml_class_diagram.png).
