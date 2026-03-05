from django.db import models

from django.db import models
from django.core.validators import FileExtensionValidator

class SiteSettings(models.Model):
    """Singleton model for site-wide settings"""
    logo = models.ImageField(
        upload_to='site_logos/',
        validators=[FileExtensionValidator(['jpg', 'jpeg', 'png', 'gif', 'webp'])],
        help_text="Upload site logo (recommended size: 40x40px)",
        null=True,
        blank=True
    )
    favicon = models.ImageField(
        upload_to='favicons/',
        validators=[FileExtensionValidator(['ico', 'png'])],
        help_text="Upload favicon",
        null=True,
        blank=True
    )
    site_name = models.CharField(max_length=100, default="Scale Reader")
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Site Setting"
        verbose_name_plural = "Site Settings"
    
    def __str__(self):
        return "Site Settings"
    
    def save(self, *args, **kwargs):
        # Ensure only one instance exists
        if not self.pk and SiteSettings.objects.exists():
            raise ValueError("Only one SiteSettings instance can exist")
        return super().save(*args, **kwargs)
