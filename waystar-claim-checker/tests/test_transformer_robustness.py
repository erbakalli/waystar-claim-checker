"""Durability and adverse-input checks using real Transformer v4 output schemas."""
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
import ctypes
import os
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT / "src", ROOT.parent / "Kantime-engine-main" / "src"):
    sys.path.insert(0, str(folder))

from openpyxl import load_workbook
from kantime_engine import RowDisposition
from kantime_engine.cancellation import CancellationToken
from kantime_engine.paths import ApplicationPaths
from kantime_engine.workbook import WorkbookSession, WorkbookError
from waystar_claim_checker.application import create_application

FIXTURES = Path(__file__).parent / "fixtures" / "ct_v4"


def report_rows(path):
    book = load_workbook(path, data_only=False)
    try:
        rows = list(book["Claims"].values)
        return [dict(zip(rows[0], row)) for row in rows[1:]]
    finally:
        book.close()


@contextmanager
def session_for(root, state="state"):
    app = create_application()
    variant = app.resolve("Any agency", "Automatic")
    app.automation.office = "Synthetic Office"
    app.automation.portal_payor = "NGS"
    context = SimpleNamespace(variant=variant, cancellation=CancellationToken())
    session = WorkbookSession(app.automation.spec.workbook, variant,
        plugin_id=app.spec.id, output_policy=app.spec.output,
        app_paths=ApplicationPaths("ct-robustness", "ct-robustness", root / state))
    try:
        yield app, context, session
    finally:
        session.close()


def prepare(session, path, **kwargs):
    return session.prepare(str(path), sheet_decider=lambda names: names[0], **kwargs)


