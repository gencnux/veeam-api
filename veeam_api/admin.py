"""
Django Admin Configuration
veeam_api/admin.py
"""

from django.contrib import admin
from django.utils.html import format_html
from .models import VeeamJob, VeeamJobSession, VeeamRepository, APILog


@admin.register(VeeamJob)
class VeeamJobAdmin(admin.ModelAdmin):
    list_display = ['name', 'job_type', 'status_badge', 'last_result_badge', 'last_run', 'next_run', 'is_enabled']
    list_filter = ['job_type', 'status', 'last_result', 'is_enabled', 'last_run']
    search_fields = ['name', 'description', 'veeam_id']
    readonly_fields = ['veeam_id', 'created_at', 'updated_at', 'last_sync']
    
    fieldsets = (
        ('Temel Bilgiler', {
            'fields': ('veeam_id', 'name', 'job_type', 'description', 'is_enabled')
        }),
        ('Durum', {
            'fields': ('status', 'last_result')
        }),
        ('Zaman Bilgileri', {
            'fields': ('last_run', 'next_run', 'last_duration_seconds')
        }),
        ('İstatistikler', {
            'fields': ('processed_objects', 'total_objects', 'transferred_size_gb', 'repository_name')
        }),
        ('Meta', {
            'fields': ('created_at', 'updated_at', 'last_sync'),
            'classes': ('collapse',)
        }),
    )
    
    def status_badge(self, obj):
        colors = {
            'Success': 'green',
            'Warning': 'orange',
            'Failed': 'red',
            'Running': 'blue',
            'Idle': 'gray',
            'Stopped': 'gray',
        }
        color = colors.get(obj.status, 'gray')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; border-radius: 3px;">{}</span>',
            color, obj.status
        )
    status_badge.short_description = 'Durum'
    
    def last_result_badge(self, obj):
        if not obj.last_result:
            return '-'
        colors = {
            'Success': 'green',
            'Warning': 'orange',
            'Failed': 'red',
        }
        color = colors.get(obj.last_result, 'gray')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; border-radius: 3px;">{}</span>',
            color, obj.last_result
        )
    last_result_badge.short_description = 'Son Sonuç'


@admin.register(VeeamJobSession)
class VeeamJobSessionAdmin(admin.ModelAdmin):
    list_display = ['job', 'start_time', 'state', 'result_badge', 'duration_formatted', 'processed_objects']
    list_filter = ['state', 'result', 'start_time']
    search_fields = ['job__name', 'veeam_session_id']
    readonly_fields = ['veeam_session_id', 'created_at', 'updated_at', 'duration_formatted']
    
    fieldsets = (
        ('Job Bilgisi', {
            'fields': ('job', 'veeam_session_id')
        }),
        ('Durum', {
            'fields': ('state', 'result')
        }),
        ('Zaman', {
            'fields': ('start_time', 'end_time', 'duration_seconds', 'duration_formatted')
        }),
        ('İstatistikler', {
            'fields': ('processed_objects', 'total_objects', 'transferred_size_gb', 'read_size_gb')
        }),
        ('Hata', {
            'fields': ('error_message',),
            'classes': ('collapse',)
        }),
        ('Meta', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def result_badge(self, obj):
        if not obj.result:
            return '-'
        colors = {
            'Success': 'green',
            'Warning': 'orange',
            'Failed': 'red',
        }
        color = colors.get(obj.result, 'gray')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; border-radius: 3px;">{}</span>',
            color, obj.result
        )
    result_badge.short_description = 'Sonuç'


@admin.register(VeeamRepository)
class VeeamRepositoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'repository_type', 'capacity_gb', 'used_space_gb', 'free_space_gb', 'usage_bar']
    list_filter = ['repository_type']
    search_fields = ['name', 'description', 'veeam_id']
    readonly_fields = ['veeam_id', 'usage_percentage', 'created_at', 'updated_at', 'last_sync']
    
    fieldsets = (
        ('Temel Bilgiler', {
            'fields': ('veeam_id', 'name', 'description', 'repository_type')
        }),
        ('Kapasite', {
            'fields': ('capacity_gb', 'used_space_gb', 'free_space_gb', 'usage_percentage')
        }),
        ('Meta', {
            'fields': ('created_at', 'updated_at', 'last_sync'),
            'classes': ('collapse',)
        }),
    )
    
    def usage_bar(self, obj):
        percentage = obj.usage_percentage
        color = 'green'
        if percentage > 80:
            color = 'red'
        elif percentage > 60:
            color = 'orange'
        
        return format_html(
            '<div style="width: 100px; background-color: #f0f0f0; border-radius: 3px;">'
            '<div style="width: {}%; background-color: {}; color: white; text-align: center; border-radius: 3px; padding: 2px 0;">{}%</div>'
            '</div>',
            min(percentage, 100), color, round(percentage, 1)
        )
    usage_bar.short_description = 'Kullanım'


@admin.register(APILog)
class APILogAdmin(admin.ModelAdmin):
    list_display = ['created_at', 'method', 'endpoint', 'status_badge', 'response_time_ms']
    list_filter = ['method', 'status_code', 'created_at']
    search_fields = ['endpoint', 'error_message']
    readonly_fields = ['endpoint', 'method', 'status_code', 'response_time_ms', 'error_message', 'created_at']
    
    def status_badge(self, obj):
        color = 'green' if obj.status_code < 300 else 'orange' if obj.status_code < 500 else 'red'
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; border-radius: 3px;">{}</span>',
            color, obj.status_code
        )
    status_badge.short_description = 'Status'
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False