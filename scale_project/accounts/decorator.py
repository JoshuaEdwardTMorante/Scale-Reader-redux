# accounts/decorators.py
from django.http import JsonResponse
from django.contrib import messages
from django.shortcuts import redirect

def active_admin_required(view_func):
    """
    Decorator to check if the logged-in admin is active.
    Prevents deactivated admins from performing actions.
    """
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.error(request, 'Please login first.')
            return redirect('login')
        
        # Check if admin is active (both Django's is_active and custom status)
        if not request.user.is_active_admin():
            messages.error(request, 'Your account is deactivated. You cannot perform any actions.')
            
            # If it's an AJAX request, return JSON
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'message': 'Account deactivated. No actions permitted.'
                }, status=403)
            
            return redirect('accounts')
        
        return view_func(request, *args, **kwargs)
    
    return wrapper