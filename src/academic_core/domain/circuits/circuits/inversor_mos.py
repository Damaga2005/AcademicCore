# SPDX-License-Identifier: MIT
"""Inversor MOS con carga activa (CI-DEV-34).

Curva de transferencia ``v_o(v_i)`` de un NMOS excitador con tres cargas: resistiva,
transistor de realce con puerta en el drenador («saturada») y PMOS complementario
(CMOS). De ella salen ``V_OH``, ``V_OL``, ``V_M``, ``V_IL``, ``V_IH`` (puntos de pendiente
−1), los márgenes de ruido y la región de cada transistor en cada tramo.

Modelo de nivel 1 sin modulación de canal: ``i_D = (K_p/2)(v_GS−V_T)²`` en saturación y
``K_p[(v_GS−V_T)v_DS − v_DS²/2]`` en tríodo (``K_p`` en A/V², el de ``.model``).

Segundo camino: (1) las formas cerradas de la carga resistiva y de ``V_M`` del CMOS; (2) el
barrido DC del circuito real con el solucionador no lineal de producción.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.calc_dispositivos import _num, _q
from academic_core.domain.engineering.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.engineering.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.engineering.math.trig import decimal_sqrt
from academic_core.domain.engineering.units import Quantity, Unit, parse_unit

_KP_DIM = (-2, -4, 6, 3, 0, 0, 0)
_LAM_DIM = (-1, -2, 3, 1, 0, 0, 0)
_DIMLESS = (0, 0, 0, 0, 0, 0, 0)
_CARGAS = ("resistiva", "saturada", "cmos")
R_GMIN = Decimal("1e9")      # derivación de 1 GΩ que necesita el Newton de producción

registra(Calculadora(
    "CI-CALC-inversor-mos", "dispositivos", "Inversor MOS: VOH, VOL, VIL, VIH y márgenes de ruido",
    (("carga", "txt"), ("VDD", "V"), ("Kn", "A/V2"), ("Vtn", "V"), ("RL", "ohm"), ("Kl", "A/V2"),
     ("Vtl", "V"), ("Kp", "A/V2"), ("Vtp", "V")),
    ("VOH", "VOL", "VM", "VIL", "VIH", "NML", "NMH", "ganancia_max", "regiones"),
    "nivel 1, λ = 0, sin efecto cuerpo; K_p = parámetro de transconductancia de .model",
    "VDD > V_T de cada dispositivo; la ganancia máxima debe superar 1 para regenerar",
    "formas cerradas y barrido DC con el solucionador no lineal de producción", "DE"))


def _k(kp: Decimal) -> Decimal:
    return kp / 2


def _i_nmos(k: Decimal, vt: Decimal, vgs: Decimal, vds: Decimal) -> Decimal:
    if vgs <= vt or vds <= 0:
        return Decimal(0)
    vov = vgs - vt
    return k * (2 * vov * vds - vds * vds) if vds < vov else k * vov * vov


def _region_n(vt: Decimal, vgs: Decimal, vds: Decimal) -> str:
    if vgs <= vt:
        return "corte"
    return "tríodo" if vds < vgs - vt else "saturación"


def _modelo(carga, vdd, kn, vtn, rl=None, kl=None, vtl=None, kp=None, vtp=None):
    """``(i_carga(vin, vo), i_driver(vin, vo), region_carga(vin, vo))``."""
    kd = _k(kn)

    def i_drv(vin, vo):
        return _i_nmos(kd, vtn, vin, vo)

    if carga == "resistiva":
        return (lambda vin, vo: (vdd - vo) / rl, i_drv,
                lambda vin, vo: "resistencia")
    if carga == "saturada":
        kk = _k(kl)
        return (lambda vin, vo: _i_nmos(kk, vtl, vdd - vo, vdd - vo), i_drv,
                lambda vin, vo: "corte" if vdd - vo <= vtl else "saturación")
    kk = _k(kp)
    return (lambda vin, vo: _i_nmos(kk, vtp, vdd - vin, vdd - vo), i_drv,
            lambda vin, vo: _region_n(vtp, vdd - vin, vdd - vo))


def _resuelve_vo(i_carga, i_drv, vdd, vin, iteraciones: int = 110) -> Decimal:
    """Menor ``v_o`` con ``i_carga ≤ i_driver`` (balance de corrientes por bisección)."""
    lo, hi = Decimal(0), vdd
    for _ in range(iteraciones):
        mid = (lo + hi) / 2
        if i_carga(vin, mid) - i_drv(vin, mid) > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def calc_inversor_mos(carga: str, vdd: str, kn: str, vtn: str, rl: str | None = None,
                      kl: str | None = None, vtl: str | None = None, kp: str | None = None,
                      vtp: str | None = None, puntos: int = 11):
    """Puntos notables de la curva de transferencia y márgenes de ruido."""
    calc = CALC["CI-CALC-inversor-mos"]
    tipo = carga.strip().lower()
    if tipo not in _CARGAS:
        raise EntradaInvalida("carga: resistiva, saturada o cmos")
    VDD = _q(vdd, "V", "VDD")
    Kn = _kp(kn, "Kn")
    Vtn = _q(vtn, "V", "Vtn")
    if VDD <= 0 or Vtn <= 0 or Vtn >= VDD:
        raise EntradaInvalida("0 < Vtn < VDD")
    RL = Kl = Vtl = Kp = Vtp = None
    if tipo == "resistiva":
        if rl is None:
            raise EntradaInvalida("la carga resistiva necesita RL")
        RL = _q(rl, "ohm", "RL")
        if RL <= 0:
            raise EntradaInvalida("RL > 0")
    elif tipo == "saturada":
        if kl is None or vtl is None:
            raise EntradaInvalida("la carga saturada necesita Kl y Vtl")
        Kl, Vtl = _kp(kl, "Kl"), _q(vtl, "V", "Vtl")
        if Vtl <= 0 or Vtl >= VDD:
            raise EntradaInvalida("0 < Vtl < VDD")
    else:
        if kp is None or vtp is None:
            raise EntradaInvalida("el CMOS necesita Kp y Vtp (módulo)")
        Kp, Vtp = _kp(kp, "Kp"), _q(vtp, "V", "Vtp")
        if Vtp <= 0 or Vtp >= VDD:
            raise EntradaInvalida("0 < Vtp < VDD")
        if VDD <= Vtn + Vtp:
            raise EntradaInvalida("VDD ≤ Vtn + Vtp: nunca conducen a la vez y no hay zona de transición")
    if puntos < 3:
        raise EntradaInvalida("al menos 3 puntos de la curva")
    tr = Traza()
    with con_precision():
        i_c, i_d, reg_c = _modelo(tipo, VDD, Kn, Vtn, RL, Kl, Vtl, Kp, Vtp)
        vo_de = lambda vin: _resuelve_vo(i_c, i_d, VDD, vin)
        voh, vol = vo_de(Decimal(0)), vo_de(VDD)
        h = VDD * Decimal("1e-12")
        g = lambda vin: -(vo_de(vin + h) - vo_de(vin - h)) / (2 * h)
        # ganancia máxima: sección áurea sobre [Vtn, VDD] (la pendiente es unimodal)
        phi = (decimal_sqrt(5) - 1) / 2
        a, b = Vtn, VDD
        for _ in range(90):
            c1, c2 = b - phi * (b - a), a + phi * (b - a)
            if g(c1) < g(c2):
                a = c1
            else:
                b = c2
        v_pico = (a + b) / 2
        g_max = g(v_pico)
        vm = _raiz(lambda vin: vo_de(vin) - vin, Vtn if tipo != "cmos" else Decimal(0), VDD)
        vil = vih = None
        if g_max > 1:
            vil = _raiz(lambda vin: Decimal(1) - g(vin), Vtn - h if Vtn - h > 0 else Decimal(0), v_pico,
                        creciente=False)
            vih = _raiz(lambda vin: g(vin) - Decimal(1), v_pico, VDD, creciente=False)
        nml = (vil - vol) if vil is not None else None
        nmh = (voh - vih) if vih is not None else None
        regiones = {}
        for etiqueta, vin in (("VIL", vil), ("VM", vm), ("VIH", vih)):
            if vin is not None:
                vo = vo_de(vin)
                regiones[etiqueta] = {"vin": vin, "vo": vo,
                                      "excitador": _region_n(Vtn, vin, vo),
                                      "carga": reg_c(vin, vo)}
        curva = [(VDD * k / (puntos - 1), vo_de(VDD * k / (puntos - 1))) for k in range(puntos)]
        tr.anade("niveles", "V_OH con v_i = 0 y V_OL con v_i = V_DD",
                 despues=f"V_OH = {voh} V, V_OL = {vol} V",
                 motivo="con la entrada baja el excitador corta y la carga sube la salida; "
                        "con la alta el excitador conduce en tríodo y la baja")
        tr.anade("transicion", "V_IL y V_IH donde la pendiente vale −1; V_M donde v_o = v_i",
                 despues=(f"V_M = {vm} V, ganancia máxima = {g_max}"
                          + (f", V_IL = {vil} V, V_IH = {vih} V" if vil is not None else
                             "; la ganancia no supera 1: no regenera")),
                 motivo="más allá de V_IL y V_IH la ganancia es menor que 1: un ruido que "
                        "llegue ahí ya no se amplifica hacia el siguiente inversor")
        if nml is not None:
            tr.anade("margenes", "NM_L = V_IL − V_OL; NM_H = V_OH − V_IH",
                     despues=f"NM_L = {nml} V, NM_H = {nmh} V",
                     motivo="cuánto ruido tolera cada nivel lógico antes de leerse mal")
    ok, det = _comprueba(tipo, VDD, Kn, Vtn, RL, Kl, Vtl, Kp, Vtp, vo_de, voh, vol, vm, vil, vih)
    return _res(calc, "i_carga(v_o) = i_excitador(v_i, v_o)",
                {"carga": tipo, "VOH": voh, "VOL": vol, "VM": vm, "VIL": vil, "VIH": vih,
                 "NML": nml, "NMH": nmh, "ganancia_max": g_max, "v_ganancia_max": v_pico,
                 "regenera": g_max > 1,
                 # con λ = 0 la transición del CMOS es vertical: la ganancia es infinita y el
                 # número grande es solo el tope de la derivada por diferencias finitas
                 "ganancia_infinita": g_max > Decimal("1e8"),
                 # exactamente en V_M con λ = 0 ambos transistores saturan y hay una meseta de
                 # soluciones: v_o no es única (se devuelve la menor)
                 "vo_indeterminada_en_vm": g_max > Decimal("1e8"), "regiones": regiones, "curva": curva},
                f"{tipo}, VDD={vdd}, Kn={kn}, Vtn={vtn}", tr, ok, det, "V",
                hipotesis=("nivel 1", "λ = 0", "sin efecto cuerpo"))


def _kp(txt, que: str) -> Decimal:
    v = _num(str(txt).replace("A/V2", "").replace("A/V²", "").strip(), que)
    if v <= 0:
        raise EntradaInvalida(f"{que} > 0")
    return v


def _raiz(f, a: Decimal, b: Decimal, creciente: bool = True) -> Decimal:
    """Raíz de ``f`` en ``[a, b]`` por bisección (cambio de signo exigido)."""
    fa = f(a)
    for _ in range(100):
        mid = (a + b) / 2
        fm = f(mid)
        if (fm > 0) == (fa > 0):
            a, fa = mid, fm
        else:
            b = mid
    return (a + b) / 2


def _comprueba(tipo, VDD, Kn, Vtn, RL, Kl, Vtl, Kp, Vtp, vo_de, voh, vol, vm, vil, vih):
    """Formas cerradas y barrido DC del motor de producción."""
    tol_cf = Decimal("1e-12")
    ok = True
    partes = []
    with con_precision():
        k = _k(Kn)
        if tipo == "resistiva":
            b = 2 * k * (VDD - Vtn) + 1 / RL
            vol_cf = (b - decimal_sqrt(b * b - 4 * k * VDD / RL)) / (2 * k)
            a_ = 1 / (2 * k * RL)
            vil_cf = Vtn + a_
            vih_cf = Vtn + 2 * decimal_sqrt(VDD / (3 * k * RL)) - a_
            x = (-1 + decimal_sqrt(1 + 4 * RL * k * (VDD - Vtn))) / (2 * RL * k)
            vm_cf = Vtn + x
            for nombre, num_, cf in (("V_OL", vol, vol_cf), ("V_M", vm, vm_cf),
                                     ("V_IL", vil, vil_cf), ("V_IH", vih, vih_cf)):
                if num_ is not None:
                    bien = abs(num_ - cf) <= tol_cf * max(Decimal(1), abs(cf))
                    ok = ok and bien
                    partes.append(f"{nombre}{'✓' if bien else '✗'}")
            partes.insert(0, "formas cerradas de la carga resistiva")
        elif tipo == "cmos":
            kp_, kn_ = _k(Kp), _k(Kn)
            r = decimal_sqrt(kn_ / kp_)
            vm_cf = (VDD - Vtp + Vtn * r) / (1 + r)
            bien = abs(vm - vm_cf) <= tol_cf * VDD
            ok = ok and bien
            partes.append("V_M del CMOS en forma cerrada" + ("✓" if bien else "✗"))
        else:
            vl = VDD - Vtl
            bien = abs(voh - vl) <= tol_cf
            ok = ok and bien
            partes.append("V_OH = V_DD − V_tl" + ("✓" if bien else "✗"))
    barrido_ok, n_ok, n_tot = _barrido_motor(tipo, VDD, Kn, Vtn, RL, Kl, Vtl, Kp, Vtp, vo_de, vm, vil, vih)
    ok = ok and barrido_ok
    partes.append(f"barrido DC del motor: {n_ok}/{n_tot} puntos")
    return ok, ("; ".join(partes) if ok else "DIFIERE: " + "; ".join(partes))


def _barrido_motor(tipo, VDD, Kn, Vtn, RL, Kl, Vtl, Kp, Vtp, vo_de, vm, vil, vih):
    from academic_core.domain.engineering.mna.nonlinear import (
        NonlinearStatus, solve_nonlinear_dc,
    )
    kp_unit = lambda v: Quantity(v, Unit("A/V2", "A", "", _KP_DIM, Decimal(1)))
    cero_l = Quantity(Decimal(0), Unit("1/V", "V", "", _LAM_DIM, Decimal(1)))
    cero_g = Quantity(Decimal(0), Unit("1", "1", "", _DIMLESS, Decimal(1)))
    V = lambda v: Quantity(v, parse_unit("V"))

    def mos(ref, d, g, s, b, pol, kpv, vt):
        return Component(ref, "M", None, {"D": d, "G": g, "S": s, "B": b}, parameters={
            "polarity": pol, "Kp": kp_unit(kpv), "Vto": V(vt), "Lambda": cero_l,
            "Phi": V(Decimal("0.6")), "Gamma": cero_g})

    i_c, i_d, _ = _modelo(tipo, VDD, Kn, Vtn, RL, Kl, Vtl, Kp, Vtp)
    vo_con_derivacion = lambda vin: _resuelve_vo(
        i_c, lambda a, b: i_d(a, b) + b / R_GMIN, VDD, vin)
    candidatos = [Decimal(0), Vtn / 2, VDD]
    for v in (vil, vm, vih):
        if v is not None:
            candidatos += [v - Decimal("0.2") if tipo == "cmos" else v]
    if tipo == "cmos":
        candidatos += [vm - Decimal("0.3"), vm + Decimal("0.3")]
    ok = n = 0
    for vin in sorted({max(Decimal(0), min(VDD, v)) for v in candidatos}):
        c = Circuit("inv")
        c.add(Component("V1", "V", V(VDD), {"+": "vdd", "-": "0"}))
        c.add(Component("V2", "V", V(vin), {"+": "in", "-": "0"}))
        c.add(mos("M1", "out", "in", "0", "0", "NMOS", Kn, Vtn))
        if tipo == "resistiva":
            c.add(Component("R1", "R", Quantity(RL, parse_unit("ohm")), {"1": "vdd", "2": "out"}))
        elif tipo == "saturada":
            c.add(mos("M2", "vdd", "vdd", "out", "0", "NMOS", Kl, Vtl))
        else:
            c.add(mos("M2", "out", "in", "vdd", "vdd", "PMOS", Kp, Vtp))
        # El Newton de producción arranca en cero y no tiene homotopía gmin: con los dos
        # transistores cortados el nudo de salida quedaría sin conductancia (Jacobiano
        # singular). Se añade una derivación de 1 GΩ y el modelo de referencia la incluye.
        c.add(Component("R9", "R", Quantity(R_GMIN, parse_unit("ohm")), {"1": "out", "2": "0"}))
        try:
            r = solve_nonlinear_dc(c)
        except Exception:
            continue
        if r.status != NonlinearStatus.CONVERGED:
            continue
        motor = next(x.voltage.value for x in r.node_voltages if x.node == "out")
        n += 1
        if abs(motor - vo_con_derivacion(vin)) <= Decimal("1e-6"):
            ok += 1
    return (n >= 3 and ok == n), ok, n


__all__ = ["calc_inversor_mos"]
