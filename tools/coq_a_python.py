# SPDX-License-Identifier: MIT
"""Genera ``src/academic_core/domain/digital/seq/_distinguir_extraido.py`` a partir de las
definiciones **demostradas** de ``formal/coq/Distinguir.v``.

Cadena: ``coqc`` compila la demostración; la extracción estándar de Coq (``Extraction
Language JSON``) escribe el programa de las definiciones (MiniML, sin tipos ni pruebas) como
JSON; este traductor lo pasa a Python, construcción a construcción, sin optimizar nada:

- cada valor de un tipo inductivo es una tupla ``(constructor, arg1, …)`` —también los
  naturales (``('O',)``, ``('S', n)``), los booleanos y las listas—: no hay ninguna
  «realización» a tipos de Python, así que no hay nada que creerse sobre ellas;
- ``fun x => e`` es ``lambda x: e`` (funciones currificadas, de un argumento);
- ``f a b`` es ``f(a)(b)``; ``let x := v in e`` es ``(lambda x: e)(v)``;
- ``match e with K1 a b => e1 | …`` es ``(lambda s: (lambda a, b: e1)(*s[1:]) if s[0] ==
  'K1' else … else _sin_caso(s))(e)``: se evalúa ``e`` una vez y solo la rama elegida (como
  en Coq: llamada por valor, ramas perezosas);
- las definiciones globales (y los grupos de puntos fijos) son variables del módulo; las
  llamadas recursivas se resuelven al llamar.

Cualquier construcción que no sea una de esas hace fallar el traductor (falla cerrado).

Uso: ``python tools/coq_a_python.py`` (necesita ``coqc``). ``--comprobar``: no escribe,
solo dice si el archivo del repositorio es el que sale de la demostración actual.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FUENTE = RAIZ / "formal" / "coq" / "Distinguir.v"
DESTINO = RAIZ / "src" / "academic_core" / "domain" / "digital" / "seq" / "_distinguir_extraido.py"
EXPORTA = ("tabla_check_none", "tabla_check_seq", "tabla_bfs")
_EXTRAER = ("From AC Require Import Distinguir.\nFrom Coq Require Import Extraction.\n"
            "Extraction Language JSON.\nExtraction \"distinguir.json\" "
            + " ".join(EXPORTA) + ".\n")


class Traductor:
    def __init__(self) -> None:
        self._n = itertools.count()

    @staticmethod
    def var(nombre: str) -> str:
        return "v_" + "".join(c if c.isalnum() else f"_{ord(c):x}_" for c in nombre)

    @staticmethod
    def glob(nombre: str) -> str:
        return "g_" + "".join(c if c.isalnum() else f"_{ord(c):x}_" for c in nombre)

    def _params(self, nombres) -> list[str]:
        # «_» puede repetirse en un patrón: cada uno, un nombre nuevo que nadie usa
        return [f"u_{next(self._n)}" if x == "_" else self.var(x) for x in nombres]

    def expr(self, e: dict) -> str:
        q = e["what"]
        if q == "expr:rel":
            return self.var(e["name"])
        if q == "expr:global":
            return self.glob(e["name"])
        if q == "expr:lambda":
            cuerpo = self.expr(e["body"])
            for x in reversed(self._params(e["argnames"])):
                cuerpo = f"(lambda {x}: {cuerpo})"
            return cuerpo
        if q == "expr:apply":
            return self.expr(e["func"]) + "".join(f"({self.expr(a)})" for a in e["args"])
        if q == "expr:constructor":
            args = "".join(f", {self.expr(a)}" for a in e["args"])
            return f"({e['name']!r}{args},)"
        if q == "expr:let":
            return f"(lambda {self.var(e['name'])}: {self.expr(e['body'])})({self.expr(e['nameval'])})"
        if q == "expr:case":
            s = f"s_{next(self._n)}"
            rama = f"_sin_caso({s})"
            for c in reversed(e["cases"]):
                p = c["pat"]
                if p["what"] != "pat:constructor":
                    raise ValueError(f"patrón no admitido: {p['what']}")
                cuerpo = self.expr(c["body"])
                if p["argnames"]:
                    cuerpo = (f"(lambda {', '.join(self._params(p['argnames']))}: {cuerpo})"
                              f"(*{s}[1:])")
                rama = f"({cuerpo} if {s}[0] == {p['name']!r} else {rama})"
            return f"(lambda {s}: {rama})({self.expr(e['expr'])})"
        raise ValueError(f"construcción no admitida: {q}")

    def modulo(self, programa: dict, procedencia: str) -> str:
        lineas = [
            "# SPDX-License-Identifier: MIT",
            "# GENERADO por tools/coq_a_python.py: NO EDITAR A MANO.",
            "# Es la extracción de las definiciones demostradas en formal/coq/Distinguir.v",
            f"# ({procedencia}). Lo comprueba tests/test_dl8b_distinguir_coq.py",
            "# (test_el_codigo_es_la_extraccion_de_la_demostracion).",
            "# ruff: noqa",
            '"""Búsqueda y comprobador de ``distinguir``, extraídos de Coq (véase',
            '``formal/README.md``). Valores: tuplas ``(constructor, args…)``."""',
            "",
            "",
            "def _sin_caso(s):",
            "    raise AssertionError(f'caso imposible en la extracción: {s!r}')",
            "",
        ]
        for d in programa["declarations"]:
            q = d["what"]
            if q in ("decl:ind", "decl:type"):
                continue
            items = d["fixlist"] if q == "decl:fixgroup" else [d]
            if q not in ("decl:fixgroup", "decl:term"):
                raise ValueError(f"declaración no admitida: {q}")
            for it in items:
                lineas.append(f"{self.glob(it['name'])} = {self.expr(it['value'])}")
                lineas.append("")
        lineas += [f"{x} = {self.glob(x)}" for x in EXPORTA]
        return "\n".join(lineas) + "\n"


def genera(directorio: str) -> str:
    """Compila la demostración en ``directorio``, extrae y traduce; devuelve el módulo."""
    shutil.copy(FUENTE, Path(directorio) / "Distinguir.v")
    for archivo, texto in (("Distinguir.v", None), ("Extraer.v", _EXTRAER)):
        if texto is not None:
            (Path(directorio) / archivo).write_text(texto, encoding="utf-8")
        r = subprocess.run(["coqc", "-Q", ".", "AC", archivo], cwd=directorio,
                           capture_output=True, text=True, timeout=900, check=False)
        if r.returncode != 0:
            raise RuntimeError(f"coqc {archivo}: {r.stdout}{r.stderr}")
        if archivo == "Distinguir.v" and "Axioms" in r.stdout:
            raise RuntimeError("la demostración depende de axiomas")
    programa = json.loads((Path(directorio) / "distinguir.json").read_text(encoding="utf-8"))
    sha = hashlib.sha256(FUENTE.read_bytes()).hexdigest()
    return Traductor().modulo(programa, f"SHA-256 de Distinguir.v: {sha}")


def main(argv: list[str]) -> int:
    with tempfile.TemporaryDirectory() as d:
        texto = genera(d)
    if "--comprobar" in argv:
        igual = DESTINO.exists() and DESTINO.read_text(encoding="utf-8") == texto
        print("coincide" if igual else "NO coincide: regenerar")
        return 0 if igual else 1
    DESTINO.write_text(texto, encoding="utf-8")
    print(f"escrito {DESTINO.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
