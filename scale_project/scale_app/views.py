from django.shortcuts import render, redirect 
from django.db.models import Count, Sum
from django.utils import timezone 
from datetime import timedelta
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from datetime import datetime
from .models import WeightMeasurement
from django.utils import timezone
from products.models import Product, Worker, Category
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import generics, filters
from rest_framework.pagination import PageNumberPagination
from django_filters.rest_framework import DjangoFilterBackend
from django_filters import FilterSet, NumberFilter, CharFilter, DateTimeFilter
from .serializers import MeasurementSerializer
from django.http import HttpResponse
from django.contrib import messages
from utility import MeasurementSearch
from django.contrib.auth.decorators import login_required
from django.core.files.base import ContentFile
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.drawing.image import Image as XLImage
from io import BytesIO
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER
from .models import WeightMeasurement
import json
import socket
import threading
import time
import re
import openpyxl
import csv




# Configuration
SCALE_IP = '122.3.236.7'
SCALE_PORT = 8080

# Global variables for real-time monitoring
current_weight_kg = 0.0  # Changed to kg
weight_unit = 'kg'       # Changed from 'g' to 'kg'
scale_socket = None
monitoring_thread = None
is_monitoring = False
last_weight_update = None
weight_history = []

# ===== REAL-TIME MONITORING THREAD =====
def start_monitoring():
    """Start real-time weight monitoring in background thread"""
    global is_monitoring, monitoring_thread
    
    if is_monitoring:
        return
    
    is_monitoring = True
    monitoring_thread = threading.Thread(target=monitor_scale_continuous)
    monitoring_thread.daemon = True
    monitoring_thread.start()
    print("🚀 Started real-time weight monitoring (kg)")

def stop_monitoring():
    """Stop real-time monitoring"""
    global is_monitoring
    is_monitoring = False
    if monitoring_thread:
        monitoring_thread.join(timeout=1)
    print("⏹️ Stopped weight monitoring")

def monitor_scale_continuous():
    """Continuously monitor scale for weight changes"""
    global current_weight_kg, scale_socket, last_weight_update, weight_history
    
    print(f"📡 Starting continuous monitoring of {SCALE_IP}:{SCALE_PORT} (kg)")
    
    while is_monitoring:
        try:
            # Connect if not connected
            if scale_socket is None:
                scale_socket = connect_to_scale()
                if scale_socket is None:
                    time.sleep(2)
                    continue
            
            # Read data from scale
            scale_socket.settimeout(0.5)
            try:
                # Send trigger if needed
                scale_socket.send(b'\r\n')
                
                # Read response
                data = scale_socket.recv(1024)
                if data:
                    raw_data = data.decode('utf-8', errors='ignore').strip()
                    
                    # Parse weight (returns in kg)
                    weight_kg = parse_weight_to_kg(raw_data)
                    
                    if weight_kg is not None:
                        # Add to history
                        weight_history.append(weight_kg)
                        if len(weight_history) > 5:
                            weight_history.pop(0)
                        
                        # Use median for stability
                        if len(weight_history) >= 3:
                            sorted_weights = sorted(weight_history)
                            median_weight = sorted_weights[len(sorted_weights)//2]
                            
                            # Only update if change is significant (> 0.0001 kg)
                            if abs(median_weight - current_weight_kg) > 0.0001:
                                current_weight_kg = median_weight
                                last_weight_update = datetime.now()
                    
                    time.sleep(0.1)
                    
            except socket.timeout:
                continue
            except BrokenPipeError:
                print("🔌 Connection broken, reconnecting...")
                scale_socket = None
                time.sleep(1)
            except Exception as e:
                print(f"⚠️ Read error: {e}")
                scale_socket = None
                time.sleep(1)
                
        except Exception as e:
            print(f"❌ Monitoring error: {e}")
            scale_socket = None
            time.sleep(2)

def connect_to_scale():
    """Connect to Fuji scale"""
    try:
        print(f"🔗 Connecting to {SCALE_IP}:{SCALE_PORT}...")
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)
        sock.connect((SCALE_IP, SCALE_PORT))
        sock.setblocking(False)
        print("✅ Connected to scale!")
        return sock
        
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        return None

def parse_weight_to_kg(raw_data):
    """Parse weight from scale data and convert to kg"""
    try:
        if not raw_data:
            return None
        
        # Patterns for different units
        patterns = [
            # Kilograms (keep as is)
            r'([-+]?\d*\.?\d+)\s*(?:kg|KG)\b',  # 0.123 kg
            r'([-+]?\d*\.?\d+)\s*K\b',  # 0.123 K (some scales)
            
            # Grams (convert to kg)
            r'([-+]?\d*\.?\d+)\s*(?:g|G)\b',  # 123.45 g → 0.12345 kg
            r'([-+]?\d*\.?\d+)\s*G\b',  # 123.45 G
            
            # No unit specified (assume grams for small numbers, kg for large)
            r'([-+]?\d*\.?\d+)\b',
            
            # Special patterns
            r'WT[=:]\s*([-+]?\d*\.?\d+)\s*(kg|g)?',  # WT=0.123 kg or WT=123 g
            r'Weight[=:]\s*([-+]?\d*\.?\d+)\s*(kg|g)?',
            r'S\s*([-+]?\d*\.?\d+)\s*(kg|g)?',  # S 0.123 kg
        ]
        
        for pattern in patterns:
            match = re.search(pattern, raw_data, re.IGNORECASE)
            if match:
                weight = float(match.group(1))
                unit = match.group(2).lower() if len(match.groups()) > 1 and match.group(2) else ''
                
                # Convert based on detected unit
                if 'g' in unit:
                    # Convert grams to kilograms
                    weight /= 1000.0
                elif not unit and weight > 100:
                    # If no unit and weight > 100, assume grams
                    weight /= 1000.0
                elif not unit and weight < 10:
                    # If no unit and weight < 10, assume already kg
                    pass
                
                # Round to 4 decimal places for precision (0.0001 kg = 0.1 g)
                return round(weight, 2)
        
        return None
        
    except Exception as e:
        return None

# ===== VIEW FUNCTIONS =====


