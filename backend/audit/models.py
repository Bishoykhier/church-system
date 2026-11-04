import uuid

from django.db import models

from churches.models import Church


class AuditEvent(models.Model):
    """A permanent record of who did what.

    It holds field names but never old or new values, so personal data removed later doesn't
    live on here. People are stored as plain IDs so that nothing can cascade into this table.
    A database trigger blocks updates and deletes; these checks just fail sooner and clearer.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    church = models.ForeignKey(Church, null=True, on_delete=models.PROTECT, related_name="+")
    actor_id = models.UUIDField(null=True, db_index=True)
    action = models.CharField(max_length=50)
    target_type = models.CharField(max_length=30, blank=True)
    target_id = models.UUIDField(null=True, db_index=True)
    changed_fields = models.JSONField(default=list)
    detail = models.JSONField(default=dict)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise TypeError("Audit events can't be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise TypeError("Audit events can't be deleted.")
