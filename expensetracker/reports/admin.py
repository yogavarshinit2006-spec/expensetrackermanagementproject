from django.contrib import admin

from .models import Expense, Income


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("date", "description", "category", "amount")
    list_filter = ("category", "date")
    search_fields = ("description", "category")
    date_hierarchy = "date"


@admin.register(Income)
class IncomeAdmin(admin.ModelAdmin):
    list_display = ("date", "description", "amount")
    search_fields = ("description",)
    date_hierarchy = "date"
