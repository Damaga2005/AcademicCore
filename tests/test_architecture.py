"""Phase 1 boundaries: Domain <- nothing; App/Infrastructure <- never Qt.

Domain: stdlib + dataclasses only (no PySide6, no sqlalchemy, no app).
Application/Infrastructure: no PySide6 (UI imports them, never the reverse).
Whole src: no sqlalchemy at all (ADR-0012, stdlib sqlite3 decision).
"""
import pathlib
import re

import pytest

SRC = pathlib.Path(__file__).resolve().parents[1] / "src" / "academic_core"

pytestmark = pytest.mark.arch

# NOTE: plain substring "academic_core.app" would false-positive on
# "academic_core.application" — match the app module exactly.
_RX_APP = re.compile(r"academic_core\.app(?!lication)")


def _texts(sub: str):
    return list((SRC / sub).rglob("*.py"))


def test_domain_is_pure():
    violations = []
    for f in _texts("domain"):
        text = f.read_text(encoding="utf-8")
        for bad in ("PySide6", "sqlalchemy", "academic_core.application",
                    "academic_core.infrastructure"):
            if bad in text:
                violations.append(f"{f.relative_to(SRC)} imports {bad}")
        if _RX_APP.search(text):
            violations.append(f"{f.relative_to(SRC)} imports academic_core.app")
    assert not violations, violations


def test_application_and_infrastructure_have_no_ui():
    import re as _re
    violations = []
    for sub in ("application", "infrastructure", "storage", "config", "engines",
                "documents", "pdf", "resources", "domain"):
        for f in _texts(sub):
            text = f.read_text(encoding="utf-8")
            # import statements only: docstring prose may name backends.
            if _re.search(r"^\s*(import|from)\s+PySide6", text, _re.MULTILINE):
                violations.append(f"{f.relative_to(SRC)} imports PySide6")
            if _RX_APP.search(text):
                violations.append(f"{f.relative_to(SRC)} imports academic_core.app")
    assert not violations, violations


def test_ui_consumes_only_application_and_domain():
    """UI never touches infrastructure/SQLite/CAS; never Flask/SQLAlchemy."""
    import re as _re
    violations = []
    for f in _texts("ui"):
        text = f.read_text(encoding="utf-8")
        for bad in ("from academic_core.infrastructure", "import sqlite3",
                    "flask", "Flask", "sqlalchemy", "SQLAlchemy"):
            if bad in text:
                violations.append(f"{f.relative_to(SRC)} uses {bad}")
        if _re.search(r"^\s*(import|from)\s+academic_core\.app\b", text, _re.MULTILINE):
            violations.append(f"{f.relative_to(SRC)} imports app module")
    assert not violations, violations


def test_no_flask_or_web_stack_anywhere():
    """No Flask/SQLAlchemy imports in src (docs may discuss them)."""
    import re as _re
    violations = []
    for f in SRC.rglob("*.py"):
        text = f.read_text(encoding="utf-8")
        if _re.search(r"^\s*(import|from)\s+(flask|sqlalchemy)\b", text,
                      _re.MULTILINE | _re.IGNORECASE):
            violations.append(str(f.relative_to(SRC)))
    assert not violations, violations


def test_no_sqlalchemy_anywhere():
    violations = []
    for f in SRC.rglob("*.py"):
        if "sqlalchemy" in f.read_text(encoding="utf-8"):
            violations.append(str(f.relative_to(SRC)))
    assert not violations, violations


def test_domain_knows_no_backends():
    """Domain != Qt, sqlite3, FTS5, filesystem, network.

    Parsed with ast: only real imports count (docstring prose mentioning a
    backend by name is documentation, not a dependency).
    """
    import ast
    forbidden = {"os", "pathlib", "sqlite3", "urllib", "socket",
                 "PySide6", "ftplib", "http"}
    violations = []
    for f in _texts("domain"):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.name.split(".")[0] in forbidden:
                        violations.append(f"{f.relative_to(SRC)} imports {a.name}")
            elif isinstance(node, ast.ImportFrom):
                if (node.module or "").split(".")[0] in forbidden:
                    violations.append(f"{f.relative_to(SRC)} imports from {node.module}")
    assert not violations, violations


def test_engines_do_not_import_each_other_circularly():
    import academic_core.engines as e
    assert hasattr(e, "AIRouter")


def test_ast_is_stdlib_only():
    """Document AST: no Qt, no backends — parse imports with ast."""
    import ast as _ast
    f = SRC / "documents" / "ast.py"
    tree = _ast.parse(f.read_text(encoding="utf-8"))
    mods = set()
    for node in _ast.walk(tree):
        if isinstance(node, _ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, _ast.ImportFrom):
            mods.add((node.module or "").split(".")[0])
    assert mods <= {"dataclasses", "__future__", "hashlib", "json"}, mods


