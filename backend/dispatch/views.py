from django.db.models import OuterRef, Subquery
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response

from config.api import DispatchPagination, DispatchView, ReasonBody, VersionBody, read
from reports.revisions import change_report

from .actions import apply_action, manual_group
from .incident_records import IncidentDetailRecord, IncidentRecord
from .merge import merge_incidents
from .models import Incident, IncidentMembership
from .representation import ReportDetailRecord, ReportRecord
from .requests import ClassifyBody, LinkBody, ManualGroupBody, MergeBody, PriorityBody
from .selectors import DispatchFilters, incident_results, report_results


class IncidentListView(DispatchView):
    pagination_class = DispatchPagination

    @extend_schema(parameters=[DispatchFilters], responses=IncidentRecord(many=True))
    def get(self, request):
        results = incident_results(read(DispatchFilters, request.query_params))
        return self.pagination_class().response(
            request, results, lambda page: IncidentRecord(page, many=True).data, self
        )

    @extend_schema(request=ManualGroupBody, responses={201: IncidentDetailRecord})
    def post(self, request):
        data = read(ManualGroupBody, request.data)
        item = manual_group(data["report_ids"], data["reason"], request.user)
        return Response(IncidentDetailRecord(item).data, status=201)


class IncidentDetailView(DispatchView):
    @extend_schema(responses=IncidentDetailRecord)
    def get(self, request, incident_id):
        item = get_object_or_404(
            Incident.objects.select_related("building__district", "assignee"),
            pk=incident_id,
        )
        return Response(IncidentDetailRecord(item).data)


class ClaimView(DispatchView):
    @extend_schema(request=VersionBody, responses=IncidentDetailRecord)
    def post(self, request, incident_id):
        item = apply_action(
            incident_id, "claim", read(VersionBody, request.data), request.user
        )
        return Response(IncidentDetailRecord(item).data)


class ResolveView(DispatchView):
    @extend_schema(request=ReasonBody, responses=IncidentDetailRecord)
    def post(self, request, incident_id):
        item = apply_action(
            incident_id, "resolve", read(ReasonBody, request.data), request.user
        )
        return Response(IncidentDetailRecord(item).data)


class PriorityView(DispatchView):
    @extend_schema(request=PriorityBody, responses=IncidentDetailRecord)
    def post(self, request, incident_id):
        item = apply_action(
            incident_id, "priority", read(PriorityBody, request.data), request.user
        )
        return Response(IncidentDetailRecord(item).data)


class LinkView(DispatchView):
    @extend_schema(request=LinkBody, responses=IncidentDetailRecord)
    def post(self, request, incident_id):
        item = apply_action(
            incident_id, "link-repair", read(LinkBody, request.data), request.user
        )
        return Response(IncidentDetailRecord(item).data)


class MergeView(DispatchView):
    @extend_schema(request=MergeBody, responses=IncidentDetailRecord)
    def post(self, request, incident_id):
        data = read(MergeBody, request.data)
        item = merge_incidents(incident_id, actor=request.user, **data)
        return Response(IncidentDetailRecord(item).data)


class ReportListView(DispatchView):
    pagination_class = DispatchPagination

    @extend_schema(parameters=[DispatchFilters], responses=ReportRecord(many=True))
    def get(self, request):
        results = report_results(read(DispatchFilters, request.query_params)).annotate(
            current_incident_id=Subquery(
                IncidentMembership.objects.filter(
                    report_id=OuterRef("pk"), ended_at__isnull=True
                ).values("incident_id")[:1]
            )
        )
        return self.pagination_class().response(
            request, results, lambda page: ReportRecord(page, many=True).data, self
        )


class ReportDetailView(DispatchView):
    @extend_schema(responses=ReportDetailRecord)
    def get(self, request, report_id):
        item = get_object_or_404(report_results({}), pk=report_id)
        return Response(ReportDetailRecord(item).data)


class ClassifyView(DispatchView):
    @extend_schema(request=ClassifyBody, responses=ReportDetailRecord)
    def post(self, request, report_id):
        data = read(ClassifyBody, request.data)
        return Response(
            ReportDetailRecord(
                change_report(report_id, actor=request.user, **data)
            ).data
        )


class ReprocessReportView(DispatchView):
    @extend_schema(request=VersionBody, responses=ReportDetailRecord)
    def post(self, request, report_id):
        version = read(VersionBody, request.data)["version"]
        return Response(
            ReportDetailRecord(change_report(report_id, version, request.user)).data
        )
