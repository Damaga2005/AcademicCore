# SPDX-License-Identifier: MIT
"""No lineales, ruido, referencias y reguladores (CI-AN-34/35/47/48/49).

* ``calc_rectificador_precision``  AN-34: media onda, onda completa y limitador con zener.
* ``calc_log_antilog``             AN-35: logarítmico, antilogarítmico, multiplicador y deriva térmica.
* ``calc_figura_ruido``            AN-47: F, NF, T_e, R_s óptima y cascada de Friis.
* ``calc_bandgap``                 AN-48: K, V_ref y compensación de la deriva.
* ``calc_regulador``               AN-49: zener y serie con regulación de línea y de carga, peor caso.
"""

from __future__ import annotations

from decimal import Decimal
from itertools import product

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import _mnaut as M
from academic_core.domain.circuits.circuits.calc_dispositivos import K_B, Q_C, VT_300, _num, _q
from academic_core.domain.circuits.circuits.calculadoras import CALC, Calculadora, _res, registra
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, Traza, con_precision
from academic_core.domain.circuits.circuits.etapas import _cerca
from academic_core.domain.circuits.math.trig import decimal_sqrt, make_context

D0 = Decimal(0)


# ---------------------------------------------------------------------------
# AN-34: rectificadores de precisión y limitadores
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-rectificador-precision", "analogico", "Rectificador de precisión y limitador con op-amp",
    (("tipo", "media|completa|limitador"), ("R1", "ohm"), ("Rf", "ohm"), ("Vi", "lista V"), ("Vz", "V"),
     ("Vgamma", "V")),
    ("regiones", "Vo(Vi)"),
    "media onda inversora: V_o = −(R_f/R₁)·V_i para V_i < 0, 0 para V_i > 0; onda completa V_o = (R_f/R₁)|V_i|; "
    "limitador: V_o = clamp(−(R_f/R₁)V_i, ±(V_z+V_γ))",
    "op-amp ideal (sin saturación a los carriles), diodos con caída V_γ constante dentro del lazo",
    "enumeración de los estados de los diodos con el op-amp ideal ('O') en el MNA de producción y comprobación de consistencia", "AN"))

_SIGNO_FUENTE: dict = {}


def _signo_corriente_fuente() -> int:
    """Sentido en que el MNA informa la corriente de una fuente de tensión (calibrado con un circuito conocido)."""
    if "s" not in _SIGNO_FUENTE:
        c = Circuit("cal")
        M.add(c, "V", "V1", 5, {"+": "a", "-": "0"})
        M.add(c, "V", "VD", "0.7", {"+": "a", "-": "k"})
        M.add(c, "R", "R1", 1000, {"1": "k", "2": "0"})
        _, i = M.dc(c)
        _SIGNO_FUENTE["s"] = 1 if i["VD"] > 0 else -1
    return _SIGNO_FUENTE["s"]


def _resuelve_estados(construye, diodos, vgamma):
    """Prueba los 2ⁿ estados de ``diodos`` y devuelve ``(estado, v, i)`` del único consistente."""
    s = _signo_corriente_fuente()
    validos = []
    for estado in product((0, 1), repeat=len(diodos)):
        c = construye(dict(zip(diodos, estado)))
        try:
            v, i = M.dc(c)
        except Exception:
            continue
        ok = True
        for d, e in zip(diodos, estado):
            ano, cat = diodos[d]
            if e:
                if s * i[d] < -Decimal("1e-30"):
                    ok = False
            else:
                if v.get(ano, D0) - v.get(cat, D0) > vgamma + Decimal("1e-30"):
                    ok = False
        if ok:
            validos.append((dict(zip(diodos, estado)), v, i))
    return validos


def _media_onda(R1, Rf, vi, vg, estado, con_salida_flotante=False, orient=1):
    c = Circuit("mo")
    M.add(c, "V", "VI", vi, {"+": "i", "-": "0"})
    M.add(c, "R", "R1", R1, {"1": "i", "2": "n"})
    M.add(c, "R", "RF", Rf, {"1": "n", "2": "vo"})
    M.add(c, "O", "O1", 0, {"+": "0", "-": "n", "o": "oa"})
    # D1: ánodo en la salida del op-amp, cátodo en v_o; D2: ánodo en n, cátodo en la salida del op-amp
    if estado["D1"]:
        M.add(c, "V", "D1", vg, {"+": "oa", "-": "vo"})
    if estado["D2"]:
        M.add(c, "V", "D2", vg, {"+": "n", "-": "oa"})
    M.add(c, "R", "RS", Decimal("1e12"), {"1": "vo", "2": "0"})        # carga abierta (referencia de tensión de salida)
    return c


def _completa(R, vi, vg, estado):
    """Media onda inversora (x = −Vi si Vi > 0) y sumador inversor: V_o = −(Vi + 2x) → |V_i|."""
    c = Circuit("fw")
    M.add(c, "V", "VI", vi, {"+": "i", "-": "0"})
    # etapa 1: Vi → R → n1; D1 de n1 a la salida del op-amp 1; D2 de la salida a x; R de n1 a x
    M.add(c, "R", "RA", R, {"1": "i", "2": "n1"})
    M.add(c, "R", "RB", R, {"1": "n1", "2": "x"})
    M.add(c, "O", "O1", 0, {"+": "0", "-": "n1", "o": "oa"})
    if estado["D1"]:
        M.add(c, "V", "D1", vg, {"+": "x", "-": "oa"})            # conduce con V_i > 0: x = −(R_B/R_A)·V_i
    if estado["D2"]:
        M.add(c, "V", "D2", vg, {"+": "oa", "-": "n1"})           # con V_i < 0 fija n1 ≈ 0 y x = 0
    # etapa 2: sumador inversor de Vi (R) y x (R/2) hacia v_o con R_f = R
    M.add(c, "R", "RC", R, {"1": "i", "2": "n2"})
    M.add(c, "R", "RD", R / 2, {"1": "x", "2": "n2"})
    M.add(c, "R", "RE", R, {"1": "n2", "2": "vo"})
    M.add(c, "O", "O2", 0, {"+": "0", "-": "n2", "o": "vo"})
    M.add(c, "R", "RX", Decimal("1e12"), {"1": "x", "2": "0"})
    return c


