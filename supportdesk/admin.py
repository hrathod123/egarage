from django.contrib import admin
from .models import SupportCase, SupportMessage, SupportHistory


class ReadOnlyDeskAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        from .access import is_admin
        return is_admin(request.user)


@admin.register(SupportCase)
class CaseAdmin(ReadOnlyDeskAdmin):
    list_display = ('reference', 'display_subject', 'display_status', 'priority', 'created_at')
    list_filter = ('priority',)
    search_fields = ('subject', 'dispute__subject')

    @admin.display(description='Subject')
    def display_subject(self, obj):
        return obj.record.subject

    @admin.display(description='Status')
    def display_status(self, obj):
        return obj.record.get_status_display()


@admin.register(SupportMessage)
class MessageAdmin(ReadOnlyDeskAdmin):
    list_display = ('case', 'sender', 'created_at')


@admin.register(SupportHistory)
class HistoryAdmin(ReadOnlyDeskAdmin):
    list_display = ('case', 'actor', 'action', 'created_at')
