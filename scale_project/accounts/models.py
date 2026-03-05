from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
import barcode
from barcode.writer import ImageWriter
from io import BytesIO
from django.core.files import File
import uuid

class UserManager(BaseUserManager):
    def create_user(self, username, password=None, **extra_fields):
        if not username:
            raise ValueError("The Username field must be set")

        user = self.model(username=username, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user
 
    def create_superuser(self, username, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(username, password, **extra_fields)
    

class User(AbstractBaseUser, PermissionsMixin):
    username = models.CharField(max_length=150, unique=True)
    first_name = models.CharField(max_length=500, null=True, blank=True)
    last_name = models.CharField(max_length=500, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    status = models.CharField(max_length=20, default="Active", null=True, blank=True)
    barcode_image = models.ImageField(upload_to='barcodes/', null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    def save(self, *args, **kwargs):
       
        if self.status == "Active":
            self.is_active = True
        elif self.status == "Inactive":
            self.is_active = False
        
        is_new = self.pk is None
        super().save(*args, **kwargs)

        if is_new and not self.barcode_image:
            self.generate_barcode()

    def generate_barcode(self):
        barcode_value = str(uuid.uuid4())
        CODE128 = barcode.get_barcode_class('code128')
        barcode_img = CODE128(barcode_value, writer=ImageWriter())
        buffer = BytesIO()
        barcode_img.write(buffer)
        self.barcode_image.save(f"barcode_{self.username}.png", File(buffer), save=True)



    