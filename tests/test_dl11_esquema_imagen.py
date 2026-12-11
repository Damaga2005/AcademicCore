"""DL-11 corte 5: esquema de puertas **desde imagen**, de extremo a extremo con OCR real.

La prueba arma circuitos combinacionales al azar en el editor (entradas ``A``…, salida
``Y``), los exporta a PNG con el exportador de esta app (DL-10) **sin** el diseño
incrustado (se vuelve a codificar la imagen: así no hay atajo exacto) y los lee con
``leer_imagen(…, "esquema")``. El oráculo es el **motor del editor** (``evaluar``) sobre el
circuito elegido, no el lector.

Se cuentan: exactos sin marca, marcados para revisar, fallos cerrados (sin expresión, con el
motivo) y **errores silenciosos** (expresión distinta, o nombres distintos, sin marca). Lo
único que se exige es **cero silenciosos**; no hay umbral de acierto (§13).

Alcance de lo medido: los dos estilos de exportación de esta app, IEC (símbolos en
rectángulos, terminales recuadrados) y, desde el corte 6, ANSI (formas distintivas,
nombres sueltos), en imagen limpia; no fotos, no manuscrito, no otros dibujantes. El lector
ANSI y el exportador ANSI son de la misma app: que se entiendan no prueba que se lean los
dibujos de otros (eso lo miden los recortes oficiales y la tabla de símbolos, §1.6).
"""
from __future__ import annotations

import itertools
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_dl11_vision import _hace_falta

TIPOS = ["AND", "OR", "NAND", "NOR", "XOR", "XNOR", "NOT"]
N = 30                      # circuitos por escala


def _circuito(semilla: int):
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.application.digital_intercambio import _colocar
    rnd = random.Random(semilla)
    d = DigitalDesign("x")
    ins = []
    for letra in "ABCD"[:rnd.choice([2, 3, 4])]:
        e = d.add_input()
        d.rename(e, letra)
        ins.append(letra)
    fuentes, puertas = list(ins), []
    for _ in range(rnd.choice([2, 3, 4, 5])):
        t = rnd.choice(TIPOS)
        g = d.add_gate(t)
        n = 1 if t == "NOT" else 2
        for p, s in enumerate(rnd.sample(fuentes, min(n, len(fuentes)))):
            d.connect(s, g, p)
        fuentes.append(g)
        puertas.append(g)
    o = d.add_output()
    d.rename(o, "Y")
    d.connect(puertas[-1], "Y", 0)
    _colocar(d)
    return d, ins


def _sin_marca(png: bytes) -> bytes:
    import cv2
    import numpy as np
    ok, buf = cv2.imencode(".png", cv2.imdecode(np.frombuffer(png, np.uint8), 0))
    assert ok
    return buf.tobytes()


def _clase(r, d, ins) -> str:
    from academic_core.domain.digital.boolean.expr import evaluate
    lec = r.lectura
    if lec.error is not None:
        assert not lec.expresiones
        return "cerrado"
    exprs = dict(lec.expresiones)
    bien = set(exprs) == {"Y"} and set(lec.entradas) <= set(ins)
    if bien:
        for bits in itertools.product((0, 1), repeat=len(ins)):
            asig = dict(zip(ins, bits))
            if evaluate(exprs["Y"], {v: asig[v] for v in lec.entradas}) != d.evaluar(asig)["Y"]:
                bien = False
                break
    if bien:
        return "marcado" if lec.dudosas else "exacto"
    return "marcado_mal" if lec.dudosas else "silencioso"


@pytest.mark.parametrize("estilo", ["iec", "ansi"])
@pytest.mark.parametrize("escala", [1.5, 1.75, 2.0, 2.5, 3.0])
def test_esquemas_exportados_sin_errores_silenciosos(qapp, escala, estilo):
    _hace_falta()
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.ui.digital_imagen import esquema_png
    cuenta = dict.fromkeys(("exacto", "marcado", "cerrado", "marcado_mal", "silencioso"), 0)
    malos = []
    for s in range(N):
        d, ins = _circuito(s)
        r = LI.leer_imagen(_sin_marca(esquema_png(d, escala, estilo)), "esquema")
        assert isinstance(r, LI.BorradorEsquema)
        c = _clase(r, d, ins)
        cuenta[c] += 1
        if c in ("silencioso", "marcado_mal", "cerrado"):
            malos.append((s, c, r.lectura.error or r.texto))
    print(f"\n{estilo} escala {escala}: {cuenta}")
    for m in malos:
        print("  ", m)
    assert cuenta["silencioso"] == 0, malos


@pytest.mark.parametrize("estilo", ["iec", "ansi"])
def test_lo_leido_abre_en_el_editor_con_la_misma_funcion(qapp, estilo):
    _hace_falta()
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.ui.digital_imagen import esquema_png
    hechos = 0
    for s in range(N):
        d, ins = _circuito(s)
        r = LI.leer_imagen(_sin_marca(esquema_png(d, 2.0, estilo)), "esquema")
        if r.lectura.error is not None or _clase(r, d, ins) != "exacto":
            continue
        d2 = LI.esquema_a_diseno(LI.confirmar_esquema(r.texto))
        usadas = [e for e in ins if e in d2.elements]
        for bits in itertools.product((0, 1), repeat=len(ins)):
            asig = dict(zip(ins, bits))
            assert d2.evaluar({e: asig[e] for e in usadas})["Y"] == d.evaluar(asig)["Y"]
        hechos += 1
        if hechos == 5:
            break
    assert hechos == 5


def test_imagen_sin_esquema_falla_cerrado():
    _hace_falta()
    import cv2
    import numpy as np

    from academic_core.application import digital_lectura_imagen as LI
    img = np.full((200, 300), 255, np.uint8)
    cv2.putText(img, "hola", (40, 100), cv2.FONT_HERSHEY_SIMPLEX, 1.5, 0, 3)
    r = LI.leer_imagen(cv2.imencode(".png", img)[1].tobytes(), "esquema")
    assert r.lectura.error is not None and not r.lectura.expresiones


def test_cancelar_la_lectura():
    _hace_falta()
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.infrastructure.vision import Cancelacion, Cancelado
    pytest.importorskip("PySide6")
    import cv2
    import numpy as np
    img = np.full((300, 400), 255, np.uint8)
    for k in range(3):
        cv2.rectangle(img, (40 + 120 * k, 40), (100 + 120 * k, 100), 0, 3)
    c = Cancelacion()
    c.cancelar()
    with pytest.raises(Cancelado):
        LI.leer_imagen(cv2.imencode(".png", img)[1].tobytes(), "esquema", cancelacion=c)
