from rest_framework import serializers
from .models import WeightMeasurement

class MeasurementSerializer(serializers.ModelSerializer):
    """Serializer for WeightMeasurement model"""
    
    class Meta:
        model = WeightMeasurement
        fields = ['id', 'weight', 'item_name', 'worker_id', 'worker_name', 'timestamp', 'created_at']