"""Collection Transformer compatible overlays on the immutable source workbook."""
from copy import copy, deepcopy
from dataclasses import replace
from pathlib import Path
import os
import textwrap
import uuid

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from .spreadsheet_source import SourceLayout, iter_source_rows, normalize_header


OUTPUT_FIELDS = {
    "Claim ID / TRN": "claim_id", "Billed Amount": "total_charges",
    "Paid amount": "paid_amount", "Claim status": "claim_status",
    "Denial Reason": "denial_reason", "Last Action Taken": "last_action_taken",
    "Finalized Date": "finalized_date", "Payment/Check Number": "check_number",
    "Payment/Check Date": "check_date", "Recheck": "recheck",
}
TRACKING = {"Last Action Taken", "Recheck"}


def recheck_disabled(value):
    return str(value).strip().casefold() in {"no", "n", "false", "0"}


def apply_ct_output_styling(ws, header_row=1, last_row=None):
    last_row = last_row or ws.max_row
    ws.sheet_view.showGridLines = True
    # Match Excel's Align Left + Middle Align throughout the output, including
    # source columns, metadata, headers and the generated Summary sheet.
    for row in ws.iter_rows(min_row=header_row, max_row=last_row):
        for cell in row:
            alignment = copy(cell.alignment)
            alignment.horizontal = "left"
            alignment.vertical = "center"
            cell.alignment = alignment
    minimum_widths = {"Claim ID / TRN": 16, "Billed Amount": 14, "Paid amount": 14,
                      "Claim status": 14, "Denial Reason": 20, "Last Action Taken": 20,
                      "Finalized Date": 14, "Payment/Check Number": 16,
                      "Payment/Check Date": 14, "Recheck": 12}
    columns = []
    for cells in ws.iter_cols(min_row=header_row, max_row=last_row):
        name = cells[0].value
        if normalize_header(name) in {"lat", "lastactiontaken", "lastaction"}:
            name = "Last Action Taken"
        elif normalize_header(name) == "recheck":
            name = "Recheck"
        if name in OUTPUT_FIELDS:
            columns.append((name, cells))
    if not columns:
        return
    ws.row_dimensions[header_row].height = 26
    for row in range(header_row + 1, last_row + 1):
        ws.row_dimensions[row].height = 20
    edge = Side(style="thin", color="D3D3D3")
    border = Border(left=edge, right=edge, top=edge, bottom=edge)
    for header in ws[header_row]:
        header.fill = PatternFill("solid", fgColor="D9E1F2")
        font = copy(header.font)
        font.color = "000000"
        header.font = font
    for name, cells in columns:
        header = cells[0]
        header.font = Font(name="Calibri", size=11, bold=True, color="000000")
        header.fill = PatternFill("solid", fgColor="D9E1F2")
        header.border = border
        header.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        for cell in cells[1:]:
            cell.font = Font(name="Calibri", size=11)
            cell.border = border
            text = str(cell.value) if cell.value is not None else ""
            multiline = "\n" in text
            if name in {"Billed Amount", "Paid amount"}:
                wrap = multiline
            elif name in {"Finalized Date", "Payment/Check Date"}:
                wrap = multiline
            elif name == "Recheck":
                wrap = False
            elif name == "Claim status":
                wrap = multiline or len(text) > 25
            else:
                wrap = multiline or len(text) > 20
            cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=wrap)
        length = max(len(str(cell.value)) if cell.value is not None else 0 for cell in cells)
        ws.column_dimensions[header.column_letter].width = min(50, max(minimum_widths[name], length + 3))


def _set_recheck_validation(ws, column, header_row, last_row):
    letter = get_column_letter(column)
    # Keep unrelated validations, including multi-column ranges, intact.
    for validation in list(ws.data_validations.dataValidation):
        ranges = []
        for area in validation.ranges:
            if area.min_col <= column <= area.max_col:
                for left, right in ((area.min_col, column - 1),
                                    (column + 1, area.max_col)):
                    if left <= right:
                        ranges.append(f"{get_column_letter(left)}{area.min_row}:{get_column_letter(right)}{area.max_row}")
            else:
                ranges.append(str(area))
        if ranges:
            validation.sqref = " ".join(ranges)
        else:
            ws.data_validations.dataValidation.remove(validation)
    validation = DataValidation(type="list", formula1='"YES,NO"', allow_blank=True,
                                showDropDown=False)
    ws.add_data_validation(validation)
    validation.add(f"{letter}{header_row + 1}:{letter}{last_row}")


