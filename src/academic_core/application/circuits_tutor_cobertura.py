# SPDX-License-Identifier: MIT
"""CI-14 (§16.1): inventario de las operaciones explicables y de lo que su traza trae.

Para cada fila de la tabla de §16.1 hay (a) un **productor real** (la función del laboratorio que
resuelve y deja traza), (b) la lista de **contenidos** que el spec dice que la traza lleva
(«elección del método con su justificación, ecuaciones, matriz, solución, comprobación…») y (c) las
**palabras** con que se reconoce cada contenido en la explicación detallada. ``evalua()`` ejecuta
los productores y dice, por fila: ¿explica en los cinco niveles con el verificador de cifras
pasando?, ¿qué contenidos aparecen?, ¿cuáles faltan?

Es una **comprobación por palabras clave**, no una lectura del sentido: «aparece» significa que
la explicación contiene alguna de las palabras del contenido. Lo que falta es lo que **la traza del
motor no trae** (no es un defecto del tutor, que no inventa): se declara como hueco, no se oculta.
"""

from __future__ import annotations

from dataclasses import dataclass

PUENTE = "br\nV1 A 0 12\nR1 A B 1k\nR2 B 0 2k\nR3 B C 3k\nR4 C 0 1k\nR5 A C 4k\n.end\n"
DIVISOR = "t\nV1 IN 0 10\nR1 IN OUT 1k\nR2 OUT 0 2k\n.end\n"
MULTI = "s\nV1 A 0 10\nV2 B 0 5\nR1 A C 1k\nR2 B C 2k\nR3 C 0 3k\n.end\n"
RC = "rc\nV1 A 0 10\nR1 A B 1k\nC1 B 0 1u\n.end\n"


def _dc(metodo):
    def f():
        from academic_core.domain.circuits.circuits.solver import resolver_dc
        from academic_core.domain.circuits.circuits.spice import parse_spice
        return resolver_dc(parse_spice(PUENTE)[0], metodo=metodo)
    return f


def _thev():
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    from academic_core.domain.circuits.circuits.spice import parse_spice
    return resolver_dc(parse_spice(DIVISOR)[0], "THEVENIN", ("OUT", "0"))


def _superposicion():
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    from academic_core.domain.circuits.circuits.spice import parse_spice
    return resolver_dc(parse_spice(MULTI)[0], "APORTES")


def _millman():
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    from academic_core.domain.circuits.circuits.spice import parse_spice
    return resolver_dc(parse_spice(MULTI)[0], "DC_OP", None, "MILLMAN")


def _transitorio():
    """El solver del transitorio de §4.7 (2026-11-27; antes la calculadora de τ, que no resuelve
    el transitorio): RC que se carga desde 2 V con 10 V de fuente."""
    from fractions import Fraction
    from academic_core.domain.circuits.circuits.pasos import Traza
    from academic_core.domain.circuits.circuits.spice import parse_spice
    from academic_core.domain.circuits.circuits.transitorio import (
        EstadoInicial, Tramo, solve_transitorio,
    )
    from academic_core.domain.circuits.tutor.explicable import desde_transitorio
    c = parse_spice(RC)[0]
    t = Traza()
    sol = solve_transitorio([Tramo(c, Fraction(0), None)], "C1",
                            EstadoInicial("valor", Fraction(2)), t)
    return desde_transitorio(sol, t)


def _ac():
    """2026-11-27: el filtro RC de primer orden (impedancias, H(jω), Bode asintótico); antes la
    calculadora de impedancia, que no tiene H(jω) ni Bode."""
    from academic_core.domain.circuits.circuits.calc_analogico import calc_filtro_rc
    return calc_filtro_rc("pb-rc", "1 kohm", "1 uF", f="1 kHz")


def _bjt_q():
    """2026-11-27: un divisor que satura, para que la traza muestre la hipótesis que falla y la
    re-hipótesis (con el de antes, en activa, no había nada que re-hipotetizar)."""
    from academic_core.domain.circuits.circuits.calc_dispositivos import calc_bjt_q
    return calc_bjt_q("12 V", "10 kohm", "10 kohm", "4.7 kohm", "1 kohm")


