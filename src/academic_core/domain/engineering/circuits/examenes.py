# SPDX-License-Identifier: MIT
"""CI-2 ola 7 (§5/§15, semilla): casos dorados de exámenes reales.

Cada caso cita su fuente (examen o sección del spec que lo transcribe),
trae datos y esperado, y se ejecuta por su motor con tolerancia declarada.
Son la semilla del conjunto dorado de CI-13: si un cambio rompe uno, se
rompe un examen. Lo que necesita topología no transcrita o modelos de
CI-9 no entra (se lista en `AUSENTES`, no se inventa).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.units import parse_quantity


@dataclass(frozen=True)
class Caso:
    """Un apartado de examen ejecutable."""

    id: str            # E-<AREA>-<n>
    asignatura: str    # CCE | AC | RF | PEE | CT | ME | CA
    fuente: str        # examen o sección que lo trae
    enunciado: str
    metodo: str        # catalogo:<ec:id> | ecuacion | dc | transitorio_t
                       # fasorial | sintesis | smith_gamma | routh
    datos: dict = field(default_factory=dict)
    esperado: str = ""
    tol: str = "1e-9"


def _q(v):
    return parse_quantity(v) if isinstance(v, str) else v


def _circuito(datos: list) -> Circuit:
    c = Circuit("examen")
    for e in datos:
        valor = parse_quantity(e["valor"]) if e.get("valor") else None
        c.add(Component(e["ref"], e["tipo"], valor, dict(e["pines"])))
    return c


def ejecuta(caso: Caso):
    """Corre el caso por su motor y devuelve (valor, unidad/dim)."""
    m = caso.metodo
    if m.startswith("catalogo:"):
        from academic_core.domain.engineering.circuits import ecuaciones as E
        from academic_core.domain.engineering.equations import (
            evaluate, parse_equation,
        )
        e = E.busca(m.split(":", 1)[1])
        v = evaluate(parse_equation(e.expresion),
                     {k: _q(x) for k, x in caso.datos.items()})
        return v.to_base(), v.dim_name
    if m == "ecuacion":
        from academic_core.domain.engineering.equations import (
            evaluate, parse_equation,
        )
        v = evaluate(parse_equation(caso.datos["expresion"]),
                     {k: _q(x) for k, x in caso.datos["entradas"].items()})
        return v.to_base(), v.dim_name
    if m == "dc":
        from academic_core.domain.engineering.circuits.solver import (
            resolver_dc,
        )
        inf = resolver_dc(_circuito(caso.datos["circuito"]),
                          caso.datos.get("objetivo", "DC_OP"),
                          tuple(caso.datos["puerto"])
                          if caso.datos.get("puerto") else None)
        if not inf.sello.ok:
            raise InvarianteRota_examen(f"{caso.id} sin sello")
        q = caso.datos["pide"]
        dims = {"Vth": "voltage", "Rth": "resistance", "In": "current",
                "Rn": "resistance"}
        if q in dims:
            return inf.equivalente[q], dims[q]
        if q[0] == "V":
            return inf.solucion.tensiones[q[1:]], "voltage"
        if q[0] == "I":
            return inf.solucion.corrientes[q[1:]], "current"
        raise EntradaInvalida(f"pide {q!r} del caso {caso.id}")
    if m == "transitorio_t":
        from academic_core.domain.engineering.circuits.transitorio import (
            EstadoInicial, Tramo, solve_transitorio,
        )
        from academic_core.domain.engineering.circuits.pasos import Traza
        tramos = [Tramo(_circuito(t["circuito"]), Fraction(t["t_ini"]),
                        Fraction(t["t_fin"]) if t["t_fin"] is not None
                        else None) for t in caso.datos["tramos"]]
        sol = solve_transitorio(
            tramos, caso.datos["elemento"],
            EstadoInicial("valor", Fraction(caso.datos["x0"])), Traza())
        dims = {"V": "voltage", "A": "current"}
        return sol.evalua(Fraction(caso.datos["t"])), dims[sol.unidad_x]
    if m == "fasorial":
        from academic_core.domain.engineering.circuits.fasores import (
            solve_fasorial,
        )
        from academic_core.domain.engineering.circuits.pasos import Traza
        inf = solve_fasorial(_circuito(caso.datos["circuito"]),
                             caso.datos["f"], "pico", Traza())
        mag, fase = inf.tensiones[caso.datos["nudo"]]
        if caso.datos.get("que", "mag") == "mag":
            return mag, "voltage"
        return fase, "dimensionless"
    if m == "sintesis":
        from academic_core.domain.engineering.circuits.sintesis import (
            sintesis_inversa,
        )
        from academic_core.domain.engineering.circuits.pasos import Traza
        h = sintesis_inversa(
            [(Fraction(a), b) for a, b in caso.datos["esquinas"]],
            Fraction(caso.datos["w_ref"]), Decimal(caso.datos["mag_ref"]),
            traza=Traza())
        return h.forma.k, "dimensionless"
    if m == "smith_gamma":
        from decimal import Decimal as D
        from academic_core.domain.engineering.math.decimal_complex import (
            DecimalComplex,
        )
        from academic_core.domain.engineering.rf.smith import z_to_gamma_full
        zl = DecimalComplex(D(caso.datos["zl"][0]), D(caso.datos["zl"][1]))
        z0 = DecimalComplex(D(caso.datos["z0"]), D(0))
        g = z_to_gamma_full(zl, z0)
        if caso.datos.get("que", "re") == "re":
            return g.re, "dimensionless"
        return g.im, "dimensionless"
    if m == "lc_match":
        from decimal import Decimal as D
        from academic_core.domain.engineering.math.decimal_complex import (
            DecimalComplex,
        )
        from academic_core.domain.engineering.rf.matching import lc_match
        zl = DecimalComplex(D(caso.datos["zl"][0]), D(caso.datos["zl"][1]))
        soluciones = lc_match(zl, D(caso.datos["z0"]))
        if not soluciones:
            raise EntradaInvalida(f"{caso.id}: la red-L no tiene solucion")
        primera = soluciones[0]
        if caso.datos.get("que", "xt") == "xt":
            # La reactancia total de la rama serie: |X_t| = sqrt(R_L*(Z0 - R_L)),
            # que es la reactancia de serie mas la de la carga ✓.
            return abs(primera.series_reactance + D(caso.datos["zl"][1])), "resistance"
        if caso.datos["que"] == "bp":
            return primera.shunt_susceptance, "admittance"
        return primera.series_reactance, "resistance"
    if m == "routh":
        from decimal import Decimal as D
        from academic_core.domain.engineering.control.poly import Polynomial
        from academic_core.domain.engineering.control.stability import (
            routh_of_poly,
        )
        r = routh_of_poly(Polynomial(tuple(D(c) for c in caso.datos["den"])))
        return r.verdict, "dimensionless"
    raise EntradaInvalida(f"método {m!r} del caso {caso.id}")


class InvarianteRota_examen(ValueError):
    """Un caso dorado sin sello: el examen no se da por bueno."""


def comprueba(caso: Caso) -> str:
    """Ejecuta y compara con lo esperado (relativa `tol` + dimensión)."""
    valor, dim = ejecuta(caso)
    if isinstance(valor, str):  # veredictos (routh)
        if valor != caso.esperado:
            return f"{caso.id}: da {valor}, se esperaba {caso.esperado}"
        return ""
    ref = parse_quantity(caso.esperado)
    if dim != "?" and dim != ref.dim_name:
        return (f"{caso.id}: dimensión {dim}, se esperaba {ref.dim_name}")
    va = Decimal(valor) if isinstance(valor, Decimal) else (
        Decimal(valor.numerator) / Decimal(valor.denominator))
    vb = ref.to_base()
    if va == vb == 0:
        return ""
    rel = abs(va - vb) / max(abs(va), abs(vb))
    if rel > Decimal(caso.tol):
        return (f"{caso.id}: da {va} y el examen dice {vb} "
                f"(rel {rel} > {caso.tol})")
    return ""


#: lo que pide examen y aún no puede correr (topología sin transcribir o
#: modelos de CI-9): listado, no promesa
AUSENTES = (
    "Final CCE 2023-24 P2 vo(vi) por diodos (el barrido con rupturas ya existe: "
    "circuits/tramos.py; falta transcribir el enunciado del examen)",
    "MOS con carga activa y par diferencial (modelos CI-9)",
    "Filtros activos Sallen-Key y Wien con valores (CI-9)",
    "Respuesta en frecuencia con ruido gráfico F18-20 (dibujo, CI-4/CI-7)",
    "Adaptación stub y doble stub con valores (los motores de stub son de CI-10.1; "
    "la red-L ya tiene caso: E-RF-04)",
    "Rectificador con rizado y THD (simulación dedicada)",
)


def _c(id, asignatura, fuente, enunciado, metodo, datos, esperado,
       tol="1e-9"):
    return Caso(id, asignatura, fuente, enunciado, metodo, datos, esperado,
                tol)


def _R(ref, valor, n1, n2):
    return {"ref": ref, "tipo": "R", "valor": valor,
            "pines": {"1": n1, "2": n2}}


def _V(ref, valor, np_, nm):
    return {"ref": ref, "tipo": "V", "valor": valor,
            "pines": {"+": np_, "-": nm}}


#: semilla dorada: cada caso corre en CI y cita su fuente
CASOS = (
    _c("E-CCE-01", "CCE", "CIRCUITS_LAB §9.8 (ejemplo BJT por divisor)",
       "Thevenin de base: VCC=12, RA=47k, RB=10k",
       "dc", {"circuito": [_V("V1", "12 V", "cc", "0"),
                           _R("R1", "47 kohm", "cc", "b"),
                           _R("R2", "10 kohm", "b", "0")],
              "objetivo": "THEVENIN", "puerto": ("b", "0"), "pide": "Vth"},
       "2.1052631578947368 V", "1e-9"),
    _c("E-CCE-02", "CCE", "CIRCUITS_LAB §9.8 (ejemplo BJT por divisor)",
       "RTH del divisor de base",
       "dc", {"circuito": [_V("V1", "12 V", "cc", "0"),
                           _R("R1", "47 kohm", "cc", "b"),
                           _R("R2", "10 kohm", "b", "0")],
              "objetivo": "THEVENIN", "puerto": ("b", "0"), "pide": "Rth"},
       "8.245614035087719 kohm", "1e-9"),
    _c("E-CCE-03", "CCE", "CIRCUITS_LAB §9.8 (IB del ejemplo)",
       "IB = (VTH−VBE)/(RTH+(β+1)·RE), β=150, RE=1k",
       "ecuacion",
       {"expresion": "IB = (VTH - VBE) / (RTH + B1 * RE + RE)",
        "entradas": {"VTH": "2.1052631578947368 V", "VBE": "0.7 V",
                     "RTH": "8.245614035087719 kohm", "B1": "150",
                     "RE": "1 kohm"}},
       "8.824e-6 A", "1e-3"),
    _c("E-CCE-04", "CCE", "CIRCUITS_LAB §9.8 (IC del ejemplo)",
       "IC = β·IB con IB = 8.824 µA",
       "ecuacion",
       {"expresion": "IC = B1 * IB",
        "entradas": {"B1": "150", "IB": "8.824e-6 A"}},
       "1.3236e-3 A", "1e-3"),
    _c("E-CCE-05", "CCE", "CIRCUITS_LAB §9.8 (VCE del ejemplo)",
       "VCE = VCC − IC·(RC+RE), RC=2.2k",
       "ecuacion",
       {"expresion": "VCE = VCC - IC * (RC + RE)",
        "entradas": {"VCC": "12 V", "IC": "1.3236e-3 A",
                     "RC": "2.2 kohm", "RE": "1 kohm"}},
       "7.7645 V", "1e-3"),
    _c("E-CCE-06", "CCE", "canónico rc_escalon (R=1k, C=1µ, 5 V)",
       "v(τ) del RC a escalón",
       "transitorio_t",
       {"tramos": [{"circuito": [_V("V1", "5 V", "n1", "0"),
                                 _R("R1", "1 kohm", "n1", "n2"),
                                 {"ref": "C1", "tipo": "C",
                                  "valor": "1 uF",
                                  "pines": {"1": "n2", "2": "0"}}],
                    "t_ini": "0", "t_fin": None}],
        "elemento": "C1", "x0": "0", "t": "1/1000"},
       "3.1606027941427884 V", "1e-9"),
    _c("E-AC-01", "AC", "catálogo ec:w0-lc",
       "pulsación propia de 1 H y 1 F",
       "catalogo:ec:w0-lc", {"L1": "1 H", "C1": "1 F"}, "1 Hz"),
    _c("E-AC-02", "AC", "catálogo ec:q-serie + ec:resonancia-f0-hz",
       "Q serie de 1 H, 1 µF y 100 Ω",
       "catalogo:ec:q-serie",
       {"L1": "1 H", "C1": "1 uF", "R1": "100 ohm"}, "10"),
    _c("E-AC-03", "AC", "Anexo A.3 (trifásica equilibrada)",
       "P de 400 V, 10 A y fp 0.8",
       "catalogo:ec:potencia-trifasica",
       {"S3": "1.7320508075688772", "Vl": "400 V", "Il": "10 A",
        "fp": "0.8"},
       "5542.562584715419 W", "1e-9"),
    _c("E-AC-04", "AC", "divisor capacitivo 10 V/1k/1µ a 1 kHz",
       "|V(n2)| del divisor",
       "fasorial",
       {"circuito": [_V("V1", "10 V", "n1", "0"),
                     _R("R1", "1 kohm", "n1", "n2"),
                     {"ref": "C1", "tipo": "C", "valor": "1 uF",
                      "pines": {"1": "n2", "2": "0"}}],
        "f": "1 kHz", "nudo": "n2", "que": "mag"},
       "1.5717672547758984 V", "1e-9"),
    _c("E-AC-05", "AC", "lectura de Bode: −20 dB/déc en 10, +20 en 1k",
       "K con +20 dB en 100 rad/s",
       "sintesis",
       {"esquinas": [("10", -20), ("1000", 20)], "w_ref": "100",
        "mag_ref": "20"},
       "100", "1e-12"),
    _c("E-RF-01", "RF", "CIRCUITS_LAB §11.6a (adaptador λ/4)",
       "ZL=100 a Z0=50",
       "catalogo:ec:adaptacion-lambda4",
       {"Z0": "50 ohm", "Zl": "100 ohm"}, "70.71067811865476 ohm", "1e-9"),
    _c("E-RF-02", "RF", "CIRCUITS_LAB §11.13 (CI-RF-06: 15−j10 en 50)",
       "parte real de Γ",
       "smith_gamma", {"zl": ("15", "-10"), "z0": "50", "que": "re"},
       "-0.503", "1e-3"),
    _c("E-RF-03", "RF", "CIRCUITS_LAB §11.13 (ROE de lo anterior)",
       "ROE con |Γ| = 0.5535",
       "catalogo:ec:roe-gamma", {"modG": "0.5535"}, "3.48", "1e-2"),
    _c("E-RF-04", "RF", "CIRCUITS_LAB §11.6d (red-L: 15−j10 a 50 ohm)",
       "reactancia total de la rama serie",
       "lc_match", {"zl": ("15", "-10"), "z0": "50", "que": "xt"},
       "22.91 ohm", "1e-2"),
    _c("E-PW-01", "PEE", "CIRCUITS_LAB §12 (buck 12→6 V)",
       "Vo con D = 0.5",
       "catalogo:ec:buck-ccm", {"D": "0.5", "Vi": "12 V"}, "6 V"),
    _c("E-PW-02", "PEE", "CIRCUITS_LAB §12 (rizado del anterior)",
       "ΔIL con 100 µH a 100 kHz",
       "catalogo:ec:rizado-l-buck",
       {"Vi": "12 V", "Vo": "6 V", "D": "0.5", "L1": "100 uH",
        "fsw": "100 kHz"},
       "0.3 A"),
    _c("E-PW-03", "PEE", "catálogo ec:trafo-tension",
       "230 V con 100:10 espiras",
       "catalogo:ec:trafo-tension",
       {"V1": "230 V", "n2": "10", "n1": "100"}, "23 V"),
    _c("E-CT-01", "CT", "control estable s³+6s²+11s+6",
       "veredicto de Routh",
       "routh", {"den": ("1", "6", "11", "6")}, "STABLE"),
    _c("E-ME-01", "ME", "Anexo E E-17 (resolución ±0.5)",
       "u tipo B rectangular",
       "catalogo:ec:gum-tipo-b-rect", {"semi": "0.5"}, "0.2886751345948129",
       "1e-9"),
    _c("E-ME-02", "ME", "Anexo E E-02 (razón 10 de tensión)",
       "dB de amplitud",
       "catalogo:ec:ganancia-db", {"Av": "10"}, "20"),
    _c("E-CA-01", "CA", "catálogo ec:adc-lsb + ec:adc-sqnr",
       "LSB de 5 V y 10 bits",
       "catalogo:ec:adc-lsb", {"Vfs": "5 V", "Nbits": "10"},
       "4.8828125 mV"),
    _c("E-CA-02", "CA", "catálogo ec:friis-cascada",
       "F de 2/4/8 con G 10/10",
       "catalogo:ec:friis-cascada",
       {"F1": "2", "F2": "4", "F3": "8", "G1": "10", "G2": "10"}, "2.37"),
)


__all__ = ["Caso", "ejecuta", "comprueba", "AUSENTES", "CASOS"]
