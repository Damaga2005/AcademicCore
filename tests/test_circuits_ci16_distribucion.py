# SPDX-License-Identifier: MIT
"""CI-16 D9 (§19.1): los PDF de exámenes no se incrustan y las transcripciones no se distribuyen.

Qué comprueba, sobre los ficheros del repositorio y la configuración de empaquetado:
- no hay **ningún PDF** en el árbol del repositorio (fuera de `.git`, entornos y cachés);
- la rueda (`pyproject.toml`) solo empaqueta `src/`: las transcripciones de exámenes, que viven en
  `tests/`, no entran;
- el ejecutable de Windows (`packaging/windows/academicore.spec`) no añade como datos nada de
  `tests/` ni ningún PDF, y excluye `pytest`;
- cada transcripción de exámenes o problemas resueltos de Circuitos (`tests/test_circuits*.py`
  que la regla `_es_transcripcion` reconoce) lleva la marca `local-only` de §19.1 (D17), y ningún
  fichero sin esa regla la lleva; ningún fichero de `src/` lleva la marca;
- ningún módulo de `src/` importa de `tests` (si lo hiciera, PyInstaller arrastraría las
  transcripciones al seguir las importaciones);
- `circuits/examenes.py`, el único módulo de Circuitos en `src` con «examen» en el nombre, cita
  como fuente secciones del spec o del catálogo, no exámenes con año o convocatoria.

Qué **no** demuestra:
- el contenido real del ejecutable de Windows: no se ha construido aquí (la rueda sí se construyó
  a mano el 2026-11-24 y tenía 908 ficheros, ningún PDF y nada de `tests/`; ver la matriz);
- que el inventario de transcripciones sea completo: es una regla (nombre del fichero o un examen
  con año en el texto) revisada a mano el 2026-11-25; una transcripción que no la cumpla se escapa;
- otros laboratorios: `domain/circuits/physics/examens_upc_electromagnetisme.py` (Física, fuera del
  alcance de Circuitos) sí está en `src` y entra en la rueda.
"""

from __future__ import annotations

import ast
import re
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SRC = RAIZ / "src"
FUERA = {".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", "build", "dist",
         ".ruff_cache", ".mypy_cache", "guias_upc"}


def _ficheros(raiz: Path):
    for p in raiz.rglob("*"):
        if any(parte in FUERA for parte in p.relative_to(raiz).parts):
            continue
        if p.is_file():
            yield p


def test_no_hay_ningun_pdf_en_el_repositorio():
    pdfs = [str(p.relative_to(RAIZ)) for p in _ficheros(RAIZ) if p.suffix.lower() == ".pdf"]
    assert pdfs == []


def test_la_rueda_solo_empaqueta_src():
    datos = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))
    setuptools = datos["tool"]["setuptools"]
    assert setuptools["packages"]["find"]["where"] == ["src"]
    assert "data-files" not in setuptools
    for patrones in setuptools.get("package-data", {}).values():
        for pat in patrones:
            assert ".pdf" not in pat.lower() and "tests" not in pat.lower()


def test_el_ejecutable_no_lleva_pruebas_ni_pdf():
    spec = (RAIZ / "packaging" / "windows" / "academicore.spec").read_text(encoding="utf-8")
    datas = spec[spec.index("datas=["):spec.index("],", spec.index("datas=["))]
    assert "tests" not in datas and ".pdf" not in datas.lower()
    assert re.search(r'excludes=\[[^\]]*"pytest"', spec)


def test_ningun_modulo_de_src_importa_de_tests():
    malos = []
    for p in SRC.rglob("*.py"):
        arbol = ast.parse(p.read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            nombres = ([a.name for a in nodo.names] if isinstance(nodo, ast.Import)
                       else [nodo.module or ""] if isinstance(nodo, ast.ImportFrom) else [])
            malos += [f"{p.relative_to(SRC)}: {n}" for n in nombres
                      if n == "tests" or n.startswith(("tests.", "conftest"))]
    assert malos == []


MARCA = "# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye"
_NOMBRE_TRANSCRIPCION = re.compile(r"upc|examen|parcial|ocw|tudelft|resuelt|oficial|garcia|_cce_")  # 2026-11-29: «_cce_» (antes «cce_20»: se escapaba ejercicios_cce_transitorios)
_EXAMEN_CON_ANO = re.compile(
    r"(?i)\b(examen|exam|parcial|final|convocatoria|quiz)\b[^\n]{0,40}\b(19|20)[0-9]{2}\b")


def _es_transcripcion(p: Path) -> bool:
    texto = p.read_text(encoding="utf-8").replace(MARCA, "")
    return bool(_NOMBRE_TRANSCRIPCION.search(p.name) or _EXAMEN_CON_ANO.search(texto))


def test_las_transcripciones_llevan_la_marca_local_only():
    ficheros = [p for p in sorted((RAIZ / "tests").glob("test_circuits*.py"))
                if p.name != Path(__file__).name]
    transcripciones = {p.name for p in ficheros if _es_transcripcion(p)}
    marcadas = {p.name for p in ficheros
                if MARCA in p.read_text(encoding="utf-8").splitlines()[:3]}
    assert len(transcripciones) >= 60                       # el inventario del 2026-11-25: 65
    assert sorted(transcripciones - marcadas) == [], "transcripción sin la marca local-only"
    assert sorted(marcadas - transcripciones) == [], "marca local-only en algo que no es transcripción"


def test_ningun_fichero_de_src_lleva_la_marca():
    assert [str(p.relative_to(SRC)) for p in SRC.rglob("*.py")
            if "local-only" in p.read_text(encoding="utf-8")] == []


def test_los_casos_dorados_de_src_citan_el_spec_no_examenes():
    from academic_core.domain.circuits.circuits.examenes import CASOS
    assert len(CASOS) >= 20
    examen = re.compile(r"(?i)\b(19|20)\d{2}\b|convocatoria|parcial|final\b|upc|etsetb")
    assert [(c.id, c.fuente) for c in CASOS if examen.search(c.fuente)] == []


def test_la_deteccion_no_es_ciega(tmp_path):
    """Contraejemplos de las comprobaciones de arriba."""
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "examen.PDF").write_bytes(b"%PDF-1.4")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "x.pdf").write_bytes(b"")
    assert [p.name for p in _ficheros(tmp_path) if p.suffix.lower() == ".pdf"] == ["examen.PDF"]
    examen = re.compile(r"(?i)\b(19|20)\d{2}\b|convocatoria|parcial|final\b|upc|etsetb")
    assert examen.search("Final 18-19 UPC") and examen.search("Parcial 2022")
    assert not examen.search("CIRCUITS_LAB §9.8 (ejemplo BJT por divisor)")


def test_la_regla_de_transcripciones_no_es_ciega(tmp_path):
    """Contraejemplos: reconoce un examen con año y no un identificador con un número."""
    examen = tmp_path / "test_circuits_x.py"
    examen.write_text('"""Examen final 2019, problema 3."""\n', encoding="utf-8")
    por_nombre = tmp_path / "test_circuits_upc_y.py"
    por_nombre.write_text("x = 1\n", encoding="utf-8")
    codigo = tmp_path / "test_circuits_z.py"
    codigo.write_text("def extremos_parciales(t, n=2048):\n    pass\n", encoding="utf-8")
    assert _es_transcripcion(examen) and _es_transcripcion(por_nombre)
    assert not _es_transcripcion(codigo)
