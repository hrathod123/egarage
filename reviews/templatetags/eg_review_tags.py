from django import template
from reviews.selectors import public_reviews, rating_summary

register = template.Library()


@register.inclusion_tag('reviews/rating_summary.html')
def eg_rating_summary(kind, pk):
    fields = {'service': 'booking__service_id', 'garage': 'booking__service__garage_id'}
    if kind not in fields:
        raise template.TemplateSyntaxError('Invalid review summary kind')
    return {'kind': kind, 'pk': pk, 'summary': rating_summary(public_reviews().filter(**{fields[kind]: pk}))}


@register.filter
def rating_stars(value):
    try:
        number = max(0, min(5, int(value)))
    except (ValueError, TypeError):
        number = 0
    return '★' * number + '☆' * (5 - number)
