"""
Django Models for Veeam API
veeam_api/models.py
"""

from django.db import models
from django.utils import timezone


class VeeamJob(models.Model):
    """Veeam Backup Job Model"""
    
    JOB_TYPES = [
        ('Backup', 'Backup'),
        ('Replication', 'Replication'),
        ('BackupCopy', 'Backup Copy'),
        ('SureBackup', 'SureBackup'),
    ]
    
    STATUS_CHOICES = [
        ('Success', 'Success'),
        ('Warning', 'Warning'),
        ('Failed', 'Failed'),
        ('Running', 'Running'),
        ('Idle', 'Idle'),
        ('Stopped', 'Stopped'),
    ]
    
    # Veeam'den gelen bilgiler
    veeam_id = models.CharField(max_length=255, unique=True, verbose_name='Veeam Job ID')
    name = models.CharField(max_length=255, verbose_name='Job Adı')
    job_type = models.CharField(max_length=50, choices=JOB_TYPES, verbose_name='Job Tipi')
    description = models.TextField(blank=True, null=True, verbose_name='Açıklama')
    
    # Durum bilgileri
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default='Idle', verbose_name='Durum')
    last_result = models.CharField(max_length=50, choices=STATUS_CHOICES, blank=True, null=True, verbose_name='Son Sonuç')
    is_enabled = models.BooleanField(default=True, verbose_name='Aktif mi?')
    
    # Zaman bilgileri
    last_run = models.DateTimeField(blank=True, null=True, verbose_name='Son Çalışma')
    next_run = models.DateTimeField(blank=True, null=True, verbose_name='Sonraki Çalışma')
    last_duration_seconds = models.IntegerField(default=0, verbose_name='Son Süre (saniye)')
    
    # İstatistikler
    processed_objects = models.IntegerField(default=0, verbose_name='İşlenen Nesne')
    total_objects = models.IntegerField(default=0, verbose_name='Toplam Nesne')
    transferred_size_gb = models.FloatField(default=0.0, verbose_name='Transfer Edilen (GB)')
    
    # Repository bilgisi
    repository_name = models.CharField(max_length=255, blank=True, null=True, verbose_name='Repository')
    
    # Meta bilgiler
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Oluşturulma')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Güncellenme')
    last_sync = models.DateTimeField(default=timezone.now, verbose_name='Son Senkronizasyon')
    
    class Meta:
        db_table = 'veeam_jobs'
        verbose_name = 'Veeam Job'
        verbose_name_plural = 'Veeam Jobs'
        ordering = ['-last_run']
        indexes = [
            models.Index(fields=['veeam_id']),
            models.Index(fields=['status']),
            models.Index(fields=['last_run']),
        ]
    
    def __str__(self):
        return f"{self.name} ({self.job_type})"
    
    @property
    def success_rate(self):
        """Son session'lara göre başarı oranı (ileride session modeli eklenince)"""
        return 0.0


