from venv import create
from django.db import models
from django.conf import settings
from io import BytesIO
from django.core.files import File
from django.urls import reverse 
import qrcode

# class Products
class Category(models.Model):
    category_name = models.CharField(max_length=255, null=True, blank=True)

    def __str__(self):
        return self.category_name
    
class Product(models.Model):
    category = models.ForeignKey('Category', on_delete=models.PROTECT, null=True, blank=True)
    name = models.CharField(max_length=255, null=True, blank=True) 
    description = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to='products/', blank=True, null=True)

    def __str__(self):
        return self.name

# class Workers
class Worker(models.Model):
    name = models.CharField(max_length=255)
    qr_code = models.ImageField(upload_to='qr_codes/', blank=True, null=True)
    qr_code_value = models.CharField(max_length=255, blank=True, null=True)

    # def saves 
    def save(self, *args, **kwargs):
        creating = self.pk is None
        super().save(*args, **kwargs)  # ALWAYS save first

        if creating and not self.qr_code:
            qr_url = f"http://localhost:8000/scale_reader/?worker_id={self.id}"

            # Store the url in the qr_code_value
            self.qr_code_value = qr_url

            # generates the QR code image
            qr = qrcode.make(qr_url)
            buffer = BytesIO()
            qr.save(buffer, format='PNG')

            filename = f'worker_{self.id}_qr.png'
            self.qr_code.save(filename, File(buffer), save=False)


            # saves both fields 
            super().save(update_fields=['qr_code', 'qr_code_value'])

    def __str__(self):
        return self.name

# ============ NEW READING MODELS ============

class Scale(models.Model):
    """Scale/Machine information linked to products"""
    name = models.CharField(max_length=100)
    location = models.CharField(max_length=200)
    model = models.CharField(max_length=100, blank=True)
    serial_number = models.CharField(max_length=100, unique=True)
    capacity = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    unit = models.CharField(max_length=10, default='kg')
    is_active = models.BooleanField(default=True)
    last_calibration = models.DateField(null=True, blank=True)
    next_calibration = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} - {self.location}"

    class Meta:
        ordering = ['name']

class Reading(models.Model):
    """Scale readings model linked to your existing Worker and Product"""
    READING_TYPES = [
        ('PRODUCTION', 'Production'),
        ('QUALITY_CHECK', 'Quality Check'),
        ('INVENTORY', 'Inventory'),
        ('SHIPPING', 'Shipping'),
        ('RECEIVING', 'Receiving'),
    ]

    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('VERIFIED', 'Verified'),
        ('REJECTED', 'Rejected'),
    ]

    # Basic info
    reading_id = models.CharField(max_length=50, unique=True, editable=False)
    reading_type = models.CharField(max_length=20, choices=READING_TYPES, default='PRODUCTION')
    
    # Foreign keys - using your existing models
    worker = models.ForeignKey(Worker, on_delete=models.PROTECT, related_name='readings')
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='readings', null=True, blank=True)
    scale = models.ForeignKey(Scale, on_delete=models.PROTECT, related_name='readings')
    
    # Reading data
    value = models.DecimalField(max_digits=10, decimal_places=2)
    unit = models.CharField(max_length=10)
    
    # Additional data
    batch_number = models.CharField(max_length=50, blank=True)
    lot_number = models.CharField(max_length=50, blank=True)
    notes = models.TextField(blank=True)
    
    # Status
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    verification_date = models.DateTimeField(null=True, blank=True)
    
    # Timestamps
    reading_date = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.reading_id:
            # Generate a unique reading ID (e.g., RD-20240115-001)
            from django.utils import timezone
            date_prefix = timezone.now().strftime('%Y%m%d')
            last_reading = Reading.objects.filter(
                reading_id__startswith=f'RD-{date_prefix}'
            ).order_by('-reading_id').first()
            
            if last_reading:
                last_num = int(last_reading.reading_id.split('-')[-1])
                new_num = last_num + 1
            else:
                new_num = 1
            
            self.reading_id = f'RD-{date_prefix}-{new_num:03d}'
        
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.reading_id} - {self.value}{self.unit}"

    class Meta:
        ordering = ['-reading_date']
        indexes = [
            models.Index(fields=['reading_date']),
            models.Index(fields=['worker']),
            models.Index(fields=['product']),
            models.Index(fields=['status']),
        ]