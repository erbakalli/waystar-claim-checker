"""Waystar-specific interpretation of the Multi-EMR master standard."""
from pathlib import Path
import sys
from decimal import Decimal
import tempfile
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT / "src", ROOT.parent / "Kantime-engine-main" / "src"):
    sys.path.insert(0, str(folder))

from openpyxl import Workbook, load_workbook
from openpyxl.styles import PatternFill
from kantime_engine import RowResult, RowDisposition
from kantime_engine.ct_reporting import apply_ct_output_styling, fit_claims_output_layout
from kantime_engine.paths import ApplicationPaths
from kantime_engine.workbook import WorkbookSession
from waystar_claim_checker.application import create_application, claim_output, not_found_output
from waystar_claim_checker.claims import identifier, money, service_date


class StandardAlignmentTests(unittest.TestCase):
    def test_claims_layout_expands_long_reasons_and_keeps_short_rows_compact(self):
        book = Workbook()
        ws = book.active
        ws.append(["PatientName", "Denial Reason", "Paid amount", "Current Reason for Non - Payment"])
        reason = "1. " + "Documentation required for the billed services. " * 8
        reason += "\n2. " + "Provider information needs correction. " * 5
        ws.append(["Synthetic patient", reason, "1. $0.00\n2. $25.00", reason])
        ws.append(["Short name", "Approved", 25, "Approved"])
        apply_ct_output_styling(ws)
        fit_claims_output_layout(ws)
        self.assertEqual(ws["B2"].value, reason)
        self.assertGreater(ws.column_dimensions["B"].width, 50)
        self.assertLessEqual(ws.column_dimensions["B"].width, 72)
        self.assertGreater(ws.row_dimensions[2].height, 150)
        self.assertEqual(ws.row_dimensions[3].height, 22)
        self.assertTrue(ws["B2"].alignment.wrap_text)
        self.assertEqual(ws["B2"].alignment.vertical, "center")
        self.assertTrue(ws["D2"].alignment.wrap_text)
        self.assertEqual(ws["C2"].value, "1. $0.00\n2. $25.00")
        book.close()

    def test_exact_sample_widths_and_multiline_alignment_preserve_historical_cells(self):
        book = Workbook()
        ws = book.active
        ws.append(["Paid Amount", "Claim Status", "Paid amount", "Claim status", "Denial Reason", "LAT", "Recheck"])
        ws.append([12, "Agency Open", "1. $0.00\n2. $10.00", "1. Paid\n2. Pending", "Short", "History", "No"])
        ws["A2"].fill = PatternFill("solid", fgColor="FF00FF")
        apply_ct_output_styling(ws)
        self.assertEqual(ws.column_dimensions["E"].width, 20)
        self.assertEqual(ws.column_dimensions["F"].width, 20)
        self.assertEqual(ws["D2"].alignment.horizontal, "left")
        self.assertEqual(ws["D2"].alignment.vertical, "center")
        self.assertEqual(ws["C2"].alignment.horizontal, "left")
        self.assertEqual(ws["C2"].alignment.vertical, "center")
        for row in ws:
            for cell in row:
                self.assertEqual(cell.alignment.horizontal, "left")
                self.assertEqual(cell.alignment.vertical, "center")
        self.assertEqual(ws["A2"].value, 12)
        self.assertEqual(ws["A2"].fill.fgColor.rgb, "00FF00FF")
        self.assertEqual(ws["B2"].value, "Agency Open")
        self.assertEqual(ws["F1"].value, "LAT")
        self.assertEqual(ws["F2"].value, "History")
        self.assertEqual(ws["G2"].value, "No")
        book.close()

    def test_paid_reason_is_kept_and_only_known_zero_payment_gets_placeholder(self):
        fields = dict(patient_full_name="Synthetic patient", status="Paid", from_date=None, to_date=None, billed=Decimal(100), paid=Decimal(100),
                      invoice="INV", dcn="DCN", received_date=None, primary_reason="Approved for payment",
                      paid_date=None, beneficiary_id="TEST", check_number="", check_date=None, notes="")
        paid = claim_output(SimpleNamespace(**fields))
        self.assertEqual(paid["denial_reason"], "Approved for payment")
        fields["paid"] = Decimal(0)
        self.assertEqual(claim_output(SimpleNamespace(**fields))["check_number"], "--")
        fields["paid"] = None
        self.assertEqual(claim_output(SimpleNamespace(**fields))["check_number"], "")
        self.assertIsNone(claim_output(SimpleNamespace(**fields))["check_date"])

    def test_returned_and_rejected_claims_fill_only_missing_monetary_values(self):
        fields = dict(patient_full_name="Synthetic patient", from_date=None, to_date=None,
                      billed=None, paid=None, invoice="INV", dcn="DCN", received_date=None,
                      primary_reason="Needs correction", paid_date=None, beneficiary_id="TEST",
                      check_number="", check_date=None, notes="")
        currency_keys = ("visit_supply_expense", "amount", "source_paid_amount", "adjustment",
                         "balance", "total_charges", "paid_amount")
        for status in ("Return to Provider", "Rejected", "  REJECTED  "):
            with self.subTest(status=status):
                output = claim_output(SimpleNamespace(status=status, **fields))
                self.assertTrue(all(output[key] == 0 for key in currency_keys))
                self.assertIsNone(output["check_date"])
                self.assertEqual(output["check_number"], "")
                existing = dict(fields, billed=Decimal("100"), paid=Decimal("25"))
                output = claim_output(SimpleNamespace(status=status, **existing), Decimal("150"))
                self.assertEqual(output["amount"], Decimal("150"))
                self.assertEqual(output["total_charges"], Decimal("100"))
                self.assertEqual(output["paid_amount"], Decimal("25"))
                self.assertEqual(output["balance"], Decimal("75"))
        for status in ("Paid", "Pending", "Denied", "Not Found"):
            with self.subTest(status=status):
                output = claim_output(SimpleNamespace(status=status, **fields))
                self.assertTrue(all(output[key] is None for key in currency_keys))

    def test_missing_sentinels_are_not_claim_identifiers_or_zero_payments(self):
        for value in (None, "null", " NaN ", "NaT", "none", float("nan")):
            with self.subTest(value=value):
                self.assertEqual(identifier(value), "")
                self.assertIsNone(money(value))
                self.assertIsNone(service_date(value))
        self.assertEqual(money(0), Decimal(0))

    def test_not_found_supports_standard_aliases_and_first_normalized_header(self):
        source = {"Client Name": "First patient", "Client_Name": "Second patient",
                  "Invoice #": "0001", "Total Billed": 100, "Member ID": "TEST",
                  "DOS": "31/01/2026"}
        values = not_found_output(source, {"claim_status": "Not Found"})
        self.assertEqual(values["patient_full_name"], "First patient")
        self.assertEqual(values["pcn"], "0001")
        self.assertEqual(values["amount"], 100)
        self.assertEqual(values["alt_patient_id"], "TEST")
        self.assertEqual(values["visit_date"], "01/31/2026")

    def test_export_contains_only_claims_and_summary_and_preserves_source_file(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temp:
            root = Path(temp)
            source = root / "synthetic.xlsx"
            book = Workbook()
            ws = book.active
            ws.title = "NGS"
            headers = ["Invoice #", "Client Name", "Client Name", "Total Billed", "Member ID"]
            ws.append(headers)
            ws.append(["0001", "First patient", "Second patient", 100, "TEST"])
            reference = book.create_sheet("Reference")
            reference["A1"] = "Keep unrelated sheet"
            reference.sheet_view.showGridLines = False
            reference["A1"].fill = PatternFill("solid", fgColor="FF00FF")
            book.save(source)
            book.close()
            original = source.read_bytes()
            app = create_application()
            session = WorkbookSession(app.automation.spec.workbook, app.automation.spec.variants[0],
                plugin_id=app.spec.id, output_policy=app.spec.output,
                app_paths=ApplicationPaths("standard-test", "standard-test", root / "state"))
            try:
                session.prepare(str(source))
                batch, _ = session.begin_batch(1)
                reason = "Missing documentation for the billed services. " * 20
                session.commit(session.claim_next(batch), RowResult(RowDisposition.RESOLVED,
                    values={"claim_rows": [{"patient_full_name": "First patient", "pcn": "0001",
                            "claim_status": "Rejected", "denial_reason": reason,
                            "total_charges": 0, "paid_amount": 0}]}))
                report = load_workbook(session.export_report())
                try:
                    self.assertEqual(report.sheetnames, ["Claims", "Summary"])
                    self.assertEqual(report.active.title, "Claims")
                    for sheet in report:
                        for row in sheet:
                            for cell in row:
                                if cell.value is not None:
                                    self.assertEqual(cell.alignment.horizontal, "left")
                                    self.assertEqual(cell.alignment.vertical, "center")
                    claims = report["Claims"]
                    columns = {c.value: c.column for c in claims[1]}
                    self.assertEqual(claims.cell(2, columns["PatientName"]).value, "First patient")
                    self.assertEqual(claims.cell(2, columns["InvoiceNumber"]).value, "0001")
                    self.assertEqual(claims.cell(2, columns["Denial Reason"]).value, reason)
                    self.assertEqual(claims.cell(1, columns["Denial Reason"]).fill.fgColor.rgb, "00D9E1F2")
                    self.assertTrue(all(cell.fill.fgColor.rgb == "00D9E1F2" for cell in claims[1]))
                    self.assertGreaterEqual(claims.row_dimensions[1].height, 30)
                    self.assertGreater(claims.row_dimensions[2].height, 150)
                    self.assertTrue(claims.sheet_view.showGridLines)
                    self.assertTrue(any(v.formula1 == '"YES,NO"' for v in claims.data_validations.dataValidation))
                    self.assertTrue(report["Summary"].sheet_view.showGridLines)
                finally:
                    report.close()
                self.assertEqual(source.read_bytes(), original)
            finally:
                session.close()