def scale_reader(request):
    """Main page - start monitoring on first visit"""
    # Manual authentication check
    if not request.user.is_authenticated:
        from django.shortcuts import redirect
        return redirect('/accounts/login/')  # Redirect directly
    
    print("🌐 Loading main page (kg mode)...")
    
    if not is_monitoring:
        start_monitoring()
    
    measurements = WeightMeasurement.objects.all().order_by('-timestamp')[:50]
    categories =   Category.objects.all()  # Get categories for dropdown
    products = Product.objects.all()  # Get all products for dropdown

    print(f"Found {products.count()} products in database")
    for product in products:
        print(f"- {product.id}: {product.name} (Category: {product.category})")
    return render(request, 'scale_app/scale_reader.html', {
        'measurements': measurements,
        'current_weight': current_weight_kg,
        'scale_ip': SCALE_IP,
        'scale_port': SCALE_PORT,
        'user': request.user,  # Add user to context
        'categories': categories,  # Add categories to context
        'products': products, 
    })

@csrf_exempt
def get_weight(request):
    """BUTTON 1: Get current weight (in kg)"""
    print("🔘 Get Current Weight button pressed (kg)")
    
    if request.method == 'POST':
        try:
            weight_to_return = current_weight_kg
            
            # If weight is 0, try to get fresh reading
            if weight_to_return == 0:
                temp_weight = quick_read_weight_kg()
                if temp_weight is not None:
                    weight_to_return = temp_weight
            
            return JsonResponse({
                'success': True,
                'weight': weight_to_return,
                'unit': 'kg',  # Changed to kg
                'timestamp': datetime.now().strftime('%H:%M:%S'),
                'message': f'Current weight: {weight_to_return:.2f} kg'
            })
            
        except Exception as e:
            print(f"❌ Error: {e}")
            return JsonResponse({
                'success': False,
                'error': str(e),
                'weight': 0.0
            })
    
    return JsonResponse({'success': False, 'error': 'Invalid method'})


@csrf_exempt
def save_weight(request):
    print("=== SAVE WEIGHT REQUEST ===")  # Debug log
    print("Method:", request.method)
    print("Content-Type:", request.content_type)
    
    if request.method == 'POST':
        try:
            # Print raw body for debugging
            raw_body = request.body.decode('utf-8')
            print("Raw body:", raw_body)
            
            data = json.loads(raw_body)
            print("Parsed data:", data)
            
            # Get all fields with defaults
            weight = float(data.get('weight', 0))
            item_name = data.get('item_name', '').strip()
            worker_id = data.get('worker_id')
            worker_name = data.get('worker_name', '').strip()
            
            print(f"Weight: {weight}")
            print(f"Item name: '{item_name}'")
            print(f"Worker ID: {worker_id}")
            print(f"Worker name: '{worker_name}'")
            
            # Validate
            if weight <= 0:
                print("Error: Invalid weight")
                return JsonResponse({
                    'success': False,
                    'error': 'Invalid weight value'
                }, status=400)
            
            # Create the measurement
            measurement = WeightMeasurement.objects.create(
                weight=weight,
                item_name=item_name,
                worker_id=worker_id,  # This should be saved
                worker_name=worker_name,  # This should be saved
                timestamp=timezone.now()
            )
            
            print(f"Created measurement ID: {measurement.id}")
            print(f"Worker ID saved: {measurement.worker_id}")
            print(f"Worker name saved: {measurement.worker_name}")
            
            return JsonResponse({
                'success': True,
                'message': f'Weight {weight}kg saved successfully',
                'measurement': {
                    'id': measurement.id,
                    'weight': float(measurement.weight),
                    'item_name': measurement.item_name,
                    'worker_id': measurement.worker_id,
                    'worker_name': measurement.worker_name,
                    'timestamp': measurement.timestamp.isoformat()
                }
            })
            
        except json.JSONDecodeError as e:
            print(f"JSON decode error: {e}")
            return JsonResponse({
                'success': False,
                'error': f'Invalid JSON: {str(e)}'
            }, status=400)
        except Exception as e:
            print(f"General error: {e}")
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=500)
    
    print("Error: Not a POST request")
    return JsonResponse({'error': 'Invalid method'}, status=405)

@csrf_exempt
def reconnect_scale(request):
    """BUTTON 3: Reconnect to scale"""
    print("🔌 Reconnect Scale button pressed")
    
    global scale_socket
    
    if request.method == 'POST':
        try:
            if scale_socket:
                scale_socket.close()
                scale_socket = None
            
            scale_socket = connect_to_scale()
            connected = scale_socket is not None
            
            return JsonResponse({
                'success': True,
                'connected': connected,
                'message': '✅ Scale reconnected!' if connected else '❌ Failed to connect'
            })
            
        except Exception as e:
            print(f"❌ Error: {e}")
            return JsonResponse({
                'success': False,
                'error': str(e)
            })
    
    return JsonResponse({'success': False, 'error': 'Invalid method'})

class MeasurementPagination(PageNumberPagination):
    """Pagination for measurements"""
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100
    
    def get_paginated_response(self, data):
        return Response({
            'success': True,
            'count': self.page.paginator.count,
            'total_pages': self.page.paginator.num_pages,
            'current_page': self.page.number,
            'next': self.get_next_link(),
            'previous': self.get_previous_link(),
            'measurements': data
        })

