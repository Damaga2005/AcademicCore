# SPDX-License-Identifier: MIT
"""Linealidad y clasificación de teoremas aplicables (CI-CCE-32).

Responde a «¿es lineal este elemento?» y «¿qué teoremas valen aquí?» con la
clasificación de ``perfil.clasifica`` (§4.2) y la tabla de métodos de §4.4, cada
uno con su condición «no vale si…». Los veredictos son ``sí``, ``no`` o
``condicional`` (cuando depende de algo que el perfil no ve, como la planaridad o que
la red se reduzca sin cruzar): nunca se promete lo que no se puede comprobar.

Segundo camino: ``verifica_superposicion`` resuelve el circuito entero y fuente a
fuente con el MNA de producción y comprueba (o refuta) la aditividad.
"""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.calculadoras import Calculadora, registra
from academic_core.domain.circuits.circuits.contrato import (
    DIFIERE, FUERA_DE_RANGO, VERIFICADO, EntradaInvalida, Resultado, Sello, Traza,
)
from academic_core.domain.circuits.circuits.perfil import clasifica
from academic_core.domain.circuits.units import Quantity

ID_CALC = "CI-CALC-teoremas"

registra(Calculadora(
    ID_CALC, "metodos", "Teoremas aplicables a un circuito",
    (("circuito", "txt"), ("regimen", "txt")),
    ("perfil", "aplican", "condicionales", "no_aplican"),
    "cada método con su motivo y con lo que lo invalida",
    "circuitos de CI-1", "superposición comprobada con el MNA de producción", "CCE"))

_ELEMENTOS = {
    "R": ("resistencia", "lineal", True),
    "V": ("fuente de tensión independiente", "lineal", True),
    "I": ("fuente de corriente independiente", "lineal", True),
    "E": ("VCVS", "lineal dependiente", True),
    "G": ("VCCS", "lineal dependiente", True),
    "H": ("CCVS", "lineal dependiente", True),
    "F": ("CCCS", "lineal dependiente", True),
    "O": ("op-amp ideal (nullor)", "lineal", True),
    "T": ("transformador ideal", "lineal", True),
    "C": ("condensador", "lineal con memoria", True),
    "L": ("bobina", "lineal con memoria", True),
    "D": ("diodo", "no lineal", False),
    "Q": ("transistor bipolar", "no lineal", False),
    "M": ("MOSFET", "no lineal", False),
    "J": ("JFET", "no lineal", False),
}


def clasifica_elemento(tipo: str) -> dict:
    """Clase y linealidad de un tipo de elemento (``R``, ``D``, ``E``…)."""
    t = tipo.strip().upper()
    if t not in _ELEMENTOS:
        raise EntradaInvalida(
            f"tipo {tipo!r} desconocido; los tipos son {', '.join(sorted(_ELEMENTOS))}")
    nombre, clase, lineal = _ELEMENTOS[t]
    return {"tipo": t, "nombre": nombre, "clase": clase, "lineal": lineal,
            "por_que": ("v e i se relacionan con una ecuación lineal (homogénea y aditiva)"
                        if lineal else
                        "la relación v–i no es lineal (no cumple homogeneidad ni aditividad)")}


def _estado(valor: str, por_que: str, no_vale_si: str) -> dict:
    return {"aplica": valor, "por_que": por_que, "no_vale_si": no_vale_si}


