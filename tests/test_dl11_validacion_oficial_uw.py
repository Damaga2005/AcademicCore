"""DL-11, regla 11 de AGENTS.md: esquemas de puertas ANSI de exámenes con solución oficial.

Fuente: University of Washington, **CSE 369 Introduction to Digital Design**, banco de
exámenes (*quiz bank*), Quiz 1, pregunta 1.A («Write out a Boolean expression for the circuit
diagram below»), 18 convocatorias de 2016 a 2026. Los PDF son material del curso (no se
versionan): huellas y descarga en ``docs/labs/DIGITAL_DL11_MATRIX.md`` §3.4. La prueba
necesita el directorio con los 18 PDF de enunciado en ``ACADEMICCORE_UW_CSE369_DIR``
(comprueba el SHA-256 de cada uno), Tesseract, OpenCV y ``pdftoppm``. Sin ellos se salta,
salvo que ``ACADEMICCORE_EXIGIR_EXTERNOS`` incluya ``uw369``: entonces falla.

Qué transcribe la prueba (y nada más):
- dónde está el circuito: la página 2 del PDF de **enunciado** renderizada con
  ``pdftoppm -r 200`` y una zona en píxeles (el circuito con sus terminales, sin el texto de
  la pregunta);
- la respuesta oficial de la solución (``-soln.pdf``, la línea ``F = …``, con ``'`` por la
  raya de negación y ``*`` por el AND).

Qué hace el motor (entrada pública): ``application.digital_lectura_imagen.leer_esquema`` sobre
los bytes PNG del recorte. La prueba compara la función de la salida ``F`` que da el motor
con la oficial, con los **nombres** oficiales de las entradas, en todas las combinaciones.
Tolerancia: ninguna (lógica exacta). Se compara la función de ``F``, no la estructura puerta a
puerta.

Dos conjuntos: **desarrollo** (11 convocatorias sobre las que se ajustó el lector) y
**reservado** (7 que no se miraron al ajustar; se ejecutaron una sola vez, al final). Solo el
reservado es evidencia independiente del ajuste, y son 7 casos de un mismo autor y estilo.

Lo que esto NO demuestra: otros autores, estilos, fotos, escritura a mano o resoluciones;
valida solo estos 18 recortes, renderizados así.
"""

from __future__ import annotations

import hashlib
import itertools
import os
import re
import shutil
import subprocess
import tempfile

import pytest

from academic_core.domain.digital.boolean import parse_expr
from academic_core.domain.digital.boolean.expr import evaluate

#: convocatoria → SHA-256 del PDF de enunciado ``CSE369-<conv>-Quiz1.pdf``
SHA256 = {
    "Au16": "266f57c610117a4fb126f508eedff9060c09b493109f0e38284ea6d9e25f9bbd",
    "Au20": "1e7bb678cfb7d90e8741629153dd92c95ad9029e5c16f09056f573fc36352f20",
    "Sp17": "a241da4077c78d0b68d3b0c5e08866f8ac5860d6d78d52219d646a34e77213d1",
    "Sp18": "a51a9f3c7acb47d181879101fa3cd92312b5a08bbd0258702cca9c705f93d78c",
    "Sp19": "25eb8a3666a05aa16b61d90d9c4ebf108a650d6ca174ce8177da99f2616d3b6d",
    "Sp20": "ecb2bf6764ae379a858bfb556eacc9b91ac1ba307a7bba3f7189bcd8543a98ee",
    "Sp21": "d80b8950a25676e0e94b69a6c83b112ab306c86090b76216f64da36be2819aae",
    "Sp22": "590d4bfa06669722b0b8a38a9ec753098127e7448dcbf990e666d20aa552fd67",
    "Sp23": "8df823f26694f6815568f08bddd1b766ba55f2a55eabecacd8958fecb51398a3",
    "Sp24": "f51e938ff65c2e3e9fbea577e88c67633922d86b5b01c86395f0278d58602378",
    "Sp26": "2c948114e33f42bc5bb9bfc09d0f3d174cc0e1bad0a6bd5892727170271e6822",
    "Wi17": "84484051daac83826f18e37b3b3d918a6e80a226f786d3ed63041f529e4b841d",
    "Wi18": "aaba7d5b772806787829600ee99c2a9aaa4b33abf048312378464a3429896bf2",
    "Wi20": "682af183f11b51f4146b99310beb2b2fb57b7c78c33eb15495914b057781702a",
    "Wi22": "d180c6018c3e99e60855b3694584a09f0ad9290656d41d5f45111ebc8756fbce",
    "Wi23": "17ba24f1d423932447f18342889a2030531398638c623de859331c6a08a82904",
    "Wi24": "b5ad789951b05cd35945e2c102727b450d37cbbe1ada46543b897082c47751a6",
    "Wi26": "8d580270208384ee0235b6bfecafcaf884ad1d6a3737e14c6af2a20c794e6972",
}

