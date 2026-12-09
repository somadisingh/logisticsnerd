"""Gate actionable guidance on a workflow selection from a trusted caller."""

from dataclasses import dataclass

import local_ai_checked_retrieval as checked
from local_ai_retrieval import digest, encode
from local_ai_workflow_facts import normalize_facts, shipment_view_requires_refresh
from local_ai_workflow_guard import reply


@dataclass(frozen=True)
class WorkflowSelection:
    """An in-process selection supplied after the user confirms the scope."""

    screen: str
    workflow: str
    question_sha256: str
    snapshot_sha256: str

    @classmethod
    def bind(cls, screen, workflow, question, snapshot):
        """Bind a caller's explicit choice to the displayed question and facts."""
        facts = normalize_facts(snapshot)
        if workflow not in checked.SCREEN_WORKFLOWS.get(screen, ()):
            raise ValueError("The selected workflow is unavailable on this screen")
        return cls(screen, workflow, digest(question.encode()), digest(encode(facts).encode()))


def assist(index, screen, question, snapshot, configuration="verified-guides", *, selection=None):
    """Search locally and show procedure steps only for the confirmed selection."""
    if configuration not in checked.CONFIGURATIONS:
        raise ValueError(f"Unknown retrieval configuration: {configuration}")
    try:
        facts = normalize_facts(snapshot)
    except ValueError:
        facts = None
    valid_question = isinstance(question, str) and bool(question.strip()) and len(question.encode()) <= checked.MAX_INPUT_BYTES
    matched = (isinstance(selection, WorkflowSelection) and facts is not None and valid_question
               and selection.screen == screen and selection.question_sha256 == digest(question.encode())
               and selection.snapshot_sha256 == digest(encode(facts).encode()))
    mode = configuration if matched else "workflow-keyword"
    result = checked.assist(index, screen, question, snapshot, mode)
    safe_message = result["workflow"] is None and not result["rendered"]["steps"] and not result["rendered"]["sourceIds"]
    if matched and (result["workflow"] == selection.workflow or safe_message):
        return {**result, "selectionState": "matched"}

    status = "selection_required" if selection is None else "selection_changed"
    if facts is None:
        status = "invalid_snapshot"
        answer = reply("refresh", "Reload the workspace and verify its current values before choosing a workflow.")
    elif facts.get("write_response") or facts.get("saved_view_error") or shipment_view_requires_refresh(facts):
        answer = reply("refresh", "Refresh the workspace and verify the original request or record before confirming a workflow.")
    else:
        answer = reply("clarify", "Confirm the workflow and current record before I show the steps.")
    return {"policy": status, "selectionState": status, "workflow": None, "searchIds": result["searchIds"],
            "dependencyIds": [], "articleIds": result["searchIds"], "missingDependencies": [], "rendered": answer}