# ========== FILTERS ==========
class WeightMeasurementFilter(FilterSet):
    """Custom filters for WeightMeasurement"""
    
    # ID filters
    id = NumberFilter(field_name='id', lookup_expr='exact')
    id_min = NumberFilter(field_name='id', lookup_expr='gte')
    id_max = NumberFilter(field_name='id', lookup_expr='lte')
    
    # Weight filters
    weight = NumberFilter(field_name='weight', lookup_expr='exact')
    weight_min = NumberFilter(field_name='weight', lookup_expr='gte')
    weight_max = NumberFilter(field_name='weight', lookup_expr='lte')
    weight_range = CharFilter(method='filter_weight_range')
    
    # Worker filters
    worker_id = NumberFilter(field_name='worker_id', lookup_expr='exact')
    worker_name = CharFilter(field_name='worker_name', lookup_expr='icontains')
    
    # Product filters
    item_name = CharFilter(field_name='item_name', lookup_expr='icontains')
    item_name_exact = CharFilter(field_name='item_name', lookup_expr='exact')
    
    # Date filters
    timestamp = DateTimeFilter(field_name='timestamp', lookup_expr='exact')
    timestamp_date = DateTimeFilter(field_name='timestamp', lookup_expr='date')
    timestamp_after = DateTimeFilter(field_name='timestamp', lookup_expr='gte')
    timestamp_before = DateTimeFilter(field_name='timestamp', lookup_expr='lte')
    
    created_at = DateTimeFilter(field_name='created_at', lookup_expr='exact')
    created_after = DateTimeFilter(field_name='created_at', lookup_expr='gte')
    created_before = DateTimeFilter(field_name='created_at', lookup_expr='lte')
    
    def filter_weight_range(self, queryset, name, value):
        """Filter weight by range (e.g., '1.5-2.5')"""
        try:
            min_weight, max_weight = value.split('-')
            return queryset.filter(
                weight__gte=float(min_weight),
                weight__lte=float(max_weight)
            )
        except (ValueError, AttributeError):
            return queryset
    
    class Meta:
        model = WeightMeasurement
        fields = []

# ========== DRF VIEW WITH FILTERING & PAGINATION ==========
class MeasurementListView(generics.ListAPIView):
    """
    Get measurements with filtering, searching, and pagination
    
    Features:
    - Pagination: ?page=1&page_size=20
    - Search: ?search=apple
    - Filter by ID: ?id=123
    - Filter by weight: ?weight_min=1.5&weight_max=2.5
    - Filter by worker: ?worker_id=456&worker_name=john
    - Filter by product: ?item_name=box
    - Filter by date: ?timestamp_after=2024-01-01&timestamp_before=2024-12-31
    """
    serializer_class =  MeasurementSerializer
    pagination_class = MeasurementPagination
    permission_classes = [IsAuthenticated]
    filterset_class = WeightMeasurementFilter
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter
    ]
    
    # Search fields (for the ?search= parameter)
    search_fields = [
        'item_name',
        'worker_name',
        'worker_id',
    ]
    
    # Ordering fields (for the ?ordering= parameter)
    ordering_fields = [
        'id',
        'weight',
        'timestamp',
        'created_at',
        'worker_id',
        'item_name'
    ]
    ordering = ['-timestamp']  # Default ordering
    
    def get_queryset(self):
        """Get queryset with optional limit"""
        queryset = WeightMeasurement.objects.all()
        
        # Optional limit parameter
        limit = self.request.query_params.get('limit')
        if limit:
            try:
                queryset = queryset[:int(limit)]
            except ValueError:
                pass
                
        return queryset
    
    def list(self, request, *args, **kwargs):
        """Customize the response format"""
        response = super().list(request, *args, **kwargs)
        
        # Add success flag to response
        if isinstance(response.data, dict):
            if 'results' in response.data:
                response.data['success'] = True
                response.data['measurements'] = response.data.pop('results')
                
                # Make sure each measurement has worker_name
                for measurement in response.data['measurements']:
                    if 'worker_name' not in measurement or measurement['worker_name'] is None:
                        # If worker_name is missing, set to empty string
                        measurement['worker_name'] = ''
        
        return response

# ========== SIMPLE SEARCH VIEW (if you don't need complex filters) ==========
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def search_measurements_simple(request):
    """Simple search endpoint with pagination"""
    query = request.GET.get('q', '')
    page_size = int(request.GET.get('page_size', 20))
    page = int(request.GET.get('page', 1))
    
    queryset = WeightMeasurement.objects.all().order_by('-timestamp')
    
    if query:
        queryset = queryset.filter(
            Q(item_name__icontains=query) |
            Q(worker_name__icontains=query) |
            Q(worker_id__icontains=query)
        )
    
    # Manual pagination
    total = queryset.count()
    start = (page - 1) * page_size
    end = start + page_size
    measurements = queryset[start:end]
    
    serializer = MeasurementSerializer(measurements, many=True)
    
    return Response({
        'success': True,
        'count': total,
        'page': page,
        'page_size': page_size,
        'total_pages': (total + page_size - 1) // page_size,
        'measurements': serializer.data
    })

@csrf_exempt
def realtime_weight(request):
    """Get real-time weight (in kg)"""
    return JsonResponse({
        'success': True,
        'weight': current_weight_kg,
        'unit': 'kg',  # Changed to kg
        'connected': scale_socket is not None,
        'timestamp': datetime.now().strftime('%H:%M:%S.%f')[:-3],
    })

@csrf_exempt
def scale_status(request):
    """Get scale status"""
    return JsonResponse({
        'connected': scale_socket is not None,
        'current_weight': current_weight_kg,
        'unit': 'kg',  # Changed to kg
        'is_monitoring': is_monitoring,
        'last_update': last_weight_update.strftime('%H:%M:%S') if last_weight_update else 'Never',
        'scale_ip': SCALE_IP,
        'scale_port': SCALE_PORT,
    })

def quick_read_weight_kg():
    """Quick manual weight reading (returns kg)"""
    global scale_socket
    
    try:
        if scale_socket is None:
            scale_socket = connect_to_scale()
            if scale_socket is None:
                return None
        
        scale_socket.send(b'\r\n')
        time.sleep(0.1)
        
        data = scale_socket.recv(1024)
        if data:
            raw_data = data.decode('utf-8', errors='ignore').strip()
            return parse_weight_to_kg(raw_data)
        
    except:
        scale_socket = None
    
    return None

# Update the model to better handle kg values
def update_model_for_kg():
    """Optional: Update database model precision for kg"""
    pass

# Worker QR code handling

