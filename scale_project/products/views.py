from django.shortcuts import render, redirect, get_object_or_404
from .models import Category, Product, Worker, Scale, Reading  # Added Scale and Reading
from .forms import AddProductForm, WorkerForm
from django.contrib import messages
from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from openpyxl.styles import Font
import openpyxl
import csv
import os
from django.conf import settings
from django.core.files import File
from urllib.parse import urlparse
import requests
from django.db.models import Q, Avg, Count, Sum
from django.utils import timezone
from datetime import datetime, timedelta
from django.core.paginator import Paginator
from openpyxl.styles import Font, Alignment, PatternFill
from scale_app.models import WeightMeasurement

# ============ YOUR EXISTING VIEWS (keep all of these) ============

# Helper function for image handling (without requests dependency)
def handle_product_image(product, image_url):
    """Helper function to handle image import from file path"""
    if not image_url or image_url == 'No Image':
        return
    
    # If it's a local file path (starts with /media/)
    if isinstance(image_url, str) and image_url.startswith('/media/'):
        relative_path = image_url.replace('/media/', '')
        full_path = os.path.join(settings.MEDIA_ROOT, relative_path)
        if os.path.exists(full_path):
            with open(full_path, 'rb') as f:
                product.image.save(os.path.basename(relative_path), File(f), save=True)


def products(request):
    form = AddProductForm()
    products = Product.objects.all()
    context = {
        'form': form,
        'products': products
    }
    
    return render(request, "products/products.html", context)
    

def add_product(request):
    if request.method == 'POST':
        form = AddProductForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
        else:
            print(form.errors)
        return redirect('products')
    
def edit_product(request, id):
    product = Product.objects.get(id=id)

    if request.method == 'POST':

        name = request.POST.get('name')
        description = request.POST.get('description')

        product.name = name
        product.description = description

        if 'image' in request.FILES:
            product.image = request.FILES['image']

        product.save()
        return redirect('products')
    
def delete_product(request, id):

    product = Product.objects.get(id=id)
    product.delete()
    return redirect('products')

def worker(request):
    form = WorkerForm()
    workers = Worker.objects.all()
    return render(request, 'products/add_worker.html', {'workers': workers,'form': form})

        
def add_worker(request):
    if request.method == 'POST':
        form = WorkerForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('workers') 
    else:
        form = WorkerForm()

    
    return redirect('workers')

def edit_worker(request, id):
    worker = Worker.objects.get(id=id)
    if request.method == 'POST':
        form = WorkerForm(request.POST, instance=worker)
        if form.is_valid():
            form.save()
            return redirect('workers')
    else:
        form = WorkerForm(instance=worker)
    return render(request, 'products/edit_worker.html', {'form': form, 'worker': worker})

def delete_worker(request, id):

    worker = Worker.objects.get(id=id)
    worker.delete()
    return redirect('workers')

def scan_worker(request, worker_id):
    worker = Worker.objects.get(id=worker_id)
    return render(request, 'workers')

def scan_barcode(request):
    worker = None
    if request.method == "POST":
        barcode = request.POST.get("barcode")
        # Adjust this depending on how your QR codes are stored
        worker = Worker.objects.filter(qr_code__icontains=barcode).first()

    context = {
        'worker':worker
    }

    return render(request, "workers/scan_qr.html", context)

def category(request):

    category = Category.objects.all()

    context = {
        'category': category,
    }

    return render(request, 'products/category.html', context)

def add_category(request): 
    if request.method == 'POST':
        category_name = request.POST.get('category_name')
        Category.objects.create(category_name=category_name)
        return redirect('category')

def update_category(request, id):
    category = Category.objects.get(id=id)
    
    if request.method == 'POST':
        category_name = request.POST.get('category_name')
        category.category_name = category_name
        category.save()
        return redirect('category')
    
    context = {
        'category': category
    }
    return render(request, 'products/update_category.html', context)

def delete_category(request, id):   
    category = Category.objects.get(id=id)
    category.delete()
    return redirect('category') 

# import views 