def _limitador(R1, Rf, vi, vl, estado):
    c = Circuit("lim")
    M.add(c, "V", "VI", vi, {"+": "i", "-": "0"})
    M.add(c, "R", "R1", R1, {"1": "i", "2": "n"})
    M.add(c, "O", "O1", 0, {"+": "0", "-": "n", "o": "vo"})
    M.add(c, "R", "RF", Rf, {"1": "n", "2": "vo"})
    if estado["Z1"]:
        M.add(c, "V", "Z1", vl, {"+": "vo", "-": "n"})             # limita V_o − V_n = V_L por arriba
    if estado["Z2"]:
        M.add(c, "V", "Z2", vl, {"+": "n", "-": "vo"})             # limita por abajo
    return c


def calc_rectificador_precision(tipo: str, r1: str, rf: str, vi: list, vgamma: str = "0.7 V", vz: str = "5.1 V"):
    """Curva ``V_o(V_i)`` y tabla de regiones del montaje; contraste con la enumeración de estados en el MNA."""
    calc = CALC["CI-CALC-rectificador-precision"]
    tp = tipo.strip().lower()
    if tp not in ("media", "completa", "limitador"):
        raise EntradaInvalida("tipo: media, completa o limitador")
    R1, Rf, Vg, Vz = _q(r1, "ohm", "R1"), _q(rf, "ohm", "Rf"), _q(vgamma, "V", "Vgamma"), _q(vz, "V", "Vz")
    if min(R1, Rf, Vz) <= 0 or Vg < 0:
        raise EntradaInvalida("R1, Rf, Vz > 0 y Vγ ≥ 0")
    puntos = [_num(str(x), "Vi") for x in vi]
    if not puntos:
        raise EntradaInvalida("faltan valores de V_i")
    tr = Traza()
    with con_precision():
        k = Rf / R1
        if tp == "media":
            f = lambda x: -k * x if x < 0 else D0
            regiones = [("V_i < 0: D1 conduce, D2 cortado", "V_o = −(R_f/R₁)·V_i"), ("V_i > 0: D2 conduce, D1 cortado", "V_o = 0")]
        elif tp == "completa":
            f = lambda x: abs(x)
            regiones = [("V_i > 0: etapa 1 da x = −V_i", "V_o = V_i"), ("V_i < 0: etapa 1 da x = 0", "V_o = −V_i")]
        else:
            VL = Vz + Vg
            f = lambda x: max(-VL, min(VL, -k * x))
            lim_in = VL / k
            regiones = [(f"|V_i| < {lim_in}: zeners cortados", "V_o = −(R_f/R₁)·V_i"),
                        (f"V_i > {lim_in}: limitado abajo", f"V_o = −{VL}"), (f"V_i < −{lim_in}: limitado arriba", f"V_o = +{VL}")]
        curva = [(x, f(x)) for x in puntos]
        tr.anade("regiones", "tabla de regiones", despues="; ".join(f"{a}: {b}" for a, b in regiones),
                 motivo="con el op-amp en lazo cerrado el diodo conduce sin perder su V_γ en la salida: el umbral efectivo es 0 V")
    ok, det = True, ""
    with con_precision():
        peor = D0
        for x in puntos:
            if tp == "media":
                diodos = {"D1": ("oa", "vo"), "D2": ("n", "oa")}
                ests = _resuelve_estados(lambda e: _media_onda(R1, Rf, x, Vg, e), diodos, Vg)
            elif tp == "completa":
                diodos = {"D1": ("x", "oa"), "D2": ("oa", "n1")}
                ests = _resuelve_estados(lambda e: _completa(R1, x, Vg, e), diodos, Vg)
            else:
                VL = Vz + Vg
                diodos = {"Z1": ("vo", "n"), "Z2": ("n", "vo")}
                ests = []
                for e in ({"Z1": 0, "Z2": 0}, {"Z1": 1, "Z2": 0}, {"Z1": 0, "Z2": 1}):
                    try:
                        v, i = M.dc(_limitador(R1, Rf, x, VL, e))
                    except Exception:
                        continue
                    s = _signo_corriente_fuente()
                    valido = True
                    if e["Z1"] and s * i["Z1"] < -Decimal("1e-30"):
                        valido = False
                    if e["Z2"] and s * i["Z2"] < -Decimal("1e-30"):
                        valido = False
                    if not e["Z1"] and not e["Z2"] and abs(v["vo"] - v["n"]) > VL + Decimal("1e-30"):
                        valido = False
                    if valido:
                        ests.append((e, v, i))
            if not ests:
                ok, det = False, f"ningún estado de los diodos es consistente para V_i = {x} (la enumeración no cierra)"
                break
            vo_m = ests[0][1]["vo"]
            peor = max(peor, abs(vo_m - f(x)))
        if ok:
            ok = peor <= Decimal("1e-15")
            det = (f"enumeración de estados de los diodos con el op-amp ideal en el MNA: V_o coincide en {len(puntos)} puntos "
                   f"(desviación máx. {peor:.2e} V)") if ok else f"DIFIERE: desviación {peor:.2e} V"
    return _res(calc, "V_o = −(R_f/R₁)·V_i (región lineal)", {"curva": curva, "regiones": regiones, "ganancia": k, "tipo": tp},
                f"{tp}, R1={r1}, Rf={rf}", tr, ok, det, "V",
                hipotesis=("op-amp ideal", "diodo con V_γ constante", "carga abierta"))


# ---------------------------------------------------------------------------
# AN-35: log, antilog y multiplicador
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-log-antilog", "analogico", "Amplificador logarítmico, antilogarítmico y multiplicador",
    (("modo", "log|antilog|multiplicador"), ("Vi", "V"), ("Vx", "V"), ("Vy", "V"), ("Vref", "V"), ("R", "ohm"),
     ("Is", "A"), ("n", "1"), ("T", "K")),
    ("Vo", "Vo_aprox", "error_aprox", "deriva_T"),
    "log: V_o = −nV_T·ln(V_i/(R·I_s) + 1) ≈ −nV_T ln(V_i/(R I_s)); antilog: V_o = −R I_s(e^{V_i/(nV_T)} − 1); "
    "multiplicador: V_o = V_xV_y/V_ref",
    "diodo (o BJT) ideal de Shockley con I_s dado; V_T = kT/q; I_s(T) ∝ T³e^{−E_g/kT}",
    "inversión numérica de la ecuación de Shockley con la función de corriente de producción", "AN"))


