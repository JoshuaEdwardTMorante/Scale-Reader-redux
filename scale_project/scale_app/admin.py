from django.contrib import admin
from .models import WeightMeasurement

@admin.register(WeightMeasurement)
class WeightMeasurementAdmin(admin.ModelAdmin):
    list_display = ('id', 'weight', 'item_name', 'timestamp', 'created_at')
    list_filter = ('timestamp', 'created_at')
    search_fields = ('item_name',)
    ordering = ('-timestamp',)
    readonly_fields = ('created_at',)
    
    fieldsets = (
        ('Measurement Details', {
            'fields': ('weight', 'item_name', 'timestamp')
        }),
        ('System Information', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )