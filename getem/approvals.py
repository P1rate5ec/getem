"""Draft queue for anything outbound.

getem never sends email, messages or posts. A run of an outreach method produces
drafts; they wait here as a pending approval until a person approves or rejects
them. Approving only records the decision: the person sends the message themselves,
and consent rules (CASL / GDPR) still apply to every recipient.
"""

from __future__ import annotations

from typing import Any

from .store import Store

KIND_OUTREACH = "outreach_draft"
CONSENT_NOTE = ("Draft only. getem does not send anything. Before you send it yourself, confirm each "
                "recipient has valid consent (CASL / GDPR), keep the unsubscribe footer and your sender "
                "identification, and never use a pretext.")


def queue_run_drafts(store: Store, tool: Any, record: dict[str, Any],
                     drafts: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Queue the drafts of one outreach run. Returns the approval, or None if there
    is nothing to review."""
    if not drafts:
        return None
    payload = {"method": tool.slug, "run_id": record["run_id"], "title": tool.spec.title,
               "drafts": drafts, "consent_note": CONSENT_NOTE}
    apr = store.add_approval(KIND_OUTREACH, payload, run_id=record["run_id"])
    store.audit("approval_created", {"approval_id": apr["approval_id"], "run_id": record["run_id"],
                                     "method": tool.slug}, record.get("surface", ""))
    return apr


def decide(store: Store, approval_id: str, decision: str, note: str | None = None,
           surface: str = "python") -> dict[str, Any]:
    """decision: approve | reject. Only a pending, unexpired approval can be decided."""
    from .service import envelope
    verb = {"approve": "approved", "approved": "approved", "reject": "rejected", "rejected": "rejected"}.get(
        decision.strip().lower())
    if not verb:
        return envelope("usage", None, ["decision must be 'approve' or 'reject'"])
    try:
        rec = store.decide_approval(approval_id, verb, note)
    except ValueError as e:
        return envelope("usage", store.get_approval(approval_id), [str(e)])
    if rec is None:
        return envelope("usage", None, [f"unknown approval '{approval_id}'"])
    store.audit("approval_decided", {"approval_id": approval_id, "status": verb}, surface)
    return envelope("ok", rec, warnings=["Recorded only. getem did not send anything."] if verb == "approved" else [])
