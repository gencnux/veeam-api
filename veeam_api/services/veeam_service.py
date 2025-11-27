"""
Business Logic Service Layer
veeam_api/services/veeam_service.py
"""

import logging
from datetime import datetime
from django.utils import timezone
from django.db import transaction

from ..models import VeeamJob, VeeamJobSession, VeeamRepository
from ..utils.veeam_client import get_veeam_client

logger = logging.getLogger('veeam_api')


class VeeamService:
    """Veeam iş mantığı servisi"""
    
    def __init__(self):
        self.client = get_veeam_client()
    
    def sync_jobs(self):
        """
        Veeam API'den job'ları çek ve veritabanını güncelle
        Returns: Liste of VeeamJob objects veya None
        """
        try:
            # API'den job'ları al
            jobs_data = self.client.get_jobs()
            
            if jobs_data is None:
                logger.error("Veeam API'den job listesi alınamadı")
                return None
            
            synced_jobs = []
            
            with transaction.atomic():
                for job_data in jobs_data:
                    job, created = self._sync_single_job(job_data)
                    if job:
                        synced_jobs.append(job)
                        action = "oluşturuldu" if created else "güncellendi"
                        logger.info(f"Job {action}: {job.name}")
            
            logger.info(f"Toplam {len(synced_jobs)} job senkronize edildi")
            return synced_jobs
            
        except Exception as e:
            logger.error(f"Job senkronizasyon hatası: {e}")
            return None
    
    def _sync_single_job(self, job_data):
        """
        Tek bir job'ı senkronize et
        Returns: (VeeamJob, created) tuple
        """
        try:
            veeam_id = job_data.get('id')
            
            # Job'ı bul veya oluştur
            job, created = VeeamJob.objects.update_or_create(
                veeam_id=veeam_id,
                defaults={
                    'name': job_data.get('name', 'Unknown'),
                    'job_type': job_data.get('type', 'Backup'),
                    'description': job_data.get('description', ''),
                    'status': self._map_status(job_data.get('status')),
                    'last_result': self._map_status(job_data.get('lastResult')),
                    'is_enabled': job_data.get('isEnabled', True),
                    'last_run': self._parse_datetime(job_data.get('lastRun')),
                    'next_run': self._parse_datetime(job_data.get('nextRun')),
                    'last_duration_seconds': job_data.get('lastDuration', 0),
                    'processed_objects': job_data.get('processedObjects', 0),
                    'total_objects': job_data.get('totalObjects', 0),
                    'transferred_size_gb': self._bytes_to_gb(job_data.get('transferredSize', 0)),
                    'repository_name': job_data.get('repositoryName', ''),
                    'last_sync': timezone.now(),
                }
            )
            
            return job, created
            
        except Exception as e:
            logger.error(f"Job senkronizasyon hatası (job_id: {job_data.get('id')}): {e}")
            return None, False
    
    def sync_job_sessions(self, job_id):
        """
        Belirli bir job'ın session geçmişini senkronize et
        """
        try:
            job = VeeamJob.objects.get(pk=job_id)
            
            # API'den session'ları al
            sessions_data = self.client.get_job_sessions(job.veeam_id)
            
            if sessions_data is None:
                return None
            
            synced_sessions = []
            
            with transaction.atomic():
                for session_data in sessions_data:
                    session, created = self._sync_single_session(job, session_data)
                    if session:
                        synced_sessions.append(session)
            
            logger.info(f"{job.name} için {len(synced_sessions)} session senkronize edildi")
            return synced_sessions
            
        except VeeamJob.DoesNotExist:
            logger.error(f"Job bulunamadı: {job_id}")
            return None
        except Exception as e:
            logger.error(f"Session senkronizasyon hatası: {e}")
            return None
    
    def _sync_single_session(self, job, session_data):
        """Tek bir session'ı senkronize et"""
        try:
            veeam_session_id = session_data.get('id')
            
            session, created = VeeamJobSession.objects.update_or_create(
                veeam_session_id=veeam_session_id,
                defaults={
                    'job': job,
                    'state': session_data.get('state', 'Finished'),
                    'result': self._map_status(session_data.get('result')),
                    'start_time': self._parse_datetime(session_data.get('startTime')),
                    'end_time': self._parse_datetime(session_data.get('endTime')),
                    'duration_seconds': session_data.get('duration', 0),
                    'processed_objects': session_data.get('processedObjects', 0),
                    'total_objects': session_data.get('totalObjects', 0),
                    'transferred_size_gb': self._bytes_to_gb(session_data.get('transferredSize', 0)),
                    'read_size_gb': self._bytes_to_gb(session_data.get('readSize', 0)),
                    'error_message': session_data.get('errorMessage', ''),
                }
            )
            
            return session, created
            
        except Exception as e:
            logger.error(f"Session senkronizasyon hatası: {e}")
            return None, False
    
    def sync_repositories(self):
        """Repository'leri senkronize et"""
        try:
            repos_data = self.client.get_repositories()
            
            if repos_data is None:
                logger.error("Repository listesi alınamadı")
                return None
            
            synced_repos = []
            
            with transaction.atomic():
                for repo_data in repos_data:
                    repo, created = self._sync_single_repository(repo_data)
                    if repo:
                        synced_repos.append(repo)
            
            logger.info(f"Toplam {len(synced_repos)} repository senkronize edildi")
            return synced_repos
            
        except Exception as e:
            logger.error(f"Repository senkronizasyon hatası: {e}")
            return None
    
    def _sync_single_repository(self, repo_data):
        """Tek bir repository'i senkronize et"""
        try:
            veeam_id = repo_data.get('id')
            
            capacity = repo_data.get('capacity', 0)
            free_space = repo_data.get('freeSpace', 0)
            used_space = capacity - free_space if capacity > 0 else 0
            
            repo, created = VeeamRepository.objects.update_or_create(
                veeam_id=veeam_id,
                defaults={
                    'name': repo_data.get('name', 'Unknown'),
                    'description': repo_data.get('description', ''),
                    'capacity_gb': self._bytes_to_gb(capacity),
                    'free_space_gb': self._bytes_to_gb(free_space),
                    'used_space_gb': self._bytes_to_gb(used_space),
                    'repository_type': repo_data.get('type', ''),
                    'last_sync': timezone.now(),
                }
            )
            
            return repo, created
            
        except Exception as e:
            logger.error(f"Repository senkronizasyon hatası: {e}")
            return None, False
    
    # Helper metodlar
    
    @staticmethod
    def _map_status(status_str):
        """Veeam status'unu Django model status'una map et"""
        if not status_str:
            return 'Idle'
        
        status_map = {
            'Success': 'Success',
            'Warning': 'Warning',
            'Failed': 'Failed',
            'Running': 'Running',
            'Stopped': 'Stopped',
            'Idle': 'Idle',
        }
        
        return status_map.get(status_str, 'Idle')
    
    @staticmethod
    def _parse_datetime(dt_str):
        """ISO datetime string'i Django datetime'a çevir"""
        if not dt_str:
            return None
        
        try:
            # ISO 8601 format parse
            if 'T' in dt_str:
                # Remove timezone info if exists
                dt_str = dt_str.split('+')[0].split('Z')[0]
                dt = datetime.fromisoformat(dt_str)
                # Make timezone aware
                return timezone.make_aware(dt)
            return None
        except Exception as e:
            logger.warning(f"Datetime parse hatası: {dt_str} - {e}")
            return None
    
    @staticmethod
    def _bytes_to_gb(bytes_value):
        """Bytes'ı GB'ye çevir"""
        if not bytes_value:
            return 0.0
        
        try:
            return round(float(bytes_value) / (1024 ** 3), 2)
        except:
            return 0.0