import os 
from django.conf import settings 
from django.shortcuts import render
from django.http import JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST
from .models import SiteSettings

@staff_member_required
@require_POST
@csrf_protect
def upload_logo(request):
    """Handle logo upload via AJAX"""
    try:
        if 'logo' not in request.FILES:
            return JsonResponse({
                'success': False,
                'error': 'No image file provided'
            }, status=400)
        
        logo_file = request.FILES['logo']
        
        # Validate file type
        allowed_types = ['image/jpeg', 'image/png', 'image/gif', 'image/webp']
        if logo_file.content_type not in allowed_types:
            return JsonResponse({
                'success': False,
                'error': 'Invalid file type. Please upload JPG, PNG, GIF, or WEBP.'
            }, status=400)
        
        # Validate file size (2MB max)
        if logo_file.size > 2 * 1024 * 1024:
            return JsonResponse({
                'success': False,
                'error': 'File size exceeds 2MB limit.'
            }, status=400)
        
        # Get or create settings
        settings, created = SiteSettings.objects.get_or_create(id=1)
        settings.logo = logo_file
        settings.save()
        
        return JsonResponse({
            'success': True,
            'image_url': settings.logo.url,
            'message': 'Logo updated successfully!'
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)

@staff_member_required
def get_logo(request):
    """Get current logo URL"""
    try:
        settings = SiteSettings.objects.get(id=1)
        return JsonResponse({
            'success': True,
            'image_url': settings.logo.url if settings.logo else None
        })
    except SiteSettings.DoesNotExist:
        return JsonResponse({
            'success': True,
            'image_url': None
        })