def _tabla(p, pide_potencia: bool, regimen: str, periodica: bool) -> dict:
    lineal = not p.nolineales
    deps = bool(p.dependientes)
    n_ind = p.n_fuentes_v + p.n_fuentes_i
    nl = ", ".join(p.nolineales)
    t = {}
    t["M-SP"] = _estado(
        "condicional" if lineal else "no",
        "menos ecuaciones: ninguna incógnita auxiliar si la red se reduce sin cruzar" if lineal
        else f"hay elementos no lineales ({nl}) y la reducción exige resistencias lineales",
        "la red no se reduce por serie/paralelo (puentes): usar nodos o Δ–Y")
    t["M-DIV"] = _estado(
        "condicional" if lineal else "no",
        "resultado directo en una línea si hay dos o más resistencias en serie/paralelo",
        "hay carga: hay que recalcular con el efecto de carga")
    t["M-ST"] = _estado(
        "condicional" if (lineal and deps) else ("sí" if lineal else "no"),
        "convierte V+R serie en I+R paralelo para fusionar ramas",
        "una fuente dependiente está controlada por la rama transformada")
    t["M-DY"] = _estado("sí" if lineal else "no",
                        "rompe un puente sin ecuaciones", "los elementos no son resistencias lineales")
    t["M-NODAL"] = _estado(
        "sí" if lineal else "condicional",
        "tensiones de nodo como incógnitas",
        "hay elementos no lineales: cada iteración de Newton resuelve el sistema linealizado")
    t["M-MESH"] = _estado("condicional", "corrientes de malla con fuentes de tensión directas",
                          "el circuito no es plano (se comprueba la planaridad)")
    t["M-MNA"] = _estado(
        "sí" if lineal else "condicional",
        "general: dependientes, op-amp ideal, fuentes V sin R serie",
        "nada en lineal; con no lineales requiere iterar (Newton)")
    sup_no = bool(p.nolineales) or pide_potencia
    t["M-SUP"] = _estado(
        "no" if sup_no else ("sí" if n_ind >= 2 else "condicional"),
        ("la superposición exige linealidad" if not p.nolineales else
         f"hay elementos no lineales ({nl}): la respuesta no es aditiva") if not pide_potencia
        else "se pide una potencia, que es cuadrática: no es aditiva",
        "se pide potencia, o hay no linealidades; las dependientes no se anulan nunca")
    t["M-TH"] = _estado(
        "sí" if lineal else "no",
        "una carga cualquiera se resuelve con un divisor sobre el equivalente",
        "la red vista desde el puerto no es lineal (la carga sí puede serlo)")
    t["M-NO"] = _estado(
        "sí" if lineal else "no", "dual de Thevenin con I_N = V_th/R_th",
        "la red vista desde el puerto no es lineal")
    t["M-MIL"] = _estado("condicional", "V = ΣV_k/R_k / ΣG_k en una línea",
                         "las ramas no comparten exactamente los dos nodos")
    t["M-TELL"] = _estado("sí", "Σ P_abs = 0 comprueba toda la solución",
                          "el convenio pasivo no es coherente")
    recip = lineal and not deps and not p.opamps
    t["M-RECIP"] = _estado(
        "sí" if recip else "no",
        "red pasiva lineal: se pueden intercambiar excitación y respuesta" if recip
        else "hay dependientes, activos o no lineales: la red no es recíproca",
        "hay fuentes dependientes, op-amps o elementos no lineales")
    t["M-MAXP"] = _estado("sí" if lineal else "no",
                          "R_L = R_th y P_max = V_th²/(4R_th), rendimiento 50 %",
                          "el equivalente de Thevenin no es válido (red no lineal)")
    nreac = len(p.reactivos)
    t["M-3C"] = _estado(
        "no" if (nreac == 0 or not lineal) else ("sí" if nreac == 1 else "condicional"),
        "x(t) = x(∞) + [x(0+) − x(∞)]e^(−t/τ)" if nreac else "no hay almacenadores: no hay transitorio",
        "hay más de un almacenador de energía tras la reducción")
    t["M-LAP"] = _estado("sí" if lineal else "no",
                         "convierte la EDO en álgebra y trata las condiciones iniciales con fuentes",
                         "el circuito no es lineal e invariante")
    t["M-PH"] = _estado(
        "no" if not lineal else ("sí" if regimen == "sinusoidal" else "condicional"),
        "álgebra compleja en un único ω" if lineal else "los fasores exigen linealidad",
        "la excitación no es sinusoidal, no hay régimen permanente o el sistema es inestable")
    t["M-FOU"] = _estado(
        "sí" if (lineal and periodica) else "no",
        "cada armónico es un régimen permanente sinusoidal",
        "la excitación no es periódica, o el circuito no es lineal")
    t["M-SS"] = _estado(
        "condicional" if p.nolineales else "no",
        "sustituye cada no lineal por su modelo lineal en el punto de trabajo" if p.nolineales
        else "el circuito ya es lineal: no hay punto de trabajo que linealizar",
        "la señal no es pequeña frente a la polarización, o el punto Q no es el verificado")
    t["M-PW"] = _estado("sí" if p.nolineales else "no",
                        "cada tramo es lineal y se prueba cada estado",
                        "las hipótesis de estado no son consistentes")
    t["M-LL"] = _estado("sí" if p.nolineales else "condicional",
                        "intersección entre la característica y la recta de carga",
                        "no se conoce la característica del no lineal")
    t["M-SENS"] = _estado("sí", "tolerancias y dispersión: sensibilidad, peor caso, Monte Carlo",
                          "no hay parámetros con tolerancia declarada")
    return t


