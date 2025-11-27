"""
Veeam Backup & Replication REST API Client
veeam_api/utils/veeam_client.py
"""

import requests
import logging
from django.conf import settings
from typing import Dict, List, Optional, Any
import urllib3

# SSL uyarılarını kapat (self-signed certificate için)
if not settings.VEEAM_VERIFY_SSL:
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logger = logging.getLogger('veeam_api')


class VeeamAPIClient:
    """Veeam Backup & Replication REST API Client"""
    
    def __init__(self):
        self.base_url = settings.VEEAM_API_URL
        self.username = settings.VEEAM_USERNAME
        self.password = settings.VEEAM_PASSWORD
        self.verify_ssl = settings.VEEAM_VERIFY_SSL
        self.timeout = settings.VEEAM_TIMEOUT
        self.access_token = None
        self.token_type = None
        
    def _get_headers(self, include_auth: bool = True) -> Dict[str, str]:
        """HTTP headers oluştur"""
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
        }
        
        if include_auth and self.access_token:
            headers['Authorization'] = f'{self.token_type} {self.access_token}'
            
        return headers
    
    def authenticate(self) -> bool:
        """
        Veeam API'ye OAuth 2.0 ile kimlik doğrulama
        Returns: True if successful, False otherwise
        """
        try:
            url = f'{self.base_url}/api/oauth2/token'
            
            data = {
                'grant_type': 'password',
                'username': self.username,
                'password': self.password,
            }
            
            headers = {
                'Content-Type': 'application/x-www-form-urlencoded',
            }
            
            logger.info(f"Veeam API'ye bağlanılıyor: {self.base_url}")
            
            response = requests.post(
                url,
                data=data,
                headers=headers,
                verify=self.verify_ssl,
                timeout=self.timeout
            )
            
            if response.status_code == 200:
                token_data = response.json()
                self.access_token = token_data.get('access_token')
                self.token_type = token_data.get('token_type', 'Bearer')
                logger.info("Veeam API kimlik doğrulama başarılı")
                return True
            else:
                logger.error(f"Kimlik doğrulama hatası: {response.status_code} - {response.text}")
                return False
                
        except requests.exceptions.ConnectionError as e:
            logger.error(f"Veeam sunucusuna bağlanılamıyor: {e}")
            return False
        except Exception as e:
            logger.error(f"Kimlik doğrulama hatası: {e}")
            return False
    
    def _make_request(self, method: str, endpoint: str, **kwargs) -> Optional[Dict]:
        """
        API isteği yap
        Args:
            method: HTTP metodu (GET, POST, PUT, DELETE)
            endpoint: API endpoint (/api/v1/jobs gibi)
            **kwargs: requests kütüphanesine geçirilecek parametreler
        """
        # Token yoksa veya geçersizse yeniden authenticate ol
        if not self.access_token:
            if not self.authenticate():
                return None
        
        url = f'{self.base_url}{endpoint}'
        
        # Default parametreler
        request_kwargs = {
            'headers': self._get_headers(),
            'verify': self.verify_ssl,
            'timeout': self.timeout,
        }
        request_kwargs.update(kwargs)
        
        try:
            response = requests.request(method, url, **request_kwargs)
            
            # Token süresi dolmuşsa yeniden authenticate ol
            if response.status_code == 401:
                logger.info("Token süresi dolmuş, yeniden kimlik doğrulanıyor...")
                if self.authenticate():
                    request_kwargs['headers'] = self._get_headers()
                    response = requests.request(method, url, **request_kwargs)
                else:
                    return None
            
            if response.status_code >= 200 and response.status_code < 300:
                # Boş response'lar için None dön
                if not response.content:
                    return {}
                return response.json()
            else:
                logger.error(f"API Hatası: {method} {endpoint} - {response.status_code}")
                logger.error(f"Response: {response.text}")
                return None
                
        except requests.exceptions.RequestException as e:
            logger.error(f"İstek hatası: {method} {endpoint} - {e}")
            return None
    
    # ============ JOBS API ============
    
    def get_jobs(self) -> Optional[List[Dict]]:
        """Tüm backup job'ları getir"""
        result = self._make_request('GET', '/api/v1/jobs')
        if result:
            return result.get('data', [])
        return None
    
    def get_job_by_id(self, job_id: str) -> Optional[Dict]:
        """Belirli bir job'ın detaylarını getir"""
        return self._make_request('GET', f'/api/v1/jobs/{job_id}')
    
    def get_job_sessions(self, job_id: str, limit: int = 10) -> Optional[List[Dict]]:
        """Job'ın session geçmişini getir"""
        result = self._make_request('GET', f'/api/v1/jobs/{job_id}/sessions', 
                                   params={'limit': limit})
        if result:
            return result.get('data', [])
        return None
    
    def start_job(self, job_id: str) -> bool:
        """Job'ı başlat"""
        result = self._make_request('POST', f'/api/v1/jobs/{job_id}/start')
        return result is not None
    
    def stop_job(self, job_id: str) -> bool:
        """Job'ı durdur"""
        result = self._make_request('POST', f'/api/v1/jobs/{job_id}/stop')
        return result is not None
    
    # ============ BACKUP SERVERS API ============
    
    def get_backup_servers(self) -> Optional[List[Dict]]:
        """Backup server'ları getir"""
        result = self._make_request('GET', '/api/v1/backupServers')
        if result:
            return result.get('data', [])
        return None
    
    # ============ REPOSITORIES API ============
    
    def get_repositories(self) -> Optional[List[Dict]]:
        """Backup repository'leri getir"""
        result = self._make_request('GET', '/api/v1/backupRepositories')
        if result:
            return result.get('data', [])
        return None
    
    # ============ SESSION STATISTICS API ============
    
    def get_session_statistics(self, session_id: str) -> Optional[Dict]:
        """Session istatistiklerini getir"""
        return self._make_request('GET', f'/api/v1/sessions/{session_id}/statistics')
    
    # ============ HEALTH CHECK ============
    
    def health_check(self) -> bool:
        """API bağlantısını kontrol et"""
        try:
            # Basit bir endpoint ile kontrol
            result = self._make_request('GET', '/api/v1/about')
            return result is not None
        except Exception as e:
            logger.error(f"Health check hatası: {e}")
            return False


# Singleton instance
_veeam_client = None

def get_veeam_client() -> VeeamAPIClient:
    """Veeam client singleton instance'ı al"""
    global _veeam_client
    if _veeam_client is None:
        _veeam_client = VeeamAPIClient()
    return _veeam_client