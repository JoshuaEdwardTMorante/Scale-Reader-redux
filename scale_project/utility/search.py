# utility/search.py
from django.db.models import Q
from django.apps import apps

class MeasurementSearch:
    """Search utility for Measurement model"""
    
    def __init__(self, app_label='scale_app', model_name='Measurement'):
        self.app_label = app_label
        self.model_name = model_name
    
    def get_model(self):
        return apps.get_model(self.app_label, self.model_name)
    
    def search(self, query=None, user=None):
        """Search measurements"""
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
        """Get most recent measurements"""
        Model = self.get_model()
        return Model.objects.all().order_by('-timestamp')[:limit]
    
    def get_by_worker(self, worker_id):
        """Get measurements by worker ID"""
        Model = self.get_model()
        return Model.objects.filter(worker_id=worker_id).order_by('-timestamp')