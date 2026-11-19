from django.db.models import TextChoices


class Service(TextChoices):
    HEATING = "HEATING", "Отопление"
    HOT_WATER = "HOT_WATER", "Горячая вода"
    POWER = "POWER", "Электроэнергия"
    COLD_WATER = "COLD_WATER", "Холодная вода"
    WASTEWATER = "WASTEWATER", "Водоотведение"
