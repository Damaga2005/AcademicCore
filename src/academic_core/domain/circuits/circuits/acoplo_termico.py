# SPDX-License-Identifier: MIT
"""Ola 47 (§7.5, «`Tj = Ta + Rθ·P` (acoplo térmico opcional)»).

El **autocalentamiento** de régimen permanente: cada pieza con resistencia
térmica `Rθ` (K/W, unión–ambiente) se pone a la temperatura de su unión

    Tj_i = Ta + Rθ_i · P_i(Tj)

donde `P_i` es la potencia que absorbe en el punto de trabajo (OP) del
circuito **con todas las piezas a su Tj**. Las piezas sin `Rθ` se quedan a
`Ta`. Cada pieza a su temperatura sigue el modelo térmico de
`sim_parametrico.aplica` (`TEMP` con `modelo_t`): Vt e Is(T) en diodos y BJT,
Bf(T), Kp(T)/Vto(T), R(T) = R·(1 + TC1·ΔT + TC2·ΔT²)…; sin `modelo_t`, solo Vt.
El acoplo es **opcional**: un OP sin `acoplo_termico` no cambia.

**Método.** Punto fijo `T ← T + ω·(Ta + Rθ·P(T) − T)`, arrancando de `Ta`,
con `ω = 1` y, si no converge, `ω = 1/2, 1/4, 1/8` (relajación: alcanza los
puntos estables con ganancia de lazo negativa grande, que con `ω = 1` oscilan).
Converge cuando ningún `Tj` cambia más de `tol` (K) en una iteración, y se
comprueba el residuo `|Ta + Rθ·P(Tj) − Tj|` con un OP más.

**Ganancia de lazo térmico** en la solución, por diferencias centrales con
`δ = 10⁻³ K`: `G_ij = Rθ_i · ∂P_i/∂T_j`. Con **una** pieza, el equilibrio es
estable si `G < 1` (con la capacidad térmica, `Cθ·dT/dt = Ta − T + Rθ·P(T)`
se linealiza a `(G − 1)·δT/(Rθ·Cθ)`), y se dice. Con varias, la estabilidad
dinámica depende de las `Cθ`, que no se modelan: se da la matriz y no se
afirma nada.

**Falla cerrado** (`FugaTermica`, **AC-SIM-007**):

* con **todos** los `ω`, alguna `Tj` pasa de `t_max` (1000 °C por defecto):
  **posible fuga térmica** (lo que pasa cuando `G ≥ 1`, p. ej. una resistencia
  con TC positivo alimentada en corriente con `α·Rθ·I²·R₀ ≥ 1`) **o** un punto
  de trabajo por encima del tope (con `G < 1`); se dice que no se ha hallado
  punto por debajo del tope, no que no exista ninguno ni cuál de las dos es;
* en otro caso, si ningún `ω` converge (el modelo deja de valer por el camino,
  R(T) ≤ 0 o Vto(T) ≤ 0, el OP no converge a alguna temperatura, o se agotan
  las iteraciones), se rehúsa con lo intentado, **sin** afirmar que haya fuga.

Lo que **no** se modela: acoplo térmico **mutuo** entre piezas (un disipador
común), redes de Foster/Cauer y transitorio térmico (`Cθ`), y la dependencia
de `Rθ` con la temperatura.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.errors import AcademicCoreError

#: tipos que admiten Rθ (tienen potencia en el OP y modelo térmico)
TIPOS_TERMICOS = ("R", "D", "Q", "M", "J")
T_MAX = Decimal(1000)
TOL_K = Decimal("1e-6")
MAX_ITER = 200
OMEGAS = (Decimal(1), Decimal("0.5"), Decimal("0.25"), Decimal("0.125"))
DELTA_K = Decimal("1e-3")


class FugaTermica(AcademicCoreError):
    """El acoplo térmico no tiene solución alcanzable (fuga térmica o sin
    convergencia). Código `AC-SIM-007`."""

    code = "AC-SIM-007"
    category = "simulation"


def _dec(valor, que: str) -> Decimal:
    if isinstance(valor, float):
        raise EntradaInvalida(f"{que}: float rechazado (da el valor como texto o Decimal)")
    try:
        d = Decimal(str(valor))
    except Exception as exc:  # noqa: BLE001 — texto no numérico
        raise EntradaInvalida(f"{que}: «{valor}» no es un número") from exc
    if not d.is_finite():
        raise EntradaInvalida(f"{que} tiene que ser finito")
    return d


def valida(circuito: Circuit, spec: dict) -> dict:
    """Normaliza `{"rtheta": {ref: K/W}, "ta": °C, "modelo_t": …, "t_max": °C}`."""
    if not isinstance(spec, dict):
        raise EntradaInvalida("acoplo_termico: un dict con rtheta, ta y modelo_t opcional")
    sobra = set(spec) - {"rtheta", "ta", "modelo_t", "t_max", "tol"}
    if sobra:
        raise EntradaInvalida(f"acoplo_termico: claves desconocidas {sorted(sobra)}")
    from academic_core.domain.circuits.circuits.sim_parametrico import CERO_ABSOLUTO, _modelo_t
    ta = _dec(spec.get("ta", "27"), "Ta")
    if ta + CERO_ABSOLUTO <= 0:
        raise EntradaInvalida("Ta por debajo del cero absoluto")
    t_max = _dec(spec.get("t_max", T_MAX), "t_max")
    if t_max <= ta:
        raise EntradaInvalida("t_max tiene que ser mayor que Ta")
    tol = _dec(spec.get("tol", TOL_K), "tol")
    if tol <= 0:
        raise EntradaInvalida("tol > 0")
    rt = spec.get("rtheta") or {}
    if not isinstance(rt, dict) or not rt:
        raise EntradaInvalida("acoplo_termico: rtheta {ref: Rθ en K/W} con al menos una pieza")
    tipos = {c.ref.upper(): (c.ref, c.type.upper()) for c in circuito.components}
    rtheta = {}
    for ref, r in rt.items():
        k = str(ref).upper()
        if k not in tipos:
            raise EntradaInvalida(f"Rθ de {ref}: no hay esa pieza")
        nombre, tipo = tipos[k]
        if tipo not in TIPOS_TERMICOS:
            raise EntradaInvalida(f"Rθ de {nombre}: un {tipo} no disipa en el OP "
                                  f"(son {', '.join(TIPOS_TERMICOS)})")
        v = _dec(r, f"Rθ de {nombre}")
        if v < 0:
            raise EntradaInvalida(f"Rθ de {nombre} tiene que ser ≥ 0 K/W")
        rtheta[nombre] = v
    modelo_t = spec.get("modelo_t")
    _modelo_t(modelo_t)                # valida (lanza EntradaInvalida si no)
    return {"rtheta": rtheta, "ta": ta, "modelo_t": modelo_t, "t_max": t_max, "tol": tol}


def a_temperaturas(circuito: Circuit, ta: Decimal, temps: dict, modelo_t) -> Circuit:
    """Copia con todo a `ta` salvo las piezas de `temps` ({ref: °C}), cada una a la suya."""
    from academic_core.domain.circuits.circuits.sim_parametrico import aplica
    base = aplica(circuito, "TEMP", ta, modelo_t)
    propias = {}
    for ref, t in temps.items():
        en_t = aplica(circuito, "TEMP", t, modelo_t)
        propias[ref] = next(c for c in en_t.components if c.ref == ref)
    out = Circuit(f"{circuito.name}@Tj")
    for c in base.components:
        out.add(propias.get(c.ref, c))
    return out


def _potencias(circuito: Circuit, ta, temps, modelo_t) -> tuple:
    """(potencias absorbidas {ref: Decimal}, ResultadoSim) con cada pieza a su T."""
    from academic_core.domain.circuits.circuits import simulacion
    from academic_core.domain.circuits.circuits.contrato import con_precision
    from academic_core.domain.circuits.circuits.pasos import Traza
    c = a_temperaturas(circuito, ta, temps, modelo_t)
    r = simulacion._op(c, {}, Traza())
    with con_precision():
        pot = {}
        for ref, p in r.medidas["potencias"].items():
            pot[ref] = (Decimal(p.numerator) / Decimal(p.denominator)
                        if hasattr(p, "numerator") and not isinstance(p, Decimal) else Decimal(p))
    return pot, r


def _paso(circuito, cfg, temps):
    try:
        return _potencias(circuito, cfg["ta"], temps, cfg["modelo_t"])
    except (EntradaInvalida, AcademicCoreError) as exc:
        raise FugaTermica(
            f"acoplo térmico: a Tj = {_txt(temps)} el modelo deja de valer o el OP no "
            f"converge ({exc}). No se da solución.") from exc


def _txt(temps: dict) -> str:
    return ", ".join(f"{r} {t:.6g} °C" for r, t in temps.items())


def resuelve(circuito: Circuit, spec: dict) -> dict:
    """Punto fijo de Tj. Devuelve un dict con `tj`, `potencias`, `iteraciones`,
    `omega`, `residuo_k`, `ganancia_lazo`, `estable` y `resultado` (el OP a Tj)."""
    from academic_core.domain.circuits.circuits.contrato import con_precision
    cfg = valida(circuito, spec)
    ta, rt, tol, t_max = cfg["ta"], cfg["rtheta"], cfg["tol"], cfg["t_max"]
    intentos, fugas = [], []
    with con_precision():
        for omega in OMEGAS:
            temps = {ref: ta for ref in rt}
            calientes, roto = {}, None
            for it in range(1, MAX_ITER + 1):
                try:
                    pot, _r = _paso(circuito, cfg, temps)
                except FugaTermica as exc:      # con otro ω el camino puede no pasar por ahí
                    roto = exc
                    break
                nuevas = {}
                for ref in rt:
                    objetivo = ta + rt[ref] * pot.get(ref, Decimal(0))
                    nuevas[ref] = temps[ref] + omega * (objetivo - temps[ref])
                calientes = {r: t for r, t in nuevas.items() if t > t_max}
                if calientes:
                    break
                cambio = max(abs(nuevas[r] - temps[r]) for r in rt)
                temps = nuevas
                if cambio <= tol:
                    break
            else:
                intentos.append(f"ω = {omega}: {MAX_ITER} iteraciones, último cambio "
                                f"{cambio:.3g} K")
                continue
            if roto is not None:
                intentos.append(f"ω = {omega}: {roto}")
                continue
            if calientes:
                fugas.append(f"ω = {omega}: {_txt(calientes)} en la iteración {it}")
                continue
            pot, r = _paso(circuito, cfg, temps)
            residuo = max(abs(ta + rt[ref] * pot.get(ref, Decimal(0)) - temps[ref])
                          for ref in rt)
            if residuo > 10 * tol:
                intentos.append(f"ω = {omega}: residuo {residuo:.3g} K tras converger")
                continue
            g = _ganancia(circuito, cfg, temps)
            estable = (g[next(iter(rt))][next(iter(rt))] < 1) if len(rt) == 1 else None
            return {"tj": temps, "ta": ta, "rtheta": rt,
                    "potencias": {ref: pot.get(ref, Decimal(0)) for ref in rt},
                    "iteraciones": it, "omega": omega, "residuo_k": residuo,
                    "ganancia_lazo": g, "estable": estable, "resultado": r}
    if fugas and not intentos:
        raise FugaTermica(
            f"Tj pasa de {t_max} °C con todos los ω (" + "; ".join(fugas) + "): posible "
            "fuga térmica (la potencia crece con la temperatura más deprisa de lo que Rθ "
            "evacua) o un punto de trabajo por encima del tope. No se ha hallado punto "
            "de trabajo térmico por debajo de ese tope; sube t_max para buscarlo más arriba.")
    raise FugaTermica("acoplo térmico: el punto fijo no converge ("
                      + "; ".join(fugas + intentos) + "). Puede que no haya punto de trabajo "
                      "térmico estable o que la iteración no lo alcance; no se afirma que "
                      "haya fuga.")


def _ganancia(circuito, cfg, temps) -> dict:
    """G_ij = Rθ_i·∂P_i/∂T_j por diferencias centrales (δ = 1 mK)."""
    rt = cfg["rtheta"]
    g = {i: {} for i in rt}
    for j in rt:
        arriba = {**temps, j: temps[j] + DELTA_K}
        abajo = {**temps, j: temps[j] - DELTA_K}
        pa, _ = _paso(circuito, cfg, arriba)
        pb, _ = _paso(circuito, cfg, abajo)
        for i in rt:
            g[i][j] = rt[i] * (pa.get(i, Decimal(0)) - pb.get(i, Decimal(0))) / (2 * DELTA_K)
    return g


__all__ = ["FugaTermica", "TIPOS_TERMICOS", "T_MAX", "valida", "a_temperaturas", "resuelve"]