def teoremas_aplicables(circuito: Circuit, *, pide_potencia: bool = False,
                        regimen: str = "dc", periodica: bool = False) -> Resultado:
    """Perfil del circuito y, método a método, si vale, si no, o si depende."""
    if regimen not in ("dc", "transitorio", "sinusoidal"):
        raise EntradaInvalida("regimen: dc, transitorio o sinusoidal")
    p = clasifica(circuito)
    tabla = _tabla(p, pide_potencia, regimen, periodica)
    tr = Traza()
    tr.anade("clasificar", "¿lineal? ¿reactivos? ¿dependientes? ¿no lineales?",
             despues=(f"lineal={'sí' if not p.nolineales else 'no'}, reactivos={len(p.reactivos)}, "
                      f"dependientes={len(p.dependientes)}, no lineales={len(p.nolineales)}"),
             motivo="la clasificación decide qué teoremas valen: la superposición y los "
                    "fasores exigen linealidad")
    for k, v in tabla.items():
        if v["aplica"] == "no":
            tr.anade("descartar", k, despues=f"no vale: {v['por_que']}", motivo=v["no_vale_si"])
    ok, det = _comprueba(circuito, p, tabla)
    veredicto = VERIFICADO if ok is True else DIFIERE if ok is False else FUERA_DE_RANGO
    valor = {
        "perfil": {"lineal": not p.nolineales, "reactivos": p.reactivos,
                   "dependientes": p.dependientes, "no_lineales": p.nolineales,
                   "fuentes_independientes": p.n_fuentes_v + p.n_fuentes_i},
        "teoremas": tabla,
        "aplican": sorted(k for k, v in tabla.items() if v["aplica"] == "sí"),
        "condicionales": sorted(k for k, v in tabla.items() if v["aplica"] == "condicional"),
        "no_aplican": sorted(k for k, v in tabla.items() if v["aplica"] == "no"),
    }
    return Resultado(ID_CALC, "perfil §4.2 + tabla de métodos §4.4", valor, tr,
                     Sello(veredicto, "superposición comprobada numéricamente con el MNA de producción", det),
                     f"regimen={regimen}, potencia={pide_potencia}", (),
                     "circuitos de CI-1: lineales por tramos y no lineales con Newton", "")


def _comprueba(circuito, p, tabla):
    """``True``/``False``/``None`` (no comprobable) y el detalle."""
    if p.n_fuentes_v + p.n_fuentes_i < 2:
        return None, "una sola fuente independiente: la superposición no se puede contrastar"
    try:
        medida = verifica_superposicion(circuito)
    except Exception as exc:  # el motor no resolvió: no se esconde
        return None, f"no se pudo contrastar con el MNA: {exc}"
    esperado = tabla["M-SUP"]["aplica"]
    if esperado == "sí":
        return medida["aditiva"], ("la suma de las respuestas por fuente coincide con la total"
                                   if medida["aditiva"] else
                                   f"DIFIERE: la tabla dice que vale y la suma se desvía {medida['desviacion']}")
    if esperado == "no":
        return (not medida["aditiva"]), ("la suma NO coincide: se confirma que no vale"
                                         if not medida["aditiva"] else
                                         "la tabla dice que no vale pero la suma coincide en este caso")
    return None, "superposición condicional: la comprobación no decide"



# Nombre calc_* para el mapeo del registro (ficha CI-CALC-teoremas).
calc_teoremas = teoremas_aplicables

def verifica_superposicion(circuito: Circuit, tolerancia: Decimal = Decimal("1e-15")) -> dict:
    """Resuelve el circuito entero y fuente a fuente; compara tensiones de nodo."""
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    from academic_core.domain.circuits.mna.solver import solve_linear_dc

    p = clasifica(circuito)
    resolver = solve_linear_dc if not p.nolineales else solve_nonlinear_dc

    def nodos(c: Circuit) -> dict:
        r = resolver(c)
        return {n.node: n.voltage.value for n in r.node_voltages}

    def con_solo(ref_activa: str) -> Circuit:
        c = Circuit(circuito.name + "-" + ref_activa)
        for comp in circuito.components:
            if comp.type.upper() in ("V", "I") and comp.ref != ref_activa:
                comp = replace(comp, value=Quantity(Decimal(0), comp.value.unit))
            c.add(comp)
        return c

    total = nodos(circuito)
    suma = {n: Decimal(0) for n in total}
    for ref in (*p.refs_v, *p.refs_i):
        for n, v in nodos(con_solo(ref)).items():
            suma[n] += v
    dev = max((abs(total[n] - suma[n]) for n in total), default=Decimal(0))
    escala = max((abs(v) for v in total.values()), default=Decimal(1))
    return {"aditiva": dev <= tolerancia * max(Decimal(1), escala), "desviacion": dev,
            "total": total, "suma": suma}


__all__ = ["clasifica_elemento", "teoremas_aplicables", "verifica_superposicion"]
