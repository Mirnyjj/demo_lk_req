from django import forms
from django.contrib import admin, messages
from django.http import HttpResponseRedirect
from django.utils import timezone

from catalog.models import Building
from config.errors import ApiFailure

from .models import RepairRevision, RepairWork
from .service import save_repair
from .validation import EDITABLE_FIELDS, TRANSITIONS, validate_repair


class RepairAdminForm(forms.ModelForm):
    building_ids = forms.ModelMultipleChoiceField(
        label="Затронутые дома",
        queryset=Building.objects.select_related("district"),
        required=False,
    )
    expected_version = forms.IntegerField(widget=forms.HiddenInput, required=False)

    class Meta:
        model = RepairWork
        fields = (*EDITABLE_FIELDS, "building_ids", "expected_version")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance._state.adding:
            self.initial["expected_version"] = self.instance.version
            self.initial["building_ids"] = self.instance.buildings.values_list(
                "pk", flat=True
            )

    def clean(self):
        data = super().clean()
        if self.errors:
            return data
        older = self.instance
        work = RepairWork(**{field: data[field] for field in EDITABLE_FIELDS})
        now = timezone.now()
        if older._state.adding:
            if work.status != "DRAFT":
                self.add_error("status", "Сначала создайте черновик.")
        else:
            if data["expected_version"] != older.version:
                self.add_error(None, "Карточка изменилась. Откройте её заново.")
            if work.status not in TRANSITIONS.get(older.status, set()):
                self.add_error("status", "Переход статуса недоступен.")
        work.activated_at = (
            now
            if work.status == "ACTIVE" and older.status != "ACTIVE"
            else older.activated_at
        )
        try:
            validate_repair(
                work, list(data["building_ids"].values_list("pk", flat=True)), now
            )
        except ApiFailure as exc:
            self.add_error(None, exc.message)
        return data


@admin.register(RepairWork)
class RepairAdmin(admin.ModelAdmin):
    form = RepairAdminForm
    list_display = (
        "description",
        "service",
        "status",
        "version",
        "processed_version",
        "processing_failed_version",
    )
    list_filter = ("service", "status", "type")
    search_fields = ("description", "source")

    def save_model(self, request, obj, form, change):
        data = {field: form.cleaned_data[field] for field in EDITABLE_FIELDS}
        data["building_ids"] = list(
            form.cleaned_data["building_ids"].values_list("pk", flat=True)
        )
        if change:
            data["version"] = form.cleaned_data["expected_version"]
        saved = save_repair(
            data, repair_id=obj.pk if change else None, actor=request.user
        )
        obj.__dict__.update(saved.__dict__)

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        try:
            return super().changeform_view(request, object_id, form_url, extra_context)
        except ApiFailure as exc:
            self.message_user(request, exc.message, messages.ERROR)
            return HttpResponseRedirect(request.path)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(RepairRevision)
class RepairRevisionAdmin(admin.ModelAdmin):
    list_display = ("repair", "version", "occurred_at", "enqueued_at")
    readonly_fields = (
        "repair",
        "version",
        "before",
        "after",
        "occurred_at",
        "enqueued_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
