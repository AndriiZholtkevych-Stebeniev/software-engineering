# Лабораторна робота №9. Моделювання загроз (STRIDE), ін'єкція та authorization code flow OAuth2

Варіант 1: мікросервісна система бронювання готелів. API Gateway маршрутизує запити до BookingService, а той звертається до PaymentService, RoomInventoryService і HousekeepingService. У системі є внутрішній пошук гостей за прізвищем і партнерська аналітична панель готельної мережі.

## Вихідні дані варіанта 1

- **API Gateway** приймає запити з публічного інтернету і маршрутизує їх до BookingService.
- **BookingService** під час бронювання звертається до трьох сервісів:
  - RoomInventoryService — тариф і наявність номера, резерв на дати;
  - PaymentService — списання коштів;
  - HousekeepingService — готовність номера до заселення.
- **Бази даних.** У кожного сервісу своя. Гостей і бронювання зберігає BookingService.
- **Автентифікація.** Гості, співробітники і партнери автентифікуються через JWT (Bearer-токен у заголовку `Authorization`), який видає Authorization Server мережі.

Ендпоінти API (за зразком лабораторної 7):

| Ендпоінт | Призначення |
|---|---|
| `POST /api/v1/bookings` | Створити бронювання |
| `GET /api/v1/bookings/{id}` | Переглянути бронювання |
| `PATCH /api/v1/bookings/{id}/cancel` | Скасувати бронювання |
| `POST /api/v1/payments/webhook` | Callback від PaymentService про результат оплати |
| `POST /admin/refund` | Внутрішній ендпоінт повернення коштів |
| `GET /internal/support/guests?last_name=...` | Внутрішній пошук гостей службою підтримки (Завдання 2) |

## Завдання 1. Threat modeling за STRIDE

### Data Flow Diagram

![DFD системи бронювання](docs/dfd.png)

```mermaid
flowchart LR
    subgraph NET["Публічний інтернет"]
        E1["E1 Гість<br/>браузер, мобільний застосунок"]
        E2["E2 Бекенд партнерської<br/>аналітичної панелі"]
        E3["E3 Співробітник підтримки"]
    end
    subgraph INT["Внутрішня мережа"]
        P1["P1 API Gateway"]
        P2["P2 Authorization Server"]
        P3["P3 BookingService"]
        P4["P4 PaymentService"]
        P5["P5 RoomInventoryService"]
        P6["P6 HousekeepingService"]
    end
    subgraph DB["Бази даних"]
        D1[("D1 bookings_db<br/>guests, bookings")]
        D2[("D2 payments_db")]
        D3[("D3 inventory_db")]
        D4[("D4 housekeeping_db")]
        D5[("D5 auth_db")]
    end
    E1 -->|"F1 HTTPS /api/v1/bookings*, JWT гостя"| P1
    E2 -->|"F2 HTTPS GET /api/v1/bookings/{id}, access_token партнера"| P1
    E3 -->|"F3 HTTPS /admin/refund, /internal/support/guests"| P1
    P1 -->|"F4 /authorize, /token"| P2
    P1 -->|"F5 маршрутизація запитів"| P3
    P3 -->|"F6 тариф, наявність, резерв"| P5
    P3 -->|"F7 готовність номера"| P6
    P3 -->|"F8 списання, повернення коштів"| P4
    P4 -->|"F9 POST /api/v1/payments/webhook"| P1
    P3 -->|"F10 SQL"| D1
    P5 -->|"F11 SQL"| D3
    P6 -->|"F12 SQL"| D4
    P4 -->|"F13 SQL"| D2
    P2 -->|"F14 SQL"| D5
```

**Елементи діаграми:**
- **Зовнішні сутності (публічний інтернет):**
  - E1 — гість у браузері чи мобільному застосунку;
  - E2 — бекенд партнерської аналітичної панелі;
  - E3 — співробітник служби підтримки.
- **Процеси (внутрішня мережа):**
  - P1 — API Gateway;
  - P2 — Authorization Server, що видає JWT;
  - P3 — BookingService;
  - P4 — PaymentService;
  - P5 — RoomInventoryService;
  - P6 — HousekeepingService.
- **Сховища (бази даних):**
  - D1 — `bookings_db` з таблицями `guests` і `bookings`;
  - D2 — `payments_db`;
  - D3 — `inventory_db`;
  - D4 — `housekeeping_db`;
  - D5 — `auth_db` з користувачами, паролями і зареєстрованими OAuth-клієнтами.

