"""Prueba de mutación del motor de SignalsLab, reproducible desde el repositorio.

Uso: ``python tools/signals_mutation.py [--jobs N] [--write] [--progress FICHERO] [--only módulo:función ...]``.

Para cada función pública altera hasta dos operadores (o constantes) elegidos con semilla fija y comprueba
que falle algún test de los que la ejecutan. Si no hay nada que alterar, perturba el valor devuelto (o borra
el cuerpo). Trabaja sobre copias temporales del repositorio; no toca el árbol real salvo ``--write``, que
actualiza ``docs/labs/signals_mutation_results.json``. Los motivos de equivalencia de ese fichero son
juicios escritos a mano y se conservan. Tarda unas 3 horas con 3 procesos en una máquina de 4 núcleos
(estimación a partir de una pasada parada a 1 h 12 min). Con ``--progress`` cada función medida se anota
en el fichero y, al relanzar, no se repite si el código del motor no ha cambiado.

Límites: es una muestra; un tiempo agotado cuenta como detectado.
"""

from __future__ import annotations

import argparse
import ast
import concurrent.futures
import hashlib
import json
import os
import pathlib
import queue
import random
import shutil
import subprocess
import sys
import tempfile
import threading

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import signals_function_inventory as INV  # noqa: E402

RESULTS = INV.MUTATION
ENGINE = "src/academic_core/domain/signals"
#: tests que leen el código fuente o documentos: detectarían cualquier cambio de texto
SKIP = ("_inventory", "data_contract", "architecture", "certification", "regla11", "es_case_catalogue")
#: tests that read the source text: any edit could fail them without the behaviour being checked
SOURCE_TESTS = ("tests/test_signals_lab_boundaries.py::test_no_other_fixed_point_engine_in_the_domain",
                "tests/test_signals_lab_boundaries.py::test_eye_q_factor_ber_uses_the_canonical_q")
BIN = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult, ast.Pow: ast.Mult,
       ast.FloorDiv: ast.Mult}
CMP = {ast.Lt: ast.GtE, ast.LtE: ast.Gt, ast.Gt: ast.LtE, ast.GtE: ast.Lt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq}

PLUGIN = '''
import collections, json, os, sys
MARK = "/academic_core/domain/signals/"
hits, current, M = collections.defaultdict(set), [None], sys.monitoring
seconds = collections.defaultdict(float)
def pytest_runtest_logreport(report):
    seconds[report.nodeid] += report.duration
def start(code, offset):
    f = code.co_filename.replace("\\\\", "/")
    if MARK in f and current[0]:
        hits[f.split(MARK)[1][:-3] + ":" + code.co_qualname].add(current[0])
    return M.DISABLE
M.use_tool_id(4, "signals-mutation")
M.register_callback(4, M.events.PY_START, start)
M.set_events(4, M.events.PY_START)
def pytest_runtest_setup(item):
    current[0] = item.nodeid
    M.restart_events()
def pytest_collectstart(collector):
    current[0] = None
def pytest_unconfigure(config):
    M.set_events(4, 0)
def pytest_sessionfinish(session):
    with open(os.environ["SIGNALS_COVERAGE_OUT"], "w") as out:
        json.dump({"hits": {k: sorted(v) for k, v in hits.items()}, "seconds": seconds}, out)
'''

#: se añade al módulo mutado para perturbar el valor devuelto
HELPER = '''

def _mut(v, _d=0):
    import copy, dataclasses, decimal, enum, fractions
    if _d > 4 or v is None or isinstance(v, enum.Enum):
        return v
    if isinstance(v, bool):
        return not v
    if isinstance(v, str):
        return v + "~"
    if isinstance(v, int):
        return v + 1
    if isinstance(v, (float, complex)):
        return v * 1.001 + 0.001
    if isinstance(v, decimal.Decimal):
        return v * decimal.Decimal("1.001") + decimal.Decimal("0.001")
    if isinstance(v, fractions.Fraction):
        return v + fractions.Fraction(1, 1000)
    if isinstance(v, list):
        return [_mut(x, _d + 1) for x in v]
    if isinstance(v, tuple):
        items = [_mut(x, _d + 1) for x in v]
        return type(v)(*items) if hasattr(v, "_fields") else tuple(items)
    if isinstance(v, dict):
        return {k: _mut(x, _d + 1) for k, x in v.items()}
    if type(v).__name__ == "ndarray":
        return v * 1.001 + 0.001
    if dataclasses.is_dataclass(v) and not isinstance(v, type):
        w = copy.copy(v)
        for f in dataclasses.fields(v):
            object.__setattr__(w, f.name, _mut(getattr(v, f.name), _d + 1))
        return w
    try:
        return v * 2
    except Exception:
        return None
'''


