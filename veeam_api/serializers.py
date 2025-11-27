"""
Django REST Framework Serializers
veeam_api/serializers.py
"""

from rest_framework import serializers
from .models import VeeamJob, VeeamJobSession, VeeamRepository, APILog


class VeeamJobSerializer(serializers.ModelSerializer):
    """VeeamJob serializer"""
    
    duration_formatted = serializers.SerializerMethodField()
    usage_percentage = serializers.SerializerMethodField()
    
    class Meta:
        model = VeeamJob
        fields = [
            'id', 'veeam_id', 'name', 'job_type', 'description',
            'status', 'last_result', 'is_enabled',
            'last_run', 'next_run', 'last_duration_seconds', 'duration_formatted',
            'processed_objects', 'total_objects', 'transferred_size_gb',
            'repository_name', 'usage_percentage',
            'created_at', 'updated_at', 'last_sync'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'last_sync']
    
    def get_duration_formatted(self, obj):
        """Süreyi okunabilir formatta döndür"""
        seconds = obj.last_duration_seconds
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60
        
        if hours > 0:
            return f"{hours}s {minutes}dk"
        return f"{minutes}dk {secs}sn"
    
    def get_usage_percentage(self, obj):
        """İşlenme yüzdesi"""
        if obj.total_objects > 0:
            return round((obj.processed_objects / obj.total_objects) * 100, 2)
        return 0.0


class VeeamJobSessionSerializer(serializers.ModelSerializer):
    """VeeamJobSession serializer"""
    
    job_name = serializers.CharField(source='job.name', read_only=True)
    duration_formatted = serializers.CharField(read_only=True)
    
    class Meta:
        model = VeeamJobSession
        fields = [
            'id', 'job', 'job_name', 'veeam_session_id',
            'state', 'result',
            'start_time', 'end_time', 'duration_seconds', 'duration_formatted',
            'processed_objects', 'total_objects',
            'transferred_size_gb', 'read_size_gb',
            'error_message',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class VeeamRepositorySerializer(serializers.ModelSerializer):
    """VeeamRepository serializer"""
    
    usage_percentage = serializers.FloatField(read_only=True)
    
    class Meta:
        model = VeeamRepository
        fields = [
            'id', 'veeam_id', 'name', 'description',
            'capacity_gb', 'free_space_gb', 'used_space_gb', 'usage_percentage',
            'repository_type',
            'created_at', 'updated_at', 'last_sync'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'last_sync']


class APILogSerializer(serializers.ModelSerializer):
    """APILog serializer"""
    
    class Meta:
        model = APILog
        fields = [
            'id', 'endpoint', 'method', 'status_code',
            'response_time_ms', 'error_message', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class JobStatisticsSerializer(serializers.Serializer):
    """Job istatistikleri için serializer"""
    
    total_jobs = serializers.IntegerField()
    success_count = serializers.IntegerField()
    warning_count = serializers.IntegerField()
    failed_count = serializers.IntegerField()
    running_count = serializers.IntegerField()
    idle_count = serializers.IntegerField()
    
    success_rate = serializers.FloatField()
    total_transferred_gb = serializers.FloatField()
    avg_duration_seconds = serializers.FloatField()


class DashboardSummarySerializer(serializers.Serializer):
    """Dashboard özet bilgileri"""
    
    total_jobs = serializers.IntegerField()
    active_jobs = serializers.IntegerField()
    success_rate = serializers.FloatField()
    
    last_24h_success = serializers.IntegerField()
    last_24h_failed = serializers.IntegerField()
    last_24h_warning = serializers.IntegerField()
    
    total_protected_vms = serializers.IntegerField()
    total_transferred_gb = serializers.FloatField()
    
    repositories = VeeamRepositorySerializer(many=True)
    recent_jobs = VeeamJobSerializer(many=True)


class JobActionSerializer(serializers.Serializer):
    """Job action (start/stop) için"""
    
    action = serializers.ChoiceField(choices=['start', 'stop', 'retry'])
    job_id = serializers.CharField()


class HealthCheckSerializer(serializers.Serializer):
    """Health check response"""
    
    status = serializers.CharField()
    veeam_connected = serializers.BooleanField()
    database_connected = serializers.BooleanField()
    last_sync = serializers.DateTimeField()
    message = serializers.CharField()