def _is_t(Is0, T0, T, Eg=Decimal("1.12")):
    return Is0 * (T / T0) ** 3 * (-(Eg * Q_C / K_B) * (1 / T - 1 / T0)).exp()


def calc_log_antilog(modo: str, r: str, is_: str, vi: str | None = None, vx: str | None = None, vy: str | None = None,
                     vref: str = "1 V", n: str = "1", t: str = "300", dt: str = "0"):
    """Salida exacta y aproximada, y deriva térmica de los montajes logarítmicos."""
    from academic_core.domain.circuits.mna.diode import DiodeParams, shockley_current
    calc = CALC["CI-CALC-log-antilog"]
    md = modo.strip().lower()
    if md not in ("log", "antilog", "multiplicador"):
        raise EntradaInvalida("modo: log, antilog o multiplicador")
    R, Is, N = _q(r, "ohm", "R"), _q(is_, "A", "Is"), _num(n, "n")
    T, dT = _num(t, "T"), _num(dt, "dT")
    Vref = _q(vref, "V", "Vref")
    if min(R, Is, N, T, Vref) <= 0 or T + dT <= 0:
        raise EntradaInvalida("R, Is, n, T, Vref > 0 y T+ΔT > 0")
    VT = K_B * T / Q_C
    tr = Traza()
    out: dict = {}
    with con_precision():
        def log_(x, VT_, Is_):
            return -N * VT_ * (x / (R * Is_) + 1).ln()
        def anti(x, VT_, Is_):
            return -R * Is_ * ((x / (N * VT_)).exp() - 1)
        if md == "log":
            if vi is None:
                raise EntradaInvalida("falta V_i")
            Vi = _q(vi, "V", "Vi")
            if Vi <= 0:
                raise EntradaInvalida("V_i debe ser > 0 (el diodo solo admite corriente en un sentido)")
            vo = log_(Vi, VT, Is)
            vo_ap = -N * VT * (Vi / (R * Is)).ln()
            out.update({"Vo": vo, "Vo_aprox": vo_ap, "error_aprox": abs(vo - vo_ap)})
            tr.anade("log", "V_o = −nV_T ln(V_i/(R I_s) + 1)", despues=f"V_o = {vo} V (sin el +1: {vo_ap} V)",
                     motivo="el diodo en la realimentación convierte la corriente V_i/R en una tensión logarítmica")
            if dT != 0:
                T2 = T + dT
                vo2 = log_(Vi, K_B * T2 / Q_C, _is_t(Is, T, T2))
                out["deriva_T"] = vo2 - vo
                out["Vo_T2"] = vo2
        elif md == "antilog":
            if vi is None:
                raise EntradaInvalida("falta V_i")
            Vi = _q(vi, "V", "Vi")
            vo = anti(Vi, VT, Is)
            out.update({"Vo": vo, "Vo_aprox": -R * Is * (Vi / (N * VT)).exp()})
            tr.anade("antilog", "V_o = −R I_s(e^{V_i/(nV_T)} − 1)", despues=f"V_o = {vo} V",
                     motivo="la exponencial de la unión es la función inversa del logaritmo")
            if dT != 0:
                T2 = T + dT
                out["deriva_T"] = anti(Vi, K_B * T2 / Q_C, _is_t(Is, T, T2)) - vo
        else:
            if vx is None or vy is None:
                raise EntradaInvalida("faltan V_x y V_y")
            Vx, Vy = _q(vx, "V", "Vx"), _q(vy, "V", "Vy")
            if min(Vx, Vy) <= 0:
                raise EntradaInvalida("V_x y V_y deben ser > 0")
            lx, ly, lr = log_(Vx, VT, Is), log_(Vy, VT, Is), log_(Vref, VT, Is)
            # suma y antilog: V_s = −(l_x + l_y − l_ref) positiva; V_o = −R I_s(e^{V_s/(nV_T)} − 1) ≈ −V_xV_y/V_ref
            vs = -(lx + ly - lr)
            vo = anti(vs, VT, Is) * -1
            vo_ideal = Vx * Vy / Vref
            out.update({"Vo": vo, "Vo_aprox": vo_ideal, "error_aprox": abs(vo - vo_ideal)})
            tr.anade("multiplicador", "V_o = V_xV_y/V_ref", despues=f"V_o = {vo} V (ideal {vo_ideal} V)",
                     motivo="sumar logaritmos y deshacerlos con el antilog multiplica; I_s y V_T se cancelan")
            if dT != 0:
                T2 = T + dT
                VT2, Is2 = K_B * T2 / Q_C, _is_t(Is, T, T2)
                lx2, ly2, lr2 = log_(Vx, VT2, Is2), log_(Vy, VT2, Is2), log_(Vref, VT2, Is2)
                vo2 = -anti(-(lx2 + ly2 - lr2), VT2, Is2)
                out["deriva_T"] = vo2 - vo
                out["Vo_T2"] = vo2
    # segundo camino: resolver la ecuación de Shockley con la función de producción (bisección)
    ok, det = True, ""
    with con_precision():
        ctx = make_context(10)
        p = DiodeParams(Is, N, VT)
        def vd_de(I):
            lo, hi = D0, Decimal("2")
            for _ in range(200):
                mid = (lo + hi) / 2
                if shockley_current(mid, p, ctx) < I:
                    lo = mid
                else:
                    hi = mid
            return (lo + hi) / 2
        if md == "log":
            vd = vd_de(Vi / R)
            ok = _cerca(-vd, out["Vo"], Decimal("1e-20"))
            det = f"V_d resuelta con shockley_current de producción: V_o = {-vd} V"
        elif md == "antilog":
            I = Is * ((Vi / (N * VT)).exp() - 1)
            ok = _cerca(-R * I, out["Vo"], Decimal("1e-20"))
            det = "corriente de Shockley × R coincide"
        else:
            # cada logaritmo por la ecuación inversa de producción; el antilog por shockley_current
            vlx, vly, vlr = -vd_de(Vx / R), -vd_de(Vy / R), -vd_de(Vref / R)
            vs = -(vlx + vly - vlr)
            I = shockley_current(vs, p, ctx)
            vo_m = R * I
            ok = _cerca(vo_m, out["Vo"], Decimal("1e-20"))
            det = f"cadena log–suma–antilog con shockley_current: V_o = {vo_m} V"
            if abs(out["Vo"] - vo_ideal) / vo_ideal > Decimal("0.02"):
                ok = False
                det = "FUERA DE RANGO: la aproximación V_xV_y/V_ref no vale (corrientes comparables con I_s); " + det
    return _res(calc, "V_o = −nV_T ln(V_i/(R I_s))", out, f"{md}", tr, ok, det, "V",
                hipotesis=("Shockley ideal", "I_s(T) ∝ T³e^{−E_g/kT}"))


