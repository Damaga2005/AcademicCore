"""DL-11, regla 11 de AGENTS.md: reservado 17, esquemas secuenciales vectoriales oficiales
de exámenes finales resueltos de Disseny Digital (ETSETB, UPC; PDFs locales del usuario en
``ACADEMICCORE_DL11_ETSETB_EXAMS_DIR``, fuera del repositorio):

- ``DD_ExF_QT25.pdf`` p. 11 (P3a): máquina *one-hot* de 4 estados (``S0``..``S3``, con ``S0``
  complementado por reset a 0) y 2 desmultiplexores 1:2 en trapecio; **coincide en primera
  pasada sin ajustar** tras añadir soporte genérico de DEMUX 1:2ⁿ.
- ``DD_ExF_24ts.pdf`` p. 7 (P3a): máquina *one-hot* de 2 estados (``Espera`` con burbuja en
  ``Q`` y ``NOR`` en ``D``, ``Opera`` con ``OR`` en ``D``), 2 desmultiplexores 1:2 y 6 salidas
  (``LD_X``, ``LD_Y``, ``CL_R``, ``CE_Y``, ``LD_R``, ``Fi``); ajustado con respaldo Otsu en
  cajas sombreadas, borrado de bordes en negrita (`±(g+2)`), emparejamiento direccional de
  pentágonos y burbuja directa en ``Q`` de biestable.

Comparación: se alimenta cada recorte al motor público (``leer_imagen(..., "esquema")``) y
se evalúan las ecuaciones de estado siguiente y salidas producidas por el motor sobre todos
los estados válidos *one-hot* y combinaciones de entradas frente a las tablas oficiales de
los exámenes. Tolerancia: ninguna.

Lo que esto NO demuestra: valida únicamente estos exámenes oficiales de ETSETB, no la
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

EX_QT25 = os.path.join("Finales", "DD_ExF_QT25.pdf")
EX_24TS = os.path.join("Finales", "DD_ExF_24ts.pdf")
EX_24PS = os.path.join("Finales", "DD_ExF_24ps.pdf")
EX_23TS = os.path.join("Finales", "DD_ExF_23ts.pdf")
EX_26PS = os.path.join("Finales", "DD_ExF_26ps_teoria_v10.pdf")

SHA256 = {
    EX_QT25: "b21ad836d2dff264aa2e515efc341144332e1b7e5322297f30848a3a2fe68684",
    EX_24TS: "cce404ddb0ffa6fafddc443ef87c83456e56a17147600cece1f4056524190e6e",
    EX_24PS: "3b31ed59079830e5df1d4f638162b20a354b48a271f2390a5cafc23a8820a13a",
    EX_23TS: "e5b345b87c0ce0185eca9b4c4fc8f1b1096334b75b0f1dfa2e91cf8c2f8932b5",
    EX_26PS: "2e535b4638b3ad57c1dc90110997329d9e741f7a351469b9fa08a43aa534d4f8",
}

RESOLUCION = 300

#: (id, fichero_relativo, pagina, caja_fraccion_(x0,y0,x1,y1))
CASOS = [
    ("etsetb-qt25-p3a-onehot4dff", EX_QT25, 11, (0.08, 0.09, 0.92, 0.305)),
    ("etsetb-24ts-p3a-onehot2dff", EX_24TS, 7, (0.36, 0.04, 0.92, 0.26)),
    ("etsetb-24ps-q2-onehot3dff", EX_24PS, 5, (0.18, 0.58, 0.84, 0.77)),
    ("etsetb-23ts-p2-moore2dff", EX_23TS, 2, (0.26, 0.44, 0.74, 0.61)),
    ("etsetb-26ps-p1d-onehot4dff", EX_26PS, 5, (0.14, 0.43, 0.90, 0.605)),
]

SIN_AJUSTAR = {
    "etsetb-qt25-p3a-onehot4dff": "coincide",
    "etsetb-24ts-p3a-onehot2dff": "sin_soporte",
    "etsetb-24ps-q2-onehot3dff": "sin_soporte",
    "etsetb-23ts-p2-moore2dff": "sin_soporte",
    "etsetb-26ps-p1d-onehot4dff": "coincide",
}

ESTADO = {
    "etsetb-qt25-p3a-onehot4dff": "coincide",
    "etsetb-24ts-p3a-onehot2dff": "coincide",
    "etsetb-24ps-q2-onehot3dff": "coincide",
    "etsetb-23ts-p2-moore2dff": "coincide",
    "etsetb-26ps-p1d-onehot4dff": "coincide",
}

AJUSTADOS = frozenset({"etsetb-24ts-p3a-onehot2dff", "etsetb-24ps-q2-onehot3dff", "etsetb-23ts-p2-moore2dff"})
DISCREPAN = frozenset(k for k, v in ESTADO.items() if v.startswith("discrepa"))


#: Tabla oficial de DD_ExF_24ts P3a (p. 7):
#: (Espera, Opera), (inici, TC) -> ((Espera+, Opera+), LD_X, LD_Y, CL_R, CE_Y, LD_R, Fi)
TABLA_24TS = {
    ((1, 0), (0, 0)): ((1, 0), 0, 0, 0, 0, 0, 0),
    ((1, 0), (0, 1)): ((1, 0), 0, 0, 0, 0, 0, 0),
    ((1, 0), (1, 0)): ((0, 1), 1, 1, 1, 0, 0, 0),
    ((1, 0), (1, 1)): ((0, 1), 1, 1, 1, 0, 0, 0),
    ((0, 1), (0, 0)): ((0, 1), 0, 0, 0, 1, 1, 0),
    ((0, 1), (1, 0)): ((0, 1), 0, 0, 0, 1, 1, 0),
    ((0, 1), (0, 1)): ((1, 0), 0, 0, 0, 1, 0, 1),
    ((0, 1), (1, 1)): ((1, 0), 0, 0, 0, 1, 0, 1),
}

#: Tabla oficial de DD_ExF_QT25 P3a (p. 11):
#: (S0, S1, S2, S3), (C, D) -> ((S0+, S1+, S2+, S3+), RST, LD, Ck)
TABLA_QT25 = {
    ((1, 0, 0, 0), (0, 0)): ((1, 0, 0, 0), 0, 0, 0),
    ((1, 0, 0, 0), (0, 1)): ((1, 0, 0, 0), 0, 0, 0),
    ((1, 0, 0, 0), (1, 0)): ((0, 1, 0, 0), 0, 0, 0),
    ((1, 0, 0, 0), (1, 1)): ((0, 1, 0, 0), 0, 0, 0),
    ((0, 1, 0, 0), (0, 0)): ((0, 0, 1, 0), 1, 0, 0),
    ((0, 1, 0, 0), (0, 1)): ((0, 0, 1, 0), 1, 0, 0),
    ((0, 1, 0, 0), (1, 0)): ((0, 0, 1, 0), 1, 0, 0),
    ((0, 1, 0, 0), (1, 1)): ((0, 0, 1, 0), 1, 0, 0),
    ((0, 0, 1, 0), (0, 0)): ((0, 0, 0, 1), 0, 1, 0),
    ((0, 0, 1, 0), (0, 1)): ((0, 0, 0, 1), 0, 1, 0),
    ((0, 0, 1, 0), (1, 0)): ((0, 0, 0, 1), 0, 1, 0),
    ((0, 0, 1, 0), (1, 1)): ((0, 0, 0, 1), 0, 1, 0),
    ((0, 0, 0, 1), (0, 0)): ((0, 0, 0, 1), 0, 0, 1),
    ((0, 0, 0, 1), (1, 0)): ((0, 0, 0, 1), 0, 0, 1),
    ((0, 0, 0, 1), (0, 1)): ((1, 0, 0, 0), 0, 0, 0),
    ((0, 0, 0, 1), (1, 1)): ((1, 0, 0, 0), 0, 0, 0),
}


#: Tabla oficial de DD_ExF_26ps P1d (p. 5):
#: (S0, S1, S2, S3), INI -> ((S0+, S1+, S2+, S3+), LD2, LD4, LD5)
TABLA_26PS = {
    ((1, 0, 0, 0), 0): ((1, 0, 0, 0), 0, 0, 0),
    ((1, 0, 0, 0), 1): ((0, 1, 0, 0), 0, 0, 0),
    ((0, 1, 0, 0), 0): ((0, 0, 1, 0), 1, 0, 0),
    ((0, 1, 0, 0), 1): ((0, 0, 1, 0), 1, 0, 0),
    ((0, 0, 1, 0), 0): ((0, 0, 0, 1), 0, 1, 0),
    ((0, 0, 1, 0), 1): ((0, 0, 0, 1), 0, 1, 0),
    ((0, 0, 0, 1), 0): ((1, 0, 0, 0), 0, 0, 1),
    ((0, 0, 0, 1), 1): ((1, 0, 0, 0), 0, 0, 1),
}

#: Ecuaciones oficiales de DD_ExF_23ts P2 Fig 1 (p. 8):
#: z0 = q0', z1 = q1'*q0, z2 = q1*q0, q1+ = z1 + q0*end', q0+ = z1 + q0*end' + q0'*start
TABLA_23TS_OUT = {
    (0, 0): (1, 0, 0),
    (0, 1): (0, 1, 0),
    (1, 0): (1, 0, 0),
    (1, 1): (0, 0, 1),
}


#: Tabla oficial de DD_ExF_24ps Q2 (p. 5):
#: (S0, S1, S2), (stop, start) -> ((S0+, S1+, S2+), Z0, Z1, Z2)
TABLA_24PS = {
    ((1, 0, 0), (0, 0)): ((1, 0, 0), 0, 0, 0),
    ((1, 0, 0), (1, 0)): ((1, 0, 0), 0, 0, 0),
    ((1, 0, 0), (0, 1)): ((0, 1, 0), 0, 0, 0),
    ((1, 0, 0), (1, 1)): ((0, 1, 0), 0, 0, 0),
    ((0, 1, 0), (0, 0)): ((0, 0, 1), 1, 1, 0),
    ((0, 1, 0), (0, 1)): ((0, 0, 1), 1, 1, 0),
    ((0, 1, 0), (1, 0)): ((0, 0, 1), 1, 1, 0),
    ((0, 1, 0), (1, 1)): ((0, 0, 1), 1, 1, 0),
    ((0, 0, 1), (0, 0)): ((0, 1, 0), 0, 1, 0),
    ((0, 0, 1), (0, 1)): ((0, 1, 0), 0, 1, 0),
    ((0, 0, 1), (1, 0)): ((1, 0, 0), 0, 1, 1),
    ((0, 0, 1), (1, 1)): ((1, 0, 0), 0, 1, 1),
}


def _exigido() -> bool:
    return "reservado17" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def imagen():
    raiz = os.environ.get("ACADEMICCORE_DL11_ETSETB_EXAMS_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_DL11_ETSETB_EXAMS_DIR (PDFs oficiales de ETSETB)")
    if shutil.which("pdftoppm") is None:
        falta.append("pdftoppm (Poppler)")
    from academic_core.infrastructure import vision as V
    falta += V.disponibilidad()["falta"]
    try:
        import PIL  # noqa: F401
    except ImportError:
        falta.append("Pillow")
    if falta:
        if _exigido():
            pytest.fail("faltan: " + "; ".join(falta))
        pytest.skip("reservado 17 NO verificado; faltan: " + "; ".join(falta))
    from PIL import Image
    tmp = tempfile.mkdtemp(prefix="dl11-res17-")

    def leer(caso) -> bytes:
        _id, rel, pag, frac = caso
        ruta = os.path.join(raiz, rel)
        with open(ruta, "rb") as fh:
            assert hashlib.sha256(fh.read()).hexdigest() == SHA256[rel], ruta
        salida = os.path.join(tmp, f"{os.path.basename(rel)}-{pag}-{RESOLUCION}")
        if not os.path.exists(salida + ".png"):
            subprocess.run(["pdftoppm", "-r", str(RESOLUCION), "-png",
                            "-f", str(pag), "-l", str(pag), "-singlefile",
                            ruta, salida], capture_output=True, check=True)
        im = Image.open(salida + ".png")
        w, h = im.size
        x0, y0, x1, y1 = frac
        rec = im.crop((int(w * x0), int(h * y0), int(w * x1), int(h * y1))).convert("L")
        b = io.BytesIO()
        rec.save(b, "PNG")
        return b.getvalue()

    yield leer
    shutil.rmtree(tmp, ignore_errors=True)


def _resultado(caso, imagen):
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.domain.digital.boolean.expr import evaluate

    lec = LI.leer_imagen(imagen(caso), "esquema").lectura
    if lec.error is not None:
        assert not lec.expresiones and not lec.estados
        return "sin_soporte"
    ests = list(lec.estados)
    sal = {n.upper(): e for n, e in lec.expresiones}

    if caso[0] == "etsetb-24ts-p3a-onehot2dff":
        if len(ests) != 2:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        e_esp, e_op = ests[0], ests[1]
        # e_esp es el DFF de Espera (con burbuja en Q, de modo que Espera = NOT(e_esp.nombre))
        n_esp, n_op = e_esp.nombre, e_op.nombre
        claves_sal = ("LDX", "LDY", "CL", "CEY", "LD", "F1")
        if not all(k in sal for k in claves_sal):
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        for (esp, op), (ini, tc) in itertools.product([(1, 0), (0, 1)], itertools.product((0, 1), repeat=2)):
            env = {n_esp: 1 - esp, n_op: op, "C": ini, "D": tc}
            nxt = (1 - int(evaluate(e_esp.siguiente, env)), int(evaluate(e_op.siguiente, env)))
            outs = tuple(int(evaluate(sal[k], env)) for k in claves_sal)
            if (nxt, *outs) != TABLA_24TS[((esp, op), (ini, tc))]:
                return "discrepa" if lec.revisar else "discrepa_silenciosa"
        return "coincide"

    if caso[0] == "etsetb-qt25-p3a-onehot4dff":
        if len(ests) != 4:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        e0, e1, e2, e3 = ests
        claves_sal = ("RST", "LD", "CK")
        if not all(k in sal for k in claves_sal):
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        for (s0, s1, s2, s3), (c, d) in itertools.product(
            [(1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)],
            itertools.product((0, 1), repeat=2),
        ):
            # e0 tiene reset a 0 con burbuja en Q (S0_activo = NOT(e0.nombre))
            env = {e0.nombre: 1 - s0, e1.nombre: s1, e2.nombre: s2, e3.nombre: s3, "C": c, "D": d}
            nxt = (
                1 - int(evaluate(e0.siguiente, env)),
                int(evaluate(e1.siguiente, env)),
                int(evaluate(e2.siguiente, env)),
                int(evaluate(e3.siguiente, env)),
            )
            outs = tuple(int(evaluate(sal[k], env)) for k in claves_sal)
            if (nxt, *outs) != TABLA_QT25[((s0, s1, s2, s3), (c, d))]:
                return "discrepa" if lec.revisar else "discrepa_silenciosa"
        return "coincide"

    if caso[0] == "etsetb-26ps-p1d-onehot4dff":
        if len(ests) != 4:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        e0, e1, e2, e3 = ests
        claves_sal = ("LD2", "LD4", "LD5")
        if not all(k in sal for k in claves_sal):
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        for (s0, s1, s2, s3), ini in itertools.product(
            [(1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)], (0, 1)
        ):
            env = {e0.nombre: 1 - s0, e1.nombre: s1, e2.nombre: s2, e3.nombre: s3, "C": ini}
            nxt = (
                1 - int(evaluate(e0.siguiente, env)),
                int(evaluate(e1.siguiente, env)),
                int(evaluate(e2.siguiente, env)),
                int(evaluate(e3.siguiente, env)),
            )
            outs = tuple(int(evaluate(sal[k], env)) for k in claves_sal)
            if (nxt, *outs) != TABLA_26PS[((s0, s1, s2, s3), ini)]:
                return "discrepa" if lec.revisar else "discrepa_silenciosa"
        return "coincide"

    if caso[0] == "etsetb-24ps-q2-onehot3dff":
        if len(ests) != 3:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        e0, e1, e2 = ests
        claves_sal = ("Z0", "Z1", "Z2")
        if not all(k in sal for k in claves_sal):
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        for (s0, s1, s2), (stop, start) in itertools.product(
            [(1, 0, 0), (0, 1, 0), (0, 0, 1)],
            itertools.product((0, 1), repeat=2),
        ):
            # e0 tiene inversor en Q y NOR en D (S0 = NOT(e0.nombre)); A=stop, B=Start
            env = {e0.nombre: 1 - s0, e1.nombre: s1, e2.nombre: s2, "A": stop, "B": start}
            nxt = (
                1 - int(evaluate(e0.siguiente, env)),
                int(evaluate(e1.siguiente, env)),
                int(evaluate(e2.siguiente, env)),
            )
            outs = tuple(int(evaluate(sal[k], env)) for k in claves_sal)
            if (nxt, *outs) != TABLA_24PS[((s0, s1, s2), (stop, start))]:
                return "discrepa" if lec.revisar else "discrepa_silenciosa"
        return "coincide"

    if caso[0] == "etsetb-23ts-p2-moore2dff":
        if len(ests) != 2 or not {"Z0", "Z1", "Z2"} <= set(sal):
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        eq1, eq0 = ests[0], ests[1]
        for q1, q0 in itertools.product((0, 1), repeat=2):
            env_out = {eq1.nombre: q1, eq0.nombre: q0}
            z0 = int(evaluate(sal["Z0"], env_out))
            z1 = int(evaluate(sal["Z1"], env_out))
            z2 = int(evaluate(sal["Z2"], env_out))
            if (z0, z1, z2) != TABLA_23TS_OUT[(q1, q0)]:
                return "discrepa" if lec.revisar else "discrepa_silenciosa"
            for end, start in itertools.product((0, 1), repeat=2):
                # conectores nombrados en el dibujo: A=end, B=start, E=z1, C0=q0
                env_st = {"A": end, "B": start, "E": z1, "C0": q0}
                nq1 = int(evaluate(eq1.siguiente, env_st))
                nq0 = int(evaluate(eq0.siguiente, env_st))
                esp_q1 = int(bool(z1 or (q0 and not end)))
                esp_q0 = int(bool(z1 or (q0 and not end) or ((not q0) and start)))
                if (nq1, nq0) != (esp_q1, esp_q0):
                    return "discrepa" if lec.revisar else "discrepa_silenciosa"
        return "coincide"

    raise AssertionError(f"caso desconocido: {caso[0]}")


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0]) for c in CASOS])
def test_caso_reservado17(caso, imagen):
    assert _resultado(caso, imagen) == ESTADO[caso[0]]
    assert ESTADO[caso[0]] in ("coincide", "sin_soporte")


def test_tablas_oficiales_r17_completas():
    assert len(TABLA_24TS) == 8
    assert len(TABLA_QT25) == 16
    assert set(ESTADO) == {c[0] for c in CASOS}
