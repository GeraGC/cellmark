import csv
import json
import os

import nbformat

from cellmark.config import Paths, load_config
from cellmark.intake import run_intake

from .conftest import write_config


def make_nb(path, sid="", name=""):
    nb = nbformat.v4.new_notebook()
    nb.cells.append(nbformat.v4.new_code_cell(f'NAME = "{name}"\nSTUDENT_ID = "{sid}"'))
    nbformat.write(nb, path)


def roster(paths):
    with open(paths.roster) as f:
        return {r["original_file"]: r for r in csv.DictReader(f)}


def test_plain_intake(tmp_path):
    cfg = load_config(write_config(tmp_path, students={"id_pattern": "^[0-9]{3}$"},
                                   intake={"filename_pattern": r"^(?P<id>[0-9]{3})\.ipynb$"}))
    raw = tmp_path / "input" / "submissions"
    raw.mkdir(parents=True)
    make_nb(raw / "101.ipynb", "101", "Ann")
    make_nb(raw / "my exam.ipynb", "102")
    make_nb(raw / "anonymous.ipynb")
    make_nb(raw / "exam_103 (1).ipynb", "103")
    make_nb(raw / "exam_104_v2.ipynb", "999")
    paths = Paths(cfg)
    problems = run_intake(cfg, paths, log=lambda *a: None)
    assert problems == 1
    assert sorted(os.listdir(paths.submissions)) == ["101.ipynb", "102.ipynb", "103.ipynb", "104.ipynb"]
    r = roster(paths)
    assert r["101.ipynb"]["first_name"] == "Ann" and r["my exam.ipynb"]["match"] == "notebook_id"
    assert r["anonymous.ipynb"]["match"] == "UNMATCHED"
    # no filename_pattern match: an ID among the parts of the name, before the notebook's
    assert r["exam_103 (1).ipynb"]["match"] == "filename_id"
    assert r["exam_104_v2.ipynb"]["id"] == "104" and "notebook ID 999 != 104" in r["exam_104_v2.ipynb"]["notes"]


def test_moodle_intake_with_class_list(tmp_path):
    with open(tmp_path / "class.csv", "w", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["First name", "Last name", "ID number"])
        w.writerow(["Ann", "Smith Jones", "201"])
        w.writerow(["Bo", "Li", "202"])
        w.writerow(["Cy", "Absent", "203"])
    cfg = load_config(write_config(tmp_path, students={"id_pattern": "^[0-9]{3}$"},
                                   intake={"mode": "moodle", "moodle_fullname": "{last_name}, {first_name}"},
                                   class_list={"file": "class.csv"}))
    raw = tmp_path / "input" / "submissions"
    raw.mkdir(parents=True)
    make_nb(raw / "Smith Jones, Ann_1234_assignsubmission_file_exam.ipynb", "201")
    make_nb(raw / "Unknown Name_99_assignsubmission_file_exam_202.ipynb", "209")
    paths = Paths(cfg)
    logs = []
    assert run_intake(cfg, paths, log=logs.append) == 0
    r = roster(paths)
    a = r["Smith Jones, Ann_1234_assignsubmission_file_exam.ipynb"]
    assert (a["id"], a["match"], a["last_name"]) == ("201", "name", "Smith Jones")
    b = r["Unknown Name_99_assignsubmission_file_exam_202.ipynb"]
    assert (b["id"], b["match"]) == ("202", "filename_id") and "notebook ID 209" in b["notes"]
    assert any("Absent, Cy (203)" in line for line in logs)


def test_xlsx_class_list(tmp_path):
    import zipfile

    from cellmark.intake.classlist import read_class_list
    sheet = ('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
             '<row r="1"><c r="A1" t="inlineStr"><is><t>ID number</t></is></c><c r="B1" t="s"><v>0</v></c>'
             '<c r="C1" t="s"><v>1</v></c></row>'
             '<row r="2"><c r="A2"><v>301</v></c><c r="B2" t="inlineStr"><is><t>Ann</t></is></c>'
             '<c r="C2" t="inlineStr"><is><t>Smith</t></is></c></row></sheetData></worksheet>')
    shared = ('<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><si><t>First name</t></si>'
              '<si><t>Last name</t></si></sst>')
    path = tmp_path / "c.xlsx"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/worksheets/sheet1.xml", sheet)
        z.writestr("xl/sharedStrings.xml", shared)
    rows = read_class_list(str(path), {"id": "ID number", "first_name": "First name", "last_name": "Last name"})
    assert rows == [{"id": "301", "first_name": "Ann", "last_name": "Smith"}]
    json.dumps(rows)
