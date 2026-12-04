from datetime import date

from django import forms

from .models import Expense


class ExpenseFilterForm(forms.Form):
    start_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}),
        label="From",
    )
    end_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}),
        label="To",
    )
    category = forms.ChoiceField(
        required=False,
        choices=[("", "All categories")],
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    search = forms.CharField(
        required=False,
        max_length=200,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Search description",
            }
        ),
        label="Description",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        categories = (
            Expense.objects.order_by("category")
            .values_list("category", flat=True)
            .distinct()
        )
        self.fields["category"].choices = [("", "All categories")] + [
            (category, category) for category in categories
        ]

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get("start_date")
        end_date = cleaned_data.get("end_date")
        if start_date and end_date and start_date > end_date:
            raise forms.ValidationError("The start date must be on or before the end date.")
        return cleaned_data


class MonthYearForm(forms.Form):
    month = forms.TypedChoiceField(
        choices=[(month, date(2000, month, 1).strftime("%B")) for month in range(1, 13)],
        coerce=int,
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Month",
    )
    year = forms.TypedChoiceField(
        choices=[],
        coerce=int,
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Year",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        current_year = date.today().year
        self.fields["year"].choices = [
            (year, year) for year in range(current_year - 10, current_year + 2)
        ]
        if not self.is_bound:
            self.initial.setdefault("month", date.today().month)
            self.initial.setdefault("year", current_year)


class CategoryReportForm(forms.Form):
    category = forms.ChoiceField(
        required=False,
        choices=[],
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Expense category",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        categories = (
            Expense.objects.order_by("category")
            .values_list("category", flat=True)
            .distinct()
        )
        self.fields["category"].choices = [("", "Choose a category")] + [
            (category, category) for category in categories
        ]
