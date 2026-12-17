# SPDX-License-Identifier: MIT
"""DL-10 (intercambio): el importador BLIF contra los ejemplos resueltos de la especificación
(regla 11 de AGENTS.md).

Fuente: *Berkeley Logic Interchange Format (BLIF)*, University of California, Berkeley,
22 de febrero de 2005 (``blif.pdf``; no se versiona; URL y SHA-256 en
``docs/labs/DIGITAL_VALIDACION_OFICIAL.md``). Los casos son los ejemplos de la propia
especificación que traen el resultado escrito: la traducción a suma de productos de la
puerta de muestra (§2), las constantes (§2), los dos modelos que «describen el mismo
circuito» (§1), la traducción del ejemplo de ``.exdc`` (§3) y el biestable con reloj (§4).

El test solo transcribe el texto BLIF del ejemplo y la respuesta impresa (como expresión,
leída con ``parse_expr``) y compara con lo que construye el motor por sus entradas públicas
(``blif_a_diseno`` → diseño del editor, simulado con ``DigitalDesign.evaluar``; para
``.exdc``, ``leer_blif``, porque el diseño no tiene indiferentes). Comparación exhaustiva
(todas las combinaciones de entrada).

Límite: valida esos ejemplos, no el formato entero (AGENTS.md, reglas 1–2). Los ejemplos que
el motor no admite o que no traen respuesta están en §4 del catálogo, con su motivo.
"""

from __future__ import annotations

import itertools

import pytest

from academic_core.application.digital_intercambio import blif_a_diseno
from academic_core.domain.digital.boolean.equiv import equivalencia_de_circuitos
from academic_core.domain.digital.boolean.expr import evaluate
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.formatos import blif as B


def _compara(importado, entradas, salida, oficial):
    """Fallos (combinación, oficial, motor) del diseño importado frente a la expresión."""
    e = parse_expr(oficial)
    d = importado.diseno
    oid = importado.nombres[salida]
    fallos = []
    for bits in itertools.product((0, 1), repeat=len(entradas)):
        x = dict(zip(entradas, bits))
        motor = d.evaluar({importado.nombres[k]: v for k, v in x.items()})[oid]
        esperado = evaluate(e, x) if entradas else int(oficial)
        if motor != esperado:
            fallos.append((x, esperado, motor))
    return fallos


def c_blif_2_sop():
    """§2: «The translation of the above sample logic-gate into a sum-of-products notation
    would be as follows: v13.15 = (v3 u78') + (v6 u78) + (v3' j u78)»."""
    texto = ".names v3 v6 j u78 v13.15\n1--0 1\n-1-1 1\n0-11 1\n"
    imp = blif_a_diseno(texto)
    return _compara(imp, ("v3", "v6", "j", "u78"), "v13.15",
                    "(v3 u78') + (v6 u78) + (v3' j u78)")


def c_blif_2_cero():
    """§2: «To assign the constant "0" to some logic gate j, use: .names j»."""
    return _compara(blif_a_diseno(".names j\n"), (), "j", "0")


def c_blif_2_uno():
    """§2: «To assign the constant "1", use: .names j / 1»."""
    return _compara(blif_a_diseno(".names j\n1\n"), (), "j", "1")


SIMPLE = """.model simple
.inputs a b
.outputs c
.names a b c                 #      .names described later
11 1
.end
"""
SIN_NOMBRE = """#   unnamed model
.names a b \\
c                            #      '\\' here only to demonstrate its use
11 1
"""


def c_blif_1_mismo_circuito():
    """§1: «Both models "simple" and the unnamed model describe the same circuit.» El motor
    importa los dos por separado y su equivalencia (miter) tiene que salir cierta."""
    a, b = blif_a_diseno(SIMPLE), blif_a_diseno(SIN_NOMBRE)
    r = equivalencia_de_circuitos(a.diseno.datos_planos(), b.diseno.datos_planos())
    return [] if r.equivalentes else [r.contraejemplo]


EXDC = """.model a
.inputs x y
.outputs j
.subckt b x=x y=y j=j
.exdc
.names x j
1 1
.end
.model b
.inputs x y
.outputs j
.names x y j
11 1
.end
"""


def c_blif_3_exdc():
    """§3: «j = x * y; external d.c. for j = x;». La función, por el diseño importado; las
    indiferentes externas, por la red leída (el diseño no las tiene)."""
    fallos = _compara(blif_a_diseno(EXDC), ("x", "y"), "j", "x * y")
    red = B.leer_blif(EXDC)
    dc = parse_expr("x")
    (n,) = [d for d in red.exdc if d.salida == "j"]
    for bits in itertools.product((0, 1), repeat=2):
        x = dict(zip(("x", "y"), bits))
        vals = {**x}
        if n.valor(vals) != evaluate(dc, x):
            fallos.append(("exdc", x))
    return fallos


def c_blif_4_biestable():
    """§4: «.latch d q re c 0» con ``.clock c``: «a clocked flip-flop»; ``re`` = «rising
    edge», ``0`` = estado inicial. El motor tiene que dar un DFF de flanco ascendente, Q
    inicial 0, D = d y reloj c."""
    texto = ".inputs d\n.output q\n.clock c\n.latch d q re c 0\n.end\n"
    imp = blif_a_diseno(texto)
    d = imp.diseno
    q = imp.nombres["q"]
    e = d.elements[q]
    obtenido = (e["type"], e["flanco"], e["inicial"], d.source_of(q, 0), d.source_of(q, 1))
    esperado = ("DFF", "asc", 0, imp.nombres["d"], imp.nombres["c"])
    return [] if obtenido == esperado else [(esperado, obtenido)]


CASOS = {
    "BLIF-1-SIMPLE": c_blif_1_mismo_circuito,
    "BLIF-2-SOP": c_blif_2_sop,
    "BLIF-2-CERO": c_blif_2_cero,
    "BLIF-2-UNO": c_blif_2_uno,
    "BLIF-3-EXDC": c_blif_3_exdc,
    "BLIF-4-FF": c_blif_4_biestable,
}
DL10_IDS = list(CASOS)


@pytest.mark.parametrize("cid", DL10_IDS)
def test_caso_oficial(cid):
    fallos = CASOS[cid]()
    assert fallos == [], f"{cid}: {fallos[:3]}"


def test_controles_negativos():
    """La comparación no es un eco: una respuesta oficial cambiada tiene que fallar."""
    imp = blif_a_diseno(".names v3 v6 j u78 v13.15\n1--0 1\n-1-1 1\n0-11 1\n")
    assert _compara(imp, ("v3", "v6", "j", "u78"), "v13.15", "(v3 u78') + (v6 u78) + (v3 j u78)")
    assert _compara(blif_a_diseno(".names j\n"), (), "j", "1")
    assert _compara(blif_a_diseno(EXDC), ("x", "y"), "j", "x + y")


def test_ejemplo_del_lazo_se_rechaza():
    """§4, segundo ejemplo («a very simple sequential circuit»): declara ``in`` en
    ``.inputs`` y a la vez lo conduce ``.latch out in 0``. Dos conductores para una red: el
    motor lo rechaza (falla cerrado); está en §4 del catálogo (excluido, contradictorio)."""
    from academic_core.errors import ValidationError
    with pytest.raises(ValidationError, match="dos conductores"):
        blif_a_diseno(".inputs in\n.outputs out\n.latch out in 0\n.names in out\n0 1\n.end\n")