class VeeamJobSession(models.Model):
    """Veeam Job Session (Execution History)"""
    
    RESULT_CHOICES = [
        ('Success', 'Success'),
        ('Warning', 'Warning'),
        ('Failed', 'Failed'),
    ]
    
    STATE_CHOICES = [
        ('Running', 'Running'),
        ('Stopped', 'Stopped'),
        ('Finished', 'Finished'),
    ]
    
    job = models.ForeignKey(VeeamJob, on_delete=models.CASCADE, related_name='sessions', verbose_name='Job')
    veeam_session_id = models.CharField(max_length=255, unique=True, verbose_name='Veeam Session ID')
    
    # Session bilgileri
    state = models.CharField(max_length=50, choices=STATE_CHOICES, verbose_name='Durum')
    result = models.CharField(max_length=50, choices=RESULT_CHOICES, blank=True, null=True, verbose_name='Sonuç')
    
    # Zaman bilgileri
    start_time = models.DateTimeField(verbose_name='Başlangıç')
    end_time = models.DateTimeField(blank=True, null=True, verbose_name='Bitiş')
    duration_seconds = models.IntegerField(default=0, verbose_name='Süre (saniye)')
    
    # İstatistikler
    processed_objects = models.IntegerField(default=0, verbose_name='İşlenen Nesne')
    total_objects = models.IntegerField(default=0, verbose_name='Toplam Nesne')
    transferred_size_gb = models.FloatField(default=0.0, verbose_name='Transfer (GB)')
    read_size_gb = models.FloatField(default=0.0, verbose_name='Okunan (GB)')
    
    # Hata bilgisi
    error_message = models.TextField(blank=True, null=True, verbose_name='Hata Mesajı')
    
    # Meta
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Oluşturulma')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Güncellenme')
    
    class Meta:
        db_table = 'veeam_job_sessions'
        verbose_name = 'Job Session'
        verbose_name_plural = 'Job Sessions'
        ordering = ['-start_time']
        indexes = [
            models.Index(fields=['veeam_session_id']),
            models.Index(fields=['job', '-start_time']),
            models.Index(fields=['result']),
        ]
    
    def __str__(self):
        return f"{self.job.name} - {self.start_time.strftime('%Y-%m-%d %H:%M')}"
    
    @property
    def duration_formatted(self):
        """Süreyi okunabilir formatta döndür"""
        hours = self.duration_seconds // 3600
        minutes = (self.duration_seconds % 3600) // 60
        seconds = self.duration_seconds % 60
        
        if hours > 0:
            return f"{hours}s {minutes}dk {seconds}sn"
        elif minutes > 0:
            return f"{minutes}dk {seconds}sn"
        else:
            return f"{seconds}sn"


class VeeamRepository(models.Model):
    """Veeam Backup Repository"""
    
    veeam_id = models.CharField(max_length=255, unique=True, verbose_name='Veeam Repository ID')
    name = models.CharField(max_length=255, verbose_name='Repository Adı')
    description = models.TextField(blank=True, null=True, verbose_name='Açıklama')
    
    # Kapasite bilgileri
    capacity_gb = models.FloatField(default=0.0, verbose_name='Toplam Kapasite (GB)')
    free_space_gb = models.FloatField(default=0.0, verbose_name='Boş Alan (GB)')
    used_space_gb = models.FloatField(default=0.0, verbose_name='Kullanılan Alan (GB)')
    
    # Repository tipi
    repository_type = models.CharField(max_length=100, blank=True, null=True, verbose_name='Repository Tipi')
    
    # Meta
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Oluşturulma')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Güncellenme')
    last_sync = models.DateTimeField(default=timezone.now, verbose_name='Son Senkronizasyon')
    
    class Meta:
        db_table = 'veeam_repositories'
        verbose_name = 'Veeam Repository'
        verbose_name_plural = 'Veeam Repositories'
        ordering = ['name']
    
    def __str__(self):
        return self.name
    
    @property
    def usage_percentage(self):
        """Kullanım yüzdesi"""
        if self.capacity_gb > 0:
            return (self.used_space_gb / self.capacity_gb) * 100
        return 0.0


class APILog(models.Model):
    """API çağrıları için log"""
    
    endpoint = models.CharField(max_length=255, verbose_name='Endpoint')
    method = models.CharField(max_length=10, verbose_name='HTTP Method')
    status_code = models.IntegerField(verbose_name='Status Code')
    response_time_ms = models.IntegerField(verbose_name='Response Time (ms)')
    error_message = models.TextField(blank=True, null=True, verbose_name='Hata')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Tarih')
    
    class Meta:
        db_table = 'api_logs'
        verbose_name = 'API Log'
        verbose_name_plural = 'API Logs'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['-created_at']),
        ]
    
    def __str__(self):
        return f"{self.method} {self.endpoint} - {self.status_code}"