def _bjt_ps():
    from academic_core.domain.circuits.circuits.calc_dispositivos import calc_bjt_ps
    return calc_bjt_ps("1 mA")


def _linea():
    from academic_core.domain.execution.engineering_deep import explain_reflection
    return explain_reflection("75+25j", "50")


def _convertidor():
    from academic_core.domain.circuits.circuits.convertidores import calc_dcdc
    return calc_dcdc("buck", "12 V", "100 kHz", "100 uH", "100 uF", "10 ohm", "0.5")


def _routh():
    from academic_core.domain.execution.engineering_deep import explain_routh
    return explain_routh("1", "1, 2, 3, 4, 5")


def _margenes():
    from academic_core.domain.execution.control import explain_margins
    return explain_margins("1", "1, 3, 3, 1")


def _gum():
    from academic_core.domain.execution.uncertainty import explain_gum
    return explain_gum("S", "S = A + B", {"A": "value=1; u=0.1", "B": "value=2; u=0.2"})


@dataclass(frozen=True)
class Contenido:
    nombre: str
    palabras: tuple          # alguna de estas (en minúsculas) en la explicación detallada


@dataclass(frozen=True)
class Operacion:
    id: str
    fila: str                # la fila de §16.1
    productor: object        # () -> InformeDC | Resultado | ExecutionTrace
    contenidos: tuple


DC = (Contenido("elección del método con su justificación", ("por qué",)),
      Contenido("ecuaciones", ("ecuaci",)),
      Contenido("matriz", ("matriz",)),
      Contenido("solución", ("v(b)", "solución")),
      Contenido("comprobación KCL/KVL", ("kcl",)),
      Contenido("balance de potencias", ("balance de potencias",)))

OPERACIONES = (
    Operacion("dc-nodal", "Resolución DC por nodos/mallas/MNA", _dc("NODAL"), DC),
    Operacion("dc-mallas", "Resolución DC por nodos/mallas/MNA", _dc("MALLAS"), DC),
    Operacion("dc-mna", "Resolución DC por nodos/mallas/MNA", _dc("MNA"), DC),
    Operacion("thevenin", "Thevenin/Norton/superposición/Millman", _thev,
              (Contenido("qué se anula y por qué", ("anula", "apaga")),
               Contenido("R_th paso a paso", ("rth", "r_th")),
               Contenido("V_th paso a paso", ("vth", "v_th")),
               Contenido("comprobación por el segundo camino", ("segundo camino",)))),
    Operacion("superposicion", "Thevenin/Norton/superposición/Millman", _superposicion,
              (Contenido("qué se anula y por qué", ("anula", "apaga")),
               Contenido("comprobación por el segundo camino", ("segundo camino",)))),
    Operacion("millman", "Thevenin/Norton/superposición/Millman", _millman,
              (Contenido("comprobación por el segundo camino", ("segundo camino",)),)),
    Operacion("transitorio", "Transitorio", _transitorio,
              (Contenido("estado inicial", ("estado inicial",)), Contenido("τ", ("τ", "tau")),
               Contenido("solución homogénea + particular", ("homogénea", "particular")),
               Contenido("condiciones en t=0⁺", ("0⁺", "0+")), Contenido("valor final", ("valor final",)))),
    Operacion("ac", "AC / fasores / Bode", _ac,
              (Contenido("impedancias", ("impedancia",)), Contenido("H(jω)", ("h(j",)),
               Contenido("asíntotas", ("asíntota",)), Contenido("quiebros", ("quiebro",)),
               Contenido("fase", ("fase",)))),
    Operacion("dispositivo", "Diodo/BJT/MOSFET", _bjt_q,
              (Contenido("hipótesis de región", ("hipótesis", "región")),
               Contenido("V_BE/V_ov", ("vbe", "vov")), Contenido("comprobación de la hipótesis", ("comprobación",)),
               Contenido("re-hipótesis si falla", ("re-hip", "backtrack")))),
    Operacion("pequena-senal", "Pequeña señal", _bjt_ps,
              (Contenido("qué se sustituye (fuentes DC a tierra AC, C en cortocircuito…)", ("tierra", "cortocircuito")),
               Contenido("modelo elegido y por qué", ("modelo",)), Contenido("parámetros", ("parámetro",)),
               Contenido("ganancia", ("ganancia",)))),
    Operacion("linea", "Línea/Smith/adaptación", _linea,
              (Contenido("Γ", ("γ",)), Contenido("giro en la carta con el ángulo", ("giro",)),
               Contenido("normalización", ("normaliz",)), Contenido("elección λ/4 o stub y por qué", ("λ/4", "stub")))),
    Operacion("convertidor", "Convertidores", _convertidor,
              (Contenido("balance voltios-segundo", ("voltios-segundo", "volt-segundo")),
               Contenido("ripple", ("dil", "ripple", "rizado")), Contenido("CCM/DCM con comprobación", ("ccm", "dcm")))),
    Operacion("routh", "Control", _routh,
              (Contenido("Routh paso a paso", ("routh",)), Contenido("polos", ("polos",)))),
    Operacion("margenes", "Control", _margenes, (Contenido("márgenes", ("margen", "gm", "pm")),)),
    Operacion("gum", "GUM", _gum,
              (Contenido("modelo", ("modelo",)), Contenido("fuentes de incertidumbre", ("fuente", "incertidumbre")),
               Contenido("coeficientes de sensibilidad", ("coeficiente", "sensibilidad")),
               Contenido("combinación", ("combinaci", "combinada")), Contenido("factor k", ("factor k", "k ="," k "))))
)

