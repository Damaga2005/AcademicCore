"""DL-11, regla 11 de AGENTS.md: reservado 18, esquemas secuenciales vectoriales oficiales
de apuntes y controles resueltos de Disseny Digital (ETSETB, UPC; PDFs locales del usuario en
``ACADEMICCORE_DL11_ETSETB_DD_DIR``, fuera del repositorio):

- ``Teoría/Tema 3/DD-Tema3-v401-redux.pdf``:
  - p. 6 (T3-11): Latch D con MUX 2:1 realimentado (``Q⁺ = clk'·Q + clk·D``); **primera pasada
    sin ajustar**.
  - p. 7 (T3-13): Biestable D con reset asíncrono activo a 0 (VHDL oficial ``if nrst='0' then
    Q <= '0'; elsif clk'event and clk='1' then Q <= D``); **primera pasada sin ajustar**.
  - p. 10 arriba (T3-19): Máquina de 3 biestables D con 6 puertas (incl. XOR/XNOR) y diagrama de
    estados oficial ``0→2→4→6→0`` (``x=0``) / ``1→3→5→7→1`` (``x=1``).
  - p. 10 abajo (T3-20): Detector Mealy de tres ceros de 2 biestables D con 9 puertas y diagrama
    de estados oficial.
  - p. 11 abajo (T3-22): Detector Moore de tres ceros de 2 biestables D (reloj ``^`` en borde
    inferior) con 5 puertas y tabla oficial.
  - p. 12 abajo (T3-24): Máquina de 3 biestables D con 9 puertas y ecuaciones oficiales
    ``D2 = q2·x' + q1·x``, ``D1 = q1·x' + q0·x``, ``D0 = q0·x' + q2'·x``.
  - p. 13 abajo (T3-26): Detector Moore de tres ceros *one-hot* de 4 biestables D (``S`` en ``Q3``,
    ``R`` en ``Q2..Q0``) + 4 desmultiplexores 1:2 + 2 OR.
- ``Exámenes/Parciales/DD_Control_2026ts_v8.pdf``:
  - p. 1 (P2 Fig. 1, solución oficial en p. 6): Máquina Mealy de 2 biestables D (reloj ``^`` en
    borde inferior) con 3 puertas y ecuaciones oficiales ``z = x·Q1``, ``D1 = x·Q0``,
    ``D0 = (x + Q1 + Q0)'``.

Comparación: se alimenta cada recorte al motor público (``leer_imagen(..., "esquema")``) y se
evalúan las ecuaciones de estado siguiente y salidas producidas por el motor sobre todas las
combinaciones de estados y entradas frente a las tablas/ecuaciones oficiales. Tolerancia: ninguna.

Lo que esto NO demuestra: valida únicamente estos 8 esquemas oficiales de ETSETB, no la
exactitud general sobre cualquier esquema secuencial vectorial.
"""

from __future__ import annotations

import hashlib
import io
import itertools
import os
import shutil
import subprocess
import tempfile

import pytest

TEMA3 = os.path.join("Teoría", "Tema 3", "DD-Tema3-v401-redux.pdf")
CTRL26T = os.path.join("Exámenes", "Parciales", "DD_Control_2026ts_v8.pdf")

SHA256 = {
    TEMA3: "fd65aab8c1d88b11c053c179917d82ed12a85d88c9bb07c142c52b4a38acfa4e",
    CTRL26T: "ce5bd9ad951fb82f61c61db2a224d19d160b65726d94eda7e5517433d7d1914e",
}

RESOLUCION = 300

#: (id, fichero_relativo, pagina, caja_fraccion_(x0,y0,x1,y1))
CASOS = [
    ("etsetb-t3-11-latchd-mux", TEMA3, 6, (0.08, 0.165, 0.32, 0.295)),
    ("etsetb-t3-13-dff-nrst", TEMA3, 7, (0.525, 0.165, 0.80, 0.275)),
    ("etsetb-t3-19-mealy3dff", TEMA3, 10, (0.08, 0.14, 0.44, 0.42)),
    ("etsetb-t3-20-mealy2dff", TEMA3, 10, (0.08, 0.64, 0.455, 0.79)),
    ("etsetb-t3-22-moore2dff", TEMA3, 11, (0.60, 0.78, 0.97, 0.96)),
    ("etsetb-t3-24-moore3dff", TEMA3, 12, (0.63, 0.71, 0.96, 0.96)),
    ("etsetb-t3-26-onehot4dff", TEMA3, 13, (0.04, 0.80, 0.85, 0.98)),
    ("etsetb-ctrl26ts-p2-mealy2dff", CTRL26T, 1, (0.33, 0.69, 0.66, 0.87)),
]

