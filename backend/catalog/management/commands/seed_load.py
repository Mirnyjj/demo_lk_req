from django.core.management.base import BaseCommand

from catalog.load_data import seed_load


class Command(BaseCommand):
    help = "Дополняет демонстрационный справочник и создаёт архив для нагрузочного прогона."

    def add_arguments(self, parser):
        parser.add_argument("--buildings", type=int, default=500)
        parser.add_argument("--reports", type=int, default=10000)

    def handle(self, *args, **options):
        buildings, reports = options["buildings"], options["reports"]
        seed_load(buildings, reports)
        self.stdout.write(
            self.style.SUCCESS(
                f"Нагрузочный набор: {buildings} домов, {reports} архивных сигналов."
            )
        )