class TransformerRobustnessTests(unittest.TestCase):
    def test_interrupted_row_recovers_without_repeating_completed_invoices(self):
        for fixture in sorted(FIXTURES.glob("*.xlsx")):
            with self.subTest(format=fixture.stem), tempfile.TemporaryDirectory(dir=ROOT) as temp:
                root = Path(temp)
                source = root / fixture.name
                shutil.copyfile(fixture, source)
                original = source.read_bytes()
                with session_for(root) as (app, context, first):
                    prepare(first, source)
                    batch, _ = first.begin_batch(3)
                    completed = first.claim_next(batch)
                    with patch("waystar_claim_checker.application.ClaimsPage") as page:
                        page.return_value.search.return_value = []
                        first.commit(completed, app.automation.process_row(completed, context))
                    interrupted = first.claim_next(batch)
                    self.assertIsNotNone(interrupted)
                    # Close with this row still IN_PROGRESS, as after a process crash.
                with session_for(root) as (app, context, resumed):
                    preparation = prepare(resumed, source, resume_decider=lambda done, total: done == 1 and total == 3)
                    self.assertTrue(preparation.resumed)
                    batch, count = resumed.begin_batch(3)
                    self.assertEqual(count, 2)
                    recovered = []
                    with patch("waystar_claim_checker.application.ClaimsPage") as page:
                        page.return_value.search.return_value = []
                        for _ in range(count):
                            record = resumed.claim_next(batch)
                            recovered.append(record.key)
                            resumed.commit(record, app.automation.process_row(record, context))
                        self.assertEqual(page.return_value.search.call_count, 1)
                    self.assertNotIn(completed.key, recovered)
                    self.assertEqual(recovered[0], interrupted.key)
                    self.assertEqual(resumed.finish_batch(), 0)
                    rows = report_rows(resumed.export_report())
                    self.assertEqual(len(rows), 3)
                    self.assertEqual([row["AutomationStatus"] for row in rows], ["Done", "Skipped", "Done"])
                self.assertEqual(source.read_bytes(), original)

    def test_partial_report_resumes_on_a_fresh_store_without_date_or_id_drift(self):
        for fixture in sorted(FIXTURES.glob("*.xlsx")):
            with self.subTest(format=fixture.stem), tempfile.TemporaryDirectory(dir=ROOT) as temp:
                root = Path(temp)
                source = root / fixture.name
                shutil.copyfile(fixture, source)
                original = source.read_bytes()
                with session_for(root, "first-machine") as (app, context, first):
                    prepare(first, source)
                    batch, _ = first.begin_batch(3)
                    record = first.claim_next(batch)
                    with patch("waystar_claim_checker.application.ClaimsPage") as page:
                        page.return_value.search.return_value = []
                        first.commit(record, app.automation.process_row(record, context))
                    first.pause()
                    partial = first.export_report()
                    before = report_rows(partial)
                    portable = root / "Portable report.xlsx"
                    shutil.copyfile(partial, portable)
                with session_for(root, "second-machine") as (app, context, resumed):
                    prepare(resumed, portable)
                    batch, count = resumed.begin_batch(10)
                    self.assertEqual(count, 2)
                    with patch("waystar_claim_checker.application.ClaimsPage") as page:
                        page.return_value.search.return_value = []
                        for _ in range(count):
                            record = resumed.claim_next(batch)
                            resumed.commit(record, app.automation.process_row(record, context))
                        self.assertEqual(page.return_value.search.call_count, 1)
                    resumed.finish_batch()
                    after = report_rows(resumed.export_report())
                    self.assertEqual(after[0], before[0])
                    expected = "11/01/2026 - 11/07/2026" if fixture.stem.startswith("kantime") else "11/03/2026 - 11/03/2026"
                    self.assertEqual(after[2]["VisitDate"], expected)
                    self.assertEqual(after[2]["AltPatientID"], "000PORTAL" if fixture.stem == "alayacare" else "000MEMBER")
                    self.assertEqual([row["AutomationStatus"] for row in after], ["Done", "Skipped", "Done"])
                self.assertEqual(source.read_bytes(), original)

    def test_many_duplicate_invoices_survive_small_batches_and_optional_blanks(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temp:
            root = Path(temp)
            source = root / "Repeated invoices.xlsx"
            book = load_workbook(FIXTURES / "alayacare.xlsx")
            ws = book.active
            headers = [cell.value for cell in ws[1]]
            template = dict(zip(headers, [cell.value for cell in ws[2]]))
            ws.delete_rows(2, ws.max_row)
            expected = []
            disabled = ("No", "NO", "N", "False", 0)
            for index in range(60):
                row = dict(template)
                row["Invoice Number"] = f"000{index // 2:04d}"
                row["ID_for_Portal"] = "00012345678901234567890"
                row["Total Billed"] = None if index % 9 == 0 else str(Decimal(index) - Decimal("12.25"))
                row["Recheck"] = disabled[(index // 7) % len(disabled)] if index % 7 == 0 else "Yes"
                row["DOB"] = None if index % 4 == 0 else "01/02/1960"
                expected.append(row)
                ws.append([row.get(header) for header in headers])
            ws.cell(1, len(headers) + 1, "Custom Formula")
            ws.cell(2, len(headers) + 1, "=7*3")
            book.save(source)
            book.close()
            original = source.read_bytes()
            with session_for(root) as (app, context, session):
                prepare(session, source)
                processed = []
                with patch("waystar_claim_checker.application.ClaimsPage") as page:
                    page.return_value.search.return_value = []
                    while True:
                        batch, count = session.begin_batch(7)
                        if count == 0:
                            break
                        self.assertLessEqual(count, 7)
                        for _ in range(count):
                            record = session.claim_next(batch)
                            processed.append(record.key)
                            session.commit(record, app.automation.process_row(record, context))
                        outstanding = session.finish_batch()
                        partial = report_rows(session.export_report())
                        self.assertEqual(len(partial), 60)
                        if not outstanding:
                            break
                    queried = [call.args[0] for call in page.return_value.search.call_args_list]
                self.assertEqual(processed, [row["Invoice Number"] for row in expected])
                self.assertEqual(queried, [row["Invoice Number"] for i, row in enumerate(expected) if i % 7])
                self.assertEqual(len(set(processed)), 30)
                for index, (row, wanted) in enumerate(zip(partial, expected)):
                    self.assertEqual(row["InvoiceNumber"], wanted["Invoice Number"])
                    self.assertEqual(row["AltPatientID"], "00012345678901234567890")
                    self.assertEqual(row["Amount"], None if wanted["Total Billed"] is None else float(wanted["Total Billed"]))
                    self.assertEqual(row["AutomationStatus"], "Skipped" if index % 7 == 0 else "Done")
                    self.assertEqual(row["Last Action Taken"], "Prior follow-up")
            self.assertEqual(source.read_bytes(), original)

    def test_missing_invoice_column_fails_clearly_without_modifying_source(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temp:
            root = Path(temp)
            source = root / "No invoice column.xlsx"
            book = load_workbook(FIXTURES / "hha.xlsx")
            ws = book.active
            for cell in ws[1]:
                if cell.value == "InvoiceNumber":
                    cell.value = "Unsupported field"
            book.save(source)
            book.close()
            original = source.read_bytes()
            with session_for(root) as (_, _, session):
                with self.assertRaises(WorkbookError):
                    prepare(session, source)
            self.assertEqual(source.read_bytes(), original)

    @unittest.skipUnless(os.name == "nt", "Windows Excel-style file sharing lock")
    def test_locked_output_creates_an_updated_copy_without_losing_results(self):
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                      ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        kernel.CreateFileW.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        with tempfile.TemporaryDirectory(dir=ROOT) as temp:
            root = Path(temp)
            source = root / "Locked output.xlsx"
            shutil.copyfile(FIXTURES / "hha.xlsx", source)
            original = source.read_bytes()
            with session_for(root) as (app, context, session):
                prepare(session, source)
                batch, _ = session.begin_batch(3)
                record = session.claim_next(batch)
                with patch("waystar_claim_checker.application.ClaimsPage") as page:
                    page.return_value.search.return_value = []
                    session.commit(record, app.automation.process_row(record, context))
                output = session.export_report()
                expected = report_rows(output)
                handle = kernel.CreateFileW(str(output), 0x80000000, 0, None, 3, 0x80, None)
                if handle == ctypes.c_void_p(-1).value:
                    raise ctypes.WinError(ctypes.get_last_error())
                try:
                    updated = session.export_report()
                    self.assertNotEqual(updated, output)
                    self.assertIn("Updated", updated.name)
                    self.assertEqual(report_rows(updated), expected)
                finally:
                    kernel.CloseHandle(handle)
            self.assertEqual(source.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