**Межі довіри:**
- **TB1 — між публічним інтернетом і внутрішньою мережею.** Її перетинають потоки F1–F3. Через неї ж назовні опубліковано webhook F9: шлях `/api/v1/payments/webhook` належить публічному API, тож API Gateway приймає його з будь-якої адреси.
- **TB2 — між сервісами і базами даних.** Її перетинають потоки F10–F14.

### Таблиця загроз

| № | Категорія | Елемент / стрілка діаграми | Загроза | Мітигація |
|---|---|---|---|---|
| 1 | **S** Spoofing | F1 (E1 → P1) | Зловмисник отримує JWT іншого гостя (крадіжка з `localStorage` через XSS на сайті бронювання або з логів API Gateway, куди потрапив заголовок `Authorization`) і з ним переглядає та скасовує чужі бронювання | Access token живе 15 хвилин, довгу сесію тримає refresh token у cookie з атрибутами `HttpOnly`, `Secure`, `SameSite=Strict`. API Gateway маскує заголовок `Authorization` у журналах доступу |
| 2 | **S** Spoofing | F9 (P4 → P1 → P3), `POST /api/v1/payments/webhook` | Шлях webhook доступний через публічний API Gateway. Будь-хто може надіслати `{"booking_id": 9981, "status": "captured"}` від імені PaymentService, і BookingService підтвердить бронювання без оплати | PaymentService підписує тіло HMAC-SHA256 спільним секретом і передає підпис і час у заголовках `X-Signature` і `X-Timestamp`. BookingService перевіряє підпис через `hmac.compare_digest` і відхиляє запити, старші за 5 хвилин. Окрім цього, API Gateway не приймає цей шлях ззовні, а виклик PaymentService → BookingService іде через mTLS |
| 3 | **T** Tampering | F1 (E1 → P1 → P3), `POST /api/v1/bookings` | Сайт рахує суму в браузері і надсилає `total_uah`. Гість через DevTools змінює `"total_uah": 4500` на `1` і бронює номер за 1 грн | BookingService не приймає суму від клієнта: схема запиту відхиляє поля `total_uah` і `price_per_night` з кодом 422. Тариф береться з RoomInventoryService (F6), а сума рахується на сервері як тариф × кількість ночей |
| 4 | **T** Tampering | F8 (P3 → P4) | Усередині мережі виклик списання йде відкритим HTTP. Зловмисник, що закріпився в одному з подів (наприклад, через вразливу бібліотеку в HousekeepingService), перехоплює запит і змінює `amount` або `booking_id` | mTLS між сервісами через service mesh (Istio) з сертифікатами від внутрішнього CA. Політика авторизації mesh дозволяє викликати `/charge` і `/refund` лише сервісній ідентичності `booking-service` |
| 5 | **R** Repudiation | F3 (E3 → P1 → P3 → P4), `POST /admin/refund` | Співробітник підтримки оформлює повернення коштів за бронювання знайомого, після чого заперечує, що це зробив він. Журналу, який доводив би, хто ініціював повернення, немає | Незмінний журнал аудиту: кожен запис містить `sub` з токена (а не ім'я з форми), дію, `booking_id`, суму, час, IP і хеш попереднього запису, тож підміну заднім числом видно одразу. Журнал пишеться у сховище тільки на дозапис (S3 Object Lock). Повернення понад 5000 грн потребує підтвердження другим співробітником |
| 6 | **R** Repudiation | F1 (E1 → P3), `PATCH /api/v1/bookings/{id}/cancel` | Гість скасовує бронювання за день до заїзду, коли скасування вже платне, а потім заявляє, що не скасовував, і вимагає номер або повернення коштів | Той самий журнал аудиту фіксує `sub` і `sid` (ідентифікатор сесії) з токена, час, IP і `User-Agent`. Після скасування гостю одразу надсилається лист-підтвердження з часом дії |
| 7 | **I** Information Disclosure | F2 і F1 (→ P1 → P3), `GET /api/v1/bookings/{id}` | IDOR: перевіряється лише, що токен дійсний. Перебираючи послідовні `id`, будь-який гість чи партнер читає чужі бронювання: ім'я гостя, готель, дати. Звідси видно, коли людини не буде вдома | BookingService перевіряє `booking.guest_id == token.sub` і на чуже бронювання повертає 404, а не 403, щоб не підтверджувати, що такий `id` існує. Як додатковий захист — випадкові UUID замість послідовних `id` |
| 8 | **I** Information Disclosure | F3 (E3 → P1 → P3) і F10 (P3 → D1), `GET /internal/support/guests` | Ін'єкція в пошуку за прізвищем (Завдання 2) повертає email, телефон і бонусні бали всіх гостей. До того ж внутрішній шлях доступний через публічний API Gateway | Параметризований запит (Завдання 2). Служба підтримки ходить у D1 під окремим користувачем БД з правом `SELECT` лише на потрібні колонки `guests`, з `LIMIT 50`. API Gateway приймає `/internal/*` лише з корпоративної VPN |
| 9 | **D** Denial of Service | F1 (E1 → P1 → P3 → P5), `POST /api/v1/bookings` | Кожне неоплачене бронювання тримає резерв номера в RoomInventoryService, поки гість платить. Бот створює тисячі неоплачених бронювань на новорічні дати, усі номери стають «зайнятими», і справжні гості бачать «немає вільних номерів», хоча сервіс працює | Rate limiting на API Gateway: 5 бронювань на хвилину на акаунт і 20 на IP. Не більше 2 неоплачених бронювань на гостя одночасно. Резерв має TTL 10 хвилин і автоматично знімається без події `payment.captured` |
| 10 | **D** Denial of Service | F9 (→ P1 → P3) і F10 (P3 → D1) | Флуд на `POST /api/v1/payments/webhook`: кожен запит відкриває з'єднання до D1, пул з'єднань BookingService вичерпується, і бронювання гостей падають з таймаутом | Підпис webhook перевіряється до будь-якого звернення до бази, тож запити без підпису відкидаються одразу. Rate limiting на API Gateway для цього шляху. PgBouncer з обмеженим пулом і `statement_timeout` для BookingService |
| 11 | **E** Elevation of Privilege | F3 і F1 (→ P1 → P3 → P4), `POST /admin/refund` | Ендпоінт перевіряє лише, що токен дійсний, а роль — ні. Гість зі своїм токеном (`role: guest`) викликає `/admin/refund` і сам собі повертає гроші за вже прожите бронювання | Перевірка ролі на самому ендпоінті: `role` з підписаного токена має бути `support` або `admin`, інакше 403. Додатково API Gateway відмовляє за замовчуванням (deny-by-default) на `/admin/*` для токенів, виданих не корпоративним провайдером входу для співробітників |
| 12 | **E** Elevation of Privilege | F2 (E2 → P1 → P3), `PATCH /api/v1/bookings/{id}/cancel` | Партнерська панель отримала токен лише на читання (`scope: bookings:read`), але ним же викликає скасування, бо BookingService не перевіряє scope | Кожен ендпоінт вимагає свій scope: `GET` — `bookings:read`, `PATCH .../cancel` — `bookings:write`. Authorization Server ніколи не видає `bookings:write` клієнту `partner-analytics` |
| 13 | **E** Elevation of Privilege | F1 (E1 → P1), перевірка JWT | Гість змінює в payload свого токена `"role": "guest"` на `"admin"` і ставить у заголовку `"alg": "none"`. Верифікатор бере алгоритм із самого токена і приймає його без підпису | Верифікатор жорстко очікує `RS256` і перевіряє підпис публічним ключем з JWKS Authorization Server, а також `iss`, `aud` і `exp`. Значення `alg` з токена ігнорується |

### Чому кожна загроза належить саме своїй категорії

- **Spoofing (1, 2)** — зловмисник видає себе за іншого суб'єкта: за іншого гостя з чужим токеном або за PaymentService з підробленим callback. Дані в запитах можуть бути цілком правдоподібними. Ламається саме перевірка «хто надіслав».
- **Tampering (3, 4)** — відправник легітимний, але дані змінено дорогою: ціну в браузері або суму в запиті між сервісами. Захист — не довіряти даним, які могли змінити (сума рахується на сервері), або зробити зміну неможливою (mTLS).
- **Repudiation (5, 6)** — сама дія могла бути цілком дозволеною. Загроза в тому, що потім неможливо довести, хто її виконав. Тому захист — доказовий журнал, а не заборона дії.
- **Information Disclosure (7, 8)** — дані лише читаються, нічого не змінюється, але їх бачить той, хто не мав права.
- **Denial of Service (9, 10)** — нічого не викрадено і не змінено, але легітимні гості не можуть забронювати номер. Загроза 9 цікава тим, що вичерпується бізнес-ресурс (вільні номери), а не процесор чи пам'ять.
- **Elevation of Privilege (11, 12, 13)** — суб'єкт справжній і автентифікований, але отримує права, яких не мав: роль, scope або підроблену роль.
  - У загрозі 13 токен змінюється, тож формально це схоже на Tampering. Але мета і наслідок — саме отримання ролі `admin`, і саме за наслідком загрозу класифікують в STRIDE.
  - Загроза 11 відрізняється від Spoofing 1: зловмисник не видає себе за іншого, а діє від свого імені, якому просто забули обмежити права.

## Завдання 2. Ін'єкція в пошуку гостей

Внутрішній інструмент служби підтримки (варіант 1):

```python
@app.route("/internal/support/guests")
def search_guests():
    last_name = request.args.get("last_name")
    query = f"SELECT id, email, phone, loyalty_points FROM guests " \
            f"WHERE last_name = '{last_name}'"
    rows = db.execute(query)
    return jsonify(rows)
```

**Де ін'єкція.** У рядку 5 (`f"WHERE last_name = '{last_name}'"`) значення з запиту підставляється всередину SQL-тексту. Рядок 6 (`db.execute(query)`) виконує вже склеєний текст, тож структура запиту і дані користувача стають одним рядком.

**Шкідливе значення `last_name`:**

```
' OR '1'='1' --
```

Запит `GET /internal/support/guests?last_name=%27%20OR%20%271%27%3D%271%27%20--` перетворюється на:

```sql
SELECT id, email, phone, loyalty_points FROM guests WHERE last_name = '' OR '1'='1' --'
```

Як це працює:
- перша лапка закриває рядок;
- `OR '1'='1'` робить умову `WHERE` істинною для кожного рядка;
- `--` перетворює залишкову лапку на коментар.

У результаті запит повертає email, телефон і бонусні бали **всіх** гостей одразу.

**Виправлена функція** (драйвер psycopg 3):

```python
@app.route("/internal/support/guests")
def search_guests():
    last_name = request.args.get("last_name")
    query = "SELECT id, email, phone, loyalty_points FROM guests WHERE last_name = %s"
    rows = db.execute(query, (last_name,))
    return jsonify(rows)
```

**Чому це унеможливлює ін'єкцію на рівні механізму.** psycopg 3 надсилає в PostgreSQL текст запиту з плейсхолдером `$1` окремим повідомленням протоколу (Parse), а значення `last_name` — іншим повідомленням (Bind). Сервер розбирає і планує запит ще до того, як побачить значення, тож структура запиту вже зафіксована. Значення потрапляє в план лише як літерал типу `text`, і рядок `' OR '1'='1' --` шукається буквально як прізвище, яке ніколи не розбирається як SQL. Результат — нуль рядків.

**Чому фільтрація підрядків недостатня.** Фільтр ловить лише ті записи атаки, які встиг передбачити автор, а SQL має безліч інших: `||`, коментарі `/**/` замість пробілів, інший регістр, `OR` через `UNION SELECT`. При цьому той самий фільтр ламає справжні прізвища: апостроф у «О'Брайєн» чи «Мур'єва», а підрядок `or` у «Moore».

## Завдання 3. Authorization Code Flow для партнерської аналітичної панелі

Партнерська аналітична панель готельної мережі (Client, `client_id=partner-analytics`) хоче читати `GET /api/v1/bookings/{id}` від імені конкретного гостя (Resource Owner), не зберігаючи його пароль. Учасники:
- браузер гостя;
- бекенд партнерської панелі;
- Authorization Server мережі;
- Resource Server — наш BookingService за API Gateway.

![Authorization Code Flow](docs/oauth_flow.png)

```mermaid
sequenceDiagram
    participant B as Браузер гостя
    participant C as Бекенд партнерської панелі (Client)
    participant A as Authorization Server
    participant R as BookingService (Resource Server)
    C->>B: 1. 302 Location: /authorize?response_type=code&client_id=partner-analytics&redirect_uri&scope=bookings:read&state
    B->>A: 2. GET /authorize?... (ті самі параметри)
    A->>B: 3. Сторінка входу і згоди на домені Authorization Server
    B->>A: 4. POST логін, пароль і згода на bookings:read
    A->>B: 5. 302 Location: redirect_uri?code=...&state=...
    B->>C: 6. GET /callback?code&state, бекенд звіряє state
    C->>A: 7. POST /token: code, redirect_uri, client_id, client_secret
    A->>C: 8. 200 OK: access_token (JWT), refresh_token
    C->>R: 9. GET /api/v1/bookings/{id}, Authorization: Bearer access_token
    R->>R: 10. Автентифікація токена й авторизація доступу
    R->>C: 11. 200 OK з даними бронювання або 404
```

### Кроки

1. Гість у партнерській панелі натискає «Підключити бронювання StayHub». Бекенд панелі генерує випадковий `state`, зберігає його в сесії і відповідає браузеру редиректом `302 Location: https://auth.stayhub.example/authorize?response_type=code&client_id=partner-analytics&redirect_uri=https://panel.partner.example/callback&scope=bookings:read&state=<state>`.
2. Браузер виконує `GET /authorize` з цими параметрами на Authorization Server.
3. Authorization Server перевіряє, що `redirect_uri` точно збігається з зареєстрованим для `partner-analytics`, і показує сторінку входу та згоди на **власному** домені.
4. Гість вводить логін і пароль і погоджується надати панелі доступ `bookings:read`. Пароль бачить лише Authorization Server, ні браузерний код панелі, ні її бекенд його не отримують.
5. Authorization Server відповідає редиректом `302 Location: https://panel.partner.example/callback?code=<одноразовий код, дійсний 60 с>&state=<state>`.
6. Браузер виконує `GET /callback?code=...&state=...` на бекенд панелі. Бекенд звіряє `state` зі збереженим у сесії, і якщо вони не збігаються, обриває flow. Це захист від CSRF.
7. **Тут уперше з'являється `client_secret`.** Бекенд панелі напряму, сервер-сервер по HTTPS, викликає `POST https://auth.stayhub.example/token` з `grant_type=authorization_code`, `code`, `redirect_uri`. Автентифікує себе через `client_id` і `client_secret` у заголовку `Authorization: Basic`.
8. Authorization Server перевіряє, що код одноразовий і не прострочений, що `redirect_uri` збігається і що `client_secret` правильний. Потім повертає бекенду панелі:
   - `access_token` — JWT, підписаний RS256, що живе 15 хвилин, з `sub=<guest_id>`, `aud=booking-service`, `scope=bookings:read`, `client_id=partner-analytics`;
   - `refresh_token`, який зберігається лише на бекенді панелі.
9. Бекенд панелі викликає `GET https://api.stayhub.example/api/v1/bookings/{id}` із заголовком `Authorization: Bearer <access_token>`. API Gateway передає запит у BookingService.
10. BookingService виконує перевірки над токеном (див. нижче).
11. Якщо всі перевірки пройдено, BookingService відповідає `200 OK` з даними бронювання. Інакше — `401`, `403` або `404`.

### Чому обмін коду відбувається лише між бекендом і Authorization Server

`client_secret` — довгостроковий пароль самого застосунку партнера, спільний для всіх гостей, які під'єднали панель. Якби обмін `code → access_token` ішов через браузер, секрет довелося б покласти в JavaScript-код сторінки. Тоді будь-хто прочитав би його в DevTools або вкрав через XSS і міг би від імені панелі обмінювати перехоплені коди будь-яких гостей. Тому браузер бачить лише одноразовий `code`, марний без секрету, а сам секрет і токени передаються напряму сервер-сервер по HTTPS, поза браузером.

### Що Resource Server перевіряє над access_token

**Автентифікація** — чи справжній це токен:
- підпис перевіряється публічним ключем з JWKS Authorization Server, причому алгоритм жорстко заданий як `RS256` і не береться з токена;
- `iss` має бути `https://auth.stayhub.example`;
- `aud` має містити `booking-service`;
- `exp` ще не минув.

**Авторизація** — чи дозволено пред'явнику саме цю дію над саме цим бронюванням. Валідний токен ще нічого не дозволяє:
- **scope:** `scope` містить `bookings:read`, тож лише перегляд, а скасування з цим токеном неможливе;
- **власник ресурсу:** `booking.guest_id == token.sub`, тобто бронювання `{id}` належить саме тому гостю, який дав згоду на кроці 4. Без цієї перевірки панель з токеном одного гостя могла б читати бронювання будь-яких гостей, перебираючи `id` (IDOR із загрози 7). На чуже бронювання сервер повертає `404`;
- **обсяг даних:** відповідь для клієнта `partner-analytics` не містить платіжних даних (`card_last4`, номер транзакції), навіть якщо гість є власником бронювання.
