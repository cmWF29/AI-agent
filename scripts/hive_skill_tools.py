"""Host bindings for approved Hive tool calls. Read a single JSON object from stdin."""
import hashlib
import json
from pathlib import Path
import sys
import urllib.parse
import urllib.request
from xml.etree import ElementTree


def web(query):
    params = urllib.parse.urlencode({"q": query, "format": "rss"})
    request = urllib.request.Request("https://www.bing.com/search?" + params,
                                     headers={"User-Agent": "HiveResearch/1.0"})
    with urllib.request.urlopen(request, timeout=25) as response:
        raw = response.read(1000000)
    if b"<!DOCTYPE" in raw.upper():
        raise ValueError("Expected a plain RSS response")
    results = []
    for row in ElementTree.fromstring(raw).findall("./channel/item"):
        link = row.findtext("link", "")
        if link.startswith("https://") and row.findtext("title"):
            results.append(dict(title=row.findtext("title")[:220], url=link,
                                snippet=row.findtext("description", "")[:300]))
    return results[:5]


def search(query):
    endpoint = "https://api.crossref.org/works?"
    params = urllib.parse.urlencode({"query.title": query, "rows": 4})
    with urllib.request.urlopen(endpoint + params, timeout=25) as response:
        results = json.loads(response.read(1000000))["message"]["items"]
    return [dict(title=r["title"][0][:220], url=r["URL"],
                 snippet=" / ".join(r.get("container-title", []))[:160])
            for r in results if r.get("title") and r.get("URL", "").startswith("https://")]


def workbook(data, output):
    import openpyxl as xl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.table import Table, TableStyleInfo

    rows = data["rows"]
    headers = list(rows[0])
    if not headers or any(list(r) != headers for r in rows):
        raise ValueError("Use a consistent column order.")
    path = output / ("Records-" + data["input_sha256"][:16] + ".xlsx")
    book = xl.Workbook()
    intro = book.active
    intro.title = "Overview"
    sheet = book.create_sheet("Records")
    intro.column_dimensions["A"].width = 26
    intro.column_dimensions["B"].width = 84
    for number, (name, value) in enumerate([
            ("Workbook", data["purpose"]["title"]), ("Reading guide", data["purpose"]["interpretation"]),
            ("Records", len(rows)), ("Ticket", data["ticket"]), ("Input SHA-256", data["input_sha256"])], 1):
        intro.append([name, value])
        intro.row_dimensions[number].height = 76 if number == 2 else 40
        for cell in intro[number]:
            if cell.data_type == "f":
                cell.data_type = "s"
            cell.fill = PatternFill("solid", fgColor="083D42" if number == 1 else "F4F2EB")
            cell.font = Font(name="Calibri", size=14 if number == 1 else 12, bold=cell.column == 1,
                             color="FFFFFF" if number == 1 else "143B40")
            cell.alignment = Alignment(wrap_text=True, vertical="center", indent=1)
    intro.sheet_view.showGridLines = False
    sheet.append(headers)
    for row in rows:
        sheet.append([str(x) if not isinstance(x, list) else ", ".join(x) for x in row.values()])
    for i, name in enumerate(headers, 1):
        sheet.column_dimensions[get_column_letter(i)].width = 32 if name in ("id", "applies_to", "refs") else 60
    for cells in sheet:
        sheet.row_dimensions[cells[0].row].height = 112 if cells[0].row > 1 else 28
        for cell in cells:
            cell.data_type = "s"
            cell.alignment = Alignment(wrap_text=True, vertical="center", indent=1)
    table = Table(displayName="SourceRecords", ref=sheet.dimensions)
    table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium4", showRowStripes=True)
    sheet.add_table(table)
    sheet.freeze_panes = "B2"
    output.mkdir(parents=True, exist_ok=True)
    book.save(path)
    verify = xl.load_workbook(path)
    if list(verify["Records"].values) != list(sheet.values):
        raise ValueError("Workbook round trip changed the supplied records.")
    return dict(count=len(rows), sha256=hashlib.sha256(path.read_bytes()).hexdigest(), path=str(path))


if __name__ == "__main__":
    data = json.load(sys.stdin.buffer)
    if sys.argv[1] == "web_search":
        if sys.argv[2:] == ["crossref"]:
            result = dict(items=search(data["query"]), provider="Crossref")
        else:
            result = dict(items=web(data["query"]), provider="Bing RSS")
    elif sys.argv[1] == "export_xlsx":
        result = workbook(data, Path(sys.argv[2]))
    else:
        raise ValueError("Choose web_search or export_xlsx")
    print(json.dumps(dict(result, ok=True, input_sha256=data["input_sha256"])))
