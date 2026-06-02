# Django-оптимизация: исправление N+1 и логических багов

Реальный пример рефакторинга Django-проекта — система записи собак на выставки.  
Найдено и исправлено 3 проблемы: два N+1 и логическая ошибка в бизнес-логике.

---

## Баг 1 — N+1 запросы в списке выставок

### Проблема

```python
# views_before.py
active = Exhibitions.objects.filter(start_time__gt=timezone.now())

for exhibition in active:
    can_register, message = exhibition.can_register(request.user)
```

Внутри `can_register()` на каждой итерации Django делал 3 отдельных SQL-запроса:

```sql
-- 1. Есть ли у пользователя собаки?
SELECT 1 FROM pets WHERE owner_id = %s LIMIT 1;

-- 2. Уже записан на эту выставку?
SELECT 1 FROM registrations WHERE exhibition_id = %s AND pet__owner_id = %s AND status = 'active' LIMIT 1;

-- 3. Сколько активных записей?
SELECT COUNT(*) FROM registrations WHERE exhibition_id = %s AND status = 'active';
```

На 10 выставках = **31 запрос** (1 основной + 30 дополнительных).  
На 50 выставках = **151 запрос**.

### Решение

```python
# views_after.py

# Загружаем питомцев пользователя один раз
user_pets = list(request.user.pets.values_list("id", flat=True))

# Загружаем все выставки где пользователь уже записан — одним запросом
user_active_reg_exhibitions = set(
    Registration.objects.filter(
        pet__owner=request.user, status="active"
    ).values_list("exhibition_id", flat=True)
)

# Считаем active_count прямо в SQL через annotate
active = Exhibitions.objects.filter(
    start_time__gt=timezone.now()
).annotate(
    active_count=Count("registrations", filter=Q(registrations__status="active"))
)
```

**Результат:** 3 запроса вместо N×3, независимо от количества выставок.

---

## Баг 2 — N UPDATE-запросов вместо одного

### Проблема

```python
# views_before.py
finished = Exhibitions.objects.filter(end_time__lt=timezone.now())

if finished:
    for exhibition in finished:
        exhibition.registrations.all().update(status="finished")
        # ↑ отдельный UPDATE на каждую выставку
```

### Решение

```python
# views_after.py
finished_ids = Exhibitions.objects.filter(
    end_time__lt=timezone.now()
).values_list("id", flat=True)

if finished_ids:
    Registration.objects.filter(
        exhibition_id__in=finished_ids,
        status="active"
    ).update(status="finished")
    # ↑ один UPDATE для всех выставок сразу
```

**Результат:** 1 запрос вместо N.

---

## Баг 3 — логическая ошибка в проверке времени

### Проблема

```python
# models.py — оригинал
checks = [
    ...
    (self.start_time - now <= timedelta(hours=1), "До выставки осталось менее часа"),
]
```

Если выставка **уже началась**, `self.start_time - now` — отрицательная дельта.  
Отрицательное значение всегда `<= timedelta(hours=1)` → условие всегда `True` → кнопка записи скрыта даже если выставка давно прошла и следующая открыта.

### Решение

```python
# models_patch.py — исправлено
checks = [
    ...
    (self.start_time <= now < self.end_time,  "Выставка уже началась"),
    (now >= self.end_time,                    "Выставка закончилась"),
    # Проверяем порог только если start_time гарантированно в будущем
    (self.start_time > now and self.start_time - now <= timedelta(hours=1),
                                              "До выставки осталось менее часа"),
]
```

---

## Итог

| # | Проблема | До | После |
|---|----------|----|-------|
| 1 | N+1 в списке выставок | N×3 запросов | 3 запроса |
| 2 | UPDATE в цикле | N запросов | 1 запрос |
| 3 | Логика проверки времени | Кнопка записи не отображалась | Работает корректно |

## Стек

Python 3.11 · Django 4.2 · PostgreSQL
