from django.db.models import TextChoices


class Service(TextChoices):
    HEATING = "HEATING", "Отопление"
    HOT_WATER = "HOT_WATER", "Горячая вода"
