from django.http import HttpResponse
from django.template.loader import get_template
from django.views.decorators.cache import never_cache


def error_page(request, code, title, message):
    # No request details, exceptions or credentials are rendered in error pages.
    template = get_template('errors/page.html')
    return HttpResponse(template.render({'code': code, 'title': title, 'message': message}), status=code)


@never_cache
def bad_request(request, exception):
    return error_page(request, 400, 'Invalid request', 'Please check your request and try again.')


@never_cache
def forbidden(request, exception):
    return error_page(request, 403, 'Access denied', 'You do not have permission to open this page.')


@never_cache
def not_found(request, exception):
    return error_page(request, 404, 'Page not found', 'The page may have moved or no longer exists.')


@never_cache
def server_error(request):
    return error_page(request, 500, 'Something went wrong', 'Please try again later. If the issue continues, contact support.')


@never_cache
def csrf_failure(request, reason=''):
    return error_page(request, 403, 'Request could not be verified', 'Reload the original page and submit the form again. Do not repeat a payment before checking its status.')
