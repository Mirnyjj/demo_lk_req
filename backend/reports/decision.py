from dispatch.votes import lower_bound

from .models import Report
from .repair_match import (
    apply_completion,
    completion_candidate,
    repair_candidates,
    set_repair_link,
)


def decide_report_state(report, membership, now):
    candidate, ambiguous_history = completion_candidate(report)
    if candidate:
        apply_completion(report, candidate, now)
        return

    works = repair_candidates(report.building_id, report.service)
    set_repair_link(
        report, works[0] if len(works) == 1 and not ambiguous_history else None, now
    )
    if ambiguous_history:
        report.state, report.processing_reason = (
            Report.State.NEEDS_REVIEW,
            "AMBIGUOUS_REPAIR_HISTORY",
        )
    elif len(works) > 1:
        report.state, report.processing_reason = (
            Report.State.NEEDS_REVIEW,
            "AMBIGUOUS_REPAIR",
        )
    elif works:
        report.state = Report.State.MATCHED_REPAIR
    elif membership:
        report.state = Report.State.LINKED_INCIDENT
    elif lower_bound(now) < report.received_at <= now:
        report.state = Report.State.WAITING_CLUSTER
    else:
        report.state, report.processing_reason = (
            Report.State.NEEDS_REVIEW,
            "WINDOW_EXPIRED",
        )
