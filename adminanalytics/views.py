from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import HttpResponseBadRequest
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe, require_POST
from .access import admin_required, REPORT_PERMISSIONS
from .forms import DateRangeForm, UserFilterForm, AccountActionForm
from .selectors import report, transaction_records, managed_users, verified_payments, date_scope
from .operations import change_account
from .exports import csv_report, pdf_report


def params(request):
    query=request.GET.copy(); query.pop('page',None)
    return query.urlencode()

@never_cache
@admin_required(*REPORT_PERMISSIONS)
@require_safe
def dashboard(request):
    form=DateRangeForm.from_query(request.GET)
    context={'form':form}
    if not form.is_valid():
        return render(request,'adminanalytics/dashboard.html',context,status=400)
    start,end=form.cleaned_data['start'],form.cleaned_data['end']
    context.update(report(start,end), start=start,end=end, date_query=f'start={start}&end={end}')
    return render(request,'adminanalytics/dashboard.html',context)

@never_cache
@admin_required(*REPORT_PERMISSIONS)
@require_safe
def export(request, kind):
    form=DateRangeForm.from_query(request.GET)
    if not form.is_valid(): return HttpResponseBadRequest('Invalid report date range.')
    start,end=form.cleaned_data['start'],form.cleaned_data['end']
    if kind not in ('csv','pdf'): return HttpResponseBadRequest('Invalid report format.')
    data=report(start,end)
    return (csv_report if kind=='csv' else pdf_report)(data,start,end)

@never_cache
@admin_required('bookings.view_booking','payments.view_payment')
@require_safe
def transactions(request):
    form=DateRangeForm.from_query(request.GET)
    context={'form':form}
    if not form.is_valid(): return render(request,'adminanalytics/transactions.html',context,status=400)
    start,end=form.cleaned_data['start'],form.cleaned_data['end']
    qs=transaction_records(start,end)
    status=request.GET.get('status','')
    if status not in ('','created','authorized','captured','failed'): return HttpResponseBadRequest('Invalid status.')
    if status: qs=qs.filter(status=status)
    context.update(page=Paginator(qs,20).get_page(request.GET.get('page')), query=f'start={start}&end={end}&status={status}',status=status,
        paid_page=Paginator(date_scope(verified_payments().select_related('booking'),'paid_at',start,end).order_by('-paid_at','-pk'),20).get_page(request.GET.get('paid_page')),
        paid_query=f'start={start}&end={end}&status={status}')
    return render(request,'adminanalytics/transactions.html',context)

@never_cache
@admin_required('accounts.view_user')
@require_safe
def users(request):
    form=UserFilterForm(request.GET)
    qs=managed_users(form.cleaned_data) if form.is_valid() else managed_users({}).none()
    return render(request,'adminanalytics/users.html',{'form':form,'page':Paginator(qs,20).get_page(request.GET.get('page')),'query':params(request)},status=200 if form.is_valid() else 400)

@never_cache
@admin_required('accounts.view_user')
@require_safe
def user_detail(request,pk):
    account=get_object_or_404(managed_users({}),pk=pk)
    return render(request,'adminanalytics/user_detail.html',{'account':account,'form':AccountActionForm(initial={'action':'deactivate' if account.is_active else 'activate'})})

@never_cache
@admin_required('accounts.view_user','accounts.change_user')
@require_POST
def account_action(request,pk):
    account=get_object_or_404(managed_users({}),pk=pk)
    form=AccountActionForm(request.POST)
    if form.is_valid():
        try:
            changed=change_account(request.user,pk,**form.cleaned_data)
        except ValidationError as error:
            form.add_error(None,error)
        else:
            messages.success(request,'Account status updated.' if changed else 'Account already has this status.')
            return redirect('adminanalytics:user_detail',pk=pk)
    return render(request,'adminanalytics/user_detail.html',{'account':account,'form':form},status=400)