def fit_claims_output_layout(ws):
    """Size the generated Claims view for wrapped descriptions and grouped claims."""
    description_headers = {"Denial Reason", "Current Reason for Non - Payment",
                           "Note(s)/ Follow Up", "Last Action Taken", "LastError"}
    for cells in ws.iter_cols():
        header = cells[0]
        longest = max((len(line) for cell in cells
                       for line in str(cell.value or "").splitlines()), default=0)
        if header.value in description_headers:
            minimum, maximum = 36, 72
        elif header.value == "PatientName":
            minimum, maximum = 24, 36
        elif header.value in {"Claim status", "Pay. Status"}:
            minimum, maximum = 20, 32
        else:
            minimum, maximum = 14, 36
        ws.column_dimensions[header.column_letter].width = min(maximum, max(minimum, longest + 3))
        for cell in cells:
            alignment = copy(cell.alignment)
            alignment.wrap_text = True
            alignment.horizontal = "left"
            alignment.vertical = "center"
            cell.alignment = alignment

    for row in ws.iter_rows():
        height = 30 if row[0].row == 1 else 20
        for cell in row:
            width = ws.column_dimensions[cell.column_letter].width
            # Leave room for font variation and Excel's cell padding.
            usable = max(4, int((width - 2) * 0.9))
            lines = sum(max(1, len(textwrap.wrap(line, width=usable)))
                        for line in str(cell.value if cell.value is not None else "").split("\n"))
            line_height = max(16, (cell.font.sz or 11) * 1.45)
            height = max(height, lines * line_height + 6)
        ws.row_dimensions[row[0].row].height = min(409.5, height)


def _copy_report_sheet(source, workbook):
    # These supplemental sheets are generated by our own writer (no drawings).
    name = source.title
    if name in workbook.sheetnames:
        name = f"Checker {name}"
    target = workbook.create_sheet(name)
    for row in source:
        for cell in row:
            new = target.cell(cell.row, cell.column, cell.value)
            new.data_type = cell.data_type
            for attribute in ("font", "fill", "border", "alignment", "protection", "number_format"):
                setattr(new, attribute, copy(getattr(cell, attribute)))
    for key, dimension in source.column_dimensions.items():
        target.column_dimensions[key] = copy(dimension)
        target.column_dimensions[key].parent = target
        for attribute in ("font", "fill", "border", "alignment", "protection", "number_format"):
            setattr(target.column_dimensions[key], attribute, copy(getattr(dimension, attribute)))
    for key, dimension in source.row_dimensions.items():
        target.row_dimensions[key] = copy(dimension)
        target.row_dimensions[key].parent = target
        for attribute in ("font", "fill", "border", "alignment", "protection", "number_format"):
            setattr(target.row_dimensions[key], attribute, copy(getattr(dimension, attribute)))
    target.sheet_view.showGridLines = source.sheet_view.showGridLines
    target.freeze_panes = source.freeze_panes
    target.auto_filter = deepcopy(source.auto_filter)
    target.conditional_formatting = deepcopy(source.conditional_formatting)
    target.sheet_state = source.sheet_state
    target.print_title_rows = source.print_title_rows
    target.page_setup = copy(source.page_setup)
    return target


