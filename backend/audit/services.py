from audit.models import AuditEvent


def record(actor, action, target=None, fields=(), detail=None, church=None):
    """Add an event. Call it inside the same transaction as the change it describes."""
    if church is None:
        church = getattr(actor, "church", None) or getattr(target, "church", None)
    return AuditEvent.objects.create(
        church=church,
        actor_id=getattr(actor, "pk", None),
        action=action,
        target_type=target.__class__.__name__ if target is not None else "",
        target_id=target.pk if target is not None else None,
        changed_fields=sorted(fields),
        detail=detail or {},
    )
