"""
Django REST Framework Views
veeam_api/views.py
"""

from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view
from rest_framework.response import Response
from rest_framework.views import APIView
from django.utils import timezone
from django.db.models import Avg, Sum, Count, Q
from datetime import timedelta
import logging

from .models import VeeamJob, VeeamJobSession, VeeamRepository, APILog
from .serializers import (
    VeeamJobSerializer, VeeamJobSessionSerializer,
    VeeamRepositorySerializer, APILogSerializer,
    JobStatisticsSerializer, DashboardSummarySerializer,
    JobActionSerializer, HealthCheckSerializer
)
from .utils.veeam_client import get_veeam_client
from .services.veeam_service import VeeamService

logger = logging.getLogger('veeam_api')


class VeeamJobViewSet(viewsets.ModelViewSet):
    """
    ViewSet for VeeamJob CRUD operations
    """
    queryset = VeeamJob.objects.all()
    serializer_class = VeeamJobSerializer
    
    def get_queryset(self):
        """Query parametrelerine göre filtreleme"""
        queryset = VeeamJob.objects.all()
        
        # Status filtresi
        status_filter = self.request.query_params.get('status', None)
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        # Type filtresi
        job_type = self.request.query_params.get('type', None)
        if job_type:
            queryset = queryset.filter(job_type=job_type)
        
        # Arama
        search = self.request.query_params.get('search', None)
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(description__icontains=search)
            )
        
        return queryset
    
    @action(detail=False, methods=['post'])
    def sync(self, request):
        """
        Veeam API'den job'ları senkronize et
        POST /api/jobs/sync/
        """
        try:
            service = VeeamService()
            jobs = service.sync_jobs()
            
            if jobs is not None:
                return Response({
                    'status': 'success',
                    'message': f'{len(jobs)} job senkronize edildi',
                    'count': len(jobs)
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    'status': 'error',
                    'message': 'Veeam API\'ye bağlanılamadı'
                }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
                
        except Exception as e:
            logger.error(f"Job senkronizasyon hatası: {e}")
            return Response({
                'status': 'error',
                'message': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['post'])
    def start(self, request, pk=None):
        """
        Job'ı başlat
        POST /api/jobs/{id}/start/
        """
        job = self.get_object()
        
        try:
            client = get_veeam_client()
            success = client.start_job(job.veeam_id)
            
            if success:
                job.status = 'Running'
                job.save()
                
                return Response({
                    'status': 'success',
                    'message': f'{job.name} başlatıldı'
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    'status': 'error',
                    'message': 'Job başlatılamadı'
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            logger.error(f"Job başlatma hatası: {e}")
            return Response({
                'status': 'error',
                'message': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['post'])
    def stop(self, request, pk=None):
        """
        Job'ı durdur
        POST /api/jobs/{id}/stop/
        """
        job = self.get_object()
        
        try:
            client = get_veeam_client()
            success = client.stop_job(job.veeam_id)
            
            if success:
                job.status = 'Stopped'
                job.save()
                
                return Response({
                    'status': 'success',
                    'message': f'{job.name} durduruldu'
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    'status': 'error',
                    'message': 'Job durdurulamadı'
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            logger.error(f"Job durdurma hatası: {e}")
            return Response({
                'status': 'error',
                'message': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['get'])
    def sessions(self, request, pk=None):
        """
        Job'ın session geçmişini getir
        GET /api/jobs/{id}/sessions/
        """
        job = self.get_object()
        sessions = job.sessions.all()[:20]  # Son 20 session
        serializer = VeeamJobSessionSerializer(sessions, many=True)
        
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """
        Job istatistiklerini getir
        GET /api/jobs/statistics/
        """
        jobs = VeeamJob.objects.all()
        
        stats = {
            'total_jobs': jobs.count(),
            'success_count': jobs.filter(last_result='Success').count(),
            'warning_count': jobs.filter(last_result='Warning').count(),
            'failed_count': jobs.filter(last_result='Failed').count(),
            'running_count': jobs.filter(status='Running').count(),
            'idle_count': jobs.filter(status='Idle').count(),
            'success_rate': 0.0,
            'total_transferred_gb': jobs.aggregate(Sum('transferred_size_gb'))['transferred_size_gb__sum'] or 0.0,
            'avg_duration_seconds': jobs.aggregate(Avg('last_duration_seconds'))['last_duration_seconds__avg'] or 0.0,
        }
        
        # Success rate hesapla
        total_with_result = jobs.exclude(last_result__isnull=True).count()
        if total_with_result > 0:
            stats['success_rate'] = round((stats['success_count'] / total_with_result) * 100, 2)
        
        serializer = JobStatisticsSerializer(stats)
        return Response(serializer.data)


class VeeamJobSessionViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for VeeamJobSession (read-only)
    """
    queryset = VeeamJobSession.objects.all()
    serializer_class = VeeamJobSessionSerializer
    
    def get_queryset(self):
        queryset = VeeamJobSession.objects.select_related('job')
        
        # Job ID filtresi
        job_id = self.request.query_params.get('job_id', None)
        if job_id:
            queryset = queryset.filter(job_id=job_id)
        
        # Result filtresi
        result = self.request.query_params.get('result', None)
        if result:
            queryset = queryset.filter(result=result)
        
        # Tarih filtresi
        days = self.request.query_params.get('days', None)
        if days:
            date_from = timezone.now() - timedelta(days=int(days))
            queryset = queryset.filter(start_time__gte=date_from)
        
        return queryset


class VeeamRepositoryViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for VeeamRepository (read-only)
    """
    queryset = VeeamRepository.objects.all()
    serializer_class = VeeamRepositorySerializer
    
    @action(detail=False, methods=['post'])
    def sync(self, request):
        """
        Veeam API'den repository'leri senkronize et
        POST /api/repositories/sync/
        """
        try:
            service = VeeamService()
            repositories = service.sync_repositories()
            
            if repositories is not None:
                return Response({
                    'status': 'success',
                    'message': f'{len(repositories)} repository senkronize edildi',
                    'count': len(repositories)
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    'status': 'error',
                    'message': 'Veeam API\'ye bağlanılamadı'
                }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
                
        except Exception as e:
            logger.error(f"Repository senkronizasyon hatası: {e}")
            return Response({
                'status': 'error',
                'message': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DashboardView(APIView):
    """
    Dashboard özet bilgileri
    GET /api/dashboard/
    """
    
    def get(self, request):
        # Son 24 saat
        last_24h = timezone.now() - timedelta(hours=24)
        
        # Temel istatistikler
        total_jobs = VeeamJob.objects.count()
        active_jobs = VeeamJob.objects.filter(is_enabled=True).count()
        
        jobs_with_result = VeeamJob.objects.exclude(last_result__isnull=True)
        success_count = jobs_with_result.filter(last_result='Success').count()
        total_with_result = jobs_with_result.count()
        
        success_rate = 0.0
        if total_with_result > 0:
            success_rate = round((success_count / total_with_result) * 100, 2)
        
        # Son 24 saat istatistikleri
        last_24h_jobs = VeeamJob.objects.filter(last_run__gte=last_24h)
        last_24h_success = last_24h_jobs.filter(last_result='Success').count()
        last_24h_failed = last_24h_jobs.filter(last_result='Failed').count()
        last_24h_warning = last_24h_jobs.filter(last_result='Warning').count()
        
        # Toplam korunan VM sayısı
        total_protected_vms = VeeamJob.objects.aggregate(Sum('total_objects'))['total_objects__sum'] or 0
        
        # Toplam transfer edilen veri
        total_transferred_gb = VeeamJob.objects.aggregate(Sum('transferred_size_gb'))['transferred_size_gb__sum'] or 0.0
        
        # Repository'ler
        repositories = VeeamRepository.objects.all()
        
        # Son job'lar
        recent_jobs = VeeamJob.objects.all()[:10]
        
        data = {
            'total_jobs': total_jobs,
            'active_jobs': active_jobs,
            'success_rate': success_rate,
            'last_24h_success': last_24h_success,
            'last_24h_failed': last_24h_failed,
            'last_24h_warning': last_24h_warning,
            'total_protected_vms': total_protected_vms,
            'total_transferred_gb': round(total_transferred_gb, 2),
            'repositories': VeeamRepositorySerializer(repositories, many=True).data,
            'recent_jobs': VeeamJobSerializer(recent_jobs, many=True).data,
        }
        
        serializer = DashboardSummarySerializer(data)
        return Response(serializer.data)


@api_view(['GET'])
def health_check(request):
    """
    Sistem sağlık kontrolü
    GET /api/health/
    """
    # Database kontrolü
    db_connected = True
    try:
        VeeamJob.objects.count()
    except Exception as e:
        db_connected = False
        logger.error(f"Database bağlantı hatası: {e}")
    
    # Veeam API kontrolü
    veeam_connected = False
    try:
        client = get_veeam_client()
        veeam_connected = client.health_check()
    except Exception as e:
        logger.error(f"Veeam API bağlantı hatası: {e}")
    
    # Son senkronizasyon
    last_sync = None
    try:
        last_job = VeeamJob.objects.order_by('-last_sync').first()
        if last_job:
            last_sync = last_job.last_sync
    except:
        pass
    
    # Genel durum
    overall_status = 'healthy' if (db_connected and veeam_connected) else 'unhealthy'
    
    data = {
        'status': overall_status,
        'veeam_connected': veeam_connected,
        'database_connected': db_connected,
        'last_sync': last_sync,
        'message': 'Sistem çalışıyor' if overall_status == 'healthy' else 'Bağlantı sorunları var'
    }
    
    serializer = HealthCheckSerializer(data)
    
    response_status = status.HTTP_200_OK if overall_status == 'healthy' else status.HTTP_503_SERVICE_UNAVAILABLE
    return Response(serializer.data, status=response_status)


class APILogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for API logs (read-only)
    """
    queryset = APILog.objects.all()
    serializer_class = APILogSerializer
    
    def get_queryset(self):
        queryset = APILog.objects.all()
        
        # Son X gün
        days = self.request.query_params.get('days', 7)
        date_from = timezone.now() - timedelta(days=int(days))
        queryset = queryset.filter(created_at__gte=date_from)
        
        return queryset[:1000]  # Max 1000 kayıt