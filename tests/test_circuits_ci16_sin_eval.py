# SPDX-License-Identifier: MIT
"""CI-16 D2 (§19.1): el código de Circuitos no evalúa texto como código.

Las pruebas de CI-15 (`test_circuits_ci15_robustez.py`) son de comportamiento: alimentan los
importadores con entrada hostil y miran que no se ejecute nada. Aquí se lee el **código** con
`ast`, en todos los módulos de Circuitos (`domain/circuits/**`, `application/circuits*`,
`ui/circuits*` e `infrastructure/ngspice*`):

- ninguna llamada a `eval`, `exec`, `compile` ni `breakpoint` (ni por `builtins.`);
- `__import__` e `importlib.import_module` solo con un nombre **literal** del propio paquete
  (`academic_core.…`): importaciones fijas, nunca un nombre que venga de fuera;
- ningún deserializador que ejecute código (`pickle`, `marshal`, `shelve`, `dill`, `yaml`);
- `subprocess` solo en `infrastructure/ngspice.py`, y toda llamada con la orden como **lista**
  (no como texto) y sin `shell=True`.

Las reglas se prueban también con código sembrado que las incumple, para que el analizador no
pase por ciego.

Qué **no** demuestra: que no haya otra forma de ejecutar texto (por ejemplo `getattr` con un
nombre construido, o un intérprete propio con un fallo); los analizadores propios (expresiones,
unidades, SPICE) se prueban por su comportamiento en sus pruebas, no aquí. El resto de los
laboratorios queda fuera de este alcance (`app.py` y `pdf/` usan `subprocess` por su cuenta).
"""

from __future__ import annotations

import ast
from pathlib import Path

import academic_core

SRC = Path(academic_core.__file__).parent
PROHIBIDAS = {"eval", "exec", "compile", "breakpoint"}
DESERIALIZADORES = {"pickle", "marshal", "shelve", "dill", "yaml", "cPickle"}
CON_SUBPROCESO = {"infrastructure/ngspice.py"}


def _modulos() -> list[Path]:
    m = list((SRC / "domain" / "circuits").rglob("*.py"))
    m += list((SRC / "application").glob("circuits*.py"))
    m += list((SRC / "ui").glob("circuits*.py"))
    m += list((SRC / "infrastructure").glob("ngspice*.py"))
    return sorted(m)


def _literal_del_paquete(n: ast.AST) -> bool:
    return isinstance(n, ast.Constant) and isinstance(n.value, str) \
        and n.value.startswith("academic_core.")


def hallazgos(codigo: str, relativo: str) -> list[str]:
    """Las infracciones de `codigo` (el texto de un módulo cuya ruta, bajo `src/academic_core`,
    es `relativo`)."""
    malos = []
    for n in ast.walk(ast.parse(codigo)):
        if isinstance(n, ast.Import | ast.ImportFrom):
            nombres = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""]
            for x in nombres:
                raiz = x.split(".")[0]
                if raiz in DESERIALIZADORES:
                    malos.append(f"{n.lineno}: importa {x}")
                if raiz == "subprocess" and relativo not in CON_SUBPROCESO:
                    malos.append(f"{n.lineno}: subprocess fuera de ngspice")
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        if isinstance(f, ast.Name) and f.id in PROHIBIDAS:
            malos.append(f"{n.lineno}: {f.id}()")
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
            if f.value.id == "builtins" and f.attr in PROHIBIDAS | {"__import__"}:
                malos.append(f"{n.lineno}: builtins.{f.attr}()")
            if f.value.id == "importlib" and f.attr == "import_module" and \
                    not (n.args and _literal_del_paquete(n.args[0])):
                malos.append(f"{n.lineno}: import_module con nombre no literal")
            if f.value.id == "subprocess":
                if n.args and not isinstance(n.args[0], ast.List | ast.Tuple | ast.Name | ast.Call):
                    malos.append(f"{n.lineno}: subprocess con la orden como texto")
                for k in n.keywords:
                    if k.arg == "shell" and not (isinstance(k.value, ast.Constant)
                                                 and k.value.value is False):
                        malos.append(f"{n.lineno}: shell no es False")
            if f.value.id == "os" and f.attr in {"system", "popen"} or \
                    f.value.id == "os" and f.attr.startswith(("exec", "spawn")):
                malos.append(f"{n.lineno}: os.{f.attr}()")
        if isinstance(f, ast.Name) and f.id == "__import__" and \
                not (n.args and _literal_del_paquete(n.args[0])):
            malos.append(f"{n.lineno}: __import__ con nombre no literal")
    return malos


def test_el_alcance_no_esta_vacio():
    rel = {str(p.relative_to(SRC)).replace("\\", "/") for p in _modulos()}
    assert len(rel) > 300
    assert {"infrastructure/ngspice.py", "ui/circuits.py", "application/circuits.py"} <= rel


def test_ningun_modulo_de_circuitos_evalua_texto():
    malos = {}
    for p in _modulos():
        rel = str(p.relative_to(SRC)).replace("\\", "/")
        h = hallazgos(p.read_text(encoding="utf-8"), rel)
        if h:
            malos[rel] = h
    assert malos == {}


def test_el_analizador_no_es_ciego():
    sembrados = {
        "eval(x)": "eval()",
        "exec(codigo)": "exec()",
        "compile(t, 'f', 'exec')": "compile()",
        "import builtins\nbuiltins.eval('1')": "builtins.eval()",
        "__import__(nombre)": "__import__ con nombre no literal",
        "__import__('os')": "__import__ con nombre no literal",
        "import importlib\nimportlib.import_module(n)": "import_module con nombre no literal",
        "import pickle": "importa pickle",
        "from yaml import load": "importa yaml",
        "import subprocess": "subprocess fuera de ngspice",
        "import os\nos.system('ls')": "os.system()",
        "import os\nos.execv('/bin/sh', [])": "os.execv()",
    }
    for codigo, esperado in sembrados.items():
        assert any(esperado in h for h in hallazgos(codigo, "domain/circuits/x.py")), codigo
    en_ngspice = {
        "import subprocess\nsubprocess.run('ngspice -b ' + f)": "orden como texto",
        "import subprocess\nsubprocess.Popen(['ngspice'], shell=True)": "shell no es False",
        "import subprocess\nsubprocess.run(f'ngspice {f}')": "orden como texto",
    }
    for codigo, esperado in en_ngspice.items():
        assert any(esperado in h for h in hallazgos(codigo, "infrastructure/ngspice.py")), codigo
    # lo legítimo no se marca
    assert hallazgos("import subprocess\nsubprocess.run([exe, '-b'], shell=False)",
                     "infrastructure/ngspice.py") == []
    assert hallazgos("__import__('academic_core.domain.circuits.x', fromlist=['y'])",
                     "domain/circuits/x.py") == []
    assert hallazgos("dialogo.exec()", "ui/circuits.py") == []