def _pdf_backend_imports(source: str) -> list[str]:
    """Imports of PDF backends. Only imports count: «Stirling» is also a
    mathematician (mathlab/stirling.py), so matching the name is not enough."""
    import ast as _ast
    found = []
    for node in _ast.walk(_ast.parse(source)):
        if isinstance(node, _ast.Import):
            mods = [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom):
            mods = [f"{node.module or ''}.{a.name}" for a in node.names]
        else:
            continue
        for mod in mods:
            segs = mod.split(".")
            if (segs[0] in ("subprocess", "fitz", "pymupdf")
                    or "pdf" in segs[:-1] or mod == "academic_core.pdf"
                    or "StirlingRuntime" in segs):
                found.append(mod)
    return found


def test_pdf_backend_never_in_domain():
    for bad in ("import subprocess", "import fitz", "from academic_core import pdf",
                "from academic_core.pdf.stirling import X", "from ...pdf import stirling"):
        assert _pdf_backend_imports(bad), bad
    assert not _pdf_backend_imports("from .stirling import limite")
    violations = [(str(f.relative_to(SRC)), m) for f in _texts("domain")
                  for m in _pdf_backend_imports(f.read_text(encoding="utf-8"))]
    assert not violations, violations


def test_dsp_layer_direction():
    """F8-P2 DSP boundaries (N-110 principle: lower layers take no edges
    from upper layers). dsp MAY consume control downward (acyclic);
    nothing flows upward into control/mna/ac/lab, and dsp never touches
    lab/simulation/UI/filesystem/network. Parsed with ast: only real
    imports count."""
    import ast as _ast
    eng = pathlib.Path(__file__).resolve().parents[1] / "src" / "academic_core" / "domain" / "circuits"
    sig = pathlib.Path(__file__).resolve().parents[1] / "src" / "academic_core" / "domain" / "signals"
    dsp_files = list((sig / "dsp").glob("*.py")) if (sig / "dsp").exists() else []
    assert dsp_files, "dsp package missing"
    violations = []
    for f in dsp_files:
        tree = _ast.parse(f.read_text(encoding="utf-8"))
        for node in _ast.walk(tree):
            mods = []
            if isinstance(node, _ast.Import):
                mods = [a.name for a in node.names]
            elif isinstance(node, _ast.ImportFrom):
                mods = [node.module or ""]
            for mod in mods:
                segs = mod.split(".")
                if "lab" in segs and "domain" in segs:
                    violations.append(f"{f.name}: dsp -> lab")
                if mod in ("simulation",) or "simulation" in segs:
                    violations.append(f"{f.name}: dsp -> simulation")
                if segs[:2] == ["academic_core", "app"] or "academic_core.app" in mod:
                    violations.append(f"{f.name}: dsp -> app")
    for f in (eng / "control").glob("*.py"):
        tree = _ast.parse(f.read_text(encoding="utf-8"))
        for node in _ast.walk(tree):
            if isinstance(node, (_ast.Import, _ast.ImportFrom)):
                mods = ([a.name for a in node.names] if isinstance(node, _ast.Import)
                        else [node.module or ""])
                for mod in mods:
                    segs_c = mod.split(".")
                    if ("signals" in segs_c and "dsp" in segs_c) or mod == "dsp":
                        violations.append(f"control/{f.name}: control -> dsp")
    for sub in ("mna", "ac", "lab"):
        for f in (eng / sub).glob("*.py"):
            tree = _ast.parse(f.read_text(encoding="utf-8"))
            for node in _ast.walk(tree):
                if isinstance(node, (_ast.Import, _ast.ImportFrom)):
                    mods = ([a.name for a in node.names] if isinstance(node, _ast.Import)
                            else [node.module or ""])
                    for mod in mods:
                        if "dsp" in mod.split("."):
                            violations.append(f"{sub}/{f.name}: {sub} -> dsp")
    assert not violations, violations


