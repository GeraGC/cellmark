"""Reading and writing notebooks, and splitting them into sections (exercises and parts)."""
import re

import nbformat

TAG_GRADER = "cellmark-grader"        # the injected cells
TAG_RAISES = "raises-exception"       # lets Run All go past failing cells
TAG_SECTION = "section:"              # optional explicit section tag on a cell, e.g. "section:2b"


def read_nb(path):
    with open(path, encoding="utf-8") as f:
        return nbformat.read(f, as_version=4)


def write_nb(nb, path):
    with open(path, "w", encoding="utf-8") as f:
        nbformat.write(nb, f)


def tags(cell):
    return cell.get("metadata", {}).get("tags", [])


def is_grader_cell(cell):
    return TAG_GRADER in tags(cell)


def add_tag(cell, tag):
    t = cell.setdefault("metadata", {}).setdefault("tags", [])
    if tag not in t:
        t.append(tag)


def hide_source(cell, outputs=False):
    j = cell.setdefault("metadata", {}).setdefault("jupyter", {})
    j["source_hidden"] = True
    if outputs:
        j["outputs_hidden"] = True


class Sections:
    """Splits a notebook into sections: 'header' (before the first exercise), '1', '1a', ...

    Markdown headings are matched with the config's exercise and part patterns; a cell tag "section:2b"
    sets the section explicitly (from that cell on)."""

    def __init__(self, cfg):
        st = cfg["structure"]
        self.rx_ex = re.compile(st["exercise_pattern"], re.I | re.M)
        self.rx_part = re.compile(st["part_pattern"], re.I | re.M)
        skip = st.get("statement_skip_pattern")
        self.rx_skip = re.compile(skip, re.I) if skip else None

    def iter(self, nb):
        """Yield (section, cell), skipping cellmark's own cells."""
        ex, part = None, None
        for cell in nb.cells:
            if is_grader_cell(cell):
                continue
            explicit = [t[len(TAG_SECTION):] for t in tags(cell) if t.startswith(TAG_SECTION)]
            if explicit:
                m = re.match(r"^(\d+)([a-z]?)$", explicit[0].strip(), re.I)
                if m:
                    ex, part = m.group(1), (m.group(2).lower() or None)
            elif cell.cell_type == "markdown":
                m = self.rx_ex.search(cell.source)
                if m:
                    ex, part = next(g for g in m.groups() if g), None
                else:
                    m = self.rx_part.search(cell.source)
                    if m and ex:
                        part = m.group(1).lower()
            yield ("header" if ex is None else ex + (part or "")), cell

    def by_section(self, nb):
        secs = {}
        for sec, c in self.iter(nb):
            secs.setdefault(sec, []).append(c)
        return secs

    def statements(self, nb):
        """{section: markdown statement}: the markdown of each exercise and part, minus answer instructions."""
        st = {}
        for sec, c in self.iter(nb):
            if c.cell_type != "markdown" or sec == "header":
                continue
            if self.rx_skip and self.rx_skip.search(c.source.strip()):
                continue
            st[sec] = (st.get(sec, "") + "\n\n" + c.source).strip()
        return st
