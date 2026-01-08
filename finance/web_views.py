"""
Web views for HTML pages
"""
from django.shortcuts import render
from django.contrib.auth.decorators import login_required


@login_required
def index(request):
    return render(request, 'index.html')


@login_required
def transactions(request):
    return render(request, 'transactions.html')


@login_required
def accounts(request):
    return render(request, 'accounts.html')


@login_required
def budgets(request):
    return render(request, 'budgets.html')


@login_required
def goals(request):
    return render(request, 'goals.html')


@login_required
def import_page(request):
    return render(request, 'import.html')


@login_required
def reports(request):
    return render(request, 'reports.html')

