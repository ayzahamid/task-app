from django.db import models

from shared.ids import new_id


class Record(models.Model):
    """Base for every table. UUIDv7 primary key plus write timestamps."""

    id = models.UUIDField(primary_key=True, default=new_id, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