def function_node(tree, qual):
    owner, _, leaf = qual.rpartition(".")
    for node in tree.body:
        if not owner and isinstance(node, ast.FunctionDef) and node.name == leaf:
            return node
        if owner and isinstance(node, ast.ClassDef) and node.name == owner:
            for sub in node.body:
                if isinstance(sub, ast.FunctionDef) and sub.name == leaf:
                    return sub
    raise LookupError(qual)


def _offsets(data):
    starts = [0]
    for line in data.split(b"\n"):
        starts.append(starts[-1] + len(line) + 1)
    return lambda line, col: starts[line - 1] + col


def _sites(fn):
    """Alterable nodes of ``fn``, leaving out error messages and guards that only raise."""
    skip = set()
    for node in ast.walk(fn):
        guard = isinstance(node, ast.If) and node.body and isinstance(node.body[0], ast.Raise)
        roots = [node.test, *node.body] if guard else [node] if isinstance(node, (ast.Raise, ast.JoinedStr)) else []
        for root in roots:
            skip.update(id(x) for x in ast.walk(root))
    for node in ast.walk(fn):
        if id(node) in skip or not hasattr(node, "col_offset"):
            continue
        if isinstance(node, ast.BinOp) and type(node.op) in BIN:
            yield node, ast.BinOp(node.left, BIN[type(node.op)](), node.right)
        elif isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in CMP:
            yield node, ast.Compare(node.left, [CMP[type(node.ops[0])]()], node.comparators)
        elif isinstance(node, ast.Constant) and type(node.value) in (int, float) and node.lineno != fn.lineno:
            yield node, ast.Constant(node.value * 2 + 1)


def operator_mutants(source, qual, count=2):
    found = sorted(_sites(function_node(ast.parse(source), qual)), key=lambda p: (p[0].lineno, p[0].col_offset))
    ops = [p for p in found if not isinstance(p[0], ast.Constant)] or found
    data = source.encode()
    off = _offsets(data)
    for node, new in random.Random(qual).sample(ops, min(count, len(ops))):
        a, b = off(node.lineno, node.col_offset), off(node.end_lineno, node.end_col_offset)
        text = f"({ast.unparse(new)})".encode()
        yield (data[:a] + text + data[b:]).decode(), f"{data[a:b].decode()[:60]} -> {ast.unparse(new)[:60]}"


def output_mutant(source, qual):
    fn = function_node(ast.parse(source), qual)
    data = source.encode()
    off = _offsets(data)
    returns, stack = [], list(fn.body)
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.Lambda, ast.ClassDef)):
            continue
        if isinstance(node, ast.Return) and node.value is not None and not (
                isinstance(node.value, ast.Constant) and node.value.value is None):
            returns.append(node.value)
        stack.extend(ast.iter_child_nodes(node))
    if returns:
        for value in sorted(returns, key=lambda v: (-v.lineno, -v.col_offset)):
            a, b = off(value.lineno, value.col_offset), off(value.end_lineno, value.end_col_offset)
            data = data[:a] + b"_mut((" + data[a:b] + b"))" + data[b:]
        return data.decode() + HELPER, "valor devuelto perturbado"
    body = fn.body[1:] if isinstance(fn.body[0], ast.Expr) and isinstance(fn.body[0].value, ast.Constant) else fn.body
    if not body:
        return None
    a, b = off(body[0].lineno, body[0].col_offset), off(body[-1].end_lineno, body[-1].end_col_offset)
    return (data[:a] + b"pass" + data[b:]).decode(), "cuerpo eliminado"


