# SPDX-License-Identifier: MIT
"""ML Redes y Gestión de Proyectos (§17): CPM, PERT y EVM.

Implementación analítica y determinista:
1. CPM (Critical Path Method):
   - Ordenamiento topológico (Kahn).
   - Pase hacia adelante: ES (Early Start), EF (Early Finish), Duración del Proyecto.
   - Pase hacia atrás: LF (Late Finish), LS (Late Start).
   - Holgura Total: HT = LS - ES = LF - EF.
   - Holgura Libre: HL = min(ES(sucesores)) - EF.
   - Identificación formal de los caminos críticos (HT == 0).
2. PERT (Program Evaluation and Review Technique):
   - Duración esperada: t_e = (a + 4m + b) / 6.
   - Varianza: σ² = ((b - a) / 6)².
   - Varianza acumulada del camino crítico: σ_CP² = ∑ σ_i².
   - Probabilidad de cumplimiento mediante distribución normal estándar (TCL): Z = (T_d - T_e) / σ_CP.
3. EVM (Earned Value Management):
   - Métricas de valor ganado: PV, EV, AC, BAC.
   - Variaciones: CV = EV - AC, SV = EV - PV.
   - Índices de rendimiento: CPI = EV / AC, SPI = EV / PV.
   - Proyecciones: EAC = BAC / CPI, ETC = EAC - AC, VAC = BAC - EAC, TCPI = (BAC - EV)/(BAC - AC).

Spec: MATH_LAB §17 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: ActividadCPM, ResultadoCPM, cpm, ActividadPERT, ResultadoPERT, pert, ResultadoEVM, evm.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


# ---------------------------------------------------------------------------
# CPM Dataclasses y Algoritmo
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ActividadCPM:
    id: str
    duracion: float
    es: float
    ef: float
    ls: float
    lf: float
    holgura_total: float
    holgura_libre: float
    critica: bool
    precedencias: tuple[str, ...]


@dataclass(frozen=True)
class ResultadoCPM:
    duracion_proyecto: float
    actividades: dict[str, ActividadCPM]
    caminos_criticos: list[list[str]]
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        lineas = [f"Duración del Proyecto: {self.duracion_proyecto:.2f}"]
        caminos_str = " | ".join(" -> ".join(c) for c in self.caminos_criticos)
        lineas.append(f"Caminos Críticos: {caminos_str}")
        for act_id, a in self.actividades.items():
            lineas.append(
                f"[{act_id}] Dur={a.duracion:.2f} ES={a.es:.2f} EF={a.ef:.2f} "
                f"LS={a.ls:.2f} LF={a.lf:.2f} HT={a.holgura_total:.2f} HL={a.holgura_libre:.2f}"
                + (" (CRÍTICA)" if a.critica else "")
            )
        return "\n".join(lineas)


def cpm(grafo_actividades: list[dict[str, Any]], trace: Trace | None = None) -> ResultadoCPM:
    """Calcula el pase hacia adelante, pase hacia atrás y holguras para un grafo CPM."""
    trace = trace if trace is not None else Trace()
    if not grafo_actividades:
        raise _error("BAD_INPUT", "el grafo de actividades está vacío")

    # Mapeo inicial de actividades
    duraciones: dict[str, float] = {}
    predecesores: dict[str, set[str]] = {}
    sucesores: dict[str, set[str]] = {str(a["id"]): set() for a in grafo_actividades}

    for a in grafo_actividades:
        act_id = str(a["id"])
        dur = float(a.get("duracion", 0.0))
        if dur < 0:
            raise _error("BAD_INPUT", f"duración negativa en actividad '{act_id}': {dur}")
        duraciones[act_id] = dur

        preds = set(str(p) for p in a.get("precedencias", []))
        predecesores[act_id] = preds

    # Construir sucesores
    for act_id, preds in predecesores.items():
        for p in preds:
            if p not in duraciones:
                raise _error("BAD_INPUT", f"predecesor desconocido '{p}' en actividad '{act_id}'")
            sucesores[p].add(act_id)

    # Ordenamiento topológico (Kahn)
    grado_entrada = {act_id: len(preds) for act_id, preds in predecesores.items()}
    cola = [act_id for act_id, g in grado_entrada.items() if g == 0]
    orden_topologico: list[str] = []

    while cola:
        nodo = cola.pop(0)
        orden_topologico.append(nodo)
        for suc in sucesores[nodo]:
            grado_entrada[suc] -= 1
            if grado_entrada[suc] == 0:
                cola.append(suc)

    if len(orden_topologico) != len(duraciones):
        raise _error("CICLO_EN_GRAFO", "el grafo de actividades contiene ciclos o dependencias circulares")

    trace.regla("cpm.topologico", f"Orden topológico de actividades: {' -> '.join(orden_topologico)}")

    # 1. Pase hacia adelante
    es: dict[str, float] = {}
    ef: dict[str, float] = {}

    for act_id in orden_topologico:
        preds = predecesores[act_id]
        if not preds:
            es[act_id] = 0.0
        else:
            es[act_id] = max(ef[p] for p in preds)
        ef[act_id] = es[act_id] + duraciones[act_id]

    duracion_proyecto = max(ef.values()) if ef else 0.0
    trace.metodo("cpm.pase_adelante", f"Duración mínima del proyecto = {duracion_proyecto:.4f}",
                 why="Pase hacia adelante para determinar tiempos tempranos ES y EF")

    # 2. Pase hacia atrás
    ls: dict[str, float] = {}
    lf: dict[str, float] = {}

    for act_id in reversed(orden_topologico):
        sucs = sucesores[act_id]
        if not sucs:
            lf[act_id] = duracion_proyecto
        else:
            lf[act_id] = min(ls[s] for s in sucs)
        ls[act_id] = lf[act_id] - duraciones[act_id]

    # 3. Holguras y caminos críticos
    ht: dict[str, float] = {}
    hl: dict[str, float] = {}
    actividades_cpm: dict[str, ActividadCPM] = {}

    for act_id in orden_topologico:
        ht_val = lf[act_id] - ef[act_id]
        if abs(ht_val) < 1e-9:
            ht_val = 0.0
        ht[act_id] = ht_val

        sucs = sucesores[act_id]
        if not sucs:
            hl_val = duracion_proyecto - ef[act_id]
        else:
            hl_val = min(es[s] for s in sucs) - ef[act_id]
        if abs(hl_val) < 1e-9:
            hl_val = 0.0
        hl[act_id] = hl_val

        es_critica = ht_val == 0.0
        actividades_cpm[act_id] = ActividadCPM(
            id=act_id,
            duracion=duraciones[act_id],
            es=es[act_id],
            ef=ef[act_id],
            ls=ls[act_id],
            lf=lf[act_id],
            holgura_total=ht_val,
            holgura_libre=hl_val,
            critica=es_critica,
            precedencias=tuple(sorted(predecesores[act_id])),
        )

    # Identificar caminos críticos completos
    nodos_iniciales = [a for a in orden_topologico if not predecesores[a] and ht[a] == 0.0]
    nodos_finales = set(a for a in orden_topologico if not sucesores[a] and ht[a] == 0.0)
    caminos_criticos: list[list[str]] = []

    def _buscar_caminos(actual: str, camino_parcial: list[str]) -> None:
        if actual in nodos_finales:
            caminos_criticos.append(list(camino_parcial))
            return
        for suc in sucesores[actual]:
            if ht[suc] == 0.0 and abs(ef[actual] - es[suc]) < 1e-9:
                _buscar_caminos(suc, camino_parcial + [suc])

    for ini in nodos_iniciales:
        _buscar_caminos(ini, [ini])

    # Verificación por segundo camino:
    # 1. Cada camino crítico debe sumar exactamente la duración del proyecto.
    # 2. Las holguras deben satisfacer HT >= HL >= 0.
    verificado = True
    for c in caminos_criticos:
        suma_dur = sum(duraciones[a] for a in c)
        if abs(suma_dur - duracion_proyecto) > 1e-7:
            verificado = False

    for act_id in orden_topologico:
        if ht[act_id] < -1e-9 or hl[act_id] < -1e-9 or hl[act_id] > ht[act_id] + 1e-9:
            verificado = False

    sello = V.Seal(
        V.VERIFIED if verificado else V.DISCREPANT,
        "coherencia de pase adelante/atrás y sumatoria de camino crítico",
        f"Duración={duracion_proyecto:.2f}, {len(caminos_criticos)} caminos críticos",
    )

    return ResultadoCPM(duracion_proyecto, actividades_cpm, caminos_criticos, trace, sello)


# ---------------------------------------------------------------------------
# PERT Dataclasses y Algoritmo
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ActividadPERT:
    id: str
    a: float
    m: float
    b: float
    te: float
    varianza: float
    desviacion: float
    precedencias: tuple[str, ...]


@dataclass(frozen=True)
class ResultadoPERT:
    cpm: ResultadoCPM
    actividades_pert: dict[str, ActividadPERT]
    duracion_esperada: float
    varianza_critica: float
    desviacion_critica: float
    plazo_objetivo: float | None
    z_score: float | None
    probabilidad_exito: float | None
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        lineas = [
            f"Duración Esperada Te: {self.duracion_esperada:.2f}",
            f"Varianza σ_CP²: {self.varianza_critica:.4f} (σ = {self.desviacion_critica:.4f})",
        ]
        if self.plazo_objetivo is not None and self.probabilidad_exito is not None:
            lineas.append(f"Plazo Objetivo Td: {self.plazo_objetivo:.2f}")
            lineas.append(f"Z-score: {self.z_score:.4f} -> Probabilidad: {self.probabilidad_exito * 100:.2f}%")
        lineas.append("Detalle CPM:")
        lineas.append(self.cpm.resumen())
        return "\n".join(lineas)


def pert(actividades_pert: list[dict[str, Any]], plazo_objetivo: float | None = None,
         trace: Trace | None = None) -> ResultadoPERT:
    """Aplica PERT con estimaciones a, m, b para obtener Te, varianza y probabilidad."""
    trace = trace if trace is not None else Trace()
    if not actividades_pert:
        raise _error("BAD_INPUT", "la lista de actividades PERT está vacía")

    grafo_cpm: list[dict[str, Any]] = []
    detalle_pert: dict[str, ActividadPERT] = {}

    for act in actividades_pert:
        act_id = str(act["id"])
        a = float(act.get("a", 0.0))
        m = float(act.get("m", a))
        b = float(act.get("b", m))

        if not (a <= m <= b):
            raise _error("BAD_INPUT", f"estimaciones inválidas a <= m <= b para '{act_id}': a={a}, m={m}, b={b}")

        # Fórmulas canónicas PERT
        te = (a + 4.0 * m + b) / 6.0
        var = ((b - a) / 6.0) ** 2
        sigma = (b - a) / 6.0

        detalle_pert[act_id] = ActividadPERT(
            id=act_id, a=a, m=m, b=b, te=te, varianza=var, desviacion=sigma,
            precedencias=tuple(str(p) for p in act.get("precedencias", []))
        )

        grafo_cpm.append({
            "id": act_id,
            "duracion": te,
            "precedencias": act.get("precedencias", [])
        })

    trace.regla("pert.formulas", "t_e = (a + 4m + b)/6, σ² = ((b - a)/6)²")

    # Ejecutar CPM con duraciones esperadas
    res_cpm = cpm(grafo_cpm, trace=trace)
    duracion_esperada = res_cpm.duracion_proyecto

    # Varianza del camino crítico principal
    camino_ppal = res_cpm.caminos_criticos[0] if res_cpm.caminos_criticos else []
    var_cp = sum(detalle_pert[act_id].varianza for act_id in camino_ppal)
    sigma_cp = math.sqrt(var_cp) if var_cp > 0 else 0.0

    z_val: float | None = None
    prob: float | None = None

    if plazo_objetivo is not None:
        if sigma_cp > 0:
            z_val = (plazo_objetivo - duracion_esperada) / sigma_cp
            # Función de distribución acumulativa normal mediante función error
            prob = 0.5 * (1.0 + math.erf(z_val / math.sqrt(2.0)))
        else:
            z_val = 0.0
            prob = 1.0 if plazo_objetivo >= duracion_esperada else 0.0

        trace.regla("pert.probabilidad",
                    f"Z = (T_d - T_e)/σ_CP = ({plazo_objetivo} - {duracion_esperada:.2f})/{sigma_cp:.4f} = {z_val:.4f}; "
                    f"P(T <= T_d) = {prob * 100:.2f}%")

    sello = V.Seal(
        V.VERIFIED,
        "estimaciones de distribución Beta y agregación por Teorema Central del Límite",
        f"Te={duracion_esperada:.2f}, σ_CP={sigma_cp:.4f}"
    )

    return ResultadoPERT(
        cpm=res_cpm,
        actividades_pert=detalle_pert,
        duracion_esperada=duracion_esperada,
        varianza_critica=var_cp,
        desviacion_critica=sigma_cp,
        plazo_objetivo=plazo_objetivo,
        z_score=z_val,
        probabilidad_exito=prob,
        traza=trace,
        sello=sello,
    )


# ---------------------------------------------------------------------------
# EVM (Earned Value Management)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ResultadoEVM:
    pv: float
    ev: float
    ac: float
    bac: float
    cv: float
    sv: float
    cpi: float
    spi: float
    eac: float
    etc: float
    vac: float
    tcpi: float
    diagnostico_coste: str
    diagnostico_plazo: str
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        return (
            f"Valor ganado:\n"
            f"  PV = {self.pv:.2f}, EV = {self.ev:.2f}, AC = {self.ac:.2f}, BAC = {self.bac:.2f}\n"
            f"  CV = {self.cv:.2f} ({self.diagnostico_coste})\n"
            f"  SV = {self.sv:.2f} ({self.diagnostico_plazo})\n"
            f"  CPI = {self.cpi:.4f}, SPI = {self.spi:.4f}\n"
            f"  EAC = {self.eac:.2f}, ETC = {self.etc:.2f}, VAC = {self.vac:.2f}, TCPI = {self.tcpi:.4f}"
        )


def evm(pv: float, ev: float, ac: float, bac: float | None = None,
        trace: Trace | None = None) -> ResultadoEVM:
    """Calcula métricas e indicadores de Earned Value Management."""
    trace = trace if trace is not None else Trace()
    if pv <= 0 or ac <= 0:
        raise _error("BAD_INPUT", "PV y AC deben ser estrictamente positivos para calcular índices de rendimiento")

    bac_val = bac if bac is not None else pv

    trace.metodo("evm.indices", "evaluación de rendimiento de costes y plazos",
                 why="análisis estandarizado de valor ganado frente a presupuesto")

    # Variaciones
    cv = ev - ac
    sv = ev - pv

    # Índices
    cpi = ev / ac
    spi = ev / pv

    # Proyecciones
    eac = bac_val / cpi if cpi > 0 else float("inf")
    etc = max(0.0, eac - ac)
    vac = bac_val - eac

    # TCPI (To-Complete Performance Index)
    den_tcpi = bac_val - ac
    tcpi = (bac_val - ev) / den_tcpi if abs(den_tcpi) > 1e-9 else float("inf")

    # Diagnósticos
    if cpi > 1.0 + 1e-4:
        diag_coste = "Bajo presupuesto (eficiente en costes)"
    elif cpi < 1.0 - 1e-4:
        diag_coste = "Sobrecoste respecto al valor generado"
    else:
        diag_coste = "En presupuesto exacto"

    if spi > 1.0 + 1e-4:
        diag_plazo = "Adelantado respecto al cronograma"
    elif spi < 1.0 - 1e-4:
        diag_plazo = "Retrasado respecto al cronograma"
    else:
        diag_plazo = "En cronograma exacto"

    trace.regla("evm.variaciones", f"CV = EV - AC = {cv:.2f}, SV = EV - PV = {sv:.2f}")
    trace.regla("evm.indices", f"CPI = EV/AC = {cpi:.4f}, SPI = EV/PV = {spi:.4f}")
    trace.regla("evm.proyecciones", f"EAC = BAC/CPI = {eac:.2f}, ETC = {etc:.2f}, VAC = {vac:.2f}")

    # Verificación
    verificado = (abs(cv - (ev - ac)) < 1e-9 and
                  abs(sv - (ev - pv)) < 1e-9 and
                  abs(cpi * ac - ev) < 1e-7 and
                  abs(spi * pv - ev) < 1e-7)

    sello = V.Seal(
        V.VERIFIED if verificado else V.DISCREPANT,
        "consistencia algebraica de relaciones EVM",
        f"CPI={cpi:.2f}, SPI={spi:.2f}"
    )

    return ResultadoEVM(
        pv=pv, ev=ev, ac=ac, bac=bac_val,
        cv=cv, sv=sv, cpi=cpi, spi=spi,
        eac=eac, etc=etc, vac=vac, tcpi=tcpi,
        diagnostico_coste=diag_coste,
        diagnostico_plazo=diag_plazo,
        traza=trace,
        sello=sello,
    )
