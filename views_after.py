from django.shortcuts import render, get_object_or_404, redirect
from .models import Exhibitions, Registration, Pet
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.db.models import Count, Q, Prefetch


@login_required
def exhibitions(request):
    """Страница с выставками"""

    # ФИКС 1: prefetch_related + annotate
    # Все связанные данные загружаются за 2-3 запроса вместо N*3
    # annotate считает active_registrations прямо в SQL одним запросом
    active = Exhibitions.objects.filter(
        start_time__gt=timezone.now()
    ).prefetch_related(
        Prefetch(
            "registrations",
            queryset=Registration.objects.select_related("pet__owner").filter(status="active"),
            to_attr="active_registrations_list"
        )
    ).annotate(
        active_count=Count("registrations", filter=Q(registrations__status="active"))
    )

    # Предзагружаем питомцев пользователя один раз — не в цикле
    user_pets = list(request.user.pets.values_list("id", flat=True))
    user_active_reg_exhibitions = set(
        Registration.objects.filter(
            pet__owner=request.user,
            status="active"
        ).values_list("exhibition_id", flat=True)
    )

    for exhibition in active:
        # can_register теперь не делает запросов — данные уже загружены
        can_register, message = exhibition.can_register_optimized(
            has_pets=bool(user_pets),
            already_registered=exhibition.id in user_active_reg_exhibitions,
            active_count=exhibition.active_count,
        )
        exhibition.can_register_flag = can_register
        exhibition.reg_message = message

    # ✅ ФИКС 2: один UPDATE-запрос вместо цикла
    # Django ORM делает один SQL: UPDATE registration SET status='finished'
    # WHERE exhibition_id IN (SELECT id FROM exhibitions WHERE end_time < now)
    finished_ids = Exhibitions.objects.filter(
        end_time__lt=timezone.now()
    ).values_list("id", flat=True)

    if finished_ids:
        Registration.objects.filter(
            exhibition_id__in=finished_ids,
            status="active"
        ).update(status="finished")

    finished = Exhibitions.objects.filter(end_time__lt=timezone.now())

    content = {"active": active, "finished": finished}
    return render(request, "exhibitions/exhibitions.html", content)