@csrf_exempt
def get_worker_by_qr(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            
            # Try worker_id first
            worker_id = data.get('worker_id')
            if worker_id:
                try:
                    worker = Worker.objects.get(id=worker_id)
                except Worker.DoesNotExist:
                    return JsonResponse({
                        'success': False,
                        'error': f'Worker with ID {worker_id} not found'
                    }, status=404)
            
            # If no worker_id, try QR code
            else:
                qr_code = data.get('qr_code')
                if not qr_code:
                    return JsonResponse({
                        'success': False,
                        'error': 'QR code or worker ID required'
                    }, status=400)
                
                # Extract worker_id from QR string
                import re
                match = re.search(r'worker_id=(\d+)', qr_code)
                if match:
                    worker_id = match.group(1)
                    worker = Worker.objects.get(id=worker_id)
                else:
                    # Try to find by QR code value
                    worker = Worker.objects.filter(qr_code_value__contains=qr_code).first()
                    if not worker:
                        return JsonResponse({
                            'success': False,
                            'error': 'Worker not found'
                        }, status=404)
            
            return JsonResponse({
                'success': True,
                'worker': {
                    'id': worker.id,
                    'name': worker.name,
                    'qr_code_url': worker.qr_code.url if worker.qr_code else '',
                    'qr_code_value': worker.qr_code_value or ''
                }
            })
                
        except json.JSONDecodeError:
            return JsonResponse({
                'success': False,
                'error': 'Invalid JSON'
            }, status=400)
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=500)
    
    return JsonResponse({'error': 'Method not allowed'}, status=405)


class GenericModelSearch:  # ← Change this from MeasurementSearch to GenericModelSearch
    """Generic search utility for any model"""
    
    def __init__(self, app_label, model_name):
        self.app_label = app_label
        self.model_name = model_name
    
    def get_model(self):
        return apps.get_model(self.app_label, self.model_name)
    
    def search(self, query=None, user=None):
        Model = self.get_model()
        queryset = Model.objects.all().order_by('-timestamp')
        
        if not query:
            return queryset[:100]
        
        query = query.strip()
        
        try:
            numeric_query = float(query)
            queryset = queryset.filter(
                Q(id=numeric_query) |
                Q(worker_id=numeric_query) |
                Q(weight__icontains=query)
            )
        except ValueError:
            queryset = queryset.filter(
                Q(item_name__icontains=query) |
                Q(worker_name__icontains=query) |
                Q(worker_id__icontains=query)
            )
        
        return queryset
    
    def get_recent(self, limit=50):
        Model = self.get_model()
        return Model.objects.all().order_by('-timestamp')[:limit]
    
    def get_by_worker(self, worker_id):
        Model = self.get_model()
        return Model.objects.filter(worker_id=worker_id).order_by('-timestamp')

# Also update __init__.py
measurement_search = GenericModelSearch('scale_app', 'Measurement')

class MeasurementPagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = 'page_size'
    max_page_size = 100

# Initialize the search utility
measurement_search = MeasurementSearch(app_label='scale_app', model_name='Measurement')

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def search_measurements_api(request):
    """
    API endpoint for searching measurements
    Uses the MeasurementSearch utility and your existing serializer
    """
    query = request.GET.get('q', '')
    
    # Use the search utility
    queryset = measurement_search.search(query)
    
    # Paginate results
    paginator = MeasurementPagination()
    result_page = paginator.paginate_queryset(queryset, request)
    
    # Use your EXISTING serializer from scale_app
    serializer = MeasurementSerializer(result_page, many=True)
    
    return paginator.get_paginated_response(serializer.data)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def worker_measurements_api(request, worker_id):
    """
    Get all measurements for a specific worker
    """
    queryset = measurement_search.get_by_worker(worker_id)
    
    paginator = MeasurementPagination()
    result_page = paginator.paginate_queryset(queryset, request)
    serializer = MeasurementSerializer(result_page, many=True)
    
    return paginator.get_paginated_response(serializer.data)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def recent_measurements_api(request):
    """
    Get recent measurements
    """
    limit = request.GET.get('limit', 50)
    try:
        limit = int(limit)
    except ValueError:
        limit = 50
    
    queryset = measurement_search.get_recent(limit)
    serializer = MeasurementSerializer(queryset, many=True)
    
    return Response({
        'success': True,
        'count': len(queryset),
        'measurements': serializer.data
    })

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def search_measurements_api(request):
    """
    API endpoint for searching measurements
    """
    query = request.GET.get('q', '')
    
    # Use utility class to search
    queryset = MeasurementSearch.search_measurements(query)
    
    # Paginate results
    paginator = MeasurementPagination()
    result_page = paginator.paginate_queryset(queryset, request)
    
    # Serialize
    serializer = MeasurementSerializer(result_page, many=True)
    
    return paginator.get_paginated_response(serializer.data)

def get_products_by_category(request, category_id):
    products = Product.objects.filter(category_id=category_id).values('id', 'name')
    return JsonResponse({'products': list(products)})

# Cleanup on exit
import atexit
atexit.register(stop_monitoring)