def test_rf_layer_direction():
    """F8-P3 RF boundaries (N-110 principle, mirrors test_dsp_layer_direction).
    rf MAY consume control/math/units downward (acyclic); nothing flows
    upward into control/math/units, and rf never touches mna/ac/lab/
    simulation/UI/filesystem/network. rf is a closed-form math layer:
    it must never import the live-circuit ac/twoport.py extraction
    layer either (gate §26)."""
    import ast as _ast
    eng = pathlib.Path(__file__).resolve().parents[1] / "src" / "academic_core" / "domain" / "circuits"
    rf_files = list((eng / "rf").glob("*.py")) if (eng / "rf").exists() else []
    assert rf_files, "rf package missing"
    violations = []
    for f in rf_files:
        tree = _ast.parse(f.read_text(encoding="utf-8"))
        for node in _ast.walk(tree):
            mods = []
            if isinstance(node, _ast.Import):
                mods = [a.name for a in node.names]
            elif isinstance(node, _ast.ImportFrom):
                mods = [node.module or ""]
            for mod in mods:
                segs = mod.split(".")
                if "lab" in segs and "domain" in segs:
                    violations.append(f"{f.name}: rf -> lab")
                if mod in ("simulation",) or "simulation" in segs:
                    violations.append(f"{f.name}: rf -> simulation")
                if segs[:2] == ["academic_core", "app"] or "academic_core.app" in mod:
                    violations.append(f"{f.name}: rf -> app")
                if "mna" in segs:
                    violations.append(f"{f.name}: rf -> mna")
                if "ac" in segs and "circuits" in segs:
                    violations.append(f"{f.name}: rf -> ac")
    for sub in ("control", "math"):
        for f in (eng / sub).glob("*.py"):
            tree = _ast.parse(f.read_text(encoding="utf-8"))
            for node in _ast.walk(tree):
                if isinstance(node, (_ast.Import, _ast.ImportFrom)):
                    mods = ([a.name for a in node.names] if isinstance(node, _ast.Import)
                            else [node.module or ""])
                    for mod in mods:
                        if "circuits.rf" in mod.split(".") or mod == "rf":
                            violations.append(f"{sub}/{f.name}: {sub} -> rf")
    units_file = eng / "units.py"
    if units_file.exists():
        tree = _ast.parse(units_file.read_text(encoding="utf-8"))
        for node in _ast.walk(tree):
            if isinstance(node, (_ast.Import, _ast.ImportFrom)):
                mods = ([a.name for a in node.names] if isinstance(node, _ast.Import)
                        else [node.module or ""])
                for mod in mods:
                    if "circuits.rf" in mod.split(".") or mod == "rf":
                        violations.append("units.py: units -> rf")
    for sub in ("mna", "ac", "lab"):
        for f in (eng / sub).glob("*.py"):
            tree = _ast.parse(f.read_text(encoding="utf-8"))
            for node in _ast.walk(tree):
                if isinstance(node, (_ast.Import, _ast.ImportFrom)):
                    mods = ([a.name for a in node.names] if isinstance(node, _ast.Import)
                            else [node.module or ""])
                    for mod in mods:
                        if "rf" in mod.split("."):
                            violations.append(f"{sub}/{f.name}: {sub} -> rf")
    assert not violations, violations


def test_comms_layer_direction():
    """F8-P4 comms boundaries (N-110 principle, mirrors dsp/rf tests).
    comms MAY consume dsp/control/math/units/metrology.o5 downward
    (acyclic); nothing flows upward into control/math/dsp/units, and
    comms never touches rf/mna/ac/lab/simulation/UI/filesystem/network.
    comms is a closed-form math layer: no second FFT/DFT/Sequence/
    digest/serializer/replay engine lives inside it."""
    import ast as _ast
    eng = pathlib.Path(__file__).resolve().parents[1] / "src" / "academic_core" / "domain" / "circuits"
    comms_files = list((eng / "comms").glob("*.py")) if (eng / "comms").exists() else []
    assert comms_files, "comms package missing"
    violations = []
    for f in comms_files:
        tree = _ast.parse(f.read_text(encoding="utf-8"))
        for node in _ast.walk(tree):
            mods = []
            if isinstance(node, _ast.Import):
                mods = [a.name for a in node.names]
            elif isinstance(node, _ast.ImportFrom):
                mods = [node.module or ""]
            for mod in mods:
                segs = mod.split(".")
                if "lab" in segs and "domain" in segs:
                    violations.append(f"{f.name}: comms -> lab")
                if mod in ("simulation",) or "simulation" in segs:
                    if "domain.circuits" not in mod:
                        violations.append(f"{f.name}: comms -> simulation")
                if segs[:2] == ["academic_core", "app"] or "academic_core.app" in mod:
                    violations.append(f"{f.name}: comms -> app")
                if "mna" in segs:
                    violations.append(f"{f.name}: comms -> mna")
                if "circuits" in segs:
                    tail = segs[segs.index("circuits") + 1:]
                    if tail[:1] == ["rf"]:
                        violations.append(f"{f.name}: comms -> rf")
                    if tail[:1] == ["ac"]:
                        violations.append(f"{f.name}: comms -> ac")
    sig = pathlib.Path(__file__).resolve().parents[1] / "src" / "academic_core" / "domain" / "signals"
    for sub, subdir in (("control", eng / "control"), ("math", eng / "math"), ("dsp", sig / "dsp")):
        for f in subdir.glob("*.py"):
            tree = _ast.parse(f.read_text(encoding="utf-8"))
            for node in _ast.walk(tree):
                if isinstance(node, (_ast.Import, _ast.ImportFrom)):
                    mods = ([a.name for a in node.names] if isinstance(node, _ast.Import)
                            else [node.module or ""])
                    for mod in mods:
                        if "circuits.comms" in mod:
                            violations.append(f"{sub}/{f.name}: {sub} -> comms")
    units_file = eng / "units.py"
    if units_file.exists():
        tree = _ast.parse(units_file.read_text(encoding="utf-8"))
        for node in _ast.walk(tree):
            if isinstance(node, (_ast.Import, _ast.ImportFrom)):
                mods = ([a.name for a in node.names] if isinstance(node, _ast.Import)
                        else [node.module or ""])
                for mod in mods:
                    if "circuits.comms" in mod:
                        violations.append("units.py: units -> comms")
    for sub in ("mna", "ac", "lab"):
        for f in (eng / sub).glob("*.py"):
            tree = _ast.parse(f.read_text(encoding="utf-8"))
            for node in _ast.walk(tree):
                if isinstance(node, (_ast.Import, _ast.ImportFrom)):
                    mods = ([a.name for a in node.names] if isinstance(node, _ast.Import)
                            else [node.module or ""])
                    for mod in mods:
                        if "comms" in mod.split("."):
                            violations.append(f"{sub}/{f.name}: {sub} -> comms")
    assert not violations, violations


