from django.db import models
from django.utils import timezone

class WeightMeasurement(models.Model):
    weight = models.DecimalField(max_digits=10, decimal_places=3)
    item_name = models.CharField(max_length=255, blank=True)
    worker_id = models.IntegerField(blank=True, null=True)  # ADD THIS
    worker_name = models.CharField(max_length=255, blank=True, null=True)  # ADD THIS
    timestamp = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        if self.worker_name:
            return f"{self.worker_name}: {self.weight}g - {self.item_name}"
        elif self.item_name:
            return f"{self.item_name}: {self.weight}g"
        else:
            return f"Weight: {self.weight}g"
    
class Meta:
    ordering = ['-timestamp']