SIN_AJUSTAR = {
    "etsetb-t3-11-latchd-mux": "coincide",
    "etsetb-t3-13-dff-nrst": "coincide",
    "etsetb-t3-19-mealy3dff": "sin_soporte",
    "etsetb-t3-20-mealy2dff": "sin_soporte",
    "etsetb-t3-22-moore2dff": "sin_soporte",
    "etsetb-t3-24-moore3dff": "sin_soporte",
    "etsetb-t3-26-onehot4dff": "sin_soporte",
    "etsetb-ctrl26ts-p2-mealy2dff": "sin_soporte",
}

ESTADO = {
    "etsetb-t3-11-latchd-mux": "coincide",
    "etsetb-t3-13-dff-nrst": "coincide",
    "etsetb-t3-19-mealy3dff": "coincide",
    "etsetb-t3-20-mealy2dff": "coincide",
    "etsetb-t3-22-moore2dff": "coincide",
    "etsetb-t3-24-moore3dff": "coincide",
    "etsetb-t3-26-onehot4dff": "coincide",
    "etsetb-ctrl26ts-p2-mealy2dff": "coincide",
}

PRIMERA_PASADA_COINCIDEN = sum(v == "coincide" for v in SIN_AJUSTAR.values())
AJUSTADOS = frozenset(k for k, v in SIN_AJUSTAR.items() if v != "coincide")
DISCREPAN = frozenset(k for k, v in ESTADO.items() if v.startswith("discrepa"))

#: Tabla oficial T3-19 (DD-Tema3-v401-redux.pdf p. 10 arriba): ((q2, q1, q0), x) -> (q2+, q1+, q0+)
TABLA_T3_19 = {
    ((0, 0, 0), 0): (0, 1, 0), ((0, 0, 0), 1): (0, 0, 1),
    ((0, 0, 1), 0): (0, 0, 0), ((0, 0, 1), 1): (0, 1, 1),
    ((0, 1, 0), 0): (1, 0, 0), ((0, 1, 0), 1): (0, 1, 1),
    ((0, 1, 1), 0): (0, 1, 0), ((0, 1, 1), 1): (1, 0, 1),
    ((1, 0, 0), 0): (1, 1, 0), ((1, 0, 0), 1): (1, 0, 1),
    ((1, 0, 1), 0): (1, 0, 0), ((1, 0, 1), 1): (1, 1, 1),
    ((1, 1, 0), 0): (0, 0, 0), ((1, 1, 0), 1): (1, 1, 1),
    ((1, 1, 1), 0): (1, 1, 0), ((1, 1, 1), 1): (0, 0, 1),
}

#: Tabla oficial T3-20 (detector Mealy de 3 ceros, p. 10 abajo): ((q1, q0), x) -> ((q1+, q0+), z)
TABLA_T3_20 = {
    ((0, 0), 0): ((0, 1), 0), ((0, 0), 1): ((0, 0), 0),
    ((0, 1), 0): ((1, 0), 0), ((0, 1), 1): ((0, 0), 0),
    ((1, 0), 0): ((1, 0), 1), ((1, 0), 1): ((0, 0), 0),
    ((1, 1), 0): ((0, 1), 0), ((1, 1), 1): ((0, 0), 0),
}

#: Tabla oficial T3-22 (detector Moore de 3 ceros, p. 11 abajo): ((q1, q0), x) -> ((q1+, q0+), z)
TABLA_T3_22 = {
    ((0, 0), 0): ((0, 1), 0), ((0, 0), 1): ((0, 0), 0),
    ((0, 1), 0): ((1, 0), 0), ((0, 1), 1): ((0, 0), 0),
    ((1, 0), 0): ((1, 1), 0), ((1, 0), 1): ((0, 0), 0),
    ((1, 1), 0): ((1, 1), 1), ((1, 1), 1): ((0, 0), 1),
}

#: Tabla oficial T3-26 (detector Moore de 3 ceros one-hot, p. 13 abajo):
#: ((q3, q2, q1, q0), x) -> (q3+, q2+, q1+, q0+)
TABLA_T3_26 = {
    ((1, 0, 0, 0), 0): (0, 1, 0, 0), ((1, 0, 0, 0), 1): (1, 0, 0, 0),
    ((0, 1, 0, 0), 0): (0, 0, 1, 0), ((0, 1, 0, 0), 1): (1, 0, 0, 0),
    ((0, 0, 1, 0), 0): (0, 0, 0, 1), ((0, 0, 1, 0), 1): (1, 0, 0, 0),
    ((0, 0, 0, 1), 0): (0, 0, 0, 1), ((0, 0, 0, 1), 1): (1, 0, 0, 0),
}