# ---------------------------------------------------------------------------
# AN-47: figura de ruido
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-figura-ruido", "analogico", "Figura de ruido de una etapa y cascada (Friis)",
    (("en", "V/√Hz"), ("in", "A/√Hz"), ("Rs", "ohm"), ("T", "K"), ("etapas", "lista (F, G)")),
    ("F", "NF", "Te", "Rs_opt", "F_min", "F_cascada"),
    "F = 1 + (e_n² + i_n²R_s²)/(4kTR_s); R_s,opt = e_n/i_n; F_min = 1 + e_ni_n/(2kT); "
    "Friis F = F₁ + (F₂−1)/G₁ + (F₃−1)/(G₁G₂) + …; T_e = T₀(F−1)",
    "ruido blanco no correlacionado; T₀ = 290 K para NF; potencias disponibles",
    "propagación de potencias de ruido etapa a etapa (P_sal = G·P_ent + (F−1)kT₀BG) y SNR_ent/SNR_sal", "AN"))


def calc_figura_ruido(en: str | None = None, in_: str | None = None, rs: str | None = None, t: str = "290",
                      etapas: list | None = None, t0: str = "290"):
    """``F`` y ``NF`` de un amplificador por sus fuentes de ruido y/o de una cascada por Friis."""
    calc = CALC["CI-CALC-figura-ruido"]
    T, T0 = _num(t, "T"), _num(t0, "T0")
    if min(T, T0) <= 0:
        raise EntradaInvalida("T y T0 deben ser > 0")
    tr = Traza()
    out: dict = {}
    ok, partes = True, []
    with con_precision():
        if en is not None:
            En = _num(en.replace("V/√Hz", "").strip(), "en")
            In = _num(in_.replace("A/√Hz", "").strip(), "in") if in_ is not None else None
            if In is None or rs is None:
                raise EntradaInvalida("faltan in y Rs")
            Rs = _q(rs, "ohm", "Rs")
            if min(En, In, Rs) <= 0:
                raise EntradaInvalida("en, in y Rs deben ser > 0")
            F = 1 + (En * En + In * In * Rs * Rs) / (4 * K_B * T * Rs)
            rs_opt = En / In
            fmin = 1 + En * In / (2 * K_B * T)
            out.update({"F": F, "NF": 10 * F.log10(), "Te": T0 * (F - 1), "Rs_opt": rs_opt, "F_min": fmin,
                        "NF_min": 10 * fmin.log10()})
            tr.anade("F", "F = 1 + (e_n² + i_n²R_s²)/(4kTR_s)", despues=f"F = {F}, NF = {out['NF']} dB, R_s,opt = {rs_opt} Ω",
                     motivo="el amplificador añade su ruido de tensión y el de corriente convertido por la R_s de la fuente")
            # segundo camino: barrido de R_s alrededor del óptimo: el mínimo numérico
            f = lambda x: 1 + (En * En + In * In * x * x) / (4 * K_B * T * x)
            a, b = rs_opt / 10, rs_opt * 10
            gr = (decimal_sqrt(Decimal(5)) - 1) / 2
            for _ in range(200):
                c1, c2 = b - gr * (b - a), a + gr * (b - a)
                if f(c1) < f(c2):
                    b = c2
                else:
                    a = c1
            xm = (a + b) / 2
            ok = ok and _cerca(xm, rs_opt, Decimal("1e-15")) and _cerca(f(xm), fmin, Decimal("1e-20"))
            partes.append("el mínimo numérico de F(R_s) cae en e_n/i_n con valor 1 + e_ni_n/2kT")
        if etapas is not None:
            if not etapas:
                raise EntradaInvalida("faltan etapas")
            Fs, Gs = [], []
            for e in etapas:
                if len(e) != 2:
                    raise EntradaInvalida("cada etapa es (F lineal, G lineal)")
                Fi, Gi = _num(str(e[0]), "F"), _num(str(e[1]), "G")
                if Fi < 1 or Gi <= 0:
                    raise EntradaInvalida("F ≥ 1 y G > 0 (en lineal, no en dB)")
                Fs.append(Fi); Gs.append(Gi)
            Ftot, acc = Fs[0], Gs[0]
            for Fi, Gi in zip(Fs[1:], Gs[1:]):
                Ftot += (Fi - 1) / acc
                acc *= Gi
            out.update({"F_cascada": Ftot, "NF_cascada": 10 * Ftot.log10(), "Te_cascada": T0 * (Ftot - 1), "G_total": acc})
            tr.anade("friis", "F = F₁ + (F₂−1)/G₁ + …", despues=f"F = {Ftot} ({out['NF_cascada']} dB), T_e = {out['Te_cascada']} K",
                     motivo="el ruido de cada etapa se refiere a la entrada dividiendo por la ganancia que la precede")
            # segundo camino: propagación de potencias de ruido y SNR (B = 1 Hz, P_s arbitraria)
            B, Ps = Decimal(1), Decimal("1e-12")
            n_in = K_B * T0 * B
            N = n_in
            Gp = Decimal(1)
            for Fi, Gi in zip(Fs, Gs):
                N = Gi * N + (Fi - 1) * K_B * T0 * B * Gi
                Gp *= Gi
            snr_in = Ps / n_in
            snr_out = Ps * Gp / N
            F_snr = snr_in / snr_out
            ok = ok and _cerca(F_snr, Ftot, Decimal("1e-25"))
            partes.append(f"propagación de potencias de ruido: SNR_ent/SNR_sal = {F_snr}")
            # el primer amplificador domina si su ganancia es alta
            if len(Fs) > 1 and Gs[0] >= 10:
                out["domina_primera_etapa"] = (Ftot - Fs[0]) < (Fs[0] - 1)
        if not out:
            raise EntradaInvalida("da (en, in, Rs) y/o etapas")
    det = "; ".join(partes) if partes else "fórmulas directas"
    return _res(calc, "F = 1 + (e_n² + i_n²R_s²)/(4kTR_s) | Friis", out, "ruido", tr, ok, det, "dB",
                hipotesis=("ruido blanco no correlacionado", "T₀ = 290 K"))