# 2026-11-28 (CI-14 §5.1): familias de solvers que no son filas de §16.1 pero cuya traza se explica
# con el adaptador de ``Resultado``; cada una con un productor real. Solo se exige que los cinco
# niveles salgan y pasen el verificador de cifras: §16.1 no fija sus contenidos.


def _modulos() -> dict:
    from academic_core.domain.circuits.circuits import (calc_ac, calc_analogico, calc_dispositivos, convertidores,
                                                         magneticos, no_lineales_an, rf_lineas, rf_sistemas,
                                                         sistemas_an)
    return {"calc_ac": calc_ac, "calc_analogico": calc_analogico, "calc_dispositivos": calc_dispositivos,
            "convertidores": convertidores, "magneticos": magneticos, "no_lineales_an": no_lineales_an,
            "rf_lineas": rf_lineas, "rf_sistemas": rf_sistemas, "sistemas_an": sistemas_an}


def _calc(modulo: str, nombre: str, *args, **kw):
    def f():
        return getattr(_modulos()[modulo], nombre)(*args, **kw)
    return f


EXTRA = (
    ("aislado-forward", "convertidores aislados", _calc("convertidores", "calc_aislado", "forward", "48 V", "2",
                                                        "1", "0.4", "100 kHz", "100 uF", "1 ohm", l="100 uH", n3="2")),
    ("aislado-flyback", "convertidores aislados", _calc("convertidores", "calc_aislado", "flyback", "24 V", "1",
                                                        "0.5", "0.5", "100 kHz", "100 uF", "10 ohm", lm="500 uH")),
    ("filtro-sallen-key", "filtros", _calc("calc_analogico", "calc_sallen_key", "1 kHz", "10n")),
    ("filtro-orden", "filtros", _calc("calc_analogico", "calc_orden_filtro", "1", "40", "1000", "2000")),
    ("oscilador-wien", "osciladores", _calc("calc_analogico", "calc_oscilador", "wien", r="16k", c="10n")),
    ("pll", "PLL", _calc("sistemas_an", "calc_pll", "0.4", "1e6", "2 us")),
    ("adc", "ADC/DAC", _calc("calc_analogico", "calc_adc", "12", "5 V", "68")),
    ("dac-r2r", "ADC/DAC", _calc("sistemas_an", "calc_dac", "r2r", "8", "5 V", "163")),
    ("rf-amplificador", "RF", _calc("rf_sistemas", "calc_amplificador_rf", "0.5", "0.05", "2", "0.4", "50 ohm",
                                     "1 GHz")),
    ("rf-ruido-friis", "RF", _calc("rf_sistemas", "calc_ruido_rf", [("1.5", "20"), ("6", "10")], "1 MHz")),
    ("rf-doble-stub", "RF", _calc("rf_lineas", "calc_doble_stub", "100+50j", "50 ohm", "0.125")),
    ("figura-ruido", "RF", _calc("no_lineales_an", "calc_figura_ruido", "5e-9", "1e-12", "1 kohm", "290")),
    ("inductor", "magnéticos", _calc("magneticos", "calc_inductor", "3 uH", "11 A", "86.6 mm2", "0.3", "40 mm",
                                     "2000", "1")),
    ("trafo-nucleo", "magnéticos", _calc("calc_ac", "calc_transformador_nucleo", "50 kHz", "1.25e-4", "0.1", n="18")),
    ("termica", "térmico", _calc("calc_dispositivos", "calc_termica", p="5 W", rth="10", tjmax="150")),
    ("red-termica", "térmico", _calc("calc_dispositivos", "calc_red_termica", "6", ta="70",
                                     etapas=[("jc", "0.27"), ("cs", "1.6"), ("sa", "10")])),
)


