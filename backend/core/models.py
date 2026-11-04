import uuid

from django.db import models


class BaseModel(models.Model):
    """Base for every record. UUIDs stop anyone guessing record IDs from a URL."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