# ---------------------------------------------------------------------------
# AN-48: bandgap
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-bandgap", "analogico", "Referencia de banda prohibida: K, V_ref y compensación de la deriva",
    (("VBE", "V"), ("dVBEdT", "V/K"), ("T0", "K"), ("N", "1"), ("R2_R1", "1"), ("Eg", "eV"), ("XTI", "1")),
    ("K", "Vref", "TC", "K_opt", "R2_R1_opt", "dVBEdT_fisico"),
    "V_ref = V_BE + K·V_T con K = (R₂/R₁)·ln N; la deriva se anula si K·k/q = −dV_BE/dT ⇒ K = 2 mV/0,0862 mV = 23,2",
    "V_BE lineal en T con pendiente dada (−2 mV/K por defecto); la curvatura no se compensa",
    "V_BE(T) por la ecuación de Shockley con I_s(T) y V_ref(T) numérica (derivada y excursión en el intervalo)", "AN"))


def calc_bandgap(vbe: str = "0.65 V", dvbe_dt: str = "-2 mV", t0: str = "300", n: str | None = None,
                 r2_r1: str | None = None, eg: str = "1.12", xti: str = "3", ic: str = "10 uA", is0: str = "1e-15 A",
                 t_min: str = "-40", t_max: str = "125"):
    """K, V_ref y su coeficiente de temperatura; K óptimo para anular la deriva y comprobación con la física."""
    calc = CALC["CI-CALC-bandgap"]
    VBE = _q(vbe, "V", "VBE")
    DV = _q(dvbe_dt.replace("/K", ""), "V", "dVBE/dT")
    T0 = _num(t0, "T0")
    Eg, XTI = _num(eg, "Eg"), _num(xti, "XTI")
    Ic, Is0 = _q(ic, "A", "Ic"), _q(is0, "A", "Is0")
    if VBE <= 0 or T0 <= 0 or DV >= 0 or min(Eg, Ic, Is0) <= 0:
        raise EntradaInvalida("V_BE, T0 > 0 y dV_BE/dT < 0")
    tr = Traza()
    out: dict = {}
    with con_precision():
        VT0 = K_B * T0 / Q_C
        k_q = K_B / Q_C                                      # 0,0862 mV/K
        Kopt = -DV / k_q
        Vref_opt = VBE + Kopt * VT0
        out.update({"K_opt": Kopt, "Vref_opt": Vref_opt, "k_q_mV_K": k_q * 1000})
        tr.anade("opt", "K·k/q = −dV_BE/dT", despues=f"K = {Kopt}, V_ref = V_BE + K V_T = {Vref_opt} V",
                 motivo="la deriva negativa de V_BE se cancela con la deriva positiva (PTAT) de K·V_T")
        K = None
        if n is not None and r2_r1 is not None:
            Nn, rr = _num(n, "N"), _num(r2_r1, "R2/R1")
            if Nn <= 1 or rr <= 0:
                raise EntradaInvalida("N > 1 y R2/R1 > 0")
            K = rr * Nn.ln()
            out.update({"K": K, "Vref": VBE + K * VT0, "TC": DV + K * k_q})
            tr.anade("K", "K = (R₂/R₁)·ln N", despues=f"K = {K}, V_ref = {out['Vref']} V, dV_ref/dT = {out['TC']} V/K",
                     motivo="el cociente de áreas y la relación de resistencias fijan la pendiente PTAT")
        if n is not None and r2_r1 is None:
            Nn = _num(n, "N")
            if Nn <= 1:
                raise EntradaInvalida("N > 1")
            out["R2_R1_opt"] = Kopt / Nn.ln()
            tr.anade("diseño", "R₂/R₁ = K_opt/ln N", despues=f"R₂/R₁ = {out['R2_R1_opt']} para N = {Nn}",
                     motivo="con el cociente de áreas elegido, la relación de resistencias da la compensación")
    # segundo camino: V_BE(T) de Shockley y V_ref(T) numérica
    ok, det = True, ""
    with con_precision():
        def vbe_t(T):
            Is = Is0 * (T / T0) ** XTI * (-(Eg * Q_C / K_B) * (1 / T - 1 / T0)).exp()
            return (K_B * T / Q_C) * (Ic / Is + 1).ln()
        h = Decimal("0.01")
        dv_fis = (vbe_t(T0 + h) - vbe_t(T0 - h)) / (2 * h)
        out["dVBEdT_fisico"] = dv_fis
        out["VBE_fisico_T0"] = vbe_t(T0)
        K_use = K if K is not None else Kopt
        # K óptimo con la pendiente física: anula la derivada de V_ref(T) en T0 en el modelo de Shockley
        K_fis = -dv_fis / k_q
        out["K_opt_fisico"] = K_fis
        vref_f = lambda T, kk: vbe_t(T) + kk * (K_B * T / Q_C)
        d_ref = (vref_f(T0 + h, K_fis) - vref_f(T0 - h, K_fis)) / (2 * h)
        ok = abs(d_ref) <= Decimal("1e-15")
        Tmin, Tmax = _num(t_min, "t_min") + Decimal("273.15"), _num(t_max, "t_max") + Decimal("273.15")
        ts = [Tmin + (Tmax - Tmin) * Decimal(i) / 40 for i in range(41)]
        vs_ = [vref_f(T, K_fis) for T in ts]
        exc = max(vs_) - min(vs_)
        out["excursion_fisica_mV"] = exc * 1000
        out["TC_ppm_C"] = exc / (vs_[len(vs_) // 2]) / (Tmax - Tmin) * Decimal("1e6")
        # V_ref de la compensación física en T0 (≈ banda prohibida del silicio extrapolada)
        out["Vref_fisico"] = vref_f(T0, K_fis)
        # el PTAT: ΔV_BE con dos corrientes iguales y áreas 1 y N es V_T ln N
        if n is not None:
            Nn = _num(n, "N")
            ptat = vbe_t(T0) - (K_B * T0 / Q_C) * (Ic / (Is0 * Nn * (Decimal(1)) * (T0 / T0) ** XTI) + 1).ln()
            ok = ok and _cerca(ptat, VT0 * Nn.ln(), Decimal("1e-9"))   # exacto salvo el «+1» de Shockley (I_c / I_s ~ 10¹⁰)
        det = (f"Shockley: dV_BE/dT = {dv_fis * 1000} mV/K (el spec usa {DV * 1000}); con K = {K_fis} la derivada de V_ref(T) en T₀ es {d_ref:.1e} V/K; "
               f"V_ref ≈ {out['Vref_fisico']} V; excursión en [{t_min}, {t_max}] °C = {out['excursion_fisica_mV']} mV")
        if abs(dv_fis - DV) / abs(DV) > Decimal("0.25"):
            ok = False
            det = "FUERA DE RANGO: la pendiente de V_BE dada no es compatible con la física de Shockley; " + det
    return _res(calc, "V_ref = V_BE + K V_T", out, f"VBE={vbe}", tr, ok, det, "V",
                hipotesis=("V_BE lineal en T para el diseño", "curvatura sin compensar"))


# ---------------------------------------------------------------------------
# AN-48 (cont.): compensación de la curvatura de V_BE
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-bandgap-curvatura", "analogico", "Bandgap con compensación de la curvatura de V_BE (término V_T·ln T)",
    (("Ic", "A"), ("Is0", "A"), ("T0", "K"), ("Eg", "eV"), ("XTI", "1"), ("alfa", "1"), ("t_min", "°C"), ("t_max", "°C")),
    ("K", "lambda", "Vref", "excursion_sin_mV", "excursion_con_mV", "mejora"),
    "V_BE(T) con I_C ∝ T^α: V_BE ≈ E_g − (E_g − V_BE0)·T/T₀ − (XTI − α)·V_T·ln(T/T₀); "
    "V_BE(α) − V_BE(α = 0) = α·V_T·ln(T/T₀). V_ref = V_BE(α) + K·V_T + λ·[V_BE(α) − V_BE(0)] con "
    "K = (E_g − V_BE0)/V_T0 y λ = (XTI − α)/α ⇒ V_ref = E_g (plana salvo el «+1» de Shockley)",
    "modelo de Shockley con I_s ∝ T^XTI·e^{−E_g/(kT)} (E_g constante, sin estrechamiento de la banda ni "
    "efecto Early); los dos transistores con el mismo I_s0 y la misma I_C en T₀; sumas ideales (resistencias "
    "sin deriva, op-amp ideal)",
    "ajuste por mínimos cuadrados de (K, λ) sobre V_BE(T) de Shockley en 41 temperaturas, frente a los valores "
    "cerrados", "AN"))