@login_required
def export_measurements_excel(request):
    """Export measurements to Excel (with optional product image embedding)."""
    # Get measurements
    measurements = WeightMeasurement.objects.all().order_by('-timestamp')
    
    # Create Excel file
    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = 'Weight Measurements'

    # Define headers (add Image column at the end)
    headers = ['ID', 'Weight (g)', 'Item Name', 'Worker ID', 'Worker Name', 'Timestamp', 'Created At', 'Image']
    
    # Style headers
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="4CAF50", end_color="4CAF50", fill_type="solid")
    header_alignment = Alignment(horizontal='center')
    
    # Write headers
    for col_num, header in enumerate(headers, 1):
        cell = worksheet.cell(row=1, column=col_num)
        cell.value = header
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment

    # Ensure the Image column has reasonable width
    worksheet.column_dimensions['H'].width = 18

    # Write data and embed product image when available
    for row_num, m in enumerate(measurements, 2):
        worksheet.cell(row=row_num, column=1, value=m.id)
        worksheet.cell(row=row_num, column=2, value=float(m.weight))
        worksheet.cell(row=row_num, column=3, value=m.item_name or '')
        worksheet.cell(row=row_num, column=4, value=m.worker_id or '')
        worksheet.cell(row=row_num, column=5, value=m.worker_name or '')
        worksheet.cell(row=row_num, column=6, value=m.timestamp.strftime('%Y-%m-%d %H:%M:%S'))
        worksheet.cell(row=row_num, column=7, value=m.created_at.strftime('%Y-%m-%d %H:%M:%S'))

        # Try to find a Product by name (case-insensitive) and attach its image
        try:
            product = Product.objects.filter(name__iexact=(m.item_name or '')).first()
            if product and product.image:
                image_path = product.image.path
                try:
                    img = XLImage(image_path)
                    # Resize image to fit cell (approximate)
                    img.width = 80
                    img.height = 80
                    anchor = f'H{row_num}'
                    worksheet.add_image(img, anchor)
                    # Increase row height so image is visible
                    worksheet.row_dimensions[row_num].height = 60
                except Exception:
                    # If image load fails, leave cell blank
                    pass
        except Exception:
            pass

    # Auto-adjust other column widths
    for col_idx in range(1, 8):
        col = worksheet.cell(row=2, column=col_idx).column_letter
        max_length = 0
        for cell in worksheet[col]:
            try:
                if cell.value and len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        worksheet.column_dimensions[col].width = adjusted_width

    # Save workbook to an in-memory buffer and return as response
    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)

    response = HttpResponse(buffer.getvalue(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="weight_measurements_with_images.xlsx"'

    return response


@login_required
def export_measurements_pdf(request):
    """Export measurements to PDF"""
    # Create buffer
    buffer = BytesIO()
    
    # Create PDF
    doc = SimpleDocTemplate(buffer, pagesize=landscape(letter))
    elements = []
    
    # Styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#4CAF50')
    )
    
    # Title
    elements.append(Paragraph("Weight Measurements Report", title_style))
    elements.append(Spacer(1, 0.2*inch))
    
    # Date
    date_style = styles['Normal']
    date_style.alignment = TA_CENTER
    elements.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", date_style))
    elements.append(Spacer(1, 0.3*inch))
    
    # Get measurements
    measurements = WeightMeasurement.objects.all().order_by('-timestamp')[:100]  # Limit for PDF
    
    # Prepare table data
    data = [['ID', 'Weight (g)', 'Item Name', 'Worker', 'Timestamp']]
    
    for m in measurements:
        worker = m.worker_name if m.worker_name else (f"ID: {m.worker_id}" if m.worker_id else '—')
        data.append([
            str(m.id),
            f"{m.weight:.3f}",
            m.item_name[:20] + '...' if len(m.item_name) > 20 else m.item_name,
            worker[:15] + '...' if len(worker) > 15 else worker,
            m.timestamp.strftime('%Y-%m-%d %H:%M')
        ])
    
    # Create table
    table = Table(data, colWidths=[0.4*inch, 0.8*inch, 1.8*inch, 1.2*inch, 1.2*inch])
    
    # Style table
    style = TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.green),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
    ])
    table.setStyle(style)
    
    elements.append(table)
    
    # Summary
    elements.append(Spacer(1, 0.2*inch))
    total = measurements.count()
    if total > 0:
        total_weight = sum(m.weight for m in measurements)
        avg_weight = total_weight / total
        
        summary_text = f"""
        Summary:
        • Total Measurements: {total}
        • Total Weight: {total_weight:.3f} g
        • Average Weight: {avg_weight:.3f} g
        """
    else:
        summary_text = "No measurements found."
    
    elements.append(Paragraph(summary_text.replace('\n', '<br/>'), styles['Normal']))
    
    # Build PDF
    doc.build(elements)
    
    # Response
    pdf = buffer.getvalue()
    buffer.close()
    
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename=weight_measurements.pdf'
    response.write(pdf)
    
    return response