@login_required
def import_products_excel(request): 
    if request.method == 'POST' and request.FILES.get('excel_file'):
        excel_file = request.FILES['excel_file']
        import_option = request.POST.get('import_option', 'add')
        
        # Check file extension
        file_extension = excel_file.name.split('.')[-1].lower()
        
        try:
            if file_extension in ['xlsx', 'xls']:
                # Process Excel file
                workbook = openpyxl.load_workbook(excel_file)
                worksheet = workbook.active
                
                # Track import stats
                products_added = 0
                products_updated = 0
                products_skipped = 0
                errors = []
                
                # Start from row 2 (skip headers)
                for row_num, row in enumerate(worksheet.iter_rows(min_row=2, values_only=True), start=2):
                    try:
                        # Based on your export format: ID, Name, Description, Category, Image URL
                        # We'll use: Name (col 2), Description (col 3), Category (col 4), Image URL (col 5)
                        
                        # Make sure row has enough columns
                        if len(row) < 4:
                            errors.append(f"Row {row_num}: Not enough columns")
                            continue
                            
                        name = row[1]  # Column B - Name
                        description = row[2]  # Column C - Description
                        category_name = row[3]  # Column D - Category
                        image_url = row[4] if len(row) > 4 and row[4] else None  # Column E - Image URL
                        
                        # Skip if no name
                        if not name or str(name).strip() == '':
                            products_skipped += 1
                            continue
                        
                        # Get or create category
                        category = None
                        if category_name and str(category_name).strip() != '':
                            category, _ = Category.objects.get_or_create(
                                category_name=str(category_name).strip()
                            )
                        
                        # Handle based on import option
                        if import_option == 'replace':
                            # For replace, we'll handle differently - clear all first
                            # This is handled after the loop
                            pass
                        
                        # Check if product exists (by name)
                        existing_product = Product.objects.filter(name=name).first()
                        
                        if existing_product:
                            if import_option == 'update':
                                # Update existing product
                                existing_product.description = description
                                existing_product.category = category
                                existing_product.save()
                                
                                # Handle image
                                if image_url:
                                    handle_product_image(existing_product, image_url)
                                    
                                products_updated += 1
                            else:
                                # Skip existing product
                                products_skipped += 1
                        else:
                            # Create new product
                            product = Product.objects.create(
                                name=name,
                                description=description,
                                category=category
                            )
                            
                            # Handle image
                            if image_url:
                                handle_product_image(product, image_url)
                                
                            products_added += 1
                            
                    except Exception as e:
                        errors.append(f"Row {row_num}: {str(e)}")
                
                # Handle replace option - delete all existing and re-add
                if import_option == 'replace':
                    # Delete all existing products
                    Product.objects.all().delete()
                    
                    # Re-import all products from file
                    for row_num, row in enumerate(worksheet.iter_rows(min_row=2, values_only=True), start=2):
                        try:
                            if len(row) < 4:
                                continue
                                
                            name = row[1]
                            description = row[2]
                            category_name = row[3]
                            image_url = row[4] if len(row) > 4 and row[4] else None
                            
                            if not name or str(name).strip() == '':
                                continue
                            
                            category = None
                            if category_name and str(category_name).strip() != '':
                                category, _ = Category.objects.get_or_create(
                                    category_name=str(category_name).strip()
                                )
                            
                            product = Product.objects.create(
                                name=name,
                                description=description,
                                category=category
                            )
                            
                            # Handle image
                            if image_url:
                                handle_product_image(product, image_url)
                                
                            products_added += 1
                        except Exception as e:
                            errors.append(f"Row {row_num} (replace): {str(e)}")
                
                # Success message
                success_msg = f'Import completed! '
                if import_option == 'replace':
                    success_msg += f'Added: {products_added}'
                else:
                    success_msg += f'Added: {products_added}, Updated: {products_updated}, Skipped: {products_skipped}'
                
                messages.success(request, success_msg)
                
                if errors:
                    messages.warning(request, f'Errors in {len(errors)} rows: ' + '; '.join(errors[:3]))
                    
            elif file_extension == 'csv':
                # Process CSV file
                decoded_file = excel_file.read().decode('utf-8').splitlines()
                reader = csv.reader(decoded_file)
                
                # Skip header
                next(reader)
                
                products_added = 0
                products_updated = 0
                products_skipped = 0
                errors = []
                
                for row_num, row in enumerate(reader, start=2):
                    try:
                        if len(row) < 4:
                            continue
                            
                        name = row[1] if len(row) > 1 else None
                        description = row[2] if len(row) > 2 else ''
                        category_name = row[3] if len(row) > 3 else None
                        image_url = row[4] if len(row) > 4 else None
                        
                        if not name or str(name).strip() == '':
                            products_skipped += 1
                            continue
                        
                        category = None
                        if category_name and str(category_name).strip() != '':
                            category, _ = Category.objects.get_or_create(
                                category_name=str(category_name).strip()
                            )
                        
                        existing_product = Product.objects.filter(name=name).first()
                        
                        if existing_product:
                            if import_option == 'update':
                                existing_product.description = description
                                existing_product.category = category
                                existing_product.save()
                                
                                # Handle image
                                if image_url:
                                    handle_product_image(existing_product, image_url)
                                    
                                products_updated += 1
                            else:
                                products_skipped += 1
                        else:
                            product = Product.objects.create(
                                name=name,
                                description=description,
                                category=category
                            )
                            
                            # Handle image
                            if image_url:
                                handle_product_image(product, image_url)
                                
                            products_added += 1
                            
                    except Exception as e:
                        errors.append(f"Row {row_num}: {str(e)}")
                
                messages.success(request, f'CSV Import: Added {products_added}, Updated {products_updated}, Skipped {products_skipped}')
                
                if errors:
                    messages.warning(request, f'Errors in {len(errors)} rows')
                
            else:
                messages.error(request, 'Unsupported file format. Please upload .xlsx, .xls, or .csv')
                
        except Exception as e:
            messages.error(request, f'Error processing file: {str(e)}')
            
        return redirect('products')
    
    return redirect('products')

