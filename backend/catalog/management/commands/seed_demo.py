import os

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from catalog.demo_data import catalog, seed_works
from events.service import wait_for_delivery


def credentials():
    entries = []
    for prefix, admin in (
        ("DEMO_DISPATCHER1", False),
        ("DEMO_DISPATCHER2", False),
        ("DEMO_ADMIN", True),
    ):
        username = os.environ.get(f"{prefix}_USERNAME")
        password = os.environ.get(f"{prefix}_PASSWORD")
        if bool(username) != bool(password):
            raise CommandError(
                f"Для {prefix} нужны обе переменные USERNAME и PASSWORD."
            )
        if username:
            entries.append((username, password, admin))
    if len({username for username, _, _ in entries}) != len(entries):
        raise CommandError("Учётные записи сотрудников должны иметь разные имена.")
    dispatcher_count = sum(not admin for _, _, admin in entries)
    if dispatcher_count == 1:
        raise CommandError("Укажите учётные данные обоих диспетчеров.")
    return entries


class Command(BaseCommand):
    help = "Создаёт синтетические справочники, работы и настроенные учётные записи."

    def handle(self, *args, **options):
        house_count, staff_count = self._seed()
        wait_for_delivery()
        self.stdout.write(
            self.style.SUCCESS(
                f"Демо подготовлено. Домов: {house_count}, сотрудников: {staff_count}."
            )
        )

    @transaction.atomic
    def _seed(self):
        accounts = credentials()
        houses = catalog()
        seed_works(houses)
        group, _ = Group.objects.get_or_create(name="dispatchers")
        users = get_user_model()
        for username, password, admin in accounts:
            user, _ = users.objects.get_or_create(username=username)
            user.is_active = True
            user.is_staff = admin
            user.is_superuser = admin
            if not user.check_password(password):
                user.set_password(password)
            user.save()
            if not admin:
                user.groups.add(group)
        return len(houses), len(accounts)
