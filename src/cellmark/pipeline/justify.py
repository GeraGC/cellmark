"""Static check: parts whose answers are typed values with no code that computes anything (flag NO_CODE).

Lines identical to the template (given data, show(...)) and plain data definitions (``Delta = 7``,
``v1 = vector([...])``) don't count as justification; anything else in the part's code cells does."""
import ast

from ..notebook import read_nb

_LIT_NAMES = {"QQ", "ZZ", "RR", "AA", "True", "False", "None"}


def _dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _dotted(node.value)
        return None if base is None else base + "." + node.attr
    return None


def statements(src):
    """Top-level statements: (normalised text, assigned name or None, value/statement node or None)."""
    def from_tree(tree):
        res = []
        for node in tree.body:
            text = ast.unparse(node)
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                res.append((text, node.targets[0].id, node.value))
            else:
                res.append((text, None, node))
        return res
    try:
        return from_tree(ast.parse(src))
    except SyntaxError:  # Sage-only syntax somewhere: line by line, unparseable lines count as code
        out = []
        for line in src.splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            try:
                out += from_tree(ast.parse(s))
            except SyntaxError:
                out.append((s, None, None))
        return out


def answer_prefix(template, part):
    """The answer-variable prefix of a part: template with {part} (1a), {ex} (1) and {letter} (a)."""
    ex, letter = part.rstrip("abcdefghijklmnopqrstuvwxyz"), part[len(part.rstrip("abcdefghijklmnopqrstuvwxyz")):]
    return template.format(part=part, ex=ex, letter=letter)


class Justify:
    def __init__(self, cfg, sections, template_nb):
        st = cfg["structure"]
        self.prefix = st["answer_prefix"]
        self.data_calls = set(st["data_calls"])
        self.sections = sections
        self.template = {t for c in template_nb.cells if c.cell_type == "code" for t, _, _ in statements(c.source)}

    @classmethod
    def from_config(cls, cfg, sections):
        return cls(cfg, sections, read_nb(cfg.template_path))

    def is_data(self, node, names_ok=True):
        if isinstance(node, ast.Constant):
            return True
        if isinstance(node, ast.Name):
            return names_ok or node.id in _LIT_NAMES
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            return all(self.is_data(e, names_ok) for e in node.elts)
        if isinstance(node, ast.Dict):
            return all(k is None or self.is_data(k, names_ok) for k in node.keys) and \
                all(self.is_data(v, names_ok) for v in node.values)
        if isinstance(node, ast.Starred):
            return self.is_data(node.value, names_ok)
        if isinstance(node, ast.UnaryOp):
            return self.is_data(node.operand, names_ok)
        if isinstance(node, ast.BinOp):
            return self.is_data(node.left, names_ok) and self.is_data(node.right, names_ok)
        if isinstance(node, ast.Subscript) and names_ok:
            return self.is_data(node.value) and self.is_data(node.slice)
        if isinstance(node, ast.Call) and _dotted(node.func) in self.data_calls:
            return all(self.is_data(a, names_ok) for a in node.args) and \
                all(self.is_data(k.value, names_ok) for k in node.keywords)
        return False

    def unjustified_parts(self, nb):
        """Parts ('1c', ...) whose answers are typed values with no computation in the part's cells."""
        literal, computed = {}, {}
        for sec, c in self.sections.iter(nb):
            if sec == "header" or not sec[-1].isalpha() or c.cell_type != "code":
                continue
            prefix = answer_prefix(self.prefix, sec)
            for text, name, node in statements(c.source):
                if text in self.template:
                    continue
                if name and name.startswith(prefix) and node is not None:
                    if self.is_data(node, names_ok=False):
                        literal[sec] = True
                    else:
                        computed[sec] = True
                elif name and node is not None and self.is_data(node):
                    continue
                elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
                    continue
                else:
                    computed[sec] = True
        return sorted(p for p in literal if not computed.get(p))