def test_satcom_layer_direction():
    """F8-P5 satcom boundaries (N-110 principle, mirrors dsp/rf/comms tests).
    satcom MAY consume rf.margins + comms.metrics/bits + control/math/
    units/metrology.o5 downward (acyclic); nothing flows upward into
    control/math/dsp/rf/comms/units, and satcom never touches lab/mna/ac/
    dsp/simulation/UI/filesystem/network. No second Q/BER/Shannon/log/
    digest/serializer/replay engine lives inside it."""
    import ast as _ast
    eng = pathlib.Path(__file__).resolve().parents[1] / "src" / "academic_core" / "domain" / "circuits"
    satcom_files = list((eng / "satcom").glob("*.py")) if (eng / "satcom").exists() else []
    assert satcom_files, "satcom package missing"
    violations = []
    for f in satcom_files:
        tree = _ast.parse(f.read_text(encoding="utf-8"))
        for node in _ast.walk(tree):
            mods = []
            if isinstance(node, _ast.Import):
                mods = [a.name for a in node.names]
            elif isinstance(node, _ast.ImportFrom):
                mods = [node.module or ""]
            for mod in mods:
                segs = mod.split(".")
                if "lab" in segs and "domain" in segs:
                    violations.append(f"{f.name}: satcom -> lab")
                if mod in ("simulation",) or "simulation" in segs:
                    if "domain.circuits" not in mod:
                        violations.append(f"{f.name}: satcom -> simulation")
                if segs[:2] == ["academic_core", "app"] or "academic_core.app" in mod:
                    violations.append(f"{f.name}: satcom -> app")
                if "mna" in segs:
                    violations.append(f"{f.name}: satcom -> mna")
                if "dsp" in segs and "signals" in segs:
                    violations.append(f"{f.name}: satcom -> dsp")
                if "circuits" in segs:
                    tail = segs[segs.index("circuits") + 1:]
                    if tail[:1] == ["rf"] and (len(tail) < 2 or tail[1] != "margins"):
                        violations.append(f"{f.name}: satcom -> rf beyond margins")
                    if tail[:1] == ["ac"]:
                        violations.append(f"{f.name}: satcom -> ac")
                    if tail[:1] == ["comms"] and len(tail) > 1 and tail[1] not in ("metrics", "bits"):
                        violations.append(f"{f.name}: satcom -> comms beyond metrics/bits")
    sig = pathlib.Path(__file__).resolve().parents[1] / "src" / "academic_core" / "domain" / "signals"
    for sub, subdir in (("control", eng / "control"), ("math", eng / "math"), ("dsp", sig / "dsp"),
                        ("rf", eng / "rf"), ("comms", eng / "comms")):
        for f in subdir.glob("*.py"):
            tree = _ast.parse(f.read_text(encoding="utf-8"))
            for node in _ast.walk(tree):
                if isinstance(node, (_ast.Import, _ast.ImportFrom)):
                    mods = ([a.name for a in node.names] if isinstance(node, _ast.Import)
                            else [node.module or ""])
                    for mod in mods:
                        if "circuits.satcom" in mod:
                            violations.append(f"{sub}/{f.name}: {sub} -> satcom")
    units_file = eng / "units.py"
    if units_file.exists():
        tree = _ast.parse(units_file.read_text(encoding="utf-8"))
        for node in _ast.walk(tree):
            if isinstance(node, (_ast.Import, _ast.ImportFrom)):
                mods = ([a.name for a in node.names] if isinstance(node, _ast.Import)
                        else [node.module or ""])
                for mod in mods:
                    if "circuits.satcom" in mod:
                        violations.append("units.py: units -> satcom")
    for sub in ("mna", "ac", "lab"):
        for f in (eng / sub).glob("*.py"):
            tree = _ast.parse(f.read_text(encoding="utf-8"))
            for node in _ast.walk(tree):
                if isinstance(node, (_ast.Import, _ast.ImportFrom)):
                    mods = ([a.name for a in node.names] if isinstance(node, _ast.Import)
                            else [node.module or ""])
                    for mod in mods:
                        if "satcom" in mod.split("."):
                            violations.append(f"{sub}/{f.name}: {sub} -> satcom")
    assert not violations, violations


