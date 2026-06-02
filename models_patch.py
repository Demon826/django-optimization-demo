# Добавить в класс Exhibitions в models.py

def can_register_optimized(self, has_pets: bool, already_registered: bool, active_count: int):
    """
    Оптимизированная версия can_register — не делает запросов к БД.
    Все данные передаются снаружи (уже загружены во view через annotate/prefetch).

    :param has_pets:          есть ли у пользователя хотя бы одна собака
    :param already_registered: записан ли пользователь на эту выставку
    :param active_count:      количество активных записей (из annotate)
    """
    from django.utils import timezone
    from datetime import timedelta

    now = timezone.localtime()
    free_places = self.capacity - active_count

    checks = [
        (not has_pets,        "у вас нет собак"),
        (already_registered,  "Вы уже записаны"),
        (free_places <= 0,    "Мест нет"),
        # ФИКС 3: добавлена проверка что start_time ещё не наступил
        # Оригинал: (self.start_time - now <= timedelta(hours=1), ...)
        # Проблема: если выставка уже началась, разница отрицательная → всегда <= 1ч → блокирует
        # Правильно: сначала убеждаемся что start_time в будущем, потом проверяем порог
        (self.start_time <= now < self.end_time, "Выставка уже началась"),
        (now >= self.end_time,                   "Выставка закончилась"),
        (self.start_time > now and self.start_time - now <= timedelta(hours=1),
                                                 "До выставки осталось менее часа"),
    ]

    for condition, message in checks:
        if condition:
            return False, message

    return True, ""