# (convocatoria, conjunto, zona x0 y0 x1 y1 a 200 ppp en la página 2, F oficial)
ESQUEMAS = [
    ("Au16", "desarrollo", (241, 414, 838, 622), "(A*B'*C)' + (B+C)'"),
    ("Sp17", "desarrollo", (244, 417, 876, 637), "(A'+C)'*B + (A*C)'"),
    ("Sp19", "desarrollo", (245, 418, 876, 637), "(A+C)*(A*(B+C))'"),
    ("Sp21", "desarrollo", (267, 395, 972, 716), "((A+B')*C + (C*D)')'"),
    ("Sp22", "desarrollo", (286, 400, 926, 648), "((A'*B')' + (B' + A*C))'"),
    ("Sp23", "desarrollo", (245, 385, 876, 605), "((A+B)' + C')*(B*C')'"),
    ("Sp26", "desarrollo", (487, 379, 1294, 671), "(A+B)*((B+C')*C')"),
    ("Wi17", "desarrollo", (244, 354, 835, 559), "((A*B)' + C)'*(B+C')"),
    ("Wi20", "desarrollo", (245, 406, 876, 626), "((A+B)*C'*(B+C)')'"),
    ("Wi23", "desarrollo", (240, 380, 823, 609), "((A*B)' + C'*(B+C))'"),
    ("Wi26", "desarrollo", (465, 417, 1308, 726), "((A+B)' + (A*B)')*C'"),
    ("Au20", "reservado", (245, 406, 876, 626), "(A*B' + (B + (A*C)'))'"),
    ("Sp18", "reservado", (244, 417, 875, 637), "((A+C)'*(B + A*C'))'"),
    ("Sp20", "reservado", (275, 391, 983, 715), "(((A'+B)*C')*(C+D)')'"),
    ("Sp24", "reservado", (245, 386, 876, 605), "((A*B)' + B)'*(A+C')"),
    ("Wi18", "reservado", (244, 417, 876, 637), "((A+B)*B' + (A*C)')'"),
    ("Wi22", "reservado", (245, 406, 876, 626), "(A*B' + (B + (A*C)'))'"),
    ("Wi24", "reservado", (245, 385, 876, 605), "((A+C)*B' + (B*C)')'"),
]
#: líneas intermedias de la solución oficial (``X``, ``Y``, ``Z`` rotulados en el dibujo), tal
#: como están impresas; una línea puede usar otra (``Z = B + Y``). Sp26 y Wi26 no tienen.
INTERMEDIAS = {
    "Au16": (("X", "A*B'"), ("Y", "(X*C)'"), ("Z", "(B+C)'")),
    "Au20": (("X", "A*B'"), ("Y", "(A*C)'"), ("Z", "B+Y")),
    "Sp17": (("X", "(A'+C)'"), ("Y", "X*B"), ("Z", "(A*C)'")),
    "Sp18": (("X", "A*C'"), ("Y", "(A+C)'"), ("Z", "B+X")),
    "Sp19": (("X", "((A+C)')'"), ("Y", "B+C"), ("Z", "(A*Y)'")),
    "Sp20": (("X", "A'+B"), ("Y", "X*C'"), ("Z", "(C+D)'")),
    "Sp21": (("X", "A+B'"), ("Y", "(C*D)'"), ("Z", "X*C")),
    "Sp22": (("X", "(A'*B')'"), ("Y", "A*C"), ("Z", "B'+Y")),
    "Sp23": (("X", "(A+B)'"), ("Y", "X+C'"), ("Z", "(B*C')'")),
    "Sp24": (("X", "(A*B)'"), ("Y", "(X+B)'"), ("Z", "A+C'")),
    "Wi17": (("X", "(A*B)'"), ("Y", "(X+C)'"), ("Z", "B+C'")),
    "Wi18": (("X", "A+B"), ("Y", "X*B'"), ("Z", "(A*C)'")),
    "Wi20": (("X", "A+B"), ("Y", "B'*X"), ("Z", "(B+C)'")),
    "Wi22": (("X", "A*B'"), ("Y", "(A*C)'"), ("Z", "B+Y")),
    "Wi23": (("X", "(A*B)'"), ("Y", "B+C"), ("Z", "C'*Y")),
    "Wi24": (("X", "A+C"), ("Y", "X*B'"), ("Z", "(B*C)'")),
}
#: líneas intermedias en las que la clave oficial se contradice a sí misma
INTERMEDIAS_DISCREPAN = {
    ("Wi20", "Y"): "la clave dice «Y = B̄X», pero su propia F dice C̄ y en el dibujo el "
                   "inversor está en C (el motor lee C̄·X); las dos F son equivalentes",
}
#: discrepancias conocidas (``xfail`` estricto: si se arreglan, la prueba lo dice)
DISCREPAN: dict[str, str] = {}
#: el motor no lo lee: falla cerrado, con el motivo
SIN_SOPORTE: dict[str, str] = {
    "Sp24": "el inversor de C mide 16 px y no se reconoce como puerta; desde este corte falla "
            "cerrado («un trazo cruza un cable y no va a ninguna puerta»). Antes se leía A + C "
            "en vez de A + C̄ **sin aviso**, y la F coincidía porque la F oficial es la "
            "constante 0: lo destapó la comparación de las líneas intermedias",
}