@login_required
def import_measurements_excel(request):
    """Import measurements from Excel or CSV, with image extraction and saving."""
    print("="*50)
    print("IMPORT FUNCTION CALLED")
    print("Method:", request.method)
    print("FILES:", request.FILES)
    
    if request.method == 'POST' and request.FILES.get('measurement_file'):
        excel_file = request.FILES['measurement_file']
        import_option = request.POST.get('import_option', 'add')
        
        print(f"File received: {excel_file.name}")
        print(f"File size: {excel_file.size} bytes")
        print(f"Import option: {import_option}")
        
        file_extension = excel_file.name.split('.')[-1].lower()
        print(f"File extension: {file_extension}")
        
        try:
            measurements_added = 0
            errors = []
            extracted_images = {}  # Map row number to image bytes
            
            # Handle replace option
            if import_option == 'replace':
                count = WeightMeasurement.objects.all().count()
                WeightMeasurement.objects.all().delete()
                print(f"Deleted {count} existing measurements")
            
            if file_extension in ['xlsx', 'xls']:
                # Process Excel file
                print("="*30)
                print("PROCESSING EXCEL FILE")
                print("="*30)
                
                workbook = openpyxl.load_workbook(excel_file)
                worksheet = workbook.active
                
                # Extract images from the worksheet
                print(f"\n{'='*60}")
                print("DETAILED IMAGE EXTRACTION DEBUG")
                print(f"{'='*60}")
                print(f"Worksheet type: {type(worksheet)}")
                print(f"Worksheet attributes containing 'image': {[attr for attr in dir(worksheet) if 'image' in attr.lower()]}")
                print(f"Worksheet attributes containing 'draw': {[attr for attr in dir(worksheet) if 'draw' in attr.lower()]}")
                
                # Check all possible image locations
                image_count = 0
                
                # Method 1: _images attribute
                if hasattr(worksheet, '_images'):
                    print(f"\n✓ Worksheet has '_images' attribute")
                    print(f"  Type of _images: {type(worksheet._images)}")
                    print(f"  Value: {worksheet._images}")
                    if worksheet._images:
                        image_count = len(worksheet._images)
                        print(f"  Found {image_count} images in _images")
                    else:
                        print(f"  _images is empty or None")
                else:
                    print(f"\n✗ Worksheet does NOT have '_images' attribute")
                
                # Method 2: Check _drawing attribute
                if hasattr(worksheet, '_drawing'):
                    print(f"\n✓ Worksheet has '_drawing' attribute: {worksheet._drawing}")
                else:
                    print(f"\n✗ Worksheet does NOT have '_drawing' attribute")
                
                # Method 3: Check drawing_anchor (used in some openpyxl versions)
                if hasattr(worksheet, 'drawing_anchor'):
                    print(f"✓ Worksheet has 'drawing_anchor': {worksheet.drawing_anchor}")
                else:
                    print(f"✗ Worksheet does NOT have 'drawing_anchor'")
                
                # Method 4: Check relationships
                if hasattr(worksheet, 'rels'):
                    print(f"\n✓ Worksheet has 'rels' (relationships)")
                    print(f"  Relationships: {worksheet.rels}")
                else:
                    print(f"\n✗ Worksheet does NOT have 'rels'")
                
                print(f"\nAttempting to extract {image_count} images...")
                
                # Try to extract images
                if hasattr(worksheet, '_images') and worksheet._images:
                    print(f"💾 Processing {len(worksheet._images)} images from _images")
                    for idx, img_obj in enumerate(worksheet._images):
                        try:
                            print(f"\n  Image {idx}:")
                            print(f"    Type: {type(img_obj)}")
                            print(f"    Dir: {[attr for attr in dir(img_obj) if not attr.startswith('_')]}")
                            
                            # Get row number from image anchor
                            anchor_row = None
                            if hasattr(img_obj, 'anchor'):
                                anchor = img_obj.anchor
                                print(f"    Anchor type: {type(anchor)}")
                                print(f"    Anchor: {anchor}")
                                
                                try:
                                    if hasattr(anchor, 'from'):
                                        anchor_row = anchor.from_.row
                                        print(f"    ✓ Got row from anchor.from_.row: {anchor_row}")
                                    elif hasattr(anchor, '_from'):
                                        anchor_row = anchor._from.row
                                        print(f"    ✓ Got row from anchor._from.row: {anchor_row}")
                                except Exception as e:
                                    print(f"    ✗ Error getting row: {e}")
                            
                            # Extract image bytes
                            if hasattr(img_obj, '_data'):
                                try:
                                    img_bytes = img_obj._data()
                                    print(f"    ✓ Got image data: {len(img_bytes)} bytes")
                                    if anchor_row is not None:
                                        extracted_images[anchor_row] = img_bytes
                                        print(f"    ✅ Stored image for row {anchor_row}")
                                    else:
                                        print(f"    ⚠️  No anchor_row, cannot store image")
                                except Exception as e:
                                    print(f"    ✗ Error calling _data(): {e}")
                            else:
                                print(f"    ✗ No _data method")
                        except Exception as e:
                            print(f"  ✗ Error processing image {idx}: {e}")
                            import traceback
                            traceback.print_exc()
                else:
                    print(f"📌 No images found in worksheet._images")
                
                print(f"\n{'='*60}")
                print(f"Total extracted images: {len(extracted_images)}")
                print(f"Image row mapping: {list(extracted_images.keys())}")
                print(f"{'='*60}\n")
                
                # Print all sheet names
                print(f"Sheet names: {workbook.sheetnames}")
                print(f"Active sheet: {worksheet.title}")
                
                # Get max rows and columns
                print(f"Max rows: {worksheet.max_row}")
                print(f"Max columns: {worksheet.max_column}")
                
                # Print ALL rows to see what's actually in the file
                print("\n--- FULL FILE CONTENT ---")
                for row_idx, row in enumerate(worksheet.iter_rows(values_only=True), 1):
                    print(f"Row {row_idx}: {row}")
                print("--- END FILE CONTENT ---\n")
                
                # Get headers (row 1)
                headers = []
                for cell in worksheet[1]:
                    headers.append(cell.value)
                print(f"Headers found: {headers}")
                
                # Start from row 2 (skip headers)
                rows_processed = 0
                for row_num, row in enumerate(worksheet.iter_rows(min_row=2, values_only=True), start=2):
                    rows_processed += 1
                    print(f"\n--- Processing row {row_num} ---")
                    print(f"Raw row data: {row}")
                    
                    try:
                        # Check if row has data
                        if not any(row):
                            print(f"Row {row_num} is empty, skipping")
                            continue
                        
                        # Print each column value with its index
                        for col_idx, value in enumerate(row):
                            print(f"  Column {col_idx}: '{value}' (type: {type(value)})")
                        
                        # Map columns based on what we see in the file
                        # Let's try to intelligently map based on content
                        
                        # Try to find weight (look for a number)
                        weight = None
                        for col_idx, value in enumerate(row):
                            if value is not None:
                                try:
                                    # Try to convert to float
                                    float_val = float(value)
                                    if float_val > 0:  # Likely a weight
                                        weight = value
                                        print(f"  Found weight at column {col_idx}: {weight}")
                                        break
                                except (ValueError, TypeError):
                                    pass
                        
                        # If no weight found, try column 1 (index 1) as fallback
                        if weight is None and len(row) > 1:
                            weight = row[1]
                            print(f"  Using column 1 as weight: {weight}")
                        
                        # Get other fields
                        item_name = ''
                        if len(row) > 2 and row[2]:
                            item_name = str(row[2])
                        
                        worker_id = None
                        if len(row) > 3 and row[3]:
                            try:
                                worker_id = int(float(str(row[3])))
                            except:
                                worker_id = None
                        
                        worker_name = ''
                        if len(row) > 4 and row[4]:
                            worker_name = str(row[4])
                        
                        timestamp_str = None
                        if len(row) > 5 and row[5]:
                            timestamp_str = row[5]
                        
                        print(f"  Extracted - Weight: {weight}, Item: {item_name}, Worker ID: {worker_id}, Worker Name: {worker_name}, Timestamp: {timestamp_str}")
                        
                        # Validate weight
                        if weight is None or str(weight).strip() == '':
                            errors.append(f"Row {row_num}: Weight is required")
                            continue
                        
                        try:
                            weight_value = float(weight)
                            print(f"  Weight parsed as: {weight_value}")
                        except (ValueError, TypeError) as e:
                            errors.append(f"Row {row_num}: Invalid weight value '{weight}' - {str(e)}")
                            continue
                        
                        # Parse timestamp
                        timestamp = timezone.now()
                        if timestamp_str and str(timestamp_str).strip():
                            try:
                                if isinstance(timestamp_str, datetime):
                                    timestamp = timestamp_str
                                else:
                                    timestamp_str = str(timestamp_str).strip()
                                    try:
                                        timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S')
                                    except:
                                        try:
                                            timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d')
                                        except:
                                            try:
                                                timestamp = datetime.strptime(timestamp_str, '%d/%m/%Y %H:%M:%S')
                                            except:
                                                print(f"Could not parse timestamp: {timestamp_str}, using current time")
                                                timestamp = timezone.now()
                            except Exception as e:
                                print(f"Timestamp parsing error: {e}")
                                timestamp = timezone.now()
                        
                        # Create measurement
                        print(f"  Creating measurement with: weight={weight_value}, item_name={item_name}, worker_id={worker_id}, worker_name={worker_name}, timestamp={timestamp}")
                        
                        measurement = WeightMeasurement.objects.create(
                            weight=weight_value,
                            item_name=item_name,
                            worker_id=worker_id,
                            worker_name=worker_name,
                            timestamp=timestamp
                        )
                        
                        measurements_added += 1
                        print(f"  ✅ CREATED measurement ID: {measurement.id}")
                        
                        # If image exists for this row, associate it with the product
                        if row_num in extracted_images and item_name:
                            try:
                                img_bytes = extracted_images[row_num]
                                product, created = Product.objects.get_or_create(name=item_name)
                                
                                if product.image:
                                    print(f"  Product '{item_name}' already has image, skipping")
                                else:
                                    # Save image to product
                                    filename = f'{item_name.replace(" ", "_").lower()}_imported.png'
                                    product.image.save(filename, ContentFile(img_bytes), save=True)
                                    print(f"  ✅ Saved image to product '{item_name}': {filename}")
                            except Exception as e:
                                print(f"  ⚠️ Error saving image for product '{item_name}': {e}")
                        
                    except Exception as e:
                        import traceback
                        error_detail = traceback.format_exc()
                        print(f"❌ Error processing row {row_num}: {str(e)}")
                        print(error_detail)
                        errors.append(f"Row {row_num}: {str(e)}")
                
                print(f"\nTotal rows processed: {rows_processed}")
                
            elif file_extension == 'csv':
                # Similar detailed debugging for CSV
                print("="*30)
                print("PROCESSING CSV FILE")
                print("="*30)
                
                try:
                    # Read file content
                    file_content = excel_file.read()
                    print(f"Raw file size: {len(file_content)} bytes")
                    
                    # Try different encodings
                    encodings = ['utf-8', 'latin-1', 'cp1252']
                    decoded_file = None
                    
                    for encoding in encodings:
                        try:
                            decoded_file = file_content.decode(encoding).splitlines()
                            print(f"Successfully decoded with {encoding}")
                            break
                        except:
                            continue
                    
                    if not decoded_file:
                        errors.append("Could not decode file with any encoding")
                        return redirect('scale_reader')
                    
                    print(f"First 5 lines:")
                    for i, line in enumerate(decoded_file[:5]):
                        print(f"  Line {i+1}: {line}")
                    
                    reader = csv.reader(decoded_file)
                    
                    # Get headers
                    try:
                        headers = next(reader)
                        print(f"CSV Headers: {headers}")
                    except StopIteration:
                        errors.append("CSV file is empty")
                        return redirect('scale_reader')
                    
                    rows_processed = 0
                    for row_num, row in enumerate(reader, start=2):
                        rows_processed += 1
                        print(f"\nCSV Row {row_num}: {row}")
                        
                        try:
                            if not row or not any(row):
                                print(f"Row {row_num} is empty, skipping")
                                continue
                            
                            # Map columns
                            weight = row[1] if len(row) > 1 else None
                            item_name = row[2] if len(row) > 2 else ''
                            worker_id = row[3] if len(row) > 3 else None
                            worker_name = row[4] if len(row) > 4 else ''
                            timestamp_str = row[5] if len(row) > 5 else None
                            
                            print(f"  Extracted - Weight: {weight}, Item: {item_name}, Worker ID: {worker_id}, Worker Name: {worker_name}, Timestamp: {timestamp_str}")
                            
                            if not weight:
                                errors.append(f"Row {row_num}: Weight is required")
                                continue
                            
                            try:
                                weight_value = float(weight)
                            except (ValueError, TypeError):
                                errors.append(f"Row {row_num}: Invalid weight '{weight}'")
                                continue
                            
                            # Parse timestamp
                            timestamp = timezone.now()
                            if timestamp_str and timestamp_str.strip():
                                try:
                                    timestamp = datetime.strptime(timestamp_str.strip(), '%Y-%m-%d %H:%M:%S')
                                except:
                                    try:
                                        timestamp = datetime.strptime(timestamp_str.strip(), '%Y-%m-%d')
                                    except:
                                        pass
                            
                            # Parse worker_id
                            worker_id_value = None
                            if worker_id and str(worker_id).strip():
                                try:
                                    worker_id_value = int(float(str(worker_id).strip()))
                                except:
                                    pass
                            
                            measurement = WeightMeasurement.objects.create(
                                weight=weight_value,
                                item_name=item_name.strip() if item_name else '',
                                worker_id=worker_id_value,
                                worker_name=worker_name.strip() if worker_name else '',
                                timestamp=timestamp
                            )
                            
                            measurements_added += 1
                            print(f"  ✅ CREATED measurement ID: {measurement.id}")
                            
                        except Exception as e:
                            import traceback
                            error_detail = traceback.format_exc()
                            print(f"❌ Error processing CSV row {row_num}: {str(e)}")
                            print(error_detail)
                            errors.append(f"Row {row_num}: {str(e)}")
                    
                    print(f"CSV rows processed: {rows_processed}")
                    
                except Exception as e:
                    errors.append(f"CSV processing error: {str(e)}")
                    import traceback
                    print(traceback.format_exc())
            
            else:
                messages.error(request, f'Unsupported file format: {file_extension}. Please upload .xlsx, .xls, or .csv')
                return redirect('scale_reader')
            
            # Success message
            if measurements_added > 0:
                success_msg = f'✅ Successfully imported {measurements_added} measurements!'
                if import_option == 'replace':
                    success_msg = f'✅ Replaced all measurements with {measurements_added} new records!'
                messages.success(request, success_msg)
                print("\n" + "="*30)
                print(success_msg)
                print("="*30)
            else:
                messages.warning(request, '⚠️ No measurements were imported. Check file format and data.')
                print("\n" + "="*30)
                print("No measurements imported")
                print("="*30)
            
            if errors:
                error_msg = f'⚠️ {len(errors)} errors: ' + '; '.join(errors[:5])
                if len(errors) > 5:
                    error_msg += f' and {len(errors)-5} more...'
                messages.warning(request, error_msg)
                print("\nErrors:")
                for error in errors:
                    print(f"  - {error}")
            
        except Exception as e:
            import traceback
            error_detail = traceback.format_exc()
            print(f"Fatal error: {str(e)}")
            print(error_detail)
            messages.error(request, f'Error processing file: {str(e)}')
        
        return redirect('scale_reader')
    
    print("No file received or wrong method")
    return redirect('scale_reader')

    

