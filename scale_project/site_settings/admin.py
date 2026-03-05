from django.contrib import admin

from django.contrib import admin
from django.utils.html import format_html
from .models import SiteSettings

@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ['site_name', 'preview_logo', 'updated_at']
    
    def preview_logo(self, obj):
        if obj.logo:
            return format_html('<img src="{}" style="max-height: 40px; border-radius: 50%;" />', obj.logo.url)
        return "No logo"
    preview_logo.short_description = 'Logo Preview'
    
    def has_add_permission(self, request):
        # Prevent adding multiple instances
        return not SiteSettings.objects.exists()
