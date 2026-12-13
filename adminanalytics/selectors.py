from datetime import datetime, time, timedelta
from django.utils import timezone
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.db.models import Avg, Count, Sum, Q, Exists, OuterRef
from django.db.models.functions import TruncDate
from bookings.models import Booking
from payments.models import Payment
from checkout.models import GatewayAttempt
from garages.models import Garage
from support.models import Dispute
from supportdesk.models import SupportCase
from reviews.selectors import public_reviews

ZERO = Decimal('0.00')

def date_scope(qs, field, start, end):
    tz = timezone.get_current_timezone()
    lower = timezone.make_aware(datetime.combine(start, time.min), tz)
    upper = timezone.make_aware(datetime.combine(end + timedelta(days=1), time.min), tz)
    return qs.filter(**{field + '__gte': lower, field + '__lt': upper})

def verified_payments():
    # Step 11 uses one gateway order per booking. Match captured evidence to the
    # same booking, order, payment ID and recorded amount (paise).
    evidence = GatewayAttempt.objects.filter(
        order__booking_id=OuterRef('booking_id'),
        order__gateway_order_id=OuterRef('razorpay_order_id'),
        gateway_payment_id=OuterRef('razorpay_payment_id'), status='captured',
        order__amount_paise=OuterRef('amount') * 100,
    )
    return Payment.objects.filter(status=Payment.Status.SUCCESS, currency='INR',
        paid_at__isnull=False, amount__gt=0).filter(Exists(evidence))

def status_counts(qs, choices):
    result = {str(key): 0 for key, _ in choices}
    for row in qs.order_by().values('status').annotate(total=Count('pk')):
        result[row['status']] = row['total']
    return result

def labeled(counts, choices):
    names = dict(choices)
    return [(names.get(key, key), value) for key, value in counts.items()]

def report(start, end):
    User = get_user_model()
    users = User.objects.filter(role__in=['customer', 'service_provider'])
    bookings = date_scope(Booking.objects.all(), 'created_at', start, end)
    paid = date_scope(verified_payments(), 'paid_at', start, end)
    attempts = date_scope(GatewayAttempt.objects.all(), 'updated_at', start, end)
    disputes = date_scope(Dispute.objects.all(), 'created_at', start, end)
    general = date_scope(SupportCase.objects.filter(dispute__isnull=True), 'created_at', start, end)
    bcounts = status_counts(bookings, Booking.Status.choices)
    dcounts = status_counts(disputes, Dispute.Status.choices)
    gcounts = status_counts(general, Dispute.Status.choices)
    support = {k: dcounts.get(k, 0)+gcounts.get(k, 0) for k in dict.fromkeys([*dcounts, *gcounts])}
    reviews = date_scope(public_reviews(), 'created_at', start, end)
    top = list(reviews.order_by().values('booking__service__garage_id', 'booking__service__garage__name')
               .annotate(average=Avg('rating'), total=Count('pk')).order_by('-average', '-total', 'booking__service__garage_id')[:10])
    services = list(bookings.order_by().values('service_id', 'service__name', 'service__garage__name')
        .annotate(total=Count('pk'), completed=Count('pk', filter=Q(status=Booking.Status.COMPLETED)))
        .order_by('-completed', '-total', 'service_id')[:10])
    daily_b = {r['day']: r['total'] for r in bookings.order_by().annotate(day=TruncDate('created_at')).values('day').annotate(total=Count('pk'))}
    daily_p = {r['day']: r['total'] for r in paid.order_by().annotate(day=TruncDate('paid_at')).values('day').annotate(total=Sum('amount'))}
    daily = []
    for offset in range((end-start).days+1):
        day = start + timedelta(days=offset)
        daily.append({'day': day.isoformat(), 'bookings': daily_b.get(day, 0), 'amount': daily_p.get(day, ZERO)})
    methods = list(paid.order_by().values('payment_method').annotate(total=Count('pk'), amount=Sum('amount')).order_by('payment_method'))
    user_counts = users.aggregate(customers=Count('pk', filter=Q(role='customer')),
                                  providers=Count('pk', filter=Q(role='service_provider')))
    payment_totals = paid.aggregate(total=Sum('amount'), count=Count('pk'))
    kpis = [
        ('Customers (current total)', user_counts['customers']),
        ('Providers (current total)', user_counts['providers']),
        ('Approved active garages (current)', Garage.objects.filter(is_active=True,is_approved=True).count()),
        ('New customer/provider accounts', date_scope(users,'date_joined',start,end).count()),
        ('Bookings created', sum(bcounts.values())),
        ('Completed bookings (current status)', bcounts.get('completed', 0)),
        ('Verified INR test collections', payment_totals['total'] or ZERO),
        ('Verified successful payments', payment_totals['count']),
        ('Gateway attempts last updated', attempts.count()),
        ('Support cases created', sum(support.values())),
        ('Open / under-review cases in period', support.get('open',0)+support.get('under_review',0)),
    ]
    booking_status = labeled(bcounts, Booking.Status.choices)
    support_status = labeled(support, Dispute.Status.choices)
    chart = {'days':[d['day'] for d in daily], 'bookings':[d['bookings'] for d in daily],
             'amounts':[float(d['amount']) for d in daily],
             'booking_labels':[k for k,v in booking_status], 'booking_counts':[v for k,v in booking_status],
             'support_labels':[k for k,v in support_status], 'support_counts':[v for k,v in support_status]}
    return dict(kpis=kpis, daily=daily, booking_status=booking_status, support_status=support_status,
                services=services, garages=top, methods=methods, chart=chart)

def transaction_records(start,end):
    return date_scope(GatewayAttempt.objects.select_related('order__booking__service__garage'), 'updated_at', start,end).order_by('-updated_at','-pk')

def managed_users(filters):
    qs = get_user_model().objects.filter(role__in=['customer','service_provider'], is_staff=False, is_superuser=False)
    if filters.get('q'):
        q = filters['q']
        qs = qs.filter(Q(username__icontains=q)|Q(email__icontains=q)|Q(first_name__icontains=q)|Q(last_name__icontains=q))
    if filters.get('role'):
        qs = qs.filter(role=filters['role'])
    if filters.get('active'):
        qs = qs.filter(is_active=filters['active']=='yes')
    return qs.order_by('-date_joined','-pk')
