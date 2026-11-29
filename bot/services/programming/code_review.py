"""Conservative AST-based Python review; never imports or executes submitted code."""
from __future__ import annotations
import ast
from dataclasses import dataclass

@dataclass(frozen=True)
class ReviewFinding:
    rule_id: str
    severity: str
    line: int
    message: str

@dataclass(frozen=True)
class ReviewReport:
    valid: bool
    findings: tuple[ReviewFinding, ...]
    error: str | None = None

class _ReviewVisitor(ast.NodeVisitor):
    def __init__(self):
        self.findings: list[ReviewFinding] = []

    def add(self, node, rule_id: str, severity: str, message: str):
        self.findings.append(ReviewFinding(rule_id, severity, getattr(node, "lineno", 1), message))

    def visit_Call(self, node: ast.Call):
        name = ""
        if isinstance(node.func, ast.Name):
            name = node.func.id
        elif isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            name = f"{node.func.value.id}.{node.func.attr}"
        if name in {"eval", "exec", "compile"}:
            self.add(node, "PY001", "high", f"Dynamic code operation {name}() deserves a careful security review.")
        if name == "os.system" or (name.startswith("subprocess.") and any(
            keyword.arg == "shell" and isinstance(keyword.value, ast.Constant) and keyword.value.value is True
            for keyword in node.keywords
        )):
            self.add(node, "PY002", "high", "Shell command execution can create command-injection risk; prefer argument arrays and validated inputs.")
        if name in {"pickle.load", "pickle.loads"}:
            self.add(node, "PY004", "high", "Unpickling untrusted data can execute attacker-controlled code.")
        if name == "yaml.load" and not any(keyword.arg == "Loader" for keyword in node.keywords):
            self.add(node, "PY005", "medium", "Use yaml.safe_load for untrusted YAML input.")
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef):
        self._check_function(node)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        self._check_function(node)
        self.generic_visit(node)

    def _check_function(self, node):
        self._check_defaults(node)
        if getattr(node, "end_lineno", node.lineno) - node.lineno + 1 > 50:
            self.add(node, "PY007", "low", "Function spans more than 50 lines; consider splitting responsibilities.")
        argument_count = len(node.args.posonlyargs) + len(node.args.args) + len(node.args.kwonlyargs)
        if argument_count > 7:
            self.add(node, "PY008", "low", "Function has more than seven parameters; consider grouping related inputs.")
        branches = sum(isinstance(child, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.Match))
                       for child in ast.walk(node))
        if branches > 10:
            self.add(node, "PY009", "medium", "Function has many branching constructs; consider simplifying control flow.")

    def _check_defaults(self, node):
        defaults = node.args.defaults + [value for value in node.args.kw_defaults if value is not None]
        for default in defaults:
            if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                self.add(default, "PY003", "medium", "Mutable default arguments are shared between calls; use None and create the value inside the function.")

    def visit_ExceptHandler(self, node: ast.ExceptHandler):
        if node.type is None:
            self.add(node, "PY006", "low", "Bare except catches BaseException; catch the specific exceptions expected.")
        self.generic_visit(node)

def review_python(source: str) -> ReviewReport:
    """Return deterministic static findings. The source is parsed, never executed."""
    if not isinstance(source, str):
        return ReviewReport(False, (), "Source must be text.")
    try:
        source_size = len(source.encode("utf-8"))
    except UnicodeEncodeError:
        return ReviewReport(False, (), "Source must contain valid UTF-8 text.")
    if source_size > 32 * 1024:
        return ReviewReport(False, (), "Source exceeds the 32 KB review limit.")
    try:
        tree = ast.parse(source)
        # Compilation checks contextual syntax such as top-level return.
        # The code object is discarded; submitted source is never executed.
        compile(source, "<submitted>", "exec", dont_inherit=True)
    except SyntaxError as exc:
        return ReviewReport(False, (), f"SyntaxError on line {exc.lineno}: {exc.msg}")
    except RecursionError:
        return ReviewReport(False, (), "Source is nested too deeply to review safely.")
    visitor = _ReviewVisitor()
    try:
        visitor.visit(tree)
    except RecursionError:
        return ReviewReport(False, (), "Source is nested too deeply to review safely.")
    findings = tuple(sorted(visitor.findings, key=lambda item: (item.line, item.rule_id)))
    return ReviewReport(True, findings)
