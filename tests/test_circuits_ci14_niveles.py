# SPDX-License-Identifier: MIT
"""CI-14 (§16.1, §16.2, §16.6): niveles de explicación, verificación contra la traza y honestidad."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.tutor import explicable as X
from academic_core.domain.circuits.tutor import honestidad as HO
from academic_core.domain.circuits.tutor import niveles as NV

NET = "div\nV1 IN 0 10\nR1 IN OUT 1k\nR2 OUT 0 2k\nR3 OUT 0 3k\n.end\n"


@pytest.fixture(scope="module")
def inf():
    return resolver_dc(parse_spice(NET)[0])


@pytest.fixture(scope="module")
def ex(inf):
    return X.desde_informe_dc(inf)


@pytest.mark.parametrize("nivel", NV.NIVELES)
def test_cada_nivel_sale_verificado_con_sello_e_hipotesis(ex, nivel):
    r = NV.explica(ex, nivel)
    assert r.verificado_cifras and not r.crudo and r.motivo == ""
    assert r.sello.startswith("✔ Verificado por segundo camino (NODAL)")
    assert r.sello in r.texto                                   # §16.6.1: el sello va siempre
    assert r.hipotesis == (("red lineal: sin estados que suponer", "CONFIRMADA"),)
    assert r.digest == ex.digest


def test_contenido_de_cada_nivel(ex):
    frase = NV.explica(ex, "frase").texto
    resumen = NV.explica(ex, "resumen").texto
    pasos = NV.explica(ex, "pasos").texto
    det = NV.explica(ex, "detallado").texto
    dem = NV.explica(ex, "demostracion").texto
    assert frase.count("\n") <= 3 and "V(OUT) = 5.455 V" in frase
    assert "Método: SERIE_PARALELO" in resumen and "Hipótesis:" in resumen and "Paso" not in resumen
    assert "1. **" in pasos and "Por qué:" not in pasos
    assert "Por qué:" in det and "Por qué no los otros" in det and "Hipótesis:" in det
    assert dem.startswith(det.split("\n\n✔")[0][:40])        # contiene el detallado
    assert "Demostración de las fórmulas usadas" in dem and "KVL" in dem
    assert "no depende de los datos" in dem
    # los niveles crecen
    assert len(frase) < len(resumen) < len(pasos) < len(det) < len(dem)


def test_los_numeros_mostrados_son_los_del_motor_contra_un_oraculo_exacto(ex):
    """Oráculo independiente: la fórmula del divisor con ``Fraction``."""
    r2r3 = Fraction(2000 * 3000, 5000)
    vout = Fraction(10) * r2r3 / (1000 + r2r3)
    frase = NV.explica(ex, "frase").texto
    assert f"{float(vout):.4g}"[:5] in frase                     # 5.455
    mostrados = {r.nombre: r.mostrar for r in ex.resultados}
    assert mostrados["V(OUT)"] == "5.455 V"
    exacto = Decimal(next(r.valor for r in ex.resultados if r.nombre == "V(OUT)"))
    assert abs(exacto - Decimal(vout.numerator) / Decimal(vout.denominator)) < Decimal("1e-20")


def test_nivel_desconocido_se_rehusa(ex):
    for malo in ("", "resumen ", "PASOS", None, 3):
        with pytest.raises(NV.NivelDesconocido):
            NV.explica(ex, malo)


def test_determinista(ex):
    assert NV.explica(ex, "detallado") == NV.explica(ex, "detallado")


def test_un_numero_nuevo_en_una_plantilla_descarta_el_texto_y_muestra_la_traza_cruda(ex, monkeypatch):
    monkeypatch.setattr(NV, "_frase", lambda e: "El resultado es 12345 V (inventado).")
    r = NV.explica(ex, "frase")
    assert not r.verificado_cifras and r.crudo and "12345" in r.motivo
    assert r.texto.startswith("⚠ Texto descartado") and "[traza cruda]" in r.texto
    assert "inventado" not in r.texto                              # el texto dudoso no se enseña
    assert r.sello in r.texto                                      # y el sello sigue


def test_un_nombre_de_componente_inventado_tambien_descarta(ex, monkeypatch):
    monkeypatch.setattr(NV, "_frase", lambda e: "Por R9 pasan 3 mA.")
    r = NV.explica(ex, "frase")
    assert r.crudo and "R9" in r.motivo


def test_optimo_o_minimo_sin_certificacion_se_descarta(ex, monkeypatch):
    monkeypatch.setattr(NV, "_frase", lambda e: "Es la solución óptima del circuito.")
    r = NV.explica(ex, "frase")
    assert r.crudo and "óptima" in r.motivo and "sin certificación" in r.motivo
    ok = NV.explica(ex, "frase", certificado=True)
    assert ok.verificado_cifras and not ok.crudo


def test_lo_que_el_propio_motor_dijo_no_cuenta_como_invencion(ex):
    """Si la traza trae «mínimo» el tutor puede repetirlo: no lo inventa él."""
    pasos = list(ex.pasos)
    p = pasos[1]
    pasos[1] = type(p)(**{**p.__dict__, "motivo": "gana el mínimo número de ecuaciones"})
    e2 = X.Explicable(**{**ex.__dict__, "pasos": tuple(pasos)})
    r = NV.explica(e2, "detallado")
    assert r.verificado_cifras and "mínimo número" in r.texto


# -- sello (§16.6.1) -----------------------------------------------------------------------

def _con_sello(ex, **kw):
    return X.Explicable(**{**ex.__dict__, "sello": X.SelloE(**kw)})


def test_sellos_de_las_cuatro_clases(ex):
    assert HO.sello_texto(_con_sello(ex, veredicto="verificado", segundo_camino="NODAL")).startswith("✔")
    n = HO.sello_texto(_con_sello(ex, veredicto="numerico", segundo_camino="RK4"))
    assert n.startswith("≈") and "no una demostración" in n
    m = HO.sello_texto(_con_sello(ex, veredicto="no_verificado", segundo_camino="X", detalle="difiere"))
    assert m.startswith("⚠ no verificado") and "difiere" in m
    k = HO.sello_texto(_con_sello(ex, veredicto="ninguno"))
    assert k.startswith("⚠ no verificado") and "no dejó un segundo camino" in k
    with pytest.raises(X.ExplicableInvalido):
        X.SelloE("bueno")


def test_una_explicacion_no_verificada_lo_dice_en_todos_los_niveles(ex):
    e2 = _con_sello(ex, veredicto="no_verificado", segundo_camino="NODAL", detalle="no coincide")
    for n in NV.NIVELES:
        r = NV.explica(e2, n)
        assert "⚠ no verificado" in r.texto and "no coincide" in r.texto


def test_hipotesis_visibles_incluidas_las_refutadas_y_los_limites_de_modelo(ex):
    h = (("diodo ideal", "REFUTADA"), ("se desprecia el efecto Early", "SUPUESTA"),
         ("región activa", "CONFIRMADA"))
    e2 = X.Explicable(**{**ex.__dict__, "hipotesis": h})
    vis = HO.hipotesis_visibles(e2)
    assert ("diodo ideal", "REFUTADA") in vis and len(vis) == 4          # + la del paso 3
    r = NV.explica(e2, "resumen")
    assert "✘ diodo ideal [REFUTADA]" in r.texto and "… se desprecia el efecto Early [SUPUESTA]" in r.texto
    lm = HO.limite_de_modelo(e2)
    assert lm.depende_de_modelo and lm.ofrece_simulacion and "refutada: diodo ideal" in lm.motivos
    assert "simulación del modelo completo" in lm.texto
    assert not HO.limite_de_modelo(ex).depende_de_modelo


def test_sin_hipotesis_lo_dice(ex):
    p = [type(q)(**{**q.__dict__, "hipotesis": ()}) for q in ex.pasos]
    e2 = X.Explicable(**{**ex.__dict__, "hipotesis": (), "pasos": tuple(p)})
    assert "Sin hipótesis declaradas por el motor" in NV.explica(e2, "resumen").texto


def test_explicable_sin_pasos_o_con_demasiados_se_rehusa(ex):
    with pytest.raises(X.ExplicableInvalido):
        X.Explicable(**{**ex.__dict__, "pasos": ()})
    p = ex.pasos[0]
    with pytest.raises(X.ExplicableInvalido):
        X.Explicable(**{**ex.__dict__, "pasos": tuple(p for _ in range(X.MAX_PASOS + 1))})


# -- afirmaciones y discrepancias ------------------------------------------------------------

def test_afirmaciones_no_certificadas():
    f = HO.afirmaciones_no_certificadas
    assert f("la solución óptima") == ("óptima",) and f("el valor mínimo") == ("mínimo",)
    assert f("minimiza el error") == ("minimiza",) and f("optimización") == ("optimización",)
    assert f("la solución óptima", certificado=True) == ()
    assert f("lo dijo el motor: mínimo", False, {"mínimo"}) == ()
    assert f("nada de eso") == ()


def test_discrepancia_con_la_solucion_oficial():
    d = HO.discrepancia
    assert d(Decimal("5"), Decimal("5"))["causa"] == "coincide"
    assert d(Decimal("5.45"), Decimal("5.4545454"), 3)["causa"] == "redondeo"
    assert d(Decimal("5.46"), Decimal("5.4545454"), 3)["causa"] != "redondeo"
    pico = d(Decimal("10") * Decimal(2).sqrt(), Decimal("10"))
    assert pico["causa"] == "convencion" and pico["indicio"] == "pico-eficaz"
    assert d(Decimal("-3"), Decimal("3"))["indicio"] == "signo"
    z = d(Decimal("7.77"), Decimal("3"))
    assert z["causa"] == "errata_o_desconocida" and "no se oculta" in z["texto"]
    assert "T=300 K" in d(Decimal("7.77"), Decimal("3"), None, (("T", "300 K"),))["texto"]
    assert d(Decimal("0"), Decimal("5"))["causa"] in ("errata_o_desconocida",)
