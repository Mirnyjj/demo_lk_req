import re

from django.contrib.postgres.indexes import GinIndex
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from .choices import Service


def normalize_address(value):
    return " ".join(re.findall(r"\w+", value.casefold().replace("ё", "е")))


class District(models.Model):
    city = models.CharField(max_length=100)
    name = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["city", "name"], name="unique_district")
        ]

    def __str__(self):
        return self.name


class Building(models.Model):
    district = models.ForeignKey(
        District, on_delete=models.PROTECT, related_name="buildings"
    )
    street = models.CharField(max_length=120)
    number = models.CharField(max_length=24)
    block = models.CharField(max_length=24, blank=True)
    normalized_address = models.CharField(max_length=300, unique=True, editable=False)
    longitude = models.FloatField(
        validators=[MinValueValidator(-180), MaxValueValidator(180)]
    )
    latitude = models.FloatField(
        validators=[MinValueValidator(-90), MaxValueValidator(90)]
    )

    class Meta:
        indexes = [
            GinIndex(
                fields=["normalized_address"],
                opclasses=["gin_trgm_ops"],
                name="building_address_trgm",
            )
        ]

    @property
    def label(self):
        block = f", корп. {self.block}" if self.block else ""
        return f"{self.district.city}, ул. {self.street}, {self.number}{block}"

    def save(self, *args, **kwargs):
        address = f"{self.district.city} {self.street} {self.number} {self.block}"
        self.normalized_address = normalize_address(address)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.label


class BuildingService(models.Model):
    building = models.ForeignKey(
        Building, on_delete=models.PROTECT, related_name="services"
    )
    service = models.CharField(max_length=10, choices=Service.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["building", "service"], name="unique_building_service"
            )
        ]


class SocialFacility(models.Model):
    class Type(models.TextChoices):
        SCHOOL = "SCHOOL", "Школа"
        HOSPITAL = "HOSPITAL", "Больница"

    type = models.CharField(max_length=10, choices=Type.choices)
    name = models.CharField(max_length=128)
    building = models.ForeignKey(
        Building, on_delete=models.PROTECT, related_name="facilities"
    )
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name