# download 

def download_template(request):
    # Create a template Excel file
    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = 'Import Template'
    
    # Add headers - match your export format
    headers = ['ID', 'Name', 'Description', 'Category', 'Image URL']
    for col_num, header in enumerate(headers, 1):
        cell = worksheet.cell(row=1, column=col_num)
        cell.value = header
        cell.font = Font(bold=True)
    
    # Add example row
    example_data = ['', 'Sample Product', 'Sample description', 'Category', '/media/products/sample.jpg']
    for col_num, value in enumerate(example_data, 1):
        worksheet.cell(row=2, column=col_num, value=value)
    
    # Create response
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename=import_template.xlsx'
    
    workbook.save(response)
    return response

# Export products excel 

@login_required
def export_products_excel(request):
    # Create workbook
    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = 'Products'

    # Check if category exists in your product model
    first_product = Product.objects.first()
    has_category = hasattr(first_product, 'category') if first_product else False
    
    # Define headers based on what your model actually has
    headers = ['ID', 'Name', 'Description']
    
    if has_category:
        headers.append('Category')
    
    headers.append('Image URL')
    
    # Style headers
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_alignment = Alignment(horizontal='center')
    
    # Write headers
    for col_num, header in enumerate(headers, 1):
        cell = worksheet.cell(row=1, column=col_num)
        cell.value = header
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment

    # Get all products
    products = Product.objects.all().order_by('name')

    # Write data
    for row_num, product in enumerate(products, 2):
        col = 1
        worksheet.cell(row=row_num, column=col, value=product.id)
        col += 1
        worksheet.cell(row=row_num, column=col, value=product.name)
        col += 1
        worksheet.cell(row=row_num, column=col, value=product.description)
        col += 1
        
        # Add category if it exists
        if has_category:
            category_name = product.category.category_name if product.category else 'Uncategorized'
            worksheet.cell(row=row_num, column=col, value=category_name)
            col += 1
        
        # Handle image field
        if product.image and hasattr(product.image, 'url'):
            worksheet.cell(row=row_num, column=col, value=product.image.url)
        else:
            worksheet.cell(row=row_num, column=col, value='No Image')

    # Auto-adjust column widths
    for column in worksheet.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            try:
                if cell.value and len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        worksheet.column_dimensions[column_letter].width = adjusted_width

    # Create response
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename=products_export.xlsx'
    
    workbook.save(response)
    return response

def update_categories_view(request):
    results = []
    
    # Show current categories
    results.append("=== CURRENT CATEGORIES IN DATABASE ===")
    all_categories = Category.objects.all()
    for cat in all_categories:
        product_count = Product.objects.filter(category=cat).count()
        results.append(f"ID: {cat.id} | Name: '{cat.category_name}' | Products: {product_count}")
    
    results.append("\n=== CREATING MISSING CATEGORIES ===")
    
    # Create new categories
    new_categories = {
        2: "Byproduct",
        3: "Finished Product",
    }
    
    for cat_id, cat_name in new_categories.items():
        category, created = Category.objects.get_or_create(
            id=cat_id,
            defaults={'category_name': cat_name}
        )
        
        if created:
            results.append(f"✅ Created new category: ID {cat_id} = '{cat_name}'")
        else:
            results.append(f"⏭️ Category ID {cat_id} already exists as '{category.category_name}'")
    
    results.append("\n=== UPDATED CATEGORY LIST ===")
    for cat in Category.objects.all().order_by('id'):
        product_count = Product.objects.filter(category=cat).count()
        results.append(f"ID: {cat.id} | {cat.category_name} | Products: {product_count}")
    
    return HttpResponse("<br>".join(results))