def test_toda_anotacion_nombra_algo_que_el_modulo_ve():
    """Con «from __future__ import annotations» una anotación es una cadena y no la
    resuelve nadie hasta que algo pide get_type_hints — o un verificador de tipos.
    Si nombra algo que el módulo no ve, el fallo es un NameError en el momento
    menos oportuno y sin ninguna traza que lo apunte al sitio.

    Se detectó en `math/decimal_complex.py`, cuya `from_rational` anotaba
    `"RationalComplex"` sin importarlo: `math.rational` importa DESDE ahí a
    nivel de módulo, así que un import de módulo formaría un ciclo, y los tres
    usos en runtime lo hacen dentro de la función. Bajo `if TYPE_CHECKING:` el
    ciclo no existe en ejecución y la anotación sí resuelve.

    Esta es la puerta de esa clase de fallo en todo src, no solo en aquel punto.
    """
    import ast as ast_mod
    import builtins

    ident = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")
    conocidos = set(dir(builtins)) | {"self", "cls", "None", "True", "False"}

    def visibles(tree):
        """Nombres que el modulo saca a su ambito, incluidos los de TYPE_CHECKING."""
        salen = set()
        for node in ast_mod.walk(tree):
            if isinstance(node, (ast_mod.FunctionDef, ast_mod.AsyncFunctionDef,
                                 ast_mod.ClassDef)):
                salen.add(node.name)
            elif isinstance(node, (ast_mod.Import, ast_mod.ImportFrom)):
                for a in node.names:
                    # un import dentro de «if TYPE_CHECKING» cuenta: para un
                    # verificador de tipos existe, y eso es lo que se comprueba
                    salen.add(a.asname or a.name.split(".")[0])
            elif isinstance(node, ast_mod.Name) and isinstance(node.ctx, ast_mod.Store):
                if node.id not in ("self", "cls"):
                    salen.add(node.id)
            elif isinstance(node, ast_mod.arg):
                salen.add(node.arg)
            elif isinstance(node, ast_mod.Assign):
                for t in node.targets:
                    if isinstance(t, ast_mod.Name):
                        salen.add(t.id)
        return salen

    def citados(anotacion):
        if anotacion is None:
            return ()
        return tuple(ident.findall(" ".join(
            n.value for n in ast_mod.walk(anotacion)
            if isinstance(n, ast_mod.Constant) and isinstance(n.value, str))))

    problemas = []
    for f in sorted(SRC.rglob("*.py")):
        try:
            tree = ast_mod.parse(f.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        vista = visibles(tree) | conocidos
        for node in ast_mod.walk(tree):
            if not isinstance(node, (ast_mod.FunctionDef, ast_mod.AsyncFunctionDef)):
                continue
            for nombre in citados(node.returns):
                if nombre not in vista:
                    problemas.append(f"{f.name}:{node.lineno}: {nombre} (retorno)")
            args = node.args
            todos = list(args.args) + list(args.kwonlyargs) + list(args.posonlyargs)
            for a in todos + [x for x in (args.vararg, args.kwarg) if x is not None]:
                for nombre in citados(a.annotation):
                    if nombre not in vista:
                        problemas.append(f"{f.name}:{node.lineno}: {nombre} ({a.arg})")
    assert not problemas, sorted(set(problemas))
