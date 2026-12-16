# Лабораторна робота №4. Стратегія тестування: TDD, property-based testing, мутаційне тестування

Дисципліна: «Програмна інженерія (Software Engineering)»
Варіант 1: `LoyaltyDiscountCalculator` мережі готелів
Специфікація: «знижка 10% нараховується від суми бронювання 1000 грн включно»
Мова: Python 3, pytest, hypothesis, mutmut

## Структура

```
.
├── loyalty_discount/
│   └── calculator.py        LoyaltyDiscountCalculator
├── tests/
│   └── test_calculator.py   два існуючі тести, RED-тест, property-based тест
├── setup.cfg                налаштування mutmut
└── requirements.txt
```

## Запуск

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pytest -v
.venv/bin/mutmut run
.venv/bin/mutmut results --all true
```

---

## 1. RED: тест, що фіксує помилку

Новий тест `test_discount_at_threshold_is_applied` перевіряє повну специфікацію: на суму рівно 1000 грн знижка має становити 100 грн. На вихідному коді тест падає:

```
>       assert calc.calculate(1000) == 100
E       assert 0.0 == 100
E        +  where 0.0 = calculate(1000)

tests/test_calculator.py:13: AssertionError
FAILED tests/test_calculator.py::test_discount_at_threshold_is_applied
========================= 1 failed, 2 passed in 0.24s ==========================
```

**Причина:** умова `booking_total > 1000` для значення рівно 1000 хибна, тому метод повертає `0.0` замість 10% знижки. Специфікація ж каже «включно», тобто має бути `>=`.

## 2. GREEN: виправлення

Змінено рівно одну умову:

```diff
--- calculator.py (до)
+++ calculator.py (після)
@@ -4,6 +4,6 @@
     def calculate(self, booking_total: float) -> float:
         """Повертає суму знижки для бронювання на суму booking_total."""
-        if booking_total > self.DISCOUNT_THRESHOLD:
+        if booking_total >= self.DISCOUNT_THRESHOLD:
             return booking_total * self.DISCOUNT_RATE
         return 0.0
```

Після виправлення всі тести зелені: два існуючі і RED-тест, який залишено як регресійний.

## 3. Property-based тест

**Інваріант (б):** для будь-якої суми бронювання `booking_total >= 1000` знижка завжди дорівнює рівно 10% від суми.

```python
@given(booking_total=st.floats(min_value=1000, max_value=100_000, allow_nan=False, allow_infinity=False))
def test_discount_is_ten_percent_from_threshold(booking_total):
    """Інваріант: для будь-якої суми бронювання booking_total >= 1000 знижка завжди рівно 10% від суми."""
    calc = LoyaltyDiscountCalculator()
    assert calc.calculate(booking_total) == pytest.approx(booking_total * 0.10)
```

**Чому обрано саме його:** він дослівно виражає специфікацію «знижка 10% від 1000 грн включно» і перевіряє її на всьому діапазоні від межі 1000 до 100 000, включно з дробовими сумами. Помилка з межею виявилась саме тут.

Hypothesis згенерував 100 значень і не знайшов контрприкладів (`100 passing, 0 failing`).

## 4. Мутаційне тестування

Інструмент: mutmut 3.10.0. Його запущено проти `loyalty_discount/calculator.py` на повному наборі тестів: два існуючі, RED-тест і property-based тест.

| № | Мутація | Яку помилку моделює | Результат |
|---|---|---|---|
| 1 | `>=` → `>` | Повернення початкового бага: межа 1000 знову не включається | killed (RED-тест) |
| 2 | `booking_total * DISCOUNT_RATE` → `booking_total / DISCOUNT_RATE` | Неправильна формула знижки | killed (`test_discount_above_threshold`, property-based тест) |
| 3 | `return 0.0` → `return 1.0` | Знижка нараховується для сум нижче порогу | killed (`test_discount_below_threshold`) |

| Етап | Усього мутантів | Вбито | Вижило | Mutation score |
|---|---|---|---|---|
| Початковий прогін | 3 | 3 | 0 | 100% |
| Після дописаних тестів | 3 | 3 | 0 | 100% |

Жоден мутант не вижив, тому дописувати тести не знадобилося. Підсумковий mutation score — **100%**, що вище порогу 80%.
