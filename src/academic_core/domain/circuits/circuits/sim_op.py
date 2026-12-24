# SPDX-License-Identifier: MIT
"""CI-6 §8.3: el punto de operación de `simulacion.corre("OP")`.

* **Lineal** (sin D/Q/M/J): la tubería exacta de CI-1 (`resolver_dc`,
  fracciones, sello de dos métodos) y, ahora, la **potencia de cada
  elemento** en convenio pasivo (`P = (V(pin1) − V(pin2))·I(pin1→pin2)`) y
  el **balance** Σ P = 0, que en fracciones es exacto (Tellegen).
* **No lineal**: Newton amortiguado del motor (`solve_nonlinear_dc`). Si no
  converge desde cero, los rescates de §8.3, en este orden y en la traza:
  0. **pnjlim** (2026-11-12): Newton desde cero con el paso limitado en las
     uniones de diodos y BJT por la regla de SPICE (`mna.pnjlim`, factor
     común del paso; mismo certificado de convergencia);
  1. **`.nodeset`** (semillas dadas: tensión de nodo; el resto a 0);
  2. **GMIN stepping**: una conductancia `g` de cada nodo a tierra,
     `g = 10⁻²…10⁻¹²` por décadas, cada una arrancando de la anterior, y
     el circuito sin `g` arrancando de la última;
  3. **source stepping**: todas las fuentes independientes escaladas por
     `λ = 0,1 … 1` (con pasos que se parten a la mitad si uno falla, hasta
     1/1024), cada una arrancando de la anterior.
  Si nada converge: `SimulacionSinConvergencia` (**AC-SIM-002**) con lo
  que se intentó y qué hacer.
* **Varias soluciones** (`buscar_soluciones=True`, biestables y Schmitt):
  Newton desde la semilla cero, las `.nodeset` dadas y, con hasta 12 nodos,
  una semilla por nodo «alto» (ese nodo a la tensión máxima de las fuentes,
  el resto a 0) y otra con todos altos. Se dan **todas** las soluciones
  distintas halladas (más de 10⁻⁶ V en algún nodo) y se avisa si hay más de
  una. No es una búsqueda exhaustiva: puede haber soluciones que ninguna
  semilla alcance (se dice).
* **OP por dispositivo**: diodo (Vd, Id, gd, rd, región), BJT (Ic, Ib, Ie,
  Vbe, Vce, gm, rπ, ro, región), MOSFET (Id, Vgs, Vds, Vth, Vov, gm, gds, ro,
  región), JFET (Id, Vgs, Vds, gm, gds, región) y su potencia disipada.
* **Verificación no lineal**: KCL en cada nodo con un ensamblado **propio**
  (corrientes de R por sus tensiones, de los dispositivos por las funciones
  del modelo, de las fuentes por su incógnita), independiente del
  estampado MNA del motor, y balance de potencias Σ P = 0 con la misma
  tolerancia. Es el **mismo modelo**: el contraste con otro simulador es
  ngspice (T8-2, pruebas `external`).

Límite medido (2026-11-12): con corrientes de decenas de kA (50 V sobre
1 mΩ) el Newton del motor se estanca en su suelo de precisión incluso
arrancando de una solución vecina; ningún rescate lo salva y se da AC-SIM-002.
El GMIN stepping no ayuda cuando una resistencia pequeña en serie domina.

Umbral de región del BJT (convención docente, se dice en la salida): una
unión «conduce» si su tensión directa es ≥ 0,5 V.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Context, Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.errors import AcademicCoreError

NO_LINEALES = ("D", "Q", "M", "J")
GMINS = tuple(Decimal(10) ** -k for k in range(2, 13))
LAMBDAS = tuple(Decimal(k) / 10 for k in range(1, 11))
PASO_LAMBDA_MIN = Decimal(1) / 1024
UMBRAL_UNION_BJT = Decimal("0.5")
#: tolerancia de KCL y del balance de potencias en el camino no lineal
TOL_KCL = Decimal("1e-9")
#: dos soluciones son distintas si difieren en más de esto en algún nodo
TOL_DISTINTAS = Decimal("1e-6")
MAX_NUDOS_SEMILLAS = 12


class SimulacionSinConvergencia(AcademicCoreError):
    """§8.14: Newton no converge ni con los rescates. Código `AC-SIM-002`."""

    code = "AC-SIM-002"
    category = "simulation"


@dataclass
class SolucionOP:
    tensiones: dict                       # nodo -> Decimal
    corrientes: dict                      # ref -> Decimal (convenio del motor)
    dispositivos: dict = field(default_factory=dict)
    potencias: dict = field(default_factory=dict)
    balance: Decimal = Decimal(0)
    kcl_max: Decimal = Decimal(0)
    rescate: str = "Newton desde cero"


def es_lineal(circuito: Circuit) -> bool:
    return not any(c.type.upper() in NO_LINEALES for c in circuito.components)


# ------------------------------------------------------------------ lineal --

def potencias_lineales(circuito: Circuit, sol) -> tuple:
    """Potencia absorbida por elemento (fracciones) y su suma."""
    from academic_core.domain.circuits.circuits.metodo_comun import DOS_PINES
    pot = {}
    for c in circuito.components:
        ref = c.ref.upper()
        t = c.type.upper()
        if t == "O":
            # op-amp ideal: la corriente de CI-1 entra por su salida; las entradas no
            # toman corriente. Absorbe V(o)·I (negativa cuando entrega)
            i = sol.corrientes.get(c.ref, sol.corrientes.get(ref))
            if i is None:
                raise InvarianteRota(f"{c.ref}: sin corriente de salida para el balance")
            pot[c.ref] = sol.tensiones.get(c.pins["o"], Fraction(0)) * i
            continue
        if t == "T":
            pot[c.ref] = Fraction(0)      # transformador ideal: sin pérdidas por definición
            continue
        if t not in DOS_PINES or c.ref not in sol.corrientes and \
                ref not in sol.corrientes:
            continue
        i = sol.corrientes.get(c.ref, sol.corrientes.get(ref))
        a, b = list(c.pins.values())[:2]
        va, vb = sol.tensiones.get(a, Fraction(0)), sol.tensiones.get(b, Fraction(0))
        pot[c.ref] = (va - vb) * i
    from academic_core.domain.circuits.circuits.invariantes import suma_exacta
    return pot, suma_exacta(pot.values())


# --------------------------------------------------------------- no lineal --

def _problema(circuito: Circuit):
    from academic_core.domain.circuits.mna.problem import build_mna_problem
    return build_mna_problem(circuito, allow_diodes=True, allow_bjts=True,
                             allow_mosfets=True, allow_jfets=True,
                             allow_diode_variants=True)


def _x_desde(circuito: Circuit, tensiones: dict, corrientes: dict | None = None):
    p = _problema(circuito)
    x = [Decimal(0)] * (len(p.node_index) + len(p.vsource_index))
    for net, i in p.node_index.items():
        x[i] = Decimal(tensiones.get(net, 0))
    for ref, i in p.vsource_index.items():
        x[i] = Decimal((corrientes or {}).get(ref.upper(), 0))
    return tuple(x)


def _resultado_a_dicts(res) -> tuple:
    v = {nv.node: nv.voltage.to_base() for nv in res.node_voltages}
    i = {bc.ref.upper(): bc.current.to_base() for bc in res.branch_currents}
    return v, i


def _newton(circuito: Circuit, x_init=None, max_iter=None, limitar: bool = False):
    from academic_core.domain.circuits.mna.nonlinear import (
        NonlinearStatus, solve_nonlinear_dc,
    )
    from academic_core.domain.circuits.circuits.sim_control import memo, punto
    kw = {} if max_iter is None else {"max_iter": max_iter}
    if limitar:
        kw["limit_junctions"] = True       # §8.3 pnjlim (mna.pnjlim)

    def calcula():
        punto("OP: Newton")
        return solve_nonlinear_dc(circuito, x_init=x_init, **kw)

    def clave():
        from academic_core.domain.circuits.mna.analysis import circuit_digest
        return ("newton", circuit_digest(circuito),
                None if x_init is None else tuple(map(repr, x_init)), max_iter, limitar)
    # §8.1/§8.2: con la memoria de `op_no_lineal`, reanudar repite los rescates y
    # saca de la memoria cada Newton ya resuelto (mismas entradas, mismo resultado)
    res = memo(clave, calcula)
    return res if res.status == NonlinearStatus.CONVERGED else None, res


def _con_gmin(circuito: Circuit, g: Decimal) -> Circuit:
    from academic_core.domain.circuits.units import Quantity, parse_unit
    p = _problema(circuito)
    out = Circuit(f"{circuito.name}+gmin")
    for c in circuito.components:
        out.add(c)
    usados = {c.ref.upper() for c in circuito.components}
    k = 90000
    for net in sorted(p.node_index):
        k += 1
        while f"R{k}" in usados:
            k += 1
        ref = f"R{k}"
        out.add(Component(ref, "R", Quantity(1 / g, parse_unit("ohm")),
                          {"1": net, "2": p.ground}))
    return out


def _escala_fuentes(circuito: Circuit, lam: Decimal) -> Circuit:
    from academic_core.domain.circuits.units import Quantity
    out = Circuit(f"{circuito.name}*{lam}")
    for c in circuito.components:
        if c.type.upper() in ("V", "I") and c.value is not None:
            out.add(Component(c.ref, c.type, Quantity(c.value.value * lam, c.value.unit),
                              dict(c.pins), dict(c.parameters or {}),
                              dict(c.metadata or {})))
        else:
            out.add(c)
    return out


def _gmin_stepping(circuito: Circuit, traza: Traza, max_iter=None):
    x = None
    from academic_core.domain.circuits.circuits.sim_control import punto
    for g in GMINS:
        punto(f"OP: GMIN {g}")
        c = _con_gmin(circuito, g)
        ok, res = _newton(c, x_init=x, max_iter=max_iter)
        if ok is None:
            traza.anade("BACKTRACK", "OP", f"GMIN stepping se para en g = {g} S",
                        despues=res.status.value)
            return None
        x = _x_desde(circuito, *_resultado_a_dicts(ok))
    ok, res = _newton(circuito, x_init=x, max_iter=max_iter)
    return ok


def _source_stepping(circuito: Circuit, traza: Traza, max_iter=None):
    x = None
    lam, paso = Decimal(0), Decimal("0.1")
    pasos = 0
    while lam < 1:
        prueba = min(Decimal(1), lam + paso)
        ok, res = _newton(_escala_fuentes(circuito, prueba), x_init=x, max_iter=max_iter)
        pasos += 1
        if ok is None:
            paso /= 2
            if paso < PASO_LAMBDA_MIN:
                traza.anade("BACKTRACK", "OP", f"source stepping se para en λ = {lam}",
                            despues=res.status.value)
                return None
            continue
        x = _x_desde(circuito, *_resultado_a_dicts(ok))
        lam = prueba
    traza.anade("SOLVE", "OP", f"source stepping hasta λ = 1 en {pasos} resoluciones")
    return _newton(circuito, x_init=x, max_iter=max_iter)[0]


# ------------------------------------------------- OP de cada dispositivo --

def dispositivos(circuito: Circuit, v: dict) -> dict:
    from academic_core.domain.circuits.mna.bjt import (
        bjt_conductances, bjt_terminal_currents, extract_bjt_params,
    )
    from academic_core.domain.circuits.mna.diode import (
        PARAM_KIND, extract_diode_params, extract_diode_variant_params,
        shockley_conductance, shockley_current, variant_conductance, variant_current,
    )
    from academic_core.domain.circuits.mna.jfet import (
        _jfet_operating_point, extract_jfet_params,
    )
    from academic_core.domain.circuits.mna.mosfet import (
        extract_mosfet_params, mos_operating_point, mos_terminal_currents,
    )
    ctx = Context(prec=50)

    def V(n):
        return v.get(n, Decimal(0))
    out = {}
    for c in circuito.components:
        t = c.type.upper()
        if t == "D":
            vd = V(c.pins["A"]) - V(c.pins["K"])
            if PARAM_KIND in (c.parameters or {}):
                p = extract_diode_variant_params(c)
                i, g = variant_current(vd, p, ctx), variant_conductance(vd, p, ctx)
            else:
                p = extract_diode_params(c)
                i, g = shockley_current(vd, p, ctx), shockley_conductance(vd, p, ctx)
            out[c.ref] = {"tipo": "D", "Vd": vd, "Id": i, "gd": g,
                          "rd": 1 / g if g else None, "P": vd * i,
                          "region": "directa" if vd > 0 else "inversa"}
        elif t == "Q":
            p = extract_bjt_params(c, allow_rbb=True)  # B = base interna si hay Rbm/Irb
            vc, vb, ve = V(c.pins["C"]), V(c.pins["B"]), V(c.pins["E"])
            ic, ib, ie = bjt_terminal_currents(vc, vb, ve, p, ctx)
            gf, gr = bjt_conductances(vc, vb, ve, p, ctx)
            s = 1 if p.polarity == "NPN" else -1
            vbe, vbc = s * (vb - ve), s * (vb - vc)
            on_e, on_c = vbe >= UMBRAL_UNION_BJT, vbc >= UMBRAL_UNION_BJT
            region = {(True, False): "activa", (True, True): "saturación",
                      (False, False): "corte", (False, True): "activa inversa"}[(on_e, on_c)]
            if not p.gummel_poon:
                # Ebers-Moll sin Early: gm = dIc/dVbe = gF; rπ = dVbe/dIb = Bf/gF
                gm, rpi, ro = gf, (p.Bf / gf if gf else None), None
                ro_nota = "Ebers-Moll sin efecto Early: ro infinita"
            else:
                # con Gummel-Poon (Vaf, Ikf, Ise…), del jacobiano en el punto: gm = ∂IC/∂VB y 1/rπ = ∂IB/∂VB (VC, VE
                # fijos ⇒ VCE fija), 1/ro = ∂IC/∂VC (VB, VE fijos ⇒ VBE fija)
                from academic_core.domain.circuits.mna.bjt import bjt_jacobian
                jac = bjt_jacobian(vc, vb, ve, p, ctx)
                if jac is None:
                    raise InvarianteRota(f"{c.ref}: jacobiano del BJT no finito")
                gm = jac[0][1]
                rpi = 1 / jac[1][1] if jac[1][1] else None
                ro = 1 / jac[0][0] if jac[0][0] else None
                ro_nota = (f"efecto Early con Vaf = {p.Vaf} V" if p.Vaf is not None
                           else "Gummel-Poon sin Vaf: ro del jacobiano (sin Early directo)")
            out[c.ref] = {"tipo": "Q", "Ic": ic, "Ib": ib, "Ie": ie, "Vbe": vb - ve,
                          "Vce": vc - ve, "gm": gm, "rpi": rpi,
                          "ro": ro, "ro_nota": ro_nota,
                          "P": vc * ic + vb * ib + ve * ie, "region": region,
                          "umbral_region": f"unión conduce si V ≥ {UMBRAL_UNION_BJT} V"}
        elif t == "M":
            p = extract_mosfet_params(c)
            vd, vg, vs, vb = (V(c.pins[k]) for k in ("D", "G", "S", "B"))
            op = mos_operating_point(vd, vg, vs, vb, p, ctx)
            if op is None:
                raise InvarianteRota(f"{c.ref}: OP del MOSFET no finito")
            region, idm, gm, gds, _gmb, vth, vov = op
            s = 1 if p.polarity == "NMOS" else -1
            # corrientes terminales totales (con los diodos de sustrato L2
            # presentes difieren de la de canal: Id incluye la union B-D)
            _idc, _igc, _isc, _ibc = mos_terminal_currents(vd, vg, vs, vb, p, ctx)
            if not all(v.is_finite() for v in (_idc, _igc, _isc, _ibc)):
                raise InvarianteRota(f"{c.ref}: corrientes terminales no finitas")
            out[c.ref] = {"tipo": "M", "Id": _idc, "Ig": _igc, "Is": _isc,
                          "Ib": _ibc, "Vgs": vg - vs, "Vds": vd - vs,
                          "Vth": vth, "Vov": vov, "gm": gm, "gds": gds,
                          "ro": 1 / gds if gds else None,
                          "P": vd * _idc + vg * _igc + vs * _isc + vb * _ibc,
                          "region": region}
        elif t == "J":
            p = extract_jfet_params(c)
            vd, vg, vs = V(c.pins["D"]), V(c.pins["G"]), V(c.pins["S"])
            op = _jfet_operating_point(vd, vg, vs, p, ctx)
            if op is None:
                raise InvarianteRota(f"{c.ref}: OP del JFET no finito")
            region, idm, gm, gds = op[2]
            s = 1 if p.polarity.upper().startswith("N") else -1
            out[c.ref] = {"tipo": "J", "Id": s * idm, "Vgs": vg - vs, "Vds": vd - vs,
                          "gm": gm, "gds": gds, "ro": 1 / gds if gds else None,
                          "P": (vd - vs) * s * idm, "region": region}
    return out


_NOMBRE_FET = {"cutoff": "corte", "triode": "óhmica (triodo)", "saturation": "saturación",
               "weak_inversion": "inversión débil"}       # EKV (CI-7 ola 44)


def hipotesis_region(circuito: Circuit, v: dict, disp: dict) -> list:
    """§8.3 (3): la hipótesis de región de cada dispositivo, comprobada como
    paso. La región se **recalcula** aquí desde las desigualdades de libro
    (otro código que el clasificador del motor) y se compara con la que da
    `dispositivos`; si no coinciden, `InvarianteRota`. Devuelve
    [(ref, región, desigualdades con números)].

    Desigualdades: diodo directa ⇔ Vd > 0; BJT con la unión «encendida» si
    su tensión ≥ `UMBRAL_UNION_BJT` (B–E y B–C con el signo de la
    polaridad); MOSFET corte ⇔ Vov = Vgs − Vth ≤ 0 (Vth con efecto cuerpo),
    óhmica ⇔ Vds < Vov, saturación ⇔ Vds ≥ Vov, y con Vds < 0 (nivel 1)
    las mismas desigualdades con D y S intercambiados (dispositivo simétrico); JFET corte ⇔ Vgs ≤ −Vp,
    óhmica ⇔ Vds < Vgs + Vp, saturación en otro caso (tensiones con el signo
    de la polaridad; con Vds < 0, D y S intercambiados, como el motor)."""
    from decimal import localcontext

    def V(n):
        return v.get(n, Decimal(0))
    out = []
    for c in sorted(circuito.components, key=lambda x: x.ref):
        t = c.type.upper()
        if c.ref not in disp:
            continue
        d = disp[c.ref]
        with localcontext() as cx:
            cx.prec = 50
            if t == "D":
                vd = V(c.pins["A"]) - V(c.pins["K"])
                region = "directa" if vd > 0 else "inversa"
                texto = f"Vd = {vd:.6g} V {'>' if vd > 0 else '≤'} 0"
                motor = d["region"]
            elif t == "Q":
                pol = str((c.parameters or {}).get("polarity", "NPN")).upper()
                s = 1 if pol == "NPN" else -1
                vbe = s * (V(c.pins["B"]) - V(c.pins["E"]))
                vbc = s * (V(c.pins["B"]) - V(c.pins["C"]))
                e, k = vbe >= UMBRAL_UNION_BJT, vbc >= UMBRAL_UNION_BJT
                region = ("saturación" if e and k else "activa" if e else
                          "activa inversa" if k else "corte")
                u = UMBRAL_UNION_BJT
                texto = (f"Vbe = {vbe:.6g} V {'≥' if e else '<'} {u} V, "
                         f"Vbc = {vbc:.6g} V {'≥' if k else '<'} {u} V")
                motor = d["region"]
            elif t == "M":
                from academic_core.domain.circuits.mna.mosfet import extract_mosfet_params
                p = extract_mosfet_params(c)
                s = 1 if p.polarity == "NMOS" else -1
                vgs = s * (V(c.pins["G"]) - V(c.pins["S"]))
                vds = s * (V(c.pins["D"]) - V(c.pins["S"]))
                vsb = s * (V(c.pins["S"]) - V(c.pins["B"]))
                inv = vds < 0 and p.model != "EKV"
                if inv:       # dispositivo simétrico: con Vds < 0 el drenador hace de fuente
                    vgs = s * (V(c.pins["G"]) - V(c.pins["D"]))
                    vsb = s * (V(c.pins["D"]) - V(c.pins["B"]))
                    vds = -vds
                if p.model == "EKV":
                    # EKV: Vth = Vto + (N−1)·Vsb; débil ⇔ Vov ≤ 0; triodo ⇔ Vds < Vov/N
                    vth = p.Vto + (p.N - 1) * vsb
                    vov = vgs - vth
                    region = ("inversión débil" if vov <= 0 else
                              "óhmica (triodo)" if vds < vov / p.N else "saturación")
                    texto = (f"EKV: Vov = Vgs − Vth = {vgs:.6g} − {vth:.6g} = {vov:.6g} V"
                             + ("" if vov <= 0 else
                                f", Vds = {vds:.6g} V {'<' if vds < vov / p.N else '≥'} "
                                f"Vov/N = {vov / p.N:.6g} V"))
                elif p.model == "L2" and getattr(p, "Nfs", 0) > 0 and d["region"] == "weak_inversion":
                    # MOS2 con NFS: bajo el von desplazado hay conduccion
                    # subumbral exponencial, no corte (mos2load.c line936)
                    region = "inversión débil"
                    texto = (f"MOS2+NFS: Vgs = {vgs:.6g} V < Von desplazado por "
                             "estados superficiales: conducción subumbral")
                else:
                    arg = p.Phi + vsb
                    vth = p.Vto + (p.Gamma * (arg.sqrt() - p.Phi.sqrt())
                                   if p.Gamma != 0 and arg > 0 else 0)
                    vov = vgs - vth
                    region = ("corte" if vov <= 0 else
                              "óhmica (triodo)" if vds < vov else "saturación")
                    texto = (("Vds < 0: D y S intercambian su papel; " if inv else "")
                             + f"Vov = Vgs − Vth = {vgs:.6g} − {vth:.6g} = {vov:.6g} V"
                             + ("" if vov <= 0 else
                                f", Vds = {vds:.6g} V {'<' if vds < vov else '≥'} Vov"))
                motor = _NOMBRE_FET.get(d["region"], d["region"])
            elif t == "J":
                from academic_core.domain.circuits.mna.jfet import extract_jfet_params
                p = extract_jfet_params(c)
                s = 1 if p.polarity.upper().startswith("N") else -1
                vgs = s * (V(c.pins["G"]) - V(c.pins["S"]))
                vds = s * (V(c.pins["D"]) - V(c.pins["S"]))
                inv = vds < 0  # 2026-12-10: modo inverso, D y S intercambiados (mna/jfet.py)
                if inv:
                    vgs = s * (V(c.pins["G"]) - V(c.pins["D"]))
                    vds = -vds
                borde = vgs + p.Vp
                region = ("corte" if vgs <= -p.Vp else
                          "óhmica (triodo)" if vds < borde else "saturación")
                texto = (("Vds < 0: D y S intercambiados; " if inv else "")
                         + f"Vgs = {vgs:.6g} V {'≤' if vgs <= -p.Vp else '>'} −Vp = {-p.Vp:.6g} V"
                         + ("" if vgs <= -p.Vp else
                            f", Vds = {vds:.6g} V {'<' if vds < borde else '≥'} "
                            f"Vgs + Vp = {borde:.6g} V"))
                motor = _NOMBRE_FET.get(d["region"], d["region"])
            else:
                continue
        if region != motor:
            raise InvarianteRota(f"{c.ref}: el motor da región «{motor}» y las "
                                 f"desigualdades dan «{region}» ({texto})")
        d["hipotesis"] = texto
        out.append((c.ref, region, texto))
    return out


def _resistencias_de_base(circuito: Circuit, v: dict) -> dict:
    """2026-12-11: ref de la R de base en serie de un BJT con Rbm/Irb → rbb en el punto.

    Esa R lleva (V_X − V_B')/rbb, no V/Rb (mna/bjt.py); el resto de resistencias, su valor.
    """
    from academic_core.domain.circuits.mna.bjt import base_resistor, bjt_rbb, extract_bjt_params
    out = {}
    ctx = Context(prec=50)
    for c in circuito.components:
        if c.type.upper() != "Q" or not ({"Rbm", "Irb"} & set(c.parameters or {})):
            continue
        p = extract_bjt_params(c, allow_rbb=True)
        r, _ext, rb = base_resistor(circuito, c)
        out[r.ref] = bjt_rbb(v.get(c.pins["C"], Decimal(0)), v.get(c.pins["B"], Decimal(0)),
                             v.get(c.pins["E"], Decimal(0)), p, rb, ctx)[0]
    return out


def _corrientes_entrantes(circuito: Circuit, v: dict, ibr: dict, disp: dict) -> dict:
    """Ensamblado propio: corriente que **sale** de cada nodo por cada
    elemento (KCL: la suma por nodo debe ser 0)."""
    sale: dict = {}
    rbb = _resistencias_de_base(circuito, v)

    def add(n, i):
        sale[n] = sale.get(n, Decimal(0)) + i

    def V(n):
        return v.get(n, Decimal(0))
    for c in circuito.components:
        t = c.type.upper()
        if t == "R":
            i = (V(c.pins["1"]) - V(c.pins["2"])) / rbb.get(c.ref, c.value.to_base())
            add(c.pins["1"], i)
            add(c.pins["2"], -i)
        elif t == "I":
            # entrega Is en «+»: sale de «+» −Is
            add(c.pins["+"], -c.value.to_base())
            add(c.pins["-"], c.value.to_base())
        elif t == "V":
            i = ibr[c.ref.upper()]
            add(c.pins["+"], i)
            add(c.pins["-"], -i)
        elif t == "D":
            i = disp[c.ref]["Id"]
            add(c.pins["A"], i)
            add(c.pins["K"], -i)
        elif t == "Q":
            d = disp[c.ref]
            add(c.pins["C"], d["Ic"])
            add(c.pins["B"], d["Ib"])
            add(c.pins["E"], d["Ie"])
        elif t == "M":
            d = disp[c.ref]
            add(c.pins["D"], d["Id"])
            add(c.pins["G"], d.get("Ig", Decimal(0)))
            add(c.pins["S"], d.get("Is", -d["Id"]))
            add(c.pins["B"], d.get("Ib", Decimal(0)))
        elif t == "J":
            i = disp[c.ref]["Id"]
            add(c.pins["D"], i)
            add(c.pins["S"], -i)
        elif t == "L":
            i = ibr.get(c.ref.upper(), Decimal(0))      # L en corto: su corriente de rama
            add(c.pins["1"], i)
            add(c.pins["2"], -i)
        elif t == "C":
            continue      # en continua: C abierto (0 A)
        elif t == "F":
            # 2026-12-08: CCCS como la I, con valor ganancia·i(control) (la corriente +→−
            # por dentro de la V de control); entrega en «+». La usa el BJT a tramos en
            # activa (tramos_bjt) cuando el circuito tiene además MOS.
            i = _valor_f(c, ibr)
            add(c.pins["+"], -i)
            add(c.pins["-"], i)
        elif t == "G":
            i = _valor_g(c, v)                          # como la I, con valor ganancia·v(control)
            add(c.pins["+"], -i)
            add(c.pins["-"], i)
        elif t in ("E", "H"):
            i = _corriente_eh(c, v, ibr)
            add(c.pins["+"], i)
            add(c.pins["-"], -i)
        else:
            raise EntradaInvalida(f"{c.ref}: tipo {t!r} no admitido en el OP no lineal "
                                  f"de CI-6 (R, V, I, C, L, D, Q, M, J, E, F, G, H)")
    return sale


def _valor_f(c, ibr: dict) -> Decimal:
    """Corriente que entrega una F: ganancia · corriente +→− de su fuente de control."""
    ctrl = str((c.parameters or {}).get("control_ref", "")).upper()
    if ctrl not in ibr:
        raise EntradaInvalida(f"{c.ref}: la fuente de control {ctrl or '?'} no tiene corriente de rama")
    return c.value.to_base() * ibr[ctrl]


def _control_v(c, v: dict) -> Decimal:
    p = c.parameters or {}
    return v.get(p.get("cp"), Decimal(0)) - v.get(p.get("cn"), Decimal(0))


def _valor_g(c, v: dict) -> Decimal:
    """Corriente que entrega una G en «+»: ganancia · tensión de control."""
    return c.value.to_base() * _control_v(c, v)


def _corriente_eh(c, v: dict, ibr: dict) -> Decimal:
    """Corriente de rama de una E o una H. Su ecuación (v = ganancia · control) no la mira la KCL: se comprueba aquí."""
    ref = c.ref.upper()
    if ref not in ibr:
        raise EntradaInvalida(f"{c.ref}: sin corriente de rama en la solución")
    if c.type.upper() == "E":
        debe = c.value.to_base() * _control_v(c, v)
    else:
        debe = c.value.to_base() * ibr.get(str((c.parameters or {}).get("control_ref", "")).upper(), Decimal(0))
    es = v.get(c.pins["+"], Decimal(0)) - v.get(c.pins["-"], Decimal(0))
    if abs(es - debe) > Decimal("1e-9") * max(Decimal(1), abs(debe)):
        raise EntradaInvalida(f"{c.ref}: la solución no cumple su ecuación ({es} V en vez de {debe} V)")
    return ibr[ref]


def verifica_no_lineal(circuito: Circuit, v: dict, ibr: dict, disp: dict) -> tuple:
    sale = _corrientes_entrantes(circuito, v, ibr, disp)
    gnd = _problema(circuito).ground
    kcl = max((abs(i) for n, i in sale.items() if n != gnd), default=Decimal(0))
    pot = {}
    rbb = _resistencias_de_base(circuito, v)
    for c in circuito.components:
        t = c.type.upper()
        if t == "R":
            pot[c.ref] = (v.get(c.pins["1"], 0) - v.get(c.pins["2"], 0)) ** 2 \
                / rbb.get(c.ref, c.value.to_base())
        elif t == "V":
            pot[c.ref] = (v.get(c.pins["+"], 0) - v.get(c.pins["-"], 0)) * ibr[c.ref.upper()]
        elif t == "I":
            pot[c.ref] = (v.get(c.pins["+"], 0) - v.get(c.pins["-"], 0)) * -c.value.to_base()
        elif t == "F":
            pot[c.ref] = (v.get(c.pins["+"], 0) - v.get(c.pins["-"], 0)) * -_valor_f(c, ibr)
        elif t == "G":
            pot[c.ref] = (v.get(c.pins["+"], 0) - v.get(c.pins["-"], 0)) * -_valor_g(c, v)
        elif t in ("E", "H"):
            pot[c.ref] = (v.get(c.pins["+"], 0) - v.get(c.pins["-"], 0)) * ibr[c.ref.upper()]
        elif c.ref in disp:
            pot[c.ref] = disp[c.ref]["P"]
    bruto = sum(abs(p) for p in pot.values()) or Decimal(1)
    balance = sum(pot.values(), Decimal(0))
    return kcl, pot, balance, bruto


def _semillas(circuito: Circuit, nodesets: list) -> list:
    p = _problema(circuito)
    nudos = sorted(p.node_index)
    vmax = max((abs(c.value.to_base()) for c in circuito.components
                if c.type.upper() == "V" and c.value is not None), default=Decimal(1))
    out = [("cero", None)]
    out += [(f"nodeset {i + 1}", ns) for i, ns in enumerate(nodesets)]
    if len(nudos) <= MAX_NUDOS_SEMILLAS:
        out += [(f"{n} alto", {n: vmax}) for n in nudos]
        out.append(("todos altos", {n: vmax for n in nudos}))
    return out


def _arranque_flotante(circuito: Circuit):
    """Arranque en `Decimal` desde el OP flotante rápido, o None si no aplica.

    Solo para circuitos no lineales grandes (≥ UMBRAL_NUDOS del motor rápido):
    el Newton exacto desde cero a ese tamaño tarda segundos (escalera de 50
    diodos: 1,29 s medidos el 2026-12-14) y desde la raíz flotante converge en
    una o dos iteraciones, con el mismo certificado exacto. Es solo un
    arranque: cualquier fallo aquí devuelve None y manda el flujo habitual
    (desde cero, pnjlim, .nodeset, GMIN, source stepping)."""
    try:
        from academic_core.domain.circuits.mna import rapido as R
        if len(circuito.nets) - 1 < R.UMBRAL_NUDOS:
            return None
        sis = R.ensambla(circuito)
        if not sis.dispositivos:
            return None
        x = R.op(sis)
    except Exception:
        return None
    tensiones = {net: Decimal(repr(x[i])) for net, i in sis.nudos.items()}
    corrientes = {ref.upper(): Decimal(repr(x[k])) for ref, k in sis.aux.items()}
    return _x_desde(circuito, tensiones, corrientes)


def op_no_lineal(circuito: Circuit, params: dict, traza: Traza) -> list:
    """Devuelve la lista de soluciones (la primera es la principal).

    §8.1/§8.2: con control, cada Newton (desde cero, con pnjlim, desde cada
    `.nodeset`, cada paso de GMIN y de source stepping, cada semilla) tiene un
    punto de control y queda en una memoria de evaluaciones; una corrida
    cortada se reanuda repitiendo la secuencia sin recalcular lo hecho."""
    from academic_core.domain.circuits.circuits.sim_control import memoria
    from academic_core.domain.circuits.mna.analysis import circuit_digest
    with memoria("OP", circuit_digest(circuito), repr(sorted(params.items(), key=str))):
        return _op_no_lineal(circuito, params, traza)


def _op_no_lineal(circuito: Circuit, params: dict, traza: Traza) -> list:
    max_iter = params.get("max_iter")
    nodesets = params.get("nodeset", [])
    if isinstance(nodesets, dict):
        nodesets = [nodesets]
    nodesets = [{k: Decimal(str(x)) for k, x in ns.items()} for ns in nodesets]
    halladas: list = []

    def guarda(ok, como):
        v, i = _resultado_a_dicts(ok)
        for s in halladas:
            if all(abs(s.tensiones.get(n, 0) - v.get(n, 0)) <= TOL_DISTINTAS
                   for n in set(v) | set(s.tensiones)):
                return
        halladas.append(SolucionOP(v, i, rescate=como))

    ok, res = None, None
    _xf = _arranque_flotante(circuito)
    if _xf is not None:
        ok, res = _newton(circuito, _xf, max_iter=max_iter)
        if ok is not None:
            guarda(ok, "Newton exacto desde el arranque flotante")
            traza.anade("SOLVE", "OP", "Newton flotante rápido como arranque; "
                        "Newton exacto desde ahí", despues="converge",
                        motivo="mismo sistema y mismo certificado exacto; el flotante "
                               "solo ahorra iteraciones en circuitos grandes")
    if ok is None:
        ok, res = _newton(circuito, max_iter=max_iter)
        if ok is not None:
            guarda(ok, "Newton desde cero")
            traza.anade("SOLVE", "OP", "Newton amortiguado desde cero", despues="converge")
        else:
            traza.anade("BACKTRACK", "OP", "Newton desde cero no converge",
                        despues=res.status.value, motivo="se prueban los rescates de §8.3")
            ok, _r = _newton(circuito, max_iter=max_iter, limitar=True)
            if ok is not None:
                guarda(ok, "Newton con pnjlim")
                traza.anade("SOLVE", "OP", "Newton desde cero con limitación pnjlim en las uniones",
                            despues="converge",
                            motivo="paso acotado por el logaritmo de SPICE en diodos y BJT; "
                                   "mismo certificado de convergencia")
    if not halladas:
        for i, ns in enumerate(nodesets):
            ok, _r = _newton(circuito, _x_desde(circuito, ns), max_iter=max_iter)
            if ok is not None:
                guarda(ok, f".nodeset {i + 1}")
                traza.anade("SOLVE", "OP", f"converge desde .nodeset {i + 1}")
                break
        if not halladas:
            ok = _gmin_stepping(circuito, traza, max_iter)
            if ok is not None:
                guarda(ok, "GMIN stepping")
                traza.anade("SOLVE", "OP", "GMIN stepping 10⁻² → 10⁻¹² S y sin GMIN",
                            despues="converge")
        if not halladas:
            ok = _source_stepping(circuito, traza, max_iter)
            if ok is not None:
                guarda(ok, "source stepping")
        if not halladas:
            error = SimulacionSinConvergencia(
                f"OP: Newton no converge ({res.status.value}) ni con pnjlim, ni con .nodeset "
                f"({len(nodesets)} dadas), GMIN stepping ({GMINS[0]}→{GMINS[-1]} S) ni "
                "source stepping (λ de 0 a 1, paso mínimo 1/1024). Qué hacer: dar "
                "semillas .nodeset cercanas a la solución, revisar valores extremos "
                "(Is, n, fuentes) y que cada nodo tenga camino en continua.")
            # §8.14 «arreglar»: un Newton más largo y lo que el DRC sabe arreglar
            from academic_core.domain.circuits.circuits.sim_arreglos import (
                FACTOR_MAX_ITER, para_drc,
            )
            from academic_core.domain.circuits.mna.nonlinear import MAX_ITER
            error.arreglos = ({"max_iter": FACTOR_MAX_ITER * int(max_iter or MAX_ITER)},
                              *para_drc(circuito))
            raise error
    if params.get("buscar_soluciones"):
        from academic_core.domain.circuits.circuits.sim_control import punto
        for nombre, ns in _semillas(circuito, nodesets):
            punto(f"OP: semilla {nombre}")
            x = None if ns is None else _x_desde(circuito, ns)
            ok, _r = _newton(circuito, x, max_iter=max_iter)
            if ok is not None:
                guarda(ok, f"semilla {nombre}")
        traza.anade("SOLVE", "OP", f"búsqueda de soluciones desde {len(_semillas(circuito, nodesets))} semillas",
                    despues=f"{len(halladas)} distintas",
                    motivo="no exhaustiva: puede quedar alguna que ninguna semilla alcance")
    for s in halladas:
        s.dispositivos = dispositivos(circuito, s.tensiones)
        kcl, pot, bal, bruto = verifica_no_lineal(circuito, s.tensiones, s.corrientes,
                                                  s.dispositivos)
        # El balance relativo no está definido si la potencia bruta es ~0
        # (un OP de corriente nula): se exige además superar el piso absoluto
        # de 1 nW (TOL_KCL a 1 V), la resolución del propio certificado.
        if kcl > TOL_KCL or (abs(bal) > TOL_KCL * bruto and abs(bal) > TOL_KCL):
            raise InvarianteRota(f"OP no lineal: KCL propia {kcl} A o balance {bal} W "
                                 f"fuera de {TOL_KCL}")
        s.kcl_max, s.potencias, s.balance = kcl, pot, bal
    traza.anade("VERIFY", "OP", "KCL con ensamblado propio y balance de potencias",
                despues=f"KCL ≤ {max(s.kcl_max for s in halladas)} A",
                motivo="independiente del estampado MNA (mismo modelo de dispositivo)")
    # §8.3 (3): la hipótesis de región de cada dispositivo, un paso por pieza
    for k, s in enumerate(halladas):
        for ref, region, texto in hipotesis_region(circuito, s.tensiones, s.dispositivos):
            traza.anade("VERIFY", "OP",
                        f"hipótesis de región de {ref}: {region}"
                        + (f" (solución {k + 1})" if len(halladas) > 1 else ""),
                        despues=texto,
                        motivo="desigualdades de la región recalculadas aparte del "
                               "clasificador del motor")
    return halladas


__all__ = ["SimulacionSinConvergencia", "SolucionOP", "es_lineal", "potencias_lineales",
           "dispositivos", "hipotesis_region", "verifica_no_lineal", "op_no_lineal",
           "GMINS"]