# ========== EDIT/DELETE API VIEWS ==========
@login_required
def get_measurement_api(request, id):
    """API endpoint to get a single measurement for editing"""
    try:
        measurement = WeightMeasurement.objects.get(id=id)
        data = {
            'success': True,
            'measurement': {
                'id': measurement.id,
                'item_name': measurement.item_name or '',
                'weight': float(measurement.weight),
                'worker_name': measurement.worker_name or '',
                'worker_id': measurement.worker_id,
                'timestamp': measurement.timestamp.isoformat() if measurement.timestamp else None,
            }
        }
    except WeightMeasurement.DoesNotExist:
        data = {'success': False, 'error': 'Measurement not found'}
    except Exception as e:
        data = {'success': False, 'error': str(e)}
    
    return JsonResponse(data)

@login_required
@require_POST
def update_measurement_api(request, id):
    """API endpoint to update a measurement"""
    try:
        data = json.loads(request.body)
        measurement = WeightMeasurement.objects.get(id=id)
        
        # Update fields
        if 'item_name' in data:
            measurement.item_name = data['item_name']
        if 'weight' in data:
            measurement.weight = data['weight']
        if 'worker_name' in data:
            measurement.worker_name = data['worker_name']
        
        measurement.save()
        
        return JsonResponse({'success': True})
    except WeightMeasurement.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Measurement not found'})
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})