def calc_bandgap_curvatura(ic: str = "10 uA", is0: str = "1e-15 A", t0: str = "300", eg: str = "1.12",
                           xti: str = "3", alfa: str = "1", t_min: str = "-40", t_max: str = "125"):
    """Coeficientes ``K`` (PTAT) y ``λ`` (término ``V_T·ln T``) que compensan la deriva y la curvatura."""
    calc = CALC["CI-CALC-bandgap-curvatura"]
    Ic, Is0 = _q(ic, "A", "Ic"), _q(is0, "A", "Is0")
    T0, Eg, XTI, AL = _num(t0, "T0"), _num(eg, "Eg"), _num(xti, "XTI"), _num(alfa, "α")
    Tmin, Tmax = _num(t_min, "t_min") + Decimal("273.15"), _num(t_max, "t_max") + Decimal("273.15")
    if min(Ic, Is0, T0, Eg) <= 0 or Ic <= Is0:
        raise EntradaInvalida("I_C > I_s0 > 0, T0 > 0 y E_g > 0")
    if AL <= 0:
        raise EntradaInvalida("α > 0: la corrección necesita una corriente que dependa de T (con α = 0 no hay término)")
    if XTI < 0 or not (0 < Tmin < Tmax):
        raise EntradaInvalida("XTI ≥ 0 y 0 K < t_min < t_max")
    tr = Traza()
    with con_precision():
        is_t: dict[Decimal, Decimal] = {}
        vbe_t: dict[tuple[Decimal, Decimal], Decimal] = {}

        def is_de(T: Decimal) -> Decimal:
            valor = is_t.get(T)
            if valor is None:
                valor = Is0 * (T / T0) ** XTI * (-(Eg * Q_C / K_B) * (1 / T - 1 / T0)).exp()
                is_t[T] = valor
            return valor

        def vbe(T, a):
            clave = (T, a)
            valor = vbe_t.get(clave)
            if valor is None:
                valor = (K_B * T / Q_C) * (Ic * (T / T0) ** a / is_de(T) + 1).ln()
                vbe_t[clave] = valor
            return valor
        VT0 = K_B * T0 / Q_C
        V0 = vbe(T0, AL)
        K = (Eg - V0) / VT0
        lam = (XTI - AL) / AL
        vt = lambda T: K_B * T / Q_C
        ts = [Tmin + (Tmax - Tmin) * Decimal(i) / 40 for i in range(41)]
        # sin compensar la curvatura: el K que anula dV_ref/dT en T0 (primer orden clásico)
        h = Decimal("0.01")
        dvbe = (vbe(T0 + h, AL) - vbe(T0 - h, AL)) / (2 * h)
        K1 = -dvbe / (K_B / Q_C)
        sin = [vbe(T, AL) + K1 * vt(T) for T in ts]
        con = [vbe(T, AL) + K * vt(T) + lam * (vbe(T, AL) - vbe(T, Decimal(0))) for T in ts]
        exc_sin, exc_con = max(sin) - min(sin), max(con) - min(con)
        vref = vbe(T0, AL) + K * VT0
        tr.anade("K", "K = (E_g − V_BE0)/V_T0", despues=f"V_BE0 = {V0} V, K = {K}",
                 motivo="el término PTAT lleva V_ref a la banda prohibida extrapolada y anula la pendiente lineal")
        tr.anade("λ", "λ = (XTI − α)/α", despues=f"λ = {lam}",
                 motivo="V_BE(α) − V_BE(0) = α·V_T·ln(T/T₀) cancela el término −(XTI − α)·V_T·ln(T/T₀)")
        tr.anade("excursión", "máx − mín en [t_min, t_max]",
                 despues=f"sin compensar {exc_sin * 1000} mV; compensada {exc_con * 1000} mV",
                 motivo="la curvatura es la que queda tras la compensación de primer orden")
        # segundo camino: mínimos cuadrados de V_ref(T) = V_BE + K·V_T + λ·Δ sobre la curva de Shockley
        # (V_ref constante ⇒ regresión de −V_BE sobre [V_T, Δ, 1])
        filas = [(vt(T), vbe(T, AL) - vbe(T, Decimal(0)), Decimal(1), -vbe(T, AL)) for T in ts]
        n = 3
        M = [[sum(f[i] * f[j] for f in filas) for j in range(n)] for i in range(n)]
        b = [sum(f[i] * f[3] for f in filas) for i in range(n)]
        for c in range(n):                       # Gauss con pivote parcial
            p_ = max(range(c, n), key=lambda r: abs(M[r][c]))
            M[c], M[p_], b[c], b[p_] = M[p_], M[c], b[p_], b[c]
            for r in range(c + 1, n):
                fct = M[r][c] / M[c][c]
                M[r] = [M[r][j] - fct * M[c][j] for j in range(n)]
                b[r] -= fct * b[c]
        x = [Decimal(0)] * n
        for r in range(n - 1, -1, -1):
            x[r] = (b[r] - sum(M[r][j] * x[j] for j in range(r + 1, n))) / M[r][r]
        K_ls, lam_ls, vref_ls = x[0], x[1], -x[2]
        # la forma cerrada desprecia el «+1» de ln(I_C/I_s + 1): el resto es del orden de δ = máx I_s/I_C
        # en el intervalo (en los dos transistores); tolerancia 10·δ relativa en K y λ y 10·δ·E_g en V_ref
        def _isic(T, a):
            return is_de(T) / (Ic * (T / T0) ** a)
        delta = max(_isic(T, a) for T in (Tmin, Tmax) for a in (AL, Decimal(0)))
        tol = max(10 * delta, Decimal("1e-30"))
        ok = (_cerca(K_ls, K, tol) and _cerca(lam_ls, lam, tol)
              and abs(vref_ls - Eg) <= tol * Eg and exc_con < exc_sin)
        det = (f"mínimos cuadrados sobre 41 temperaturas: K = {K_ls}, λ = {lam_ls}, V_ref = {vref_ls} V "
               f"(tolerancia 10·δ = {tol}, δ = máx I_s/I_C)"
               + ("" if ok else " DIFIERE de los valores cerrados o no mejora la excursión"))
        out = {"K": K, "lambda": lam, "Vref": vref, "VBE0": V0, "K_primer_orden": K1,
               "excursion_sin_mV": exc_sin * 1000, "excursion_con_mV": exc_con * 1000,
               "mejora": exc_sin / exc_con if exc_con > 0 else None, "delta_Is_Ic": delta,
               "curva_sin": tuple(zip(ts, sin)), "curva_con": tuple(zip(ts, con))}
    return _res(calc, "V_ref = V_BE + K·V_T + λ·[V_BE(α) − V_BE(0)]", out, f"Ic={ic}, XTI={xti}, α={alfa}",
                tr, ok, det, "V", hipotesis=("Shockley con E_g constante", "sumas ideales", "mismo I_s0"))


# ---------------------------------------------------------------------------
# AN-49: reguladores
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-regulador", "analogico", "Regulador zener y serie: línea, carga y peor caso",
    (("tipo", "zener|serie"), ("Vin", "V"), ("Io", "A"), ("Vz", "V"), ("rz", "ohm"), ("R", "ohm"), ("Vref", "V"),
     ("R1", "ohm"), ("R2", "ohm"), ("A", "1"), ("Ro", "ohm"), ("kf", "1"), ("tol", "1")),
    ("Vo", "reg_linea", "reg_carga", "Rout", "peor_caso"),
    "zener: V_o = V_z + r_z I_z, S_línea = r_z/(R+r_z), R_out = R∥r_z; serie: V_o = (A·V_ref + k_fV_in − I_oR_o)/(1 + Aβ + R_o/(R₁+R₂)), β = R₂/(R₁+R₂)",
    "modelo lineal con parámetros constantes; el regulador serie con elemento de paso seguidor",
    "MNA de producción del modelo (E, V, R) y esquinas exhaustivas de tolerancias", "AN"))


def calc_regulador(tipo: str, vin: str, io: str, vin2: str | None = None, io2: str | None = None, vz: str | None = None,
                   rz: str = "0 ohm", r: str | None = None, vref: str | None = None, r1: str | None = None,
                   r2: str | None = None, a: str = "1e5", ro: str = "0.5 ohm", kf: str = "0.01", tol: str = "0.01"):
    """Tensión de salida, regulación de línea y de carga, resistencia de salida y peor caso de tolerancias."""
    calc = CALC["CI-CALC-regulador"]
    tp = tipo.strip().lower()
    if tp not in ("zener", "serie"):
        raise EntradaInvalida("tipo: zener o serie")
    Vin, Io = _q(vin, "V", "Vin"), _q(io, "A", "Io")
    Vin2 = _q(vin2, "V", "Vin2") if vin2 else Vin
    Io2 = _q(io2, "A", "Io2") if io2 else Io
    if Vin <= 0 or Io < 0 or Vin2 <= 0 or Io2 < 0:
        raise EntradaInvalida("Vin > 0 e Io ≥ 0")
    tr = Traza()
    out: dict = {}
    with con_precision():
        if tp == "zener":
            if vz is None or r is None:
                raise EntradaInvalida("el regulador zener necesita Vz y R")
            Vz, rz_, R = _q(vz, "V", "Vz"), _q(rz, "ohm", "rz"), _q(r, "ohm", "R")
            if min(Vz, R) <= 0 or rz_ < 0:
                raise EntradaInvalida("Vz, R > 0 y rz ≥ 0")
            def vo_f(vin_, io_):
                # Thevenin: (V_in − V_o)/R = I_z + I_o, V_o = V_z + r_zI_z
                iz = ((vin_ - Vz) / R - io_) / (1 + rz_ / R)
                if iz <= 0:
                    raise EntradaInvalida(f"el zener sale de ruptura (I_z = {iz} A): la carga pide demasiada corriente o V_in es baja")
                return Vz + rz_ * iz
            S = rz_ / (R + rz_)
            Rout = R * rz_ / (R + rz_)
            vo_f2 = vo_f
            nominal_par = {"Vz": Vz, "rz": rz_, "R": R}
        else:
            if vref is None or r1 is None or r2 is None:
                raise EntradaInvalida("el regulador serie necesita Vref, R1 y R2")
            Vref, R1, R2 = _q(vref, "V", "Vref"), _q(r1, "ohm", "R1"), _q(r2, "ohm", "R2")
            A, Ro_, Kf = _num(a, "A"), _q(ro, "ohm", "Ro"), _num(kf, "kf")
            if min(Vref, R1, R2, A, Ro_) <= 0 or Kf < 0:
                raise EntradaInvalida("Vref, R1, R2, A, Ro > 0 y kf ≥ 0")
            beta = R2 / (R1 + R2)
            den = 1 + A * beta + Ro_ / (R1 + R2)
            def vo_f(vin_, io_):
                return (A * Vref + Kf * vin_ - io_ * Ro_) / den
            S = Kf / den
            Rout = Ro_ / den
            out["Vo_ideal"] = Vref * (1 + R1 / R2)
            out["ganancia_lazo"] = A * beta
            nominal_par = {"Vref": Vref, "R1": R1, "R2": R2}
        Vo = vo_f(Vin, Io)
        reg_linea = (vo_f(Vin2, Io) - Vo) / (Vin2 - Vin) if Vin2 != Vin else S
        reg_carga = (vo_f(Vin, Io2) - Vo) / (Io2 - Io) if Io2 != Io else -Rout
        out.update({"Vo": Vo, "reg_linea": S, "reg_carga": -Rout, "Rout": Rout, "reg_linea_pct": (vo_f(Vin2, Io) - Vo) / Vo * 100,
                    "reg_carga_pct": (vo_f(Vin, Io2) - Vo) / Vo * 100})
        # peor caso de tolerancia: sensibilidades (cota lineal) frente a las 2ⁿ esquinas exactas
        T = _num(tol, "tol")
        if not (0 <= T < 1):
            raise EntradaInvalida("0 ≤ tol < 1")
        claves = list(nominal_par)
        def con(par):
            if tp == "zener":
                Vz2, rz2, R2_ = par["Vz"], par["rz"], par["R"]
                iz = ((Vin - Vz2) / R2_ - Io) / (1 + rz2 / R2_)
                return Vz2 + rz2 * iz
            b2 = par["R2"] / (par["R1"] + par["R2"])
            return (A * par["Vref"] + Kf * Vin - Io * Ro_) / (1 + A * b2 + Ro_ / (par["R1"] + par["R2"]))
        esquinas = []
        for signos in product((-1, 1), repeat=len(claves)):
            par = {k: nominal_par[k] * (1 + s * T) for k, s in zip(claves, signos)}
            esquinas.append(con(par))
        peor_max, peor_min = max(esquinas), min(esquinas)
        sens = D0
        h = Decimal("1e-8")
        for k in claves:
            p1 = dict(nominal_par); p1[k] = nominal_par[k] * (1 + h)
            p0 = dict(nominal_par); p0[k] = nominal_par[k] * (1 - h)
            ck = (con(p1) - con(p0)) / (2 * h * nominal_par[k])
            sens += abs(ck * nominal_par[k] * T)
        out["peor_caso"] = {"Vo_max": peor_max, "Vo_min": peor_min, "cota_sensibilidades": sens,
                            "variacion_pct": (peor_max - peor_min) / 2 / Vo * 100}
        tr.anade("regulacion", "S_línea = ΔV_o/ΔV_in; R_out = −ΔV_o/ΔI_o", despues=f"V_o = {Vo} V, S = {S}, R_out = {Rout} Ω",
                 motivo={"zener": "el zener divide con la resistencia serie: cuanto menor r_z, mejor regula",
                         "serie": "el lazo cierra la regulación 1+Aβ veces mejor que el elemento de paso solo"}[tp])
    ok, det = True, ""
    with con_precision():
        c = Circuit("reg")
        M.add(c, "V", "VI", Vin, {"+": "in", "-": "0"})
        if tp == "zener":
            M.add(c, "R", "R1", R, {"1": "in", "2": "vo"})
            M.add(c, "V", "VZ", Vz, {"+": "z", "-": "0"})
            M.add(c, "R", "RZ", rz_ if rz_ > 0 else Decimal("1e-12"), {"1": "vo", "2": "z"})
            M.add(c, "I", "IL", Io, {"+": "0", "-": "vo"})
        else:
            M.add(c, "V", "VR", Vref, {"+": "ref", "-": "0"})
            M.add(c, "R", "RA", R1, {"1": "vo", "2": "fb"})
            M.add(c, "R", "RB", R2, {"1": "fb", "2": "0"})
            M.add(c, "E", "E1", A, {"+": "y", "-": "0"}, cp="ref", cn="fb")
            M.add(c, "E", "E2", Kf, {"+": "x", "-": "y"}, cp="in", cn="0")
            M.add(c, "R", "RO", Ro_, {"1": "x", "2": "vo"})
            M.add(c, "I", "IL", Io, {"+": "0", "-": "vo"})
        v, _ = M.dc(c)
        ok = _cerca(v["vo"], Vo, Decimal("1e-20"))
        # el peor caso exacto no puede superar la cota lineal de sensibilidades (a primer orden)
        exacta = (peor_max - peor_min) / 2
        ok = ok and exacta <= sens * (1 + Decimal("0.05")) and exacta >= sens * (1 - Decimal("0.05"))
        det = (f"MNA con la fuente controlada del lazo: V_o = {v['vo']} V; peor caso exacto ±{exacta} V frente a la cota lineal ±{sens} V")
        if not ok:
            det = "DIFIERE: " + det
    return _res(calc, "S = ΔV_o/ΔV_in; R_out", out, f"{tp}, Vin={vin}, Io={io}", tr, ok, det, "V",
                hipotesis=("modelo lineal", "tolerancias simétricas e independientes"))


__all__ = ["calc_rectificador_precision", "calc_log_antilog", "calc_figura_ruido", "calc_bandgap",
           "calc_bandgap_curvatura", "calc_regulador"]