def _exigido() -> bool:
    return "uw369" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def pagina2():
    """Función ``convocatoria → PNG de la página 2 a 200 ppp``."""
    raiz = os.environ.get("ACADEMICCORE_UW_CSE369_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_UW_CSE369_DIR (los 18 PDF de enunciado de UW CSE 369)")
    if shutil.which("pdftoppm") is None:
        falta.append("pdftoppm (Poppler)")
    from academic_core.infrastructure import vision as V
    falta += V.disponibilidad()["falta"]
    if falta:
        if _exigido():
            pytest.fail("faltan: " + "; ".join(falta))
        pytest.skip("validación oficial UW CSE 369 NO verificada; faltan: " + "; ".join(falta))
    tmp = tempfile.mkdtemp(prefix="dl11-uw369-")
    cache: dict = {}

    def pagina(conv: str) -> bytes:
        if conv not in cache:
            pdf = os.path.join(raiz, f"CSE369-{conv}-Quiz1.pdf")
            with open(pdf, "rb") as fh:
                assert hashlib.sha256(fh.read()).hexdigest() == SHA256[conv], pdf
            salida = os.path.join(tmp, conv)
            subprocess.run(["pdftoppm", "-r", "200", "-f", "2", "-l", "2", "-png",
                            "-singlefile", pdf, salida], capture_output=True, check=True)
            with open(salida + ".png", "rb") as fh:
                cache[conv] = fh.read()
        return cache[conv]
    yield pagina
    shutil.rmtree(tmp, ignore_errors=True)


def _recorte(png: bytes, zona) -> bytes:
    import cv2
    import numpy as np
    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
    x0, y0, x1, y1 = zona
    ok, buf = cv2.imencode(".png", img[y0:y1, x0:x1])
    assert ok
    return buf.tobytes()


def _marcas(c):
    if c[0] in DISCREPAN:
        return [pytest.mark.xfail(strict=True, reason=DISCREPAN[c[0]])]
    return []


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0]) for c in ESQUEMAS
                                  if c[0] in SIN_SOPORTE])
def test_sin_soporte_falla_cerrado(caso, pagina2):
    from academic_core.application.digital_lectura_imagen import leer_esquema
    conv, _conjunto, zona, _oficial = caso
    lec = leer_esquema(_recorte(pagina2(conv), zona)).lectura
    assert lec.error is not None and not lec.expresiones, lec.texto()


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_marcas(c)) for c in ESQUEMAS
                                  if c[0] not in SIN_SOPORTE])
def test_esquema_oficial_uw(caso, pagina2):
    from academic_core.application.digital_lectura_imagen import leer_esquema
    conv, _conjunto, zona, oficial = caso
    lec = leer_esquema(_recorte(pagina2(conv), zona)).lectura
    assert lec.error is None, lec.error
    e = parse_expr(oficial)
    entradas = sorted({c for c in oficial if c.isalpha()})
    assert sorted(lec.entradas) == entradas, lec.entradas
    exprs = dict(lec.expresiones)
    assert "F" in exprs, lec.texto()
    for bits in itertools.product((0, 1), repeat=len(entradas)):
        v = dict(zip(entradas, bits))
        assert int(evaluate(exprs["F"], v)) == int(evaluate(e, v)), bits


#: entradas de las que la F oficial **no** depende: un error del lector en su cable no se
#: vería en la comparación de F (en Sp17, A·C̄·B está contenido en (A·C)'; en Wi24,
#: (A+C)·B̄ está contenido en (B·C)', y F = B·C); las líneas intermedias sí lo ven
NO_DEPENDE = {("Sp17", "B"), ("Wi24", "A")}
#: F oficiales constantes (0): la comparación de F no distingue nada; lo hacen las líneas
#: intermedias (``test_linea_intermedia_oficial_uw``)
CONSTANTES = {"Au20", "Sp22", "Sp24", "Wi22"}


