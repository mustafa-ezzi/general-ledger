from django.db import models


class WhatsAppConnection(models.Model):
    """Singleton-ish row storing the last known Evolution connection state."""

    instance_name = models.CharField(max_length=80, unique=True)
    state = models.CharField(max_length=40, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["instance_name"]

    def __str__(self):
        return f"{self.instance_name}: {self.state or 'unknown'}"