def _env(work, **extra):
    return dict(os.environ, PYTHONPATH=os.pathsep.join([str(work / "src"), str(work)]), QT_QPA_PLATFORM="offscreen",
                PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", **extra)


def _passes(work, tests, timeout=600):
    try:
        done = subprocess.run([sys.executable, "-m", "pytest", "-x", "-p", "no:cacheprovider", "--tb=no", *tests],
                              cwd=work, env=_env(work), capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False
    return done.returncode == 0


def coverage(copies):
    """(function -> ids of the tests that execute it, test id -> seconds); fails if a test fails unaltered."""
    files = sorted(f"tests/{p.name}" for p in (copies[0] / "tests").glob("test_signals*.py")
                   if not any(s in p.name for s in SKIP))

    def part(i):
        work = copies[i]
        (work / "signals_cov_plugin.py").write_text(PLUGIN, encoding="utf-8")
        out = work / "coverage.json"
        done = subprocess.run([sys.executable, "-m", "pytest", "-p", "signals_cov_plugin", "-p", "no:cacheprovider",
                               "--tb=short", *(f"--deselect={t}" for t in SOURCE_TESTS), *files[i::len(copies)]], cwd=work,
                              env=_env(work, SIGNALS_COVERAGE_OUT=str(out)), capture_output=True, text=True)
        if done.returncode:
            raise SystemExit("los tests fallan sin mutar:\n" + done.stdout[-3000:])
        return json.loads(out.read_text(encoding="utf-8"))

    hits: dict[str, set] = {}
    seconds: dict[str, float] = {}
    with concurrent.futures.ThreadPoolExecutor(len(copies)) as pool:
        for data in pool.map(part, range(len(copies))):
            seconds.update(data["seconds"])
            for key, ids in data["hits"].items():
                hits.setdefault(key, set()).update(ids)
    return hits, seconds


def fastest_first(tests, seconds):
    """Cheap files first and, inside each, cheap tests first: with ``-x`` a mutant is caught sooner. Tests of
    one file stay together so that module fixtures are built once."""
    cost: dict[str, float] = {}
    for test in tests:
        name = test.split("::")[0]
        cost[name] = cost.get(name, 0.0) + seconds.get(test, 0.0)
    return sorted(tests, key=lambda t: (cost[t.split("::")[0]], t.split("::")[0], seconds.get(t, 0.0), t))


def measure(work, key, tests, seconds):
    module, qual = key.split(":")
    path = work / ENGINE / f"{module}.py"
    original = path.read_text(encoding="utf-8")
    oracle = fastest_first([t for t in tests if "oracle" in t], seconds)
    everything = fastest_first(tests, seconds)

    def detected(text):
        path.write_text(text, encoding="utf-8", newline="")
        if oracle and not _passes(work, oracle):
            return True
        return len(everything) > len(oracle) and not _passes(work, everything)

    try:
        mutants = list(operator_mutants(original, qual))
        kind = "detectada"
        if not mutants:
            extra = output_mutant(original, qual)
            mutants, kind = ([extra] if extra else []), "salida"
        if not mutants:
            return "sin-punto", []
        missed = [label for text, label in mutants if not detected(text)]
        return ("abierta" if missed else kind), missed
    finally:
        path.write_text(original, encoding="utf-8", newline="")


def engine_digest() -> str:
    """Hash of the engine and test sources: a saved result only counts for the same code."""
    digest = hashlib.sha256()
    for path in sorted([*(ROOT / ENGINE).rglob("*.py"), *(ROOT / "tests").glob("test_signals*.py")]):
        digest.update(path.relative_to(ROOT).as_posix().encode() + path.read_bytes())
    return digest.hexdigest()


def load_progress(path, digest):
    done = {}
    if path and path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except ValueError:  # line cut short by the interruption
                continue
            if row["digest"] == digest:
                done[row["key"]] = (row["kind"], row["labels"])
    return done


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--only", nargs="*", help="claves módulo:función")
    parser.add_argument("--progress", type=pathlib.Path, help="fichero para guardar y reanudar")
    args = parser.parse_args()
    keys = args.only or [f"{m}:{q}" for m, q in INV.public_functions()]
    saved = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() else {"status": {}, "reasons": {}}

    with tempfile.TemporaryDirectory() as tmp:
        copies = [pathlib.Path(tmp) / f"copy{i}" for i in range(args.jobs)]
        for copy in copies:
            shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        digest, lock = engine_digest(), threading.Lock()
        done = load_progress(args.progress, digest)
        hits, seconds = coverage(copies) if set(keys) - set(done) else ({}, {})
        free: queue.Queue = queue.Queue()
        for copy in copies:
            free.put(copy)

        def one(key):
            if key in done:
                return key, done[key]
            work = free.get()
            try:
                kind, labels = measure(work, key, hits.get(key, set()), seconds)
            finally:
                free.put(work)
            if args.progress:
                with lock, args.progress.open("a", encoding="utf-8") as out:
                    out.write(json.dumps({"digest": digest, "key": key, "kind": kind, "labels": labels}) + "\n")
            return key, (kind, labels)

        status, missed = {}, {}
        with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
            for n, (key, (kind, labels)) in enumerate(pool.map(one, keys), 1):
                if kind == "abierta" and saved["status"].get(key) == "equivalente":
                    kind = "equivalente"
                status[key] = kind
                if labels:
                    missed[key] = labels
                if n % 50 == 0 or n == len(keys):
                    print(f"{n}/{len(keys)}", flush=True)

    counts = {k: sum(v == k for v in status.values()) for k in sorted(set(status.values()))}
    print(counts)
    for key, kind in status.items():
        if kind == "abierta":
            print("abierta", key, "|", "; ".join(missed[key]))
    if args.write and not args.only:
        saved["status"] = dict(sorted(status.items()))
        RESULTS.write_text(json.dumps(saved, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 1 if counts.get("abierta") else 0


if __name__ == "__main__":
    raise SystemExit(main())