# ============ NEW READING VIEWS ============

# Scale Views
@login_required
def scales_list(request):
    """List all scales"""
    scales = Scale.objects.all().order_by('name')
    return render(request, 'products/scales/list.html', {'scales': scales})

@login_required
def add_scale(request):
    """Add a new scale"""
    if request.method == 'POST':
        name = request.POST.get('name')
        location = request.POST.get('location')
        model = request.POST.get('model', '')
        serial_number = request.POST.get('serial_number')
        capacity = request.POST.get('capacity')
        unit = request.POST.get('unit', 'kg')
        
        try:
            scale = Scale.objects.create(
                name=name,
                location=location,
                model=model,
                serial_number=serial_number,
                capacity=capacity if capacity else None,
                unit=unit
            )
            messages.success(request, f'Scale "{name}" added successfully!')
        except Exception as e:
            messages.error(request, f'Error adding scale: {str(e)}')
        
        return redirect('scales_list')
    
    return render(request, 'products/scales/add.html')

@login_required
def edit_scale(request, id):
    """Edit a scale"""
    scale = get_object_or_404(Scale, id=id)
    
    if request.method == 'POST':
        scale.name = request.POST.get('name')
        scale.location = request.POST.get('location')
        scale.model = request.POST.get('model', '')
        scale.serial_number = request.POST.get('serial_number')
        scale.capacity = request.POST.get('capacity') if request.POST.get('capacity') else None
        scale.unit = request.POST.get('unit', 'kg')
        scale.last_calibration = request.POST.get('last_calibration') or None
        scale.next_calibration = request.POST.get('next_calibration') or None
        scale.is_active = request.POST.get('is_active') == 'on'
        
        scale.save()
        messages.success(request, 'Scale updated successfully!')
        return redirect('scales_list')
    
    return render(request, 'products/scales/edit.html', {'scale': scale})

@login_required
def delete_scale(request, id):
    """Delete a scale"""
    scale = get_object_or_404(Scale, id=id)
    scale.delete()
    messages.success(request, 'Scale deleted successfully!')
    return redirect('scales_list')

