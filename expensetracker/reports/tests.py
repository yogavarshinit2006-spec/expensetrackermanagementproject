from datetime import date
from decimal import Decimal
from io import BytesIO
from xml.etree import ElementTree
from zipfile import ZipFile

from django.test import TestCase
from django.urls import reverse

from .models import Expense, Income


class ReportsViewsTests(TestCase):
    def setUp(self):
        self.expense = Expense.objects.create(
            description="Weekly groceries",
            category="Food",
            amount=Decimal("45.50"),
            date=date(2026, 4, 12),
        )
        Expense.objects.create(
            description="Bus pass",
            category="Travel",
            amount=Decimal("20.00"),
            date=date(2026, 4, 15),
        )
        Expense.objects.create(
            description="Annual groceries",
            category="Food",
            amount=Decimal("80.00"),
            date=date(2025, 4, 12),
        )
        Income.objects.create(
            description="Salary",
            amount=Decimal("500.00"),
            date=date(2026, 4, 1),
        )

    def test_dashboard_shows_financial_totals(self):
        response = self.client.get(reverse("reports:dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["expense_total"], Decimal("145.50"))
        self.assertEqual(response.context["income_total"], Decimal("500.00"))
        self.assertEqual(response.context["balance"], Decimal("354.50"))

    def test_expense_filters_apply_all_selected_criteria(self):
        response = self.client.get(
            reverse("reports:expenses"),
            {
                "start_date": "2026-04-01",
                "end_date": "2026-04-30",
                "category": "Food",
                "search": "weekly",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["expenses"]), [self.expense])
        self.assertEqual(response.context["total"], Decimal("45.50"))

    def test_expense_report_lists_all_records_without_filters(self):
        response = self.client.get(reverse("reports:expenses"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["expenses"]), 3)

    def test_expense_filter_rejects_reversed_date_range(self):
        response = self.client.get(
            reverse("reports:expenses"),
            {"start_date": "2026-04-30", "end_date": "2026-04-01"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["form"].is_valid())
        self.assertEqual(len(response.context["expenses"]), 0)

    def test_monthly_report_uses_selected_calendar_month(self):
        response = self.client.get(
            reverse("reports:monthly"), {"month": "4", "year": "2026"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["expense_total"], Decimal("65.50"))
        self.assertEqual(response.context["income_total"], Decimal("500.00"))
        self.assertEqual(response.context["balance"], Decimal("434.50"))

    def test_category_report_shows_category_total(self):
        response = self.client.get(
            reverse("reports:categories"), {"category": "Food"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total"], Decimal("125.50"))
        self.assertEqual(len(response.context["expenses"]), 2)

    def test_pdf_and_excel_downloads_are_valid_responses(self):
        pdf = self.client.get(
            reverse(
                "reports:download",
                kwargs={"report_type": "expenses", "file_format": "pdf"},
            )
        )
        excel = self.client.get(
            reverse(
                "reports:download",
                kwargs={"report_type": "expenses", "file_format": "xlsx"},
            )
        )

        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF-1.4"))
        self.assertTrue(pdf.content.endswith(b"%%EOF"))
        self.assertEqual(excel.status_code, 200)
        self.assertIn("spreadsheetml", excel["Content-Type"])
        with ZipFile(BytesIO(excel.content)) as workbook:
            self.assertIn("xl/worksheets/sheet1.xml", workbook.namelist())
            for name in workbook.namelist():
                if name.endswith(".xml") or name.endswith(".rels"):
                    ElementTree.fromstring(workbook.read(name))
            self.assertIn(
                "Weekly groceries",
                workbook.read("xl/worksheets/sheet1.xml").decode(),
            )

    def test_download_rejects_invalid_report_filters(self):
        response = self.client.get(
            reverse(
                "reports:download",
                kwargs={"report_type": "monthly", "file_format": "pdf"},
            ),
            {"month": "99", "year": "2026"},
        )

        self.assertEqual(response.status_code, 400)
