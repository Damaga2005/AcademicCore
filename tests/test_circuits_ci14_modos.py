# SPDX-License-Identifier: MIT
"""CI-14 (§16.4): modos didácticos. Oráculos independientes: ``Fraction`` con eliminación gaussiana
propia y las fórmulas cerradas del divisor; mutaciones de los comparadores."""

from __future__ import annotations

import itertools
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.exercises import mistakes as M
from academic_core.domain.circuits.tutor import explicable as X
from academic_core.domain.circuits.tutor import modos as MO

DIV = "div\nV1 IN 0 10\nR1 IN OUT 1k\nR2 OUT 0 2k\nR3 OUT 0 3k\n.end\n"
PUENTE = "br\nV1 A 0 12\nR1 A B 1k\nR2 B 0 2k\nR3 B C 3k\nR4 C 0 1k\nR5 A C 4k\n.end\n"


def _gauss(a, b):
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = next(r for r in range(c, n) if m[r][c] != 0)
        m[c], m[p] = m[p], m[c]
        m[c] = [x / m[c][c] for x in m[c]]
        for r in range(n):
            if r != c and m[r][c] != 0:
                f = m[r][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    return [m[i][n] for i in range(n)]


def puente_exacto():
    """V(B), V(C) del puente por KCL con ``Fraction`` (V(A) = 12)."""
    g = lambda r: Fraction(1, r)           # noqa: E731
    a = [[g(1000) + g(2000) + g(3000), -g(3000)], [-g(3000), g(3000) + g(1000) + g(4000)]]
    b = [Fraction(12) * g(1000), Fraction(12) * g(4000)]
    return _gauss(a, b)


@pytest.fixture(scope="module")
def circ():
    return parse_spice(PUENTE)[0]


@pytest.fixture(scope="module")
def inf(circ):
    return resolver_dc(circ)


@pytest.fixture(scope="module")
def ex(inf):
    return X.desde_informe_dc(inf)


def test_el_motor_coincide_con_el_oraculo_exacto(inf):
    vb, vc = puente_exacto()
    assert inf.solucion.tensiones["B"] == vb and inf.solucion.tensiones["C"] == vc


# -- estudio ---------------------------------------------------------------------------------

def test_preguntas_deterministas_y_con_contenido(ex):
    p1, p2 = MO.preguntas_de(ex, 12), MO.preguntas_de(ex, 12)
    assert p1 == p2 and [p.id for p in p1][:2] == ["metodo", "hip1"]
    num = {p.id: p for p in p1 if p.tipo == "numero"}
    assert set(num) == {"num:V(A)", "num:V(B)", "num:V(C)", "num:I(R1)", "num:I(R2)", "num:I(R3)",
                        "num:I(R4)", "num:I(R5)", "num:I(V1)"}
    vb, _ = puente_exacto()
    assert Decimal(num["num:V(B)"].correcta) == pytest.approx(Decimal(vb.numerator) / Decimal(vb.denominator),
                                                              abs=Decimal("1e-20"))
    assert len(MO.preguntas_de(ex, 3)) == 3
    for malo in (0, 13, -1):
        with pytest.raises(MO.ModoInvalido):
            MO.preguntas_de(ex, malo)


def test_evalua_numerica_con_lector_de_ci13_y_error_tipico(ex):
    p = next(p for p in MO.preguntas_de(ex, 12) if p.id == "num:V(B)")
    v = Decimal(p.correcta)
    assert MO.evalua(p, "7.164 V").ok and MO.evalua(p, "7,164 V").ok and MO.evalua(p, "7164 mV").ok
    assert MO.evalua(p, f"{v}").ok and MO.evalua(p, "7.164").ok                 # sin unidad: se acepta
    e2 = MO.evalua(p, f"{v * 2} V")
    assert not e2.ok and e2.error_tipico == "factor-2" and "doble" in e2.explicacion
    assert MO.evalua(p, f"{-v} V").error_tipico == "signo"
    assert MO.evalua(p, "7.164 A").estado == "dimension"
    assert MO.evalua(p, "7.164 dB").estado == "dimension"
    assert MO.evalua(p, "casi 7").estado == "ilegible"
    assert MO.evalua(p, "").estado == "sin_respuesta" and MO.evalua(p, None).estado == "sin_respuesta"
    ex1 = MO.evalua(p, "1 V")
    assert ex1.estado == "incorrecto" and "El motor da V(B) = 7.164 V" in ex1.explicacion
    # tolerancia: 1 % dentro, 2 % fuera
    assert MO.evalua(p, f"{v * Decimal('1.009')} V").ok and not MO.evalua(p, f"{v * Decimal('1.02')} V").ok


def test_evalua_de_opcion(ex):
    p = MO.preguntas_de(ex)[0]
    assert p.id == "metodo" and p.correcta == "NODAL"
    assert MO.evalua(p, "NODAL").ok and not MO.evalua(p, "MNA").ok
    assert MO.evalua(p, "Nodal").estado == "ilegible" and MO.evalua(p, 5).estado == "ilegible"
    h = next(q for q in MO.preguntas_de(ex) if q.id.startswith("hip"))
    assert MO.evalua(h, "sí").ok and not MO.evalua(h, "no").ok


def test_sesion_de_estudio_no_revela_antes_de_responder(ex):
    s = MO.SesionEstudio(MO.preguntas_de(ex, 4))
    pend = s.enunciado_actual()
    assert set(pend) == {"id", "tipo", "enunciado", "unidad", "opciones"}        # sin `correcta` ni explicación
    assert "NODAL" not in str(pend["enunciado"])
    n = 0
    while s.actual is not None:
        s.responde("???")
        n += 1
    assert n == 4 and s.resumen() == {"preguntas": 4, "respondidas": 4, "correctas": 0, "terminada": True}
    with pytest.raises(MO.ModoInvalido):
        s.responde("x")
    assert s.enunciado_actual() is None


# -- asistido ------------------------------------------------------------------------------------

def test_asistido_valida_metodo_y_cada_incognita(circ, inf):
    a = MO.SesionAsistida(circ, inf)
    assert a.metodos_validos() == ("NODAL", "MALLAS", "MNA")
    assert a.elige_metodo("MNA").ok and a.elige_metodo("NODAL").ok
    r = a.elige_metodo("SUPERPOSICION")
    assert not r.ok and "NODAL, MALLAS, MNA" in r.explicacion
    vb, vc = puente_exacto()
    ref = {**{f"V({k})": Fraction(v) for k, v in inf.solucion.tensiones.items() if k != "0"},
           **{f"I({k})": Fraction(v) for k, v in inf.solucion.corrientes.items()}}
    assert ref["V(B)"] == vb and ref["V(C)"] == vc
    while a.siguiente is not None:
        k = a.siguiente
        u = "A" if k.startswith("I(") else "V"
        mal = a.paso(f"{float(ref[k]) * 3 + 1} {u}")
        assert not mal.ok and "Te desvías" in mal.explicacion
        ok = a.paso(f"{float(ref[k]):.6g} {u}")
        assert ok.ok, (k, ok)
    res = a.resumen()
    assert res["terminada"] and res["hechas"] == res["incognitas"] == len(ref) - 0 and res["desvios"] == res["incognitas"]
    with pytest.raises(MO.ModoInvalido):
        a.paso("1 V")


def test_asistido_no_revela_el_valor_al_fallar(circ, inf):
    a = MO.SesionAsistida(circ, inf)
    k = a.siguiente
    u = "A" if k.startswith("I(") else "V"
    ev = a.paso(f"123456 {u}")
    assert not ev.ok and "123456" not in ev.explicacion
    real = f"{float(Fraction(inf.solucion.corrientes['R1']) if k == 'I(R1)' else 0):.3g}"
    assert real not in ev.explicacion or real == "0"
    assert a.paso("1 Hz").estado == "dimension" or a.paso("1 Hz").estado == "dimension"
    assert len(a.desvios) == 1                                  # la unidad errónea no es un desvío


# -- pistas ----------------------------------------------------------------------------------------

def test_pistas_por_nivel_y_penalizacion(ex):
    p1, p2, p3 = (MO.pista(ex, n) for n in (1, 2, 3))
    assert "Mira cómo se elige el método" in p1.texto and "V(" not in p1.texto
    assert p2.texto.startswith("El primer valor intermedio es V(A)") and p3.texto.startswith("Solución:")
    assert [p.penalizacion for p in (p1, p2, p3)] == [Decimal("0.8"), Decimal("0.5"), Decimal("0")]
    for malo in (0, 4, "1", None, True):
        with pytest.raises(MO.ModoInvalido):
            MO.pista(ex, malo)
    assert MO.factor_maestria([]) == 1 and MO.factor_maestria([1, 2]) == Decimal("0.5")
    assert MO.factor_maestria([1, 3, 2]) == 0
    for malo in ([4], [True], [0], ["1"]):
        with pytest.raises(MO.ModoInvalido):
            MO.factor_maestria(malo)


@pytest.mark.parametrize("nivel,acierto", list(itertools.product((0, 1, 2, 3), (True, False, None))))
def test_efecto_pista_tabla_completa(nivel, acierto):
    veredicto, factor = MO.efecto_pista(nivel, acierto)
    esperado = {
        (0, True): (True, 1), (0, False): (False, 1), (0, None): (None, 1),
        (1, True): (True, Decimal("0.8")), (1, False): (False, Decimal("0.8")), (1, None): (None, Decimal("0.8")),
        (2, True): (None, Decimal("0.5")), (2, False): (False, Decimal("0.5")), (2, None): (None, Decimal("0.5")),
        (3, True): (None, 0), (3, False): (None, 0), (3, None): (None, 0),
    }[(nivel, acierto)]
    assert (veredicto, factor) == esperado


def test_efecto_pista_nivel_invalido():
    for malo in (-1, 4, "1", None, True, 1.0):
        with pytest.raises(MO.ModoInvalido):
            MO.efecto_pista(malo, True)


# -- qué pasaría si ----------------------------------------------------------------------------------

def test_que_pasaria_si_contra_la_formula_cerrada_del_divisor():
    c = parse_spice("d\nV1 IN 0 10\nR1 IN OUT 1k\nR2 OUT 0 2k\n.end\n")[0]
    for factor in ("2", "0.5", "1.01", "3"):
        q = MO.que_pasaria_si(c, "R2", factor=factor, observable="OUT")
        vs, r1, r2 = Decimal(10), Decimal(1000), Decimal(2000)
        v0 = vs * r2 / (r1 + r2)
        d = vs * r1 / (r1 + r2) ** 2
        r2n = r2 * Decimal(factor)
        v1 = vs * r2n / (r1 + r2n)
        assert abs(q.y_nominal - v0) < Decimal("1e-20") and abs(q.derivada - d) < Decimal("1e-20")
        assert abs(q.sensibilidad_normalizada - r1 / (r1 + r2)) < Decimal("1e-20")      # (R2/V)·∂V/∂R2
        assert abs(q.y_nuevo - v1) < Decimal("1e-20")
        assert abs(q.y_lineal - (v0 + d * (r2n - r2))) < Decimal("1e-20")
        assert abs(q.error_lineal - abs(v1 - q.y_lineal)) < Decimal("1e-20")
    assert "sensibilidad normalizada" in q.texto and "R2" in q.texto
    # el error de la aproximación lineal crece con el cambio: a 1 % es mucho menor que a ×3
    assert MO.que_pasaria_si(c, "R2", factor="1.01").error_lineal < MO.que_pasaria_si(c, "R2", factor="3").error_lineal / 100


def test_que_pasaria_si_con_valor_absoluto_y_entradas_invalidas():
    c = parse_spice("d\nV1 IN 0 10\nR1 IN OUT 1k\nR2 OUT 0 2k\n.end\n")[0]
    q = MO.que_pasaria_si(c, "R2", valor="4000", observable="OUT")
    assert q.valor_nuevo == 4000 and abs(q.y_nuevo - Decimal(10) * 4 / 5) < Decimal("1e-20")
    for kw in (dict(componente="R2"), dict(componente="R2", factor="2", valor="1"),
               dict(componente="R9", factor="2"), dict(componente="R2", factor="0"),
               dict(componente="R2", factor="-1"), dict(componente="R2", factor="x"),
               dict(componente="R2", factor="2", observable="NOPE")):
        with pytest.raises(MO.ModoInvalido):
            MO.que_pasaria_si(c, **kw)


# -- encuentra el error ---------------------------------------------------------------------------

def test_desafio_exhaustivo_en_200_semillas(ex):
    ids = set()
    cat = {e.id for e in M.CATALOGO if "dc" in e.tipos}
    for semilla in range(200):
        d = MO.desafio_error(ex, semilla)
        assert d == MO.desafio_error(ex, semilla)                              # determinista
        assert d.error_id in cat and 0 <= d.indice < len(d.lineas)
        ids.add(d.error_id)
        nombre = d.lineas[d.indice].split(" = ")[0]
        assert nombre in d.correcta and d.lineas[d.indice] != d.correcta       # la línea plantada difiere
        # todas las demás líneas coinciden con las cifras del motor
        buenas = {f"{r.nombre} = {r.mostrar}" for r in ex.resultados}
        assert sum(1 for ln in d.lineas if ln not in buenas) == 1
    assert len(ids) >= 5                                                       # varía el error plantado
    assert MO.desafio_error(ex, "a").digest != MO.desafio_error(ex, "b").digest


def test_evalua_error(ex):
    d = MO.desafio_error(ex, 7)
    ok = MO.evalua_error(d, d.indice, d.error_id)
    assert ok.ok and d.correcta in ok.explicacion
    parcial = MO.evalua_error(d, d.indice, "otra-causa")
    assert parcial.ok and f"la causa es «{d.error_id}»" in parcial.explicacion
    otra = (d.indice + 1) % len(d.lineas)
    assert not MO.evalua_error(d, otra).ok
    for malo in (-1, len(d.lineas), "1", None, True, 1.0):
        assert MO.evalua_error(d, malo).estado == "ilegible"


def test_desafio_necesita_dos_incognitas_no_nulas():
    p = X.PasoE(1, "SOLVE", "x", "r")
    uno = X.Explicable("informe-dc", "x", "t", "m", (p,), (X.ResultadoE("V(A)", "5", "V", "5 V"),
                                                          X.ResultadoE("V(B)", "0", "V", "0 V")), (),
                       X.SelloE("verificado", "m"))
    with pytest.raises(MO.ModoInvalido):
        MO.desafio_error(uno, 1)


# -- comparación de métodos ----------------------------------------------------------------------

def test_comparacion_de_metodos(circ):
    c = MO.compara_metodos(circ)
    por = {f.metodo: f for f in c.filas}
    assert [f.metodo for f in c.filas] == ["SERIE_PARALELO", "MILLMAN", "NODAL", "MALLAS", "MNA",
                                          "SUPERPOSICION", "THEVENIN", "NORTON"]
    assert {m for m, f in por.items() if f.aplica} == {"NODAL", "MALLAS", "MNA"}
    assert por["NODAL"].coste == 3 and por["MALLAS"].coste == 3 and por["MNA"].coste == 4
    assert c.elegido_por_el_motor == "NODAL" and c.mas_corto == "NODAL"      # empate: gana el del motor
    assert c.coinciden and "misma solución exacta" in c.texto
    assert "no aplica" not in por["SERIE_PARALELO"].motivo and "varias fuentes" in por["SERIE_PARALELO"].motivo
    assert not por["THEVENIN"].aplica and "puerto" in por["THEVENIN"].motivo


def test_comparacion_cuando_gana_otro_metodo_y_cuando_no_coinciden(circ, monkeypatch):
    c = MO.compara_metodos(parse_spice(DIV)[0])
    assert c.elegido_por_el_motor == "SERIE_PARALELO" and c.mas_corto == "SERIE_PARALELO"
    from academic_core.domain.circuits.circuits import solver
    real = solver.resolver_dc

    def roto(circuito, objetivo="DC_OP", puerto=None, metodo=None):
        i = real(circuito, objetivo, puerto, metodo)
        if metodo == "MNA":
            import dataclasses
            t = dict(i.solucion.tensiones)
            t["B"] = t["B"] + 1
            i = dataclasses.replace(i, solucion=dataclasses.replace(i.solucion, tensiones=t))
        return i
    monkeypatch.setattr(solver, "resolver_dc", roto)
    c2 = MO.compara_metodos(circ)
    assert not c2.coinciden and "NO dan la misma solución" in c2.texto
