"""Small dependency-free helpers for creating Excel and PDF downloads."""

from decimal import Decimal
from io import BytesIO
from textwrap import wrap
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZipFile


def _column_name(number):
    """Convert a one-based column number to an Excel column name."""
    name = ""
    while number:
        number, remainder = divmod(number - 1, 26)
        name = chr(65 + remainder) + name
    return name


def make_xlsx(rows):
    """Create a basic, valid XLSX workbook with one worksheet."""
    namespace = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    ElementTree.register_namespace("", namespace)
    worksheet = ElementTree.Element(f"{{{namespace}}}worksheet")
    sheet_data = ElementTree.SubElement(worksheet, f"{{{namespace}}}sheetData")

    for row_number, values in enumerate(rows, start=1):
        row_element = ElementTree.SubElement(
            sheet_data, f"{{{namespace}}}row", {"r": str(row_number)}
        )
        for column_number, value in enumerate(values, start=1):
            cell = ElementTree.SubElement(
                row_element,
                f"{{{namespace}}}c",
                {"r": f"{_column_name(column_number)}{row_number}"},
            )
            if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
                ElementTree.SubElement(cell, f"{{{namespace}}}v").text = str(value)
            else:
                cell.set("t", "inlineStr")
                inline_string = ElementTree.SubElement(
                    cell, f"{{{namespace}}}is"
                )
                ElementTree.SubElement(
                    inline_string, f"{{{namespace}}}t"
                ).text = str(value)

    files = {
        "[Content_Types].xml": (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '</Types>'
        ),
        "_rels/.rels": (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>'
        ),
        "xl/workbook.xml": (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="Report" sheetId="1" r:id="rId1"/></sheets></workbook>'
        ),
        "xl/_rels/workbook.xml.rels": (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '</Relationships>'
        ),
        "xl/worksheets/sheet1.xml": ElementTree.tostring(
            worksheet, encoding="utf-8", xml_declaration=True
        ),
    }

    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as workbook:
        for path, content in files.items():
            workbook.writestr(path, content)
    return output.getvalue()


def make_pdf(title, rows):
    """Create a simple multi-page PDF report using the built-in Helvetica font."""
    lines = [title, ""]
    for row in rows:
        line = " | ".join(str(value) for value in row)
        lines.extend(wrap(line, width=92) or [""])

    pages = [lines[index : index + 44] for index in range(0, len(lines), 44)] or [[]]
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    page_ids = []
    for page_lines in pages:
        page_id = len(objects) + 1
        stream_id = page_id + 1
        page_ids.append(page_id)
        commands = ["BT", "/F1 10 Tf", "50 790 Td"]
        for line in page_lines:
            safe_line = line.encode("latin-1", "replace").decode("latin-1")
            safe_line = safe_line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            commands.extend([f"({safe_line}) Tj", "0 -16 Td"])
        commands.append("ET")
        stream = "\n".join(commands).encode("latin-1")
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {stream_id} 0 R >>".encode()
        )
        objects.append(
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n"
            + stream + b"\nendstream"
        )

    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode()

    output = BytesIO()
    output.write(b"%PDF-1.4\n")
    offsets = [0]
    for object_number, content in enumerate(objects, start=1):
        offsets.append(output.tell())
        output.write(f"{object_number} 0 obj\n".encode())
        output.write(content)
        output.write(b"\nendobj\n")
    xref_offset = output.tell()
    output.write(f"xref\n0 {len(objects) + 1}\n".encode())
    output.write(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.write(f"{offset:010d} 00000 n \n".encode())
    output.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF".encode()
    )
    return output.getvalue()