# Reading Views
@login_required
def readings_list(request):
    """List all readings with filters"""
    # Start with all measurements
    readings = WeightMeasurement.objects.all()
    
    # Get filter values
    worker_id = request.GET.get('worker')
    product_id = request.GET.get('product')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    
    # Apply filters
    if worker_id:
        if hasattr(WeightMeasurement, 'worker_id'):
            readings = readings.filter(worker_id=worker_id)
        elif hasattr(WeightMeasurement, 'worker'):
            readings = readings.filter(worker=worker_id)
    
    if product_id:

        try:
            product = Product.objects.get(id=product_id)
            readings = readings.filter(item_name=product.name)
            # print(f"Filtering by item_name: {product.name}")
        except Product.DoesNotExist:
            readings = readings.none()    

    # Date filters - try common date field names
    date_field = None
    if hasattr(WeightMeasurement, 'created_at'):
        date_field = 'created_at'
    elif hasattr(WeightMeasurement, 'created'):
        date_field = 'created'
    elif hasattr(WeightMeasurement, 'timestamp'):
        date_field = 'timestamp'
    elif hasattr(WeightMeasurement, 'date'):
        date_field = 'date'
    
    if date_field:
        if date_from:
            readings = readings.filter(**{f"{date_field}__date__gte": date_from})
        if date_to:
            readings = readings.filter(**{f"{date_field}__date__lte": date_to})
    
    # Order by most recent
    if date_field:
        readings = readings.order_by(f'-{date_field}')
    else:
        readings = readings.order_by('-id')
    
    # Pagination
    paginator = Paginator(readings, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    # Get filter dropdown data
    workers = Worker.objects.all()
    products = Product.objects.all()
    
    # Calculate stats
    total_readings = readings.count()
    total_weight = 0
    avg_reading = 0
    
    # Try to find weight field
    weight_field = None
    for field in ['weight', 'value', 'measurement', 'reading']:
        if hasattr(WeightMeasurement, field):
            weight_field = field
            break
    
    if weight_field:
        total_weight = readings.aggregate(Sum(weight_field))[f'{weight_field}__sum'] or 0
        avg_reading = readings.aggregate(Avg(weight_field))[f'{weight_field}__avg'] or 0
    
    context = {
        'page_obj': page_obj,
        'workers': workers,
        'products': products,
        'total_readings': total_readings,
        'total_weight': total_weight,
        'avg_reading': avg_reading,
        'reading_types': [],  # Add if you have types
        'status_choices': [],  # Add if you have status
        'current_filters': {
            'worker': worker_id,
            'product': product_id,
            'date_from': date_from,
            'date_to': date_to,
        }
    }
    
    # IMPORTANT: Make sure this line is at the end and not inside any if statement
    return render(request, 'products/readings_list.html', context)
    

@login_required
def add_reading(request):
    """Add a new reading"""
    if request.method == 'POST':
        worker_id = request.POST.get('worker')
        product_id = request.POST.get('product')
        scale_id = request.POST.get('scale')
        value = request.POST.get('value')
        unit = request.POST.get('unit')
        reading_type = request.POST.get('reading_type')
        batch_number = request.POST.get('batch_number', '')
        lot_number = request.POST.get('lot_number', '')
        notes = request.POST.get('notes', '')
        
        try:
            reading = Reading.objects.create(
                worker_id=worker_id,
                product_id=product_id if product_id else None,
                scale_id=scale_id,
                value=value,
                unit=unit,
                reading_type=reading_type,
                batch_number=batch_number,
                lot_number=lot_number,
                notes=notes,
                status='PENDING'
            )
            messages.success(request, f'Reading {reading.reading_id} added successfully!')
            return redirect('readings_list')
        except Exception as e:
            messages.error(request, f'Error adding reading: {str(e)}')
    
    # GET request - show form
    workers = Worker.objects.all()
    products = Product.objects.all()
    scales = Scale.objects.filter(is_active=True)
    
    context = {
        'workers': workers,
        'products': products,
        'scales': scales,
        'reading_types': Reading.READING_TYPES,
    }
    
    return render(request, 'products/readings/add.html', context)

@login_required
def reading_detail(request, id):
    """View reading details"""
    reading = get_object_or_404(
        Reading.objects.select_related('worker', 'product', 'scale', 'verified_by'), 
        id=id
    )
    
    # Get previous and next readings by the same worker
    worker_readings = Reading.objects.filter(worker=reading.worker).exclude(id=id).order_by('-reading_date')[:5]
    
    context = {
        'reading': reading,
        'worker_readings': worker_readings,
    }
    
    return render(request, 'products/readings/detail.html', context)

@login_required
def verify_reading(request, id):
    """Verify a reading (mark as verified)"""
    reading = get_object_or_404(Reading, id=id)
    
    if request.method == 'POST':
        reading.status = 'VERIFIED'
        reading.verified_by = request.user
        reading.verification_date = timezone.now()
        reading.save()
        
        messages.success(request, f'Reading {reading.reading_id} verified successfully!')
    
    return redirect('reading_detail', id=id)

@login_required
def reject_reading(request, id):
    """Reject a reading"""
    reading = get_object_or_404(Reading, id=id)
    
    if request.method == 'POST':
        reason = request.POST.get('reason', '')
        reading.status = 'REJECTED'
        reading.notes += f"\n\nREJECTED: {reason}" if reading.notes else f"REJECTED: {reason}"
        reading.save()
        
        messages.warning(request, f'Reading {reading.reading_id} rejected!')
    
    return redirect('reading_detail', id=id)

@login_required
def export_readings_excel(request):
    """Export filtered readings to Excel"""
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    from django.http import HttpResponse
    from datetime import datetime
    
    # Start with all measurements
    readings = WeightMeasurement.objects.all()
    
    # Apply the SAME filters as your list view
    worker_id = request.GET.get('worker')
    product_id = request.GET.get('product')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    
    # Apply worker filter
    if worker_id:
        readings = readings.filter(worker_id=worker_id)
    
    # Apply product filter (using item_name)
    if product_id:
        try:
            product = Product.objects.get(id=product_id)
            readings = readings.filter(item_name=product.name)
        except Product.DoesNotExist:
            readings = readings.none()
    
    # Apply date filters
    if date_from:
        readings = readings.filter(created_at__date__gte=date_from)
    if date_to:
        readings = readings.filter(created_at__date__lte=date_to)
    
    # Order by most recent
    readings = readings.order_by('-created_at')
    
    # Create workbook
    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = 'Scale Readings'

    # Define headers
    headers = [
        'ID', 
        'Date', 
        'Worker', 
        'Product', 
        'Weight (kg)'
    ]
    
    # Style headers
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_alignment = Alignment(horizontal='center')
    
    # Write headers
    for col_num, header in enumerate(headers, 1):
        cell = worksheet.cell(row=1, column=col_num)
        cell.value = header
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment

    # Write data
    for row_num, reading in enumerate(readings, 2):
        # Get worker name
        worker_name = "Unknown"
        if hasattr(reading, 'worker') and reading.worker:
            worker_name = reading.worker.name
        elif hasattr(reading, 'worker_name'):
            worker_name = reading.worker_name
        
        worksheet.cell(row=row_num, column=1, value=reading.id)
        worksheet.cell(row=row_num, column=2, value=reading.created_at.strftime('%Y-%m-%d %H:%M'))
        worksheet.cell(row=row_num, column=3, value=worker_name)
        worksheet.cell(row=row_num, column=4, value=reading.item_name or 'N/A')
        worksheet.cell(row=row_num, column=5, value=float(reading.weight))

    # Auto-adjust column widths
    for column in worksheet.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            try:
                if cell.value and len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        worksheet.column_dimensions[column_letter].width = adjusted_width

    # Create response with filename including date
    filename = f"readings_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename={filename}'
    
    workbook.save(response)
    return response

@login_required
def reading_stats(request):
    """Show reading statistics"""
    # Date range filter
    days = int(request.GET.get('days', 30))
    date_from = timezone.now() - timedelta(days=days)
    
    readings = Reading.objects.filter(reading_date__gte=date_from)
    
    # Overall stats
    total_readings = readings.count()
    total_weight = readings.aggregate(Sum('value'))['value__sum'] or 0
    avg_reading = readings.aggregate(Avg('value'))['value__avg'] or 0
    
    # Stats by worker
    worker_stats = readings.values('worker__name').annotate(
        count=Count('id'),
        total=Sum('value')
    ).order_by('-count')[:10]
    
    # Stats by product
    product_stats = readings.values('product__name').annotate(
        count=Count('id'),
        total=Sum('value')
    ).exclude(product__isnull=True).order_by('-count')[:10]
    
    # Stats by day
    daily_stats = readings.extra({'day': "date(reading_date)"}).values('day').annotate(
        count=Count('id'),
        total=Sum('value')
    ).order_by('-day')[:30]
    
    # Stats by status
    status_stats = readings.values('status').annotate(count=Count('id'))
    
    # Stats by type
    type_stats = readings.values('reading_type').annotate(count=Count('id'))
    
    context = {
        'days': days,
        'total_readings': total_readings,
        'total_weight': total_weight,
        'avg_reading': avg_reading,
        'worker_stats': worker_stats,
        'product_stats': product_stats,
        'daily_stats': daily_stats,
        'status_stats': status_stats,
        'type_stats': type_stats,
    }
    
    return render(request, 'products/readings/stats.html', context)

# API-like JSON endpoints for AJAX calls
@login_required
def get_workers_json(request):
    """Return workers list as JSON for dropdowns"""
    workers = Worker.objects.all().values('id', 'name')
    return JsonResponse(list(workers), safe=False)

@login_required
def get_products_json(request):
    """Return products list as JSON for dropdowns"""
    products = Product.objects.all().values('id', 'name')
    return JsonResponse(list(products), safe=False)

@login_required
def get_scales_json(request):
    """Return scales list as JSON for dropdowns"""
    scales = Scale.objects.filter(is_active=True).values('id', 'name', 'location', 'unit')
    return JsonResponse(list(scales), safe=False)

@login_required
def get_worker_readings_json(request, worker_id):
    """Return readings for a specific worker as JSON"""
    days = int(request.GET.get('days', 7))
    date_from = timezone.now() - timedelta(days=days)
    
    readings = Reading.objects.filter(
        worker_id=worker_id,
        reading_date__gte=date_from
    ).values('reading_date', 'value', 'reading_type')[:100]
    
    return JsonResponse(list(readings), safe=False)