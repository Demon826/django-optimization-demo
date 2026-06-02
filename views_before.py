from django.shortcuts import render, get_object_or_404, redirect
from .models import Exhibitions, Registration, Pet
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone


@login_required
def exhibitions(request):
    """Страница с выставками"""

    # БАГ 1: QuerySet без prefetch_related
    # При вызове can_register() для каждой выставки Django делает
    # отдельные SQL-запросы: pets.exists(), registrations.filter(), active_registrations
    # На 10 выставках = ~30 лишних запросов к БД (проблема N+1)
    active = Exhibitions.objects.filter(
        start_time__gt=timezone.now()
    )

    for exhibition in active:
        can_register, message = exhibition.can_register(request.user)
        exhibition.can_register_flag = can_register
        exhibition.reg_message = message

    # БАГ 2: обновление статусов через Python-цикл
    # Вместо одного UPDATE-запроса делается N отдельных UPDATE по каждой выставке
    finished = Exhibitions.objects.filter(
        end_time__lt=timezone.now()
    )

    if finished:
        for exhibition in finished:
            exhibition.registrations.all().update(status="finished")

    content = {"active": active, "finished": finished}
    return render(request, "exhibitions/exhibitions.html", content)
