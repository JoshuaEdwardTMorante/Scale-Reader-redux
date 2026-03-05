from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth import get_user_model, authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import User
from .forms import AddUserForm
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password
from django.core.files.storage import FileSystemStorage
import os
import uuid

def is_admin_active(user):
    """Check if admin is active (both Django's is_active and custom status)"""
    return user.is_active and user.status == "Active"

@login_required
def accounts(request):
    form = AddUserForm()
    users = User.objects.all()
    
    context = {
        'form': form,
        'users': users, 
        'current_user': request.user,
        'is_admin_active': is_admin_active(request.user),  
    }
    
    return render(request, "accounts/accounts.html", context)

@login_required
def add_user(request):
    
    if not is_admin_active(request.user):
        messages.error(request, 'Your account is deactivated. Cannot add users.')
        return redirect('accounts')
    
    if request.method == 'POST':
        
        if not is_admin_active(request.user):
            messages.error(request, 'Account deactivated. Cannot add users.')
            return redirect('accounts')
        
        
        username = request.POST.get('username')
        password = request.POST.get('password')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        
        
        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already exists')
            return redirect('accounts')
        
        
        try:
            user = User.objects.create_user(
                username=username,
                password=password,
                first_name=first_name,
                last_name=last_name
            )
            messages.success(request, f'User {username} created successfully!')
        except Exception as e:
            messages.error(request, f'Error creating user: {str(e)}')
        
        return redirect('accounts')
    
    return redirect('accounts')


@login_required
def edit_user(request, id):
    
    if not request.user.is_active or request.user.status != "Active":
        messages.error(request, 'Your account is deactivated. Cannot edit users.')
        return redirect('accounts')
    
    user = get_object_or_404(User, id=id)

    if request.method == 'POST':
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        username = request.POST.get('username')
        new_status = request.POST.get('status', user.status)  
        
       
        new_password = request.POST.get('new_password')
        
        
        if user.id == request.user.id and new_status == 'Inactive':
            messages.error(request, 'You cannot deactivate yourself.')
            return redirect('accounts')
        
        user.first_name = first_name
        user.last_name = last_name
        user.username = username
        user.status = new_status
        
       
        if new_status == 'Active':
            user.is_active = True
        else:
            user.is_active = False
        
        
        if new_password:
            user.set_password(new_password)
        
        user.save()
        messages.success(request, f'User {username} updated successfully!')
        return redirect('accounts')

@login_required
def deactivate_user(request, id):
    
    if not request.user.is_active or request.user.status != "Active":
        messages.error(request, 'Your account is deactivated. Cannot deactivate users.')
        return redirect('accounts')
    
    user = get_object_or_404(User, id=id)
    
    
    if user.id == request.user.id:
        messages.error(request, 'You cannot deactivate yourself.')
        return redirect('accounts')
    
    user.status = "Inactive"
    user.is_active = False  
    user.save()
    messages.success(request, f'User {user.username} has been deactivated.')
    return redirect('accounts')

@login_required
def reactivate_user(request, id):
    
    if not request.user.is_active or request.user.status != "Active":
        messages.error(request, 'Your account is deactivated. Cannot reactivate users.')
        return redirect('accounts')
    
    user = get_object_or_404(User, id=id)
    user.status = "Active"
    user.is_active = True  
    user.save()
    messages.success(request, f'User {user.username} has been reactivated.')
    return redirect('accounts')

@csrf_exempt
@require_POST
@login_required
def toggle_user_status(request):
    
    if not request.user.is_active or request.user.status != "Active":
        return JsonResponse({
            'success': False, 
            'error': 'Account deactivated. Cannot toggle user status.'
        }, status=403)
    
    user_id = request.POST.get('user_id')
    action = request.POST.get('action')

    try:
        user = User.objects.get(id=user_id)
        
       
        if user.id == request.user.id and action == 'deactivate':
            return JsonResponse({
                'success': False, 
                'error': 'You cannot deactivate yourself.'
            })
        
        if action == 'activate':
            user.status = 'Active'
            user.is_active = True  
        else:  
            user.status = 'Inactive'
            user.is_active = False  
        
        user.save()
        return JsonResponse({
            'success': True, 
            'new_status': 'Active' if user.is_active else 'Deactivated'
        })
    except User.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'User not found'})


# Alternative: Using Django messages system
# accounts/views.py - Update your login_view function

def login_view(request):
    if request.user.is_authenticated:
        return redirect('scale_reader')

    if request.method == "POST":
        username = request.POST.get('username')
        password = request.POST.get('password')

        try:
            user = User.objects.get(username=username)

            # Check password manually
            if check_password(password, user.password):

                # Now check deactivation
                if not user.is_active or user.status != "Active":
                    messages.error(
                        request,
                        'Your account has been deactivated. Please contact an administrator.'
                    )
                    return render(request, 'accounts/login.html', {
                        'username_value': username
                    })

                # Everything is good
                login(request, user)
                return redirect('scale_reader')

            else:
                messages.error(request, 'Invalid username or password.')

        except User.DoesNotExist:
            messages.error(request, 'Invalid username or password.')

        return render(request, 'accounts/login.html', {
            'username_value': username
        })

    return render(request, 'accounts/login.html')


@login_required
def scale_reader_view(request):
    """View for the scale reader page - requires login"""
   
    if not request.user.is_active or request.user.status != "Active":
        messages.warning(request, 'Your account is deactivated. Some features may be limited.')
    
    return render(request, 'scale_reader.html', {'user': request.user})

def logout_view(request):
    logout(request)
    return redirect('login')

@csrf_exempt
def upload_profile_image(request):
    if request.method == 'POST' and request.FILES.get('profile_image'):
        image = request.FILES['profile_image']
        
        # Generate unique filename
        ext = os.path.splitext(image.name)[1]
        filename = f'profile_{uuid.uuid4().hex}{ext}'
        
        # Save file
        fs = FileSystemStorage(location='media/profile_images/')
        filename = fs.save(filename, image)
        file_url = fs.url(filename)
        
        # If you have a Profile model connected to User, you can save it
        if request.user.is_authenticated:
            # Example if you have a profile model:
            # profile = request.user.profile
            # profile.image = f'profile_images/{filename}'
            # profile.save()
            pass
        
        return JsonResponse({
            'success': True,
            'image_url': file_url,
            'message': 'Image uploaded successfully'
        })
    
    return JsonResponse({
        'success': False,
        'error': 'No image provided'
    })