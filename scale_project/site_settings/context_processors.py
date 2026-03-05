from .models import SiteSettings

def site_settings(request):
    """Make site settings available to all templates"""
    try:
        settings = SiteSettings.objects.get(id=1)
        return {
            'site_settings': settings,
            'site_logo_url': settings.logo.url if settings.logo else None,
            'site_name': settings.site_name,
        }
    except SiteSettings.DoesNotExist:
        return {
            'site_settings': None,
            'site_logo_url': None,
            'site_name': 'Scale Reader',
        }