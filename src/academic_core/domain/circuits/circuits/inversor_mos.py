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

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.calc_dispositivos import _num, _q
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.circuits.circuits.dispositivos_ext import _kfac
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.math.trig import decimal_sqrt
from academic_core.domain.circuits.units import Quantity, Unit, parse_unit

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


def _i_nmos(k: Decimal, vt: Decimal, vgs: Decimal, vds: Decimal, lam: Decimal = Decimal(0)) -> Decimal:
    """Nivel 1 con modulación de canal ``(1 + λ·v_DS)`` en tríodo y saturación (la de SPICE)."""
    if vgs <= vt or vds <= 0:
        return Decimal(0)
    vov = vgs - vt
    base = k * (2 * vov * vds - vds * vds) if vds < vov else k * vov * vov
    return base * (1 + lam * vds)


def _region_n(vt: Decimal, vgs: Decimal, vds: Decimal) -> str:
    if vgs <= vt:
        return "corte"
    return "tríodo" if vds < vgs - vt else "saturación"


def _modelo(carga, vdd, kn, vtn, rl=None, kl=None, vtl=None, kp=None, vtp=None,
            lam_n=Decimal(0), lam_l=Decimal(0)):
    """``(i_carga(vin, vo), i_driver(vin, vo), region_carga(vin, vo))``."""
    kd = _k(kn)

    def i_drv(vin, vo):
        return _i_nmos(kd, vtn, vin, vo, lam_n)

    if carga == "resistiva":
        return (lambda vin, vo: (vdd - vo) / rl, i_drv,
                lambda vin, vo: "resistencia")
    if carga == "saturada":
        kk = _k(kl)
        return (lambda vin, vo: _i_nmos(kk, vtl, vdd - vo, vdd - vo, lam_l), i_drv,
                lambda vin, vo: "corte" if vdd - vo <= vtl else "saturación")
    kk = _k(kp)
    return (lambda vin, vo: _i_nmos(kk, vtp, vdd - vin, vdd - vo, lam_l), i_drv,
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


def _kp_de_proceso(mu: str, cox: str | None, tox: str | None, eps_ox: str | None,
                   w: str, l: str, que: str) -> Decimal:
    """``K_p = μ·C_ox·W/L`` con ``C_ox = ε_ox/t_ox`` si no se da ``C_ox`` (con su unidad: cm²/Vs, F/cm, nm…)."""
    from academic_core.domain.circuits.circuits.semiconductores import _leer
    if cox is None:
        if tox is None or eps_ox is None:
            raise EntradaInvalida(f"{que}: falta C_ox (o t_ox y ε_ox)")
        Cox = _leer(eps_ox, "permitividad", "ε_ox") / _leer(tox, "longitud", "t_ox")
    else:
        Cox = _leer(cox, "capacidad_area", "C_ox")
    MU, W, L = _leer(mu, "movilidad", "μ"), _leer(w, "longitud", "W"), _leer(l, "longitud", "L")
    if min(Cox, MU, W, L) <= 0:
        raise EntradaInvalida(f"{que}: μ, C_ox, W y L deben ser > 0")
    return MU * Cox * W / L


def calc_inversor_mos(carga: str, vdd: str, kn: str | None, vtn: str, rl: str | None = None,
                      kl: str | None = None, vtl: str | None = None, kp: str | None = None,
                      vtp: str | None = None, puntos: int = 11, *, lam_n: str = "0",
                      lam_l: str = "0", mu_n: str | None = None, mu_p: str | None = None,
                      cox: str | None = None, tox: str | None = None, eps_ox: str | None = None,
                      wn: str | None = None, ln: str | None = None, wp: str | None = None,
                      lp: str | None = None):
    """Puntos notables de la curva de transferencia y márgenes de ruido.

    ``lam_n``/``lam_l`` (1/V): modulación de canal del excitador y del transistor de carga
    (``i_D·(1 + λ·v_DS)``, la de SPICE nivel 1). En vez de ``kn``/``kp`` pueden darse los
    datos de proceso del enunciado (``mu_n``/``mu_p``, ``cox`` o ``tox`` y ``eps_ox``,
    ``wn``/``ln``, ``wp``/``lp``): el motor calcula ``K = μ·C_ox·W/L``.
    """
    calc = CALC["CI-CALC-inversor-mos"]
    tipo = carga.strip().lower()
    if tipo not in _CARGAS:
        raise EntradaInvalida("carga: resistiva, saturada o cmos")
    VDD = _q(vdd, "V", "VDD")
    if kn is None:
        if mu_n is None or wn is None or ln is None:
            raise EntradaInvalida("falta Kn (o μn, C_ox, Wn y Ln)")
        with con_precision():
            kn = str(_kp_de_proceso(mu_n, cox, tox, eps_ox, wn, ln, "Kn"))
    if kp is None and tipo == "cmos" and mu_p is not None:
        if wp is None or lp is None:
            raise EntradaInvalida("falta Kp (o μp, C_ox, Wp y Lp)")
        with con_precision():
            kp = str(_kp_de_proceso(mu_p, cox, tox, eps_ox, wp, lp, "Kp"))
    LAMN, LAML = _num(lam_n, "λn"), _num(lam_l, "λ de la carga")
    if LAMN < 0 or LAML < 0:
        raise EntradaInvalida("λ ≥ 0")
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
        Kp, Vtp = _kp(kp, "Kp"), abs(_q(vtp, "V", "Vtp"))   # se acepta con el signo del PMOS
        if Vtp <= 0 or Vtp >= VDD:
            raise EntradaInvalida("0 < Vtp < VDD")
        if VDD <= Vtn + Vtp:
            raise EntradaInvalida("VDD ≤ Vtn + Vtp: nunca conducen a la vez y no hay zona de transición")
    if puntos < 3:
        raise EntradaInvalida("al menos 3 puntos de la curva")
    tr = Traza()
    with con_precision():
        i_c, i_d, reg_c = _modelo(tipo, VDD, Kn, Vtn, RL, Kl, Vtl, Kp, Vtp, LAMN, LAML)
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
        g_vm = g(vm)
        # aproximación lineal a tramos de la curva (la de muchos cursos): recta por V_M con la
        # pendiente de V_M hasta cortar V_OH y V_OL
        vil_lin = vih_lin = nml_lin = nmh_lin = None
        if g_vm > 1 and g_vm < Decimal("1e8"):
            vil_lin = vm - (voh - vm) / g_vm
            vih_lin = vm + (vm - vol) / g_vm
            nml_lin, nmh_lin = vil_lin - vol, voh - vih_lin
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
    ok, det = _comprueba(tipo, VDD, Kn, Vtn, RL, Kl, Vtl, Kp, Vtp, vo_de, voh, vol, vm, vil, vih,
                         LAMN, LAML)
    return _res(calc, "i_carga(v_o) = i_excitador(v_i, v_o)",
                {"carga": tipo, "VOH": voh, "VOL": vol, "VM": vm, "VIL": vil, "VIH": vih,
                 "NML": nml, "NMH": nmh, "ganancia_max": g_max, "ganancia_vm": g_vm,
                 "VIL_lineal": vil_lin, "VIH_lineal": vih_lin, "NML_lineal": nml_lin,
                 "NMH_lineal": nmh_lin,
                 "Kn": Kn, "Kp": Kp, "v_ganancia_max": v_pico,
                 "regenera": g_max > 1,
                 # con λ = 0 la transición del CMOS es vertical: la ganancia es infinita y el
                 # número grande es solo el tope de la derivada por diferencias finitas
                 "ganancia_infinita": g_max > Decimal("1e8"),
                 # exactamente en V_M con λ = 0 ambos transistores saturan y hay una meseta de
                 # soluciones: v_o no es única (se devuelve la menor)
                 "vo_indeterminada_en_vm": g_max > Decimal("1e8"), "regiones": regiones, "curva": curva},
                f"{tipo}, VDD={vdd}, Kn={kn}, Vtn={vtn}", tr, ok, det, "V",
                hipotesis=("nivel 1", "λ = 0" if LAMN == 0 and LAML == 0 else
                           f"λn = {LAMN}, λ carga = {LAML} (1/V)", "sin efecto cuerpo"))


def _kp(txt, que: str) -> Decimal:
    v = _kfac(txt, que)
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


def _comprueba(tipo, VDD, Kn, Vtn, RL, Kl, Vtl, Kp, Vtp, vo_de, voh, vol, vm, vil, vih,
               lam_n=Decimal(0), lam_l=Decimal(0)):
    """Formas cerradas y barrido DC del motor de producción."""
    tol_cf = Decimal("1e-12")
    ok = True
    partes = []
    con_lambda = lam_n != 0 or lam_l != 0
    with con_precision():
        k = _k(Kn)
        if con_lambda:
            # con λ no hay forma cerrada de V_M/V_IL/V_IH: queda el balance de corrientes con
            # una expresión escrita aparte (saturación de los dos en V_M) y el barrido del motor
            if tipo == "cmos":
                i_n = _k(Kn) * (vm - Vtn) ** 2 * (1 + lam_n * vm)
                i_p = _k(Kp) * (VDD - vm - Vtp) ** 2 * (1 + lam_l * (VDD - vm))
                bien = vm - Vtn <= vm and abs(i_n - i_p) <= Decimal("1e-9") * max(i_n, i_p)
                ok = ok and bien
                partes.append("balance de saturación en V_M" + ("✓" if bien else "✗"))
            else:
                partes.append("con λ ≠ 0 no hay forma cerrada: solo el barrido del motor")
        elif tipo == "resistiva":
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
    barrido_ok, n_ok, n_tot = _barrido_motor(tipo, VDD, Kn, Vtn, RL, Kl, Vtl, Kp, Vtp, vo_de, vm, vil, vih,
                                             lam_n, lam_l)
    ok = ok and barrido_ok
    partes.append(f"barrido DC del motor: {n_ok}/{n_tot} puntos")
    return ok, ("; ".join(partes) if ok else "DIFIERE: " + "; ".join(partes))


def _barrido_motor(tipo, VDD, Kn, Vtn, RL, Kl, Vtl, Kp, Vtp, vo_de, vm, vil, vih,
                   lam_n=Decimal(0), lam_l=Decimal(0)):
    from academic_core.domain.circuits.mna.nonlinear import (
        NonlinearStatus, solve_nonlinear_dc,
    )
    kp_unit = lambda v: Quantity(v, Unit("A/V2", "A", "", _KP_DIM, Decimal(1)))
    lam_q = lambda v: Quantity(v, Unit("1/V", "V", "", _LAM_DIM, Decimal(1)))
    cero_g = Quantity(Decimal(0), Unit("1", "1", "", _DIMLESS, Decimal(1)))
    V = lambda v: Quantity(v, parse_unit("V"))

    def mos(ref, d, g, s, b, pol, kpv, vt, lam=Decimal(0)):
        return Component(ref, "M", None, {"D": d, "G": g, "S": s, "B": b}, parameters={
            "polarity": pol, "Kp": kp_unit(kpv), "Vto": V(vt), "Lambda": lam_q(lam),
            "Phi": V(Decimal("0.6")), "Gamma": cero_g})

    i_c, i_d, _ = _modelo(tipo, VDD, Kn, Vtn, RL, Kl, Vtl, Kp, Vtp, lam_n, lam_l)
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
        c.add(mos("M1", "out", "in", "0", "0", "NMOS", Kn, Vtn, lam_n))
        if tipo == "resistiva":
            c.add(Component("R1", "R", Quantity(RL, parse_unit("ohm")), {"1": "vdd", "2": "out"}))
        elif tipo == "saturada":
            c.add(mos("M2", "vdd", "vdd", "out", "0", "NMOS", Kl, Vtl, lam_l))
        else:
            c.add(mos("M2", "out", "in", "vdd", "vdd", "PMOS", Kp, Vtp, lam_l))
        # El Newton de producción arranca en cero y no tiene homotopía gmin: con los dos
        # transistores cortados el nodo de salida quedaría sin conductancia (Jacobiano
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


registra(Calculadora(
    "CI-CALC-inversor-cmos-vm", "dispositivos", "Inversor CMOS: relación Wp/Wn para una V_M dada",
    (("VDD", "V"), ("VM", "V"), ("Vtn", "V"), ("Vtp", "V"), ("mu_n", "cm2/Vs"), ("mu_p", "cm2/Vs"),
     ("lam_n", "1/V"), ("lam_p", "1/V"), ("Ln", "m"), ("Lp", "m")),
    ("Wp_Wn",),
    "en V_M los dos saturan: Kn(V_M−Vtn)²(1+λn·V_M) = Kp(VDD−V_M−|Vtp|)²(1+λp(VDD−V_M))",
    "Vtn < V_M < VDD − |Vtp|; nivel 1, sin efecto cuerpo",
    "la curva de transferencia del inversor con esa relación (calc_inversor_mos) devuelve V_M", "DE"))


def calc_inversor_cmos_vm(vdd: str, vm: str, vtn: str, vtp: str, mu_n: str, mu_p: str, *,
                          lam_n: str = "0", lam_p: str = "0", ln: str | None = None,
                          lp: str | None = None):
    """Relación de anchos ``Wp/Wn`` que pone la tensión de conmutación en ``vm``.

    ``vtp`` es el módulo de la tensión umbral del PMOS (se acepta con signo). Con ``ln``/``lp``
    distintos entra su cociente; sin ellos se toman iguales.
    """
    from academic_core.domain.circuits.circuits.semiconductores import _leer
    calc = CALC["CI-CALC-inversor-cmos-vm"]
    VDD, VM = _q(vdd, "V", "VDD"), _q(vm, "V", "VM")
    Vtn, Vtp = _q(vtn, "V", "Vtn"), abs(_q(vtp, "V", "Vtp"))
    MUN, MUP = _leer(mu_n, "movilidad", "μn"), _leer(mu_p, "movilidad", "μp")
    LAMN, LAMP = _num(lam_n, "λn"), _num(lam_p, "λp")
    # sin L se toman iguales (solo cuenta su cociente); con una sola, vale para los dos
    LN = _leer(ln if ln is not None else (lp or "1 m"), "longitud", "Ln")
    LP = _leer(lp, "longitud", "Lp") if lp is not None else LN
    if not (Vtn < VM < VDD - Vtp):
        raise EntradaInvalida("hace falta Vtn < V_M < VDD − |Vtp| (si no, un transistor corta en V_M)")
    if min(MUN, MUP, LN, LP) <= 0 or LAMN < 0 or LAMP < 0:
        raise EntradaInvalida("μ, L > 0 y λ ≥ 0")
    tr = Traza()
    with con_precision():
        num = (VM - Vtn) ** 2 * (1 + LAMN * VM)
        den = (VDD - VM - Vtp) ** 2 * (1 + LAMP * (VDD - VM))
        rel = (MUN / MUP) * (LP / LN) * num / den
        tr.anade("balance", "en V_M = v_i = v_o los dos transistores saturan; se igualan sus corrientes",
                 despues=f"Wp/Wn = (μn/μp)(Lp/Ln)·{num}/{den} = {rel}",
                 motivo="V_M es el punto de la curva donde la salida iguala a la entrada")
    # segundo camino: la curva de transferencia con esa relación (Wn = Ln arbitrario: V_M solo
    # depende del cociente) da la V_M pedida
    try:
        inv = calc_inversor_mos("cmos", f"{VDD} V", None, f"{Vtn} V", vtp=f"{Vtp} V",
                                lam_n=str(LAMN), lam_l=str(LAMP), mu_n=f"{MUN} m2/Vs",
                                mu_p=f"{MUP} m2/Vs", cox="1 F/m2", wn=f"{LN} m", ln=f"{LN} m",
                                wp=f"{rel * LN} m", lp=f"{LP} m")
        vm_curva = inv.valor["VM"]
        ok = abs(vm_curva - VM) <= Decimal("1e-9") * VDD and inv.sello.veredicto == VERIFICADO_TXT
        det = f"V_M de la curva con Wp/Wn = {rel}: {vm_curva} V (pedida {VM} V)"
    except EntradaInvalida as exc:
        ok, det = False, f"la curva no se pudo calcular: {exc}"
    return _res(calc, "Wp/Wn = (μn/μp)(Lp/Ln)(V_M−Vtn)²(1+λn·V_M) / [(VDD−V_M−|Vtp|)²(1+λp(VDD−V_M))]",
                {"Wp_Wn": rel}, f"VDD={vdd}, VM={vm}, Vtn={vtn}, Vtp={vtp}", tr, ok,
                det if ok else "DIFIERE: " + det, "",
                hipotesis=("nivel 1", "sin efecto cuerpo", "los dos saturados en V_M"))


VERIFICADO_TXT = "verificado"


registra(Calculadora(
    "CI-CALC-inversor-cmos-tp", "dispositivos", "Inversor CMOS: anchos para un retardo medio dado",
    (("VDD", "V"), ("CL", "F"), ("tp", "s"), ("Wp_Wn", "1"), ("Vtn", "V"), ("Vtp", "V"),
     ("mu_n", "cm2/Vs"), ("mu_p", "cm2/Vs"), ("Cox", "F/m2"), ("Ln", "m"), ("Lp", "m")),
    ("Wn", "Wp", "tPHL", "tPLH"),
    "t_PHL = C_L·(VDD/2)/I_Dsat,n con I_Dsat = ½(W/L)μC_ox(VDD−V_T)²; t_p = (t_PHL + t_PLH)/2",
    "corriente de saturación constante durante media excursión; λ = 0; sin capacidades propias",
    "t_PHL y t_PLH recalculados como carga/corriente con los anchos hallados", "DE"))


def calc_inversor_cmos_tp(vdd: str, cl: str, tp: str, wp_wn: str, vtn: str, vtp: str,
                          mu_n: str, mu_p: str, *, cox: str | None = None,
                          tox: str | None = None, eps_ox: str | None = None,
                          ln: str = "1 um", lp: str | None = None):
    """``Wn`` y ``Wp`` (con su relación ``wp_wn`` fija) para que ``t_p`` sea el pedido."""
    from academic_core.domain.circuits.circuits.semiconductores import _leer
    calc = CALC["CI-CALC-inversor-cmos-tp"]
    VDD, CL, TP = _q(vdd, "V", "VDD"), _q(cl, "F", "CL"), _q(tp, "s", "tp")
    REL = _num(wp_wn, "Wp/Wn")
    Vtn, Vtp = _q(vtn, "V", "Vtn"), abs(_q(vtp, "V", "Vtp"))
    MUN, MUP = _leer(mu_n, "movilidad", "μn"), _leer(mu_p, "movilidad", "μp")
    if cox is not None:
        COX = _leer(cox, "capacidad_area", "C_ox")
    elif tox is not None and eps_ox is not None:
        COX = _leer(eps_ox, "permitividad", "ε_ox") / _leer(tox, "longitud", "t_ox")
    else:
        raise EntradaInvalida("falta C_ox (o t_ox y ε_ox)")
    LN = _leer(ln, "longitud", "Ln")
    LP = _leer(lp, "longitud", "Lp") if lp is not None else LN
    if min(VDD, CL, TP, REL, MUN, MUP, COX, LN, LP) <= 0 or not (0 < Vtn < VDD and Vtp < VDD):
        raise EntradaInvalida("magnitudes > 0 y 0 < V_T < VDD")
    tr = Traza()
    with con_precision():
        # t_PHL·Wn = CL·VDD·Ln/(μn·Cox·(VDD−Vtn)²); t_PLH·Wp = ídem con p
        a_n = CL * VDD * LN / (MUN * COX * (VDD - Vtn) ** 2)
        a_p = CL * VDD * LP / (MUP * COX * (VDD - Vtp) ** 2)
        wn = (a_n + a_p / REL) / (2 * TP)
        wp = REL * wn
        tphl, tplh = a_n / wn, a_p / wp
        tr.anade("retardo", "t_p = ½[C_L·VDD/((Wn/Ln)μnC_ox(VDD−Vtn)²) + C_L·VDD/((Wp/Lp)μpC_ox(VDD−|Vtp|)²)]",
                 despues=f"Wn = {wn} m, Wp = {wp} m", motivo="con Wp = (Wp/Wn)·Wn queda una sola incógnita")
    # segundo camino: cada retardo como carga C_L·VDD/2 entre la corriente de saturación
    i_n = MUN * COX * (wn / LN) * (VDD - Vtn) ** 2 / 2
    i_p = MUP * COX * (wp / LP) * (VDD - Vtp) ** 2 / 2
    tp2 = (CL * VDD / 2 / i_n + CL * VDD / 2 / i_p) / 2
    ok = abs(tp2 - TP) <= Decimal("1e-20") + Decimal("1e-12") * TP
    det = f"Q/I: t_p = (C_L·VDD/2)/I_Dsat de cada uno = {tp2} s (pedido {TP} s)"
    return _res(calc, "t_PHL = C_L·VDD·L/(μ·C_ox·W·(VDD−V_T)²)",
                {"Wn": wn, "Wp": wp, "tPHL": tphl, "tPLH": tplh},
                f"VDD={vdd}, CL={cl}, tp={tp}, Wp/Wn={wp_wn}", tr, ok, det if ok else "DIFIERE: " + det,
                "m", hipotesis=("λ = 0", "corriente de saturación durante media excursión"))


registra(Calculadora(
    "CI-CALC-inversor-energia", "dispositivos", "Inversor: energía en C_L y potencia dinámica",
    (("CL", "F"), ("VDD", "V"), ("f", "Hz")),
    ("E_almacenada", "E_ciclo", "P"),
    "E = ½C_L·VDD² en el condensador con la salida en alto; por ciclo la fuente entrega C_L·VDD²; P = f·C_L·VDD²",
    "C_L domina; excursión completa 0 ↔ VDD; sin corriente de cortocircuito ni fugas",
    "energía entregada por la fuente al cargar C_L por una resistencia cualquiera (integral numérica de VDD·i(t))", "DE"))


def calc_inversor_energia(cl: str, vdd: str, f: str | None = None):
    """Energía almacenada en ``C_L`` en alto, energía por ciclo y potencia a la frecuencia ``f``."""
    calc = CALC["CI-CALC-inversor-energia"]
    CL, VDD = _q(cl, "F", "CL"), _q(vdd, "V", "VDD")
    FR = _q(f, "Hz", "f") if f is not None else None
    if CL <= 0 or VDD <= 0 or (FR is not None and FR <= 0):
        raise EntradaInvalida("C_L, VDD y f deben ser > 0")
    tr = Traza()
    with con_precision():
        e = CL * VDD * VDD / 2
        e_ciclo = 2 * e
        p = FR * e_ciclo if FR is not None else None
        tr.anade("energia", "E = ½·C_L·VDD²; la mitad de C_L·VDD² se disipa al cargar y la otra al descargar",
                 despues=f"E = {e} J, por ciclo {e_ciclo} J" + (f", P = {p} W" if p is not None else ""),
                 motivo="en cada ciclo C_L se carga desde VDD y se descarga a masa")
        # segundo camino: carga por R = 1 kΩ, ∫VDD·i dt con i = (VDD/R)e^(−t/RC), Simpson hasta 40τ
        R = Decimal(1000)
        tau = R * CL
        n = 4000
        h = 40 * tau / n
        g = lambda t: VDD * VDD / R * (-(t / tau)).exp()  # noqa: E731
        ent = (g(Decimal(0)) + g(40 * tau) + sum((4 if i % 2 else 2) * g(h * i) for i in range(1, n))) * h / 3
        ok = abs(ent - e_ciclo) <= e_ciclo * Decimal("1e-9")
    det = f"la fuente entrega {ent} J al cargar C_L (frente a C_L·VDD² = {e_ciclo} J)"
    return _res(calc, "E = ½·C_L·VDD²; P = f·C_L·VDD²",
                {"E_almacenada": e, "E_ciclo": e_ciclo, "P": p}, f"CL={cl}, VDD={vdd}, f={f}", tr, ok,
                det if ok else "DIFIERE: " + det, "J/W", hipotesis=("excursión completa", "C_L dominante"))


__all__ = ["calc_inversor_mos", "calc_inversor_cmos_vm", "calc_inversor_cmos_tp",
           "calc_inversor_energia"]