def evalua_extra() -> tuple:
    """(id, familia, explica en 5 niveles, fallo) de cada productor de ``EXTRA``."""
    from academic_core.application.circuits_tutor import CircuitTutorService
    from academic_core.domain.circuits.tutor import niveles as NV
    s = CircuitTutorService()
    out = []
    for i, familia, prod in EXTRA:
        try:
            e = s.explicable(prod())
        except Exception as ex:  # noqa: BLE001 - un productor que falla es un hueco
            out.append((i, familia, False, f"el productor falló: {ex}"))
            continue
        fallo = next((f"nivel {n}: {NV.explica(e, n).motivo}" for n in NV.NIVELES
                      if not NV.explica(e, n).verificado_cifras), "")
        out.append((i, familia, not fallo, fallo))
    return tuple(out)


FILAS_DEL_SPEC = ("Resolución DC por nodos/mallas/MNA", "Thevenin/Norton/superposición/Millman", "Transitorio",
                  "AC / fasores / Bode", "Diodo/BJT/MOSFET", "Pequeña señal", "Línea/Smith/adaptación",
                  "Convertidores", "Control", "GUM")


@dataclass(frozen=True)
class ResultadoOperacion:
    id: str
    fila: str
    explica_en_5_niveles: bool       # los 5 niveles salen y pasan el verificador de cifras
    fallo: str
    presentes: tuple
    faltan: tuple


def evalua(ids=None) -> tuple:
    from academic_core.application.circuits_tutor import CircuitTutorService
    from academic_core.domain.circuits.tutor import niveles as NV
    s = CircuitTutorService()
    out = []
    for op in OPERACIONES:
        if ids is not None and op.id not in ids:
            continue
        try:
            e = s.explicable(op.productor())
        except Exception as ex:  # noqa: BLE001 - un productor que falla es un hueco, no un éxito
            out.append(ResultadoOperacion(op.id, op.fila, False, f"el productor falló: {ex}", (),
                                          tuple(c.nombre for c in op.contenidos)))
            continue
        fallo = ""
        for n in NV.NIVELES:
            r = NV.explica(e, n)
            if not r.verificado_cifras:
                fallo = f"nivel {n}: {r.motivo}"
                break
        texto = NV.explica(e, "detallado").texto.lower()
        pres = tuple(c.nombre for c in op.contenidos if any(w in texto for w in c.palabras))
        falt = tuple(c.nombre for c in op.contenidos if c.nombre not in pres)
        out.append(ResultadoOperacion(op.id, op.fila, not fallo, fallo, pres, falt))
    return tuple(out)
