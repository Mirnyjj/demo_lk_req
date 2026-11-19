from django import forms
from django.contrib import admin
from django.db import transaction

from dispatch.locking import lock_dispatch

from .models import (
    Building,
    BuildingService,
    District,
    SocialFacility,
    normalize_address,
)


class BuildingForm(forms.ModelForm):
    class Meta:
        model = Building
        fields = "__all__"

    def clean(self):
        data = super().clean()
        if all(name in data for name in ("district", "street", "number", "block")):
            normalized = normalize_address(
                f"{data['district'].city} {data['street']} {data['number']} {data['block']}"
            )
            duplicates = Building.objects.filter(normalized_address=normalized).exclude(
                pk=self.instance.pk
            )
            if duplicates.exists():
                self.add_error("number", "Этот дом уже зарегистрирован.")
        return data


@admin.register(Building)
class BuildingAdmin(admin.ModelAdmin):
    form = BuildingForm
    list_display = ("street", "number", "block", "district")
    list_filter = ("district",)
    search_fields = ("street", "number", "normalized_address")


@admin.register(BuildingService)
class BuildingServiceAdmin(admin.ModelAdmin):
    list_display = ("building", "service")
    list_filter = ("service",)
    autocomplete_fields = ("building",)

    @transaction.atomic
    def save_model(self, request, obj, form, change):
        lock_dispatch()
        super().save_model(request, obj, form, change)

    @transaction.atomic
    def delete_model(self, request, obj):
        lock_dispatch()
        super().delete_model(request, obj)

    @transaction.atomic
    def delete_queryset(self, request, queryset):
        lock_dispatch()
        super().delete_queryset(request, queryset)


@admin.register(SocialFacility)
class SocialFacilityAdmin(admin.ModelAdmin):
    list_display = ("name", "type", "building", "is_active")
    list_filter = ("type", "is_active")
    autocomplete_fields = ("building",)


admin.site.register(District)
