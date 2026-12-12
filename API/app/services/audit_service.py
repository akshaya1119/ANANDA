import json
from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy.orm import Session
from app.models import ProjectAuditLog


def _serialize(val: Any) -> Optional[str]:
    if val is None:
        return None
    if isinstance(val, str):
        return val
    return json.dumps(val, default=str, ensure_ascii=False)


def log_project_audit(
    db: Session,
    *,
    project_id: Optional[int],
    operation: str,
    module: str,
    performed_by: Optional[str],
    previous_value: Any = None,
    updated_value: Any = None,
    entity_id: Optional[str] = None,
    status: str = "SUCCESS",
    remarks: Optional[str] = None,
) -> ProjectAuditLog:
    """Persist an auditable project-level operation record."""
    entry = ProjectAuditLog(
        project_id=project_id,
        operation=operation,
        module=module,
        entity_id=str(entity_id) if entity_id is not None else None,
        performed_by=performed_by or "System",
        performed_at=datetime.now(timezone.utc),
        previous_value=_serialize(previous_value),
        updated_value=_serialize(updated_value),
        status=status,
        remarks=remarks,
    )
    db.add(entry)
    return entry
