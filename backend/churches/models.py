from django.conf import settings
from django.db import models

from core.models import BaseModel


class Church(BaseModel):
    name = models.CharField(max_length=200)
    default_language = models.CharField(
        max_length=2, choices=settings.LANGUAGES, default=settings.LANGUAGE_CODE
    )
    settings = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return self.name


class ChurchOwnedQuerySet(models.QuerySet):
    def for_church(self, church):
        return self.filter(church=church)


class ChurchOwnedModel(BaseModel):
    """Base for every record that belongs to one church."""

    church = models.ForeignKey(Church, on_delete=models.PROTECT, related_name="+")

    objects = ChurchOwnedQuerySet.as_manager()

    class Meta:
        abstract = True
