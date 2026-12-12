"""Class lists: CSV, ODS or XLSX, first sheet, header row, columns mapped by the config."""
import csv
import os
import re
import xml.etree.ElementTree as ET
import zipfile

ODS_T = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
ODS_TXT = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
XLSX_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _rows_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        return [r for r in csv.reader(f, dialect)]


def _rows_ods(path):
    root = ET.fromstring(zipfile.ZipFile(path).read("content.xml"))
    table = next(root.iter(ODS_T + "table"))
    rows = []
    for r in table.iter(ODS_T + "table-row"):
        row = []
        for c in r.findall(ODS_T + "table-cell"):
            rep = min(int(c.get(ODS_T + "number-columns-repeated", "1")), 50)
            row += [" ".join("".join(p.itertext()) for p in c.findall(ODS_TXT + "p")).strip()] * rep
        rows.append(row)
    return rows


def _col_index(ref):
    letters = re.match(r"[A-Z]+", ref).group(0)
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n - 1


def _rows_xlsx(path):
    z = zipfile.ZipFile(path)
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(XLSX_NS + "si"):
            shared.append("".join(t.text or "" for t in si.iter(XLSX_NS + "t")))
    sheets = sorted(n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n))
    root = ET.fromstring(z.read(sheets[0]))
    rows = []
    for r in root.iter(XLSX_NS + "row"):
        row = []
        for c in r.findall(XLSX_NS + "c"):
            i = _col_index(c.get("r", "A1"))
            v = c.find(XLSX_NS + "v")
            t = c.get("t")
            if t == "s" and v is not None:
                val = shared[int(v.text)]
            elif t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter(XLSX_NS + "t"))
            else:
                val = v.text if v is not None else ""
                if val and re.fullmatch(r"-?\d+\.0", val):
                    val = val[:-2]
            row += [""] * (i - len(row))
            row.append(val)
        rows.append(row)
    return rows


def read_class_list(path, columns):
    """[{"id", "first_name", "last_name"}], from the columns named in config class_list.columns."""
    ext = os.path.splitext(path)[1].lower()
    reader = {".csv": _rows_csv, ".tsv": _rows_csv, ".txt": _rows_csv, ".ods": _rows_ods, ".xlsx": _rows_xlsx}.get(ext)
    if reader is None:
        raise ValueError(f"class list must be .csv, .ods or .xlsx: {path}")
    rows = [[str(c).strip() for c in r] for r in reader(path) if any(str(c).strip() for c in r)]
    if not rows:
        return []
    header = rows[0]
    idx = {}
    for field, name in columns.items():
        if name not in header:
            raise ValueError(f"class list {os.path.basename(path)}: no column {name!r} (for {field}); "
                             f"columns are {header}")
        idx[field] = header.index(name)
    out = []
    for r in rows[1:]:
        rec = {f: (r[i] if i < len(r) else "") for f, i in idx.items()}
        if rec.get("id"):
            out.append(rec)
    return out
