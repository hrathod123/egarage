"""Minimal health probe; exposes no database details or credentials."""
from django.conf import settings
from django.db import connection
from django.http import JsonResponse
from django.views.decorators.http import require_safe
from redis import Redis


@require_safe
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
        host = settings.CHANNEL_LAYERS['default']['CONFIG']['hosts'][0]
        if not isinstance(host, str):
            # Production uses a URL. Local development may use a host/port tuple.
            client = Redis(host=host[0], port=host[1], socket_connect_timeout=2, socket_timeout=2)
        else:
            client = Redis.from_url(host, socket_connect_timeout=2, socket_timeout=2)
        try:
            if not client.ping():
                raise RuntimeError('Redis unavailable')
        finally:
            client.close()
    except Exception:
        response = JsonResponse({'status': 'unavailable'}, status=503)
    else:
        response = JsonResponse({'status': 'ok'})
    response['Cache-Control'] = 'no-store'
    return response
