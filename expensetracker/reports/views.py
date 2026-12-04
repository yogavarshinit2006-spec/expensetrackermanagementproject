from calendar import month_name
from datetime import date
from decimal import Decimal

from django.db.models import Sum
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import render

from .exports import make_pdf, make_xlsx
from .forms import CategoryReportForm, ExpenseFilterForm, MonthYearForm
from .models import Expense, Income


ZERO = Decimal("0.00")


def _expense_totals(expenses):
    return expenses.aggregate(total=Sum("amount"))["total"] or ZERO


def _income_totals(incomes):
    return incomes.aggregate(total=Sum("amount"))["total"] or ZERO


def _filtered_expenses(form):
    # Each condition is optional, so users can combine filters or use just one.
    expenses = Expense.objects.all()
    filters = form.cleaned_data
    if filters.get("start_date"):
        expenses = expenses.filter(date__gte=filters["start_date"])
    if filters.get("end_date"):
        expenses = expenses.filter(date__lte=filters["end_date"])
    if filters.get("category"):
        expenses = expenses.filter(category=filters["category"])
    if filters.get("search"):
        expenses = expenses.filter(description__icontains=filters["search"])
    return expenses


def _month_data(month, year):
    start = date(year, month, 1)
    # Using the first day of the next month keeps the end date inclusive.
    if month == 12:
        end = date(year + 1, 1, 1)
    else:
        end = date(year, month + 1, 1)
    expenses = Expense.objects.filter(date__gte=start, date__lt=end)
    incomes = Income.objects.filter(date__gte=start, date__lt=end)
    expense_total = _expense_totals(expenses)
    income_total = _income_totals(incomes)
    return expenses, incomes, expense_total, income_total


def dashboard(request):
    expense_total = _expense_totals(Expense.objects.all())
    income_total = _income_totals(Income.objects.all())
    return render(
        request,
        "reports/dashboard.html",
        {
            "expense_total": expense_total,
            "income_total": income_total,
            "balance": income_total - expense_total,
            "expense_count": Expense.objects.count(),
            "income_count": Income.objects.count(),
        },
    )


def expense_report(request):
    form = ExpenseFilterForm(request.GET)
    expenses = Expense.objects.none()
    total = ZERO
    if form.is_valid():
        expenses = _filtered_expenses(form)
        total = _expense_totals(expenses)
    return render(
        request,
        "reports/expense_report.html",
        {"form": form, "expenses": expenses, "total": total},
    )


def monthly_report(request):
    form = MonthYearForm(
        request.GET
        if request.GET
        else {"month": date.today().month, "year": date.today().year}
    )
    expenses = Expense.objects.none()
    expense_total = income_total = balance = ZERO
    report_month = report_year = None
    if form.is_valid():
        report_month = form.cleaned_data["month"]
        report_year = form.cleaned_data["year"]
        expenses, _, expense_total, income_total = _month_data(
            report_month, report_year
        )
        balance = income_total - expense_total
    return render(
        request,
        "reports/monthly_report.html",
        {
            "form": form,
            "expenses": expenses,
            "expense_total": expense_total,
            "income_total": income_total,
            "balance": balance,
            "report_month": report_month,
            "report_year": report_year,
            "month_label": month_name[report_month] if report_month else "",
        },
    )


def category_report(request):
    form = CategoryReportForm(request.GET or None)
    expenses = Expense.objects.none()
    total = ZERO
    selected_category = ""
    if form.is_valid():
        selected_category = form.cleaned_data["category"]
        if selected_category:
            expenses = Expense.objects.filter(category=selected_category)
            total = _expense_totals(expenses)
    return render(
        request,
        "reports/category_report.html",
        {
            "form": form,
            "expenses": expenses,
            "total": total,
            "selected_category": selected_category,
        },
    )


def _export_data(request, report_type):
    if report_type == "dashboard":
        expense_total = _expense_totals(Expense.objects.all())
        income_total = _income_totals(Income.objects.all())
        return "Reports dashboard", [
            ["Metric", "Amount"],
            ["Total expenses", expense_total],
            ["Total income", income_total],
            ["Balance", income_total - expense_total],
        ]

    if report_type == "expenses":
        form = ExpenseFilterForm(request.GET)
        if not form.is_valid():
            return None, None
        expenses = _filtered_expenses(form)
        rows = [["Date", "Description", "Category", "Amount"]]
        rows.extend(
            [expense.date, expense.description, expense.category, expense.amount]
            for expense in expenses
        )
        rows.append(["", "", "Total", _expense_totals(expenses)])
        return "All expenses report", rows

    if report_type == "monthly":
        form = MonthYearForm(request.GET)
        if not form.is_valid():
            return None, None
        month = form.cleaned_data["month"]
        year = form.cleaned_data["year"]
        _, _, expense_total, income_total = _month_data(month, year)
        return f"{month_name[month]} {year} report", [
            ["Item", "Amount"],
            ["Total income", income_total],
            ["Total expenses", expense_total],
            ["Balance", income_total - expense_total],
        ]

    if report_type == "category":
        form = CategoryReportForm(request.GET)
        if not form.is_valid() or not form.cleaned_data["category"]:
            return None, None
        category = form.cleaned_data["category"]
        expenses = Expense.objects.filter(category=category)
        rows = [["Date", "Description", "Category", "Amount"]]
        rows.extend(
            [expense.date, expense.description, expense.category, expense.amount]
            for expense in expenses
        )
        rows.append(["", "", "Total", _expense_totals(expenses)])
        return f"{category} category report", rows

    return None, None


def download_report(request, report_type, file_format):
    if file_format not in {"pdf", "xlsx"}:
        return HttpResponseBadRequest("Unsupported report format.")
    title, rows = _export_data(request, report_type)
    if rows is None:
        return HttpResponseBadRequest("Please provide valid report filters.")

    if file_format == "pdf":
        content = make_pdf(title, rows)
        content_type = "application/pdf"
    else:
        content = make_xlsx(rows)
        content_type = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    response = HttpResponse(content, content_type=content_type)
    response["Content-Disposition"] = (
        f'attachment; filename="{report_type}-report.{file_format}"'
    )
    return response


