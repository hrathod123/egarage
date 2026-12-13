from django.contrib import admin
from .models import CheckoutOrder, GatewayAttempt, WebhookReceipt


class ReadOnlyAdmin(admin.ModelAdmin):
    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(CheckoutOrder)
class CheckoutOrderAdmin(ReadOnlyAdmin):
    list_display = ('booking', 'receipt', 'gateway_order_id', 'amount_paise', 'created_at')
    search_fields = ('receipt', 'gateway_order_id', 'booking__reference')


@admin.register(GatewayAttempt)
class GatewayAttemptAdmin(ReadOnlyAdmin):
    list_display = ('gateway_payment_id', 'order', 'status', 'method', 'updated_at')
    list_filter = ('status',)
    search_fields = ('gateway_payment_id',)


@admin.register(WebhookReceipt)
class WebhookReceiptAdmin(ReadOnlyAdmin):
    list_display = ('event_id', 'event_type', 'processed_at')
    search_fields = ('event_id',)