def _intermedia(conv: str, nombre: str) -> str:
    """La línea oficial ``nombre`` con las otras líneas que usa sustituidas (texto oficial)."""
    lineas = dict(INTERMEDIAS[conv])
    e = lineas[nombre]
    for _ in range(len(lineas)):
        e = re.sub(r"\b([XYZ])\b", lambda m: f"({lineas[m.group(1)]})", e)
    return e


def _casos_intermedios():
    for conv, _c, zona, _f in ESQUEMAS:
        if conv in SIN_SOPORTE:
            continue
        for nombre, _e in INTERMEDIAS.get(conv, ()):
            marca = ([pytest.mark.xfail(strict=True, reason=INTERMEDIAS_DISCREPAN[(conv, nombre)])]
                     if (conv, nombre) in INTERMEDIAS_DISCREPAN else [])
            yield pytest.param(conv, zona, nombre, id=f"{conv}-{nombre}", marks=marca)


@pytest.mark.parametrize("conv,zona,nombre", list(_casos_intermedios()))
def test_linea_intermedia_oficial_uw(conv, zona, nombre, pagina2):
    """Cada línea intermedia oficial (X, Y, Z) es la función de **alguna** puerta leída. La
    función de cada puerta la da el propio motor: la lista leída, con una salida más por
    puerta, pasa por ``leer_lista``. Refuerza la comparación de F donde es débil (en Sp22 la
    F oficial es la constante 0)."""
    from academic_core.application.digital_lectura_imagen import leer_esquema
    from academic_core.domain.digital.lectura_esquema import leer_lista
    lec = leer_esquema(_recorte(pagina2(conv), zona)).lectura
    assert lec.error is None, lec.error
    texto = lec.texto() + "".join(f"\nP_{p.nombre} = {p.nombre}" for p in lec.puertas)
    por_puerta = leer_lista(texto)
    assert por_puerta.error is None, por_puerta.error
    oficial = parse_expr(_intermedia(conv, nombre))
    entradas = sorted(lec.entradas)
    filas = list(itertools.product((0, 1), repeat=len(entradas)))
    tabla = [int(evaluate(oficial, dict(zip(entradas, b)))) for b in filas]
    funciones = [[int(evaluate(e, dict(zip(entradas, b)))) for b in filas]
                 for n, e in por_puerta.expresiones if n.startswith("P_")]
    assert tabla in funciones, (nombre, lec.texto())


def test_la_respuesta_oficial_distingue():
    """La comparación no es trivial: ninguna respuesta oficial es constante, y negar una
    entrada cambia la función en todas salvo las de ``NO_DEPENDE`` (un lector que perdiera
    una burbuja o un inversor en el camino de esa entrada fallaría)."""
    sin_efecto = set()
    for conv, _c, _z, oficial in ESQUEMAS:
        e = parse_expr(oficial)
        ents = sorted({c for c in oficial if c.isalpha()})
        filas = list(itertools.product((0, 1), repeat=len(ents)))
        tabla = [int(evaluate(e, dict(zip(ents, b)))) for b in filas]
        if conv in CONSTANTES:
            assert sum(tabla) == 0 and conv in INTERMEDIAS, conv
            continue
        assert 0 < sum(tabla) < len(tabla), conv
        for x in ents:
            otra = [int(evaluate(e, {**dict(zip(ents, b)), x: 1 - b[ents.index(x)]}))
                    for b in filas]
            if otra == tabla:
                sin_efecto.add((conv, x))
    assert sin_efecto == NO_DEPENDE


def test_recuento_uw():
    """El catálogo (``DIGITAL_DL11_MATRIX.md`` §3.4) dice lo mismo que esta prueba."""
    import pathlib
    doc = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "labs"
           / "DIGITAL_DL11_MATRIX.md").read_text(encoding="utf-8")
    sec = doc.split("\n## 3.4 ", 1)[1].split("\n## ", 1)[0]
    filas = dict(re.findall(r"^\| uw-([A-Za-z0-9]+) \|.*\| \**(coincide|discrepa|sin soporte)"
                            r"\**[^|]*\|$", sec, re.MULTILINE))
    ids = {c[0] for c in ESQUEMAS}
    assert set(filas) == ids
    assert {k for k, v in filas.items() if v == "discrepa"} == set(DISCREPAN)
    assert {k for k, v in filas.items() if v == "sin soporte"} == set(SIN_SOPORTE)
    for conjunto in ("desarrollo", "reservado"):
        cs = {c[0] for c in ESQUEMAS if c[1] == conjunto}
        bien = cs - set(DISCREPAN) - set(SIN_SOPORTE)
        assert (f"{conjunto}: en el alcance {len(cs)}; coinciden {len(bien)}; discrepan "
                f"{len(cs & set(DISCREPAN))}; sin soporte {len(cs & set(SIN_SOPORTE))}") in sec