@login_required
@require_POST
def delete_measurement_api(request, id):
    """API endpoint to delete a measurement"""
    try:
        measurement = WeightMeasurement.objects.get(id=id)
        measurement.delete()
        return JsonResponse({'success': True})
    except WeightMeasurement.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Measurement not found'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@login_required
def download_measurement_template(request):
    """Download template for measurements import"""
    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = 'Measurement Template'
    
    # Headers with instructions
    headers = [
        'ID (leave blank)',
        'Weight (g) *required',
        'Item Name',
        'Worker ID',
        'Worker Name',
        'Timestamp (YYYY-MM-DD HH:MM:SS)'
    ]
    
    # Style headers
    for col_num, header in enumerate(headers, 1):
        cell = worksheet.cell(row=1, column=col_num)
        cell.value = header
        cell.font = Font(bold=True)
        cell.fill = PatternFill(start_color="E0E0E0", end_color="E0E0E0", fill_type="solid")
    
    # Example rows
    examples = [
        ['', '250.5', 'Sample Product', '1', 'John Doe', datetime.now().strftime('%Y-%m-%d %H:%M:%S')],
        ['', '1000.0', 'Another Product', '', '', datetime.now().strftime('%Y-%m-%d %H:%M:%S')],
        ['', '75.25', '', '2', 'Jane Smith', ''],
    ]
    
    for row_num, example in enumerate(examples, 2):
        for col_num, value in enumerate(example, 1):
            worksheet.cell(row=row_num, column=col_num, value=value)
    
    # Add instructions
    worksheet.cell(row=6, column=1, value='INSTRUCTIONS:')
    worksheet.cell(row=7, column=1, value='1. Weight is required (decimal number)')
    worksheet.cell(row=8, column=1, value='2. Timestamp format: YYYY-MM-DD HH:MM:SS (optional)')
    worksheet.cell(row=9, column=1, value='3. Either Worker ID or Worker Name can be used')
    worksheet.cell(row=10, column=1, value='4. Leave ID blank (auto-generated)')
    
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
        adjusted_width = min(max_length + 2, 70)
        worksheet.column_dimensions[column_letter].width = adjusted_width
    
    # Create response
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename=measurement_import_template.xlsx'
    
    workbook.save(response)

@login_required
def get_most_scaled_products(request):
    """Get the most frequently scaled products"""
    try:
        # Get time period from request (default: last 30 days)
        period = request.GET.get('period', '30')
        try:
            days = int(period)
        except ValueError:
            days = 30
        
        # Calculate date range
        end_date = timezone.now()
        start_date = end_date - timedelta(days=days)
        
        # Get top products by count
        top_products = WeightMeasurement.objects.filter(
            timestamp__gte=start_date,
            timestamp__lte=end_date
        ).exclude(
            item_name__isnull=True
        ).exclude(
            item_name=''
        ).values('item_name').annotate(
            count=Count('id'),
            total_weight=Sum('weight'),
            avg_weight=Sum('weight') / Count('id')
        ).order_by('-count')[:10]
        
        # Format the data
        products_list = []
        for idx, product in enumerate(top_products, 1):
            products_list.append({
                'rank': idx,
                'name': product['item_name'],
                'count': product['count'],
                'total_weight': round(product['total_weight'], 2) if product['total_weight'] else 0,
                'avg_weight': round(product['avg_weight'], 2) if product['avg_weight'] else 0,
            })
        
        # Get overall statistics
        total_measurements = WeightMeasurement.objects.filter(
            timestamp__gte=start_date,
            timestamp__lte=end_date
        ).count()
        
        unique_products = WeightMeasurement.objects.filter(
            timestamp__gte=start_date,
            timestamp__lte=end_date
        ).exclude(
            item_name__isnull=True
        ).exclude(
            item_name=''
        ).values('item_name').distinct().count()
        
        return JsonResponse({
            'success': True,
            'products': products_list,
            'stats': {
                'total_measurements': total_measurements,
                'unique_products': unique_products,
                'period_days': days,
                'period_label': f'Last {days} Days' if days < 365 else f'Last {days//365} Year{"s" if days//365 > 1 else ""}'
            }
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        })
    return response