def generate_preserved_report(*, store, run, spec, statistics, detail_writer):
    from .reporting import ReportError, _group_detail_records, _parse_currency, _parse_date
    output = Path(run.output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex
    temp = output.with_name(f".{output.stem}.{token}.tmp.xlsx")
    details_path = output.with_name(f".{output.stem}.{token}.details.xlsx")
    workbook = details = None
    try:
        headers = tuple(store.headers(run.id))
        if run.source_ext == ".xlsx":
            workbook = load_workbook(run.snapshot_path, data_only=False)
            ws = workbook[run.sheet_name]
        else:
            from .spreadsheet_source import _csv_settings
            encoding, delimiter = _csv_settings(Path(run.snapshot_path))
            workbook = Workbook()
            ws = workbook.active
            ws.title = run.sheet_name
            ws.append(headers)
            layout = SourceLayout(run.source_ext, run.sheet_name, run.header_row,
                                  run.first_col, headers, encoding, delimiter)
            for _, values in iter_source_rows(run.snapshot_path, layout):
                ws.append(values)
                for cell in ws[ws.max_row]:
                    if isinstance(cell.value, str):
                        cell.data_type = "s"
        positions = {}
        # Exact casing is essential: raw Paid Amount and Claim Status are separate.
        for name in OUTPUT_FIELDS:
            matches = [c.column for c in ws[run.header_row] if c.value == name]
            if name == "Last Action Taken" and not matches:
                matches = [c.column for c in ws[run.header_row]
                           if normalize_header(c.value) in {"lat", "lastactiontaken", "lastaction"}]
            if name == "Recheck" and not matches:
                matches = [c.column for c in ws[run.header_row] if normalize_header(c.value) == "recheck"]
            if not matches:
                index = ws.max_column + 1
                ws.cell(run.header_row, index, name)
                matches = [index]
            positions[name] = matches[0]
        metadata_positions = {}
        for name, key in spec.metadata_columns.items():
            column = next((c.column for c in ws[run.header_row] if c.value == name), None)
            if column is None:
                column = ws.max_column + 1
                ws.cell(run.header_row, column, name)
            metadata_positions[name] = (column, key)
        for persisted in store.iter_rows(run.id):
            row = persisted.source_row
            if recheck_disabled(ws.cell(row, positions["Recheck"]).value):
                continue
            result = persisted.result
            for name, (column, key) in metadata_positions.items():
                cell = ws.cell(row, column)
                # Existing input identity is evidence, never silently overwritten.
                if key != "identity_review" and cell.value is not None and str(cell.value).strip():
                    continue
                value = result.get(key, "")
                if key == "identity_review" and not value:
                    missing = [label for label, (index, field) in metadata_positions.items()
                               if field != "identity_review" and not str(ws.cell(row, index).value or "").strip()]
                    if missing:
                        value = "Missing metadata: " + ", ".join(missing) + ". Review the file/portal identity."
                if isinstance(value, str):
                    cell.value = value or None
                    cell.data_type = "s"
                    cell.number_format = "@"
            records = result.get(spec.result_sheets[0].result_key, []) if spec.result_sheets else []
            if records:
                values = _group_detail_records(records, spec.result_sheets[0])
            elif result.get("claim_status") == "Not Found":
                values = {"claim_status": "Claim Not Found"}
                # Clear stale portal values after a completed search.
                values.update({key: None for name, key in OUTPUT_FIELDS.items()
                               if name not in TRACKING and key != "claim_status"})
            else:
                continue
            for name, key in OUTPUT_FIELDS.items():
                if name in TRACKING or key not in values:
                    continue
                value = values[key]
                if name in {"Billed Amount", "Paid amount"}:
                    value = _parse_currency(value)
                elif name in {"Finalized Date", "Payment/Check Date"}:
                    value = _parse_date(value)
                cell = ws.cell(row, positions[name])
                cell.value = value
                if isinstance(value, str):
                    cell.data_type = "s"
                cell.number_format = ('"$"#,##0.00' if name in {"Billed Amount", "Paid amount"}
                                      else "mm/dd/yyyy" if name in {"Finalized Date", "Payment/Check Date"}
                                      else "@")
        last_row = max(ws.max_row, run.header_row + run.row_count)
        if last_row > run.header_row:
            _set_recheck_validation(ws, positions["Recheck"], run.header_row, last_row)
        apply_ct_output_styling(ws, run.header_row, last_row)
        # Retain the existing multi-claim review and run-summary views as supplements.
        detail_writer(store=store, run=replace(run, output_path=str(details_path)),
                      spec=replace(spec, preserve_source_workbook=False), statistics=statistics)
        details = load_workbook(details_path)
        if not spec.include_source_sheets:
            for sheet in list(workbook):
                workbook.remove(sheet)
        review_names = {sheet.name for sheet in spec.result_sheets} | {"Summary"}
        for sheet in details:
            if not spec.include_source_sheets and sheet.title not in review_names:
                continue
            copied = _copy_report_sheet(sheet, workbook)
            apply_ct_output_styling(copied)
            if not spec.include_source_sheets and sheet.title != "Summary":
                fit_claims_output_layout(copied)
            recheck_column = next((c.column for c in copied[1]
                                   if normalize_header(c.value) == "recheck"), None)
            if recheck_column and copied.max_row > 1:
                _set_recheck_validation(copied, recheck_column, 1, copied.max_row)
        if spec.include_source_sheets:
            workbook.active = workbook.sheetnames.index(ws.title)
            ws.sheet_state = "visible"
        else:
            primary = next((sheet.name for sheet in spec.result_sheets if sheet.primary), "Summary")
            workbook.active = workbook.sheetnames.index(primary)
        with temp.open("wb") as handle:
            workbook.save(handle)
        workbook.close()
        workbook = None
        try:
            os.replace(temp, output)
        except PermissionError:
            if not spec.save_copy_if_locked:
                raise
            output = output.with_name(f"{output.stem} - Updated {token[:8]}.xlsx")
            os.replace(temp, output)
        return output
    except OSError as exc:
        raise ReportError(f"Could not save report: {exc}") from exc
    finally:
        if workbook is not None:
            workbook.close()
        if details is not None:
            details.close()
        for path in (temp, details_path):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