def _directorio() -> str:
    d = os.environ.get("ACADEMICCORE_DL11_ETSETB_DD_DIR", "").strip()
    if not d:
        pytest.skip("ACADEMICCORE_DL11_ETSETB_DD_DIR no está definido (PDFs locales del usuario)")
    if not os.path.isdir(d):
        pytest.skip(f"no existe el directorio {d}")
    return d


@pytest.fixture(scope="module")
def imagen():
    if shutil.which("tesseract") is None:
        pytest.skip("tesseract no está instalado")
    if shutil.which("pdftoppm") is None:
        pytest.skip("pdftoppm no está instalado")
    from PIL import Image

    raiz = _directorio()
    rutas = {}
    for rel, esperado in SHA256.items():
        ruta = os.path.join(raiz, rel)
        if not os.path.isfile(ruta):
            pytest.skip(f"falta {ruta}")
        h = hashlib.sha256(open(ruta, "rb").read()).hexdigest()
        assert h == esperado, f"SHA-256 distinto en {rel}: {h}"
        rutas[rel] = ruta

    tmp = tempfile.mkdtemp(prefix="dl11_r18_")
    paginas: dict[tuple[str, int], str] = {}

    def leer(caso) -> bytes:
        _cid, rel, pag, frac = caso
        clave = (rel, pag)
        if clave not in paginas:
            pref = os.path.join(tmp, f"{abs(hash(rel)) % 100000}_p{pag}")
            subprocess.run(
                ["pdftoppm", "-png", "-r", str(RESOLUCION), "-f", str(pag), "-l", str(pag),
                 rutas[rel], pref],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            cands = sorted(f for f in os.listdir(tmp)
                           if f.startswith(os.path.basename(pref) + "-") and f.endswith(".png"))
            assert len(cands) == 1
            paginas[clave] = os.path.join(tmp, cands[0])
        im = Image.open(paginas[clave])
        w, h = im.size
        x0, y0, x1, y1 = frac
        rec = im.crop((int(w * x0), int(h * y0), int(w * x1), int(h * y1))).convert("L")
        b = io.BytesIO()
        rec.save(b, "PNG")
        return b.getvalue()

    yield leer
    shutil.rmtree(tmp, ignore_errors=True)


def _var_entrada(exprs, excluir: set[str]) -> str | None:
    from academic_core.domain.digital.boolean.expr import variables

    vars_ = set()
    for e in exprs:
        vars_ |= set(variables(e))
    libres = sorted(vars_ - excluir)
    return libres[0] if len(libres) == 1 else None


def _resultado(caso, imagen):
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.domain.digital.boolean.expr import evaluate

    lec = LI.leer_imagen(imagen(caso), "esquema").lectura
    if lec.error is not None:
        assert not lec.expresiones and not lec.estados
        return "sin_soporte"
    ests = list(lec.estados)
    sal = {n.upper(): e for n, e in lec.expresiones}
    cid = caso[0]

    if cid == "etsetb-t3-11-latchd-mux":
        if len(ests) != 1:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        eq = ests[0]
        v_clk = _var_entrada([eq.siguiente], {eq.nombre, "D"})
        if v_clk is None:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        for q, d, clk in itertools.product((0, 1), repeat=3):
            env = {eq.nombre: q, "D": d, v_clk: clk}
            if int(evaluate(eq.siguiente, env)) != (d if clk else q):
                return "discrepa" if lec.revisar else "discrepa_silenciosa"
        return "coincide"

    if cid == "etsetb-t3-13-dff-nrst":
        if len(ests) != 1:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        eq = ests[0]
        if eq.clase != "DFF" or eq.reloj is None or eq.clr is None:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        for d in (0, 1):
            if int(evaluate(eq.siguiente, {"D": d})) != d:
                return "discrepa" if lec.revisar else "discrepa_silenciosa"
        return "coincide"

    if cid == "etsetb-t3-19-mealy3dff":
        if len(ests) != 3:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        e2, e1, e0 = ests
        v_x = _var_entrada([e2.siguiente, e1.siguiente, e0.siguiente],
                           {e2.nombre, e1.nombre, e0.nombre})
        if v_x is None:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        for (q2, q1, q0), x in TABLA_T3_19:
            env = {e2.nombre: q2, e1.nombre: q1, e0.nombre: q0, v_x: x}
            nxt = (
                int(evaluate(e2.siguiente, env)),
                int(evaluate(e1.siguiente, env)),
                int(evaluate(e0.siguiente, env)),
            )
            if nxt != TABLA_T3_19[((q2, q1, q0), x)]:
                return "discrepa" if lec.revisar else "discrepa_silenciosa"
        return "coincide"

    if cid == "etsetb-t3-20-mealy2dff":
        if len(ests) != 2 or "Z" not in sal:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        e1, e0 = ests
        v_x = _var_entrada([e1.siguiente, e0.siguiente, sal["Z"]], {e1.nombre, e0.nombre})
        if v_x is None:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        for (q1, q0), x in TABLA_T3_20:
            env = {e1.nombre: q1, e0.nombre: q0, v_x: x}
            nxt = (int(evaluate(e1.siguiente, env)), int(evaluate(e0.siguiente, env)))
            z = int(evaluate(sal["Z"], env))
            if (nxt, z) != TABLA_T3_20[((q1, q0), x)]:
                return "discrepa" if lec.revisar else "discrepa_silenciosa"
        return "coincide"

    if cid == "etsetb-t3-22-moore2dff":
        if len(ests) != 2 or "Z" not in sal:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        e1, e0 = ests
        v_x = _var_entrada([e1.siguiente, e0.siguiente, sal["Z"]], {e1.nombre, e0.nombre})
        if v_x is None:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        for (q1, q0), x in TABLA_T3_22:
            env = {e1.nombre: q1, e0.nombre: q0, v_x: x}
            nxt = (int(evaluate(e1.siguiente, env)), int(evaluate(e0.siguiente, env)))
            z = int(evaluate(sal["Z"], env))
            if (nxt, z) != TABLA_T3_22[((q1, q0), x)]:
                return "discrepa" if lec.revisar else "discrepa_silenciosa"
        return "coincide"

    if cid == "etsetb-t3-24-moore3dff":
        if len(ests) != 3:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        e2, e1, e0 = ests
        v_x = _var_entrada([e2.siguiente, e1.siguiente, e0.siguiente],
                           {e2.nombre, e1.nombre, e0.nombre})
        if v_x is None:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        for q2, q1, q0, x in itertools.product((0, 1), repeat=4):
            env = {e2.nombre: q2, e1.nombre: q1, e0.nombre: q0, v_x: x}
            nxt = (
                int(evaluate(e2.siguiente, env)),
                int(evaluate(e1.siguiente, env)),
                int(evaluate(e0.siguiente, env)),
            )
            esp = (
                int(bool((q2 and not x) or (q1 and x))),
                int(bool((q1 and not x) or (q0 and x))),
                int(bool((q0 and not x) or ((not q2) and x))),
            )
            if nxt != esp:
                return "discrepa" if lec.revisar else "discrepa_silenciosa"
        return "coincide"

    if cid == "etsetb-t3-26-onehot4dff":
        if len(ests) != 4:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        e3, e2, e1, e0 = ests
        v_x = _var_entrada([e.siguiente for e in ests], {e.nombre for e in ests})
        if v_x is None or e3.pre is None or e2.clr is None or e1.clr is None or e0.clr is None:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        for (q3, q2, q1, q0), x in TABLA_T3_26:
            env = {e3.nombre: q3, e2.nombre: q2, e1.nombre: q1, e0.nombre: q0, v_x: x}
            nxt = tuple(int(evaluate(e.siguiente, env)) for e in ests)
            if nxt != TABLA_T3_26[((q3, q2, q1, q0), x)]:
                return "discrepa" if lec.revisar else "discrepa_silenciosa"
        return "coincide"

    if cid == "etsetb-ctrl26ts-p2-mealy2dff":
        if len(ests) != 2 or "Z" not in sal:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        e1, e0 = ests
        v_x = _var_entrada([e1.siguiente, e0.siguiente, sal["Z"]], {e1.nombre, e0.nombre})
        if v_x is None:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        for q1, q0, x in itertools.product((0, 1), repeat=3):
            env = {e1.nombre: q1, e0.nombre: q0, v_x: x}
            d1 = int(evaluate(e1.siguiente, env))
            d0 = int(evaluate(e0.siguiente, env))
            z = int(evaluate(sal["Z"], env))
            if (d1, d0, z) != (int(bool(x and q0)), int(not (x or q1 or q0)), int(bool(x and q1))):
                return "discrepa" if lec.revisar else "discrepa_silenciosa"
        return "coincide"

    raise AssertionError(f"caso desconocido: {cid}")


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0]) for c in CASOS])
def test_caso_reservado18(caso, imagen):
    assert _resultado(caso, imagen) == ESTADO[caso[0]]
    assert ESTADO[caso[0]] in ("coincide", "sin_soporte")


def test_tablas_oficiales_r18_completas():
    assert len(TABLA_T3_19) == 16
    assert len(TABLA_T3_20) == 8
    assert len(TABLA_T3_22) == 8
    assert len(TABLA_T3_26) == 8
    assert set(ESTADO) == {c[0] for c in CASOS}
