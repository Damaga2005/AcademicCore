# SPDX-License-Identifier: MIT
"""CI-6 §8.8: ruido de cuantización (ADC) y de fase (osciladores) en `corre("NOISE")`.

**Cuantización** (`cuantizacion`): cuantizador uniforme de `B` bits sobre un
fondo de escala `Vfs` (pico a pico), escalón `q = Vfs/2^B` y error uniforme
en `[−q/2, q/2]`: `e_rms = q/√12`. Con frecuencia de muestreo `fs` y banda
`B_w` (sobremuestreo, ruido blanco), en banda `e_rms·√(2·B_w/fs)`. La SNR
ideal de una senoide a fondo de escala es `6,02·B + 1,76 dB` (+
`10·log(fs/2B_w)`). Si se da el ruido del circuito, el total en cuadratura
y el **ENOB** `(SINAD − 1,76)/6,02` con la señal dada (o la senoide a fondo
de escala). Segundo camino: el error de un cuantizador por redondeo sobre
una rampa de `M` muestras por escalón (M par, intervalo semiabierto), en fracciones exactas, cuya media
de `e²` es exactamente `q²/12·(1 + 2/M²)` → `q²/12`; se exige esa igualdad
(contrasta el modelo de error uniforme con un cuantizador de verdad).
Hipótesis: error uniforme e incorrelado con la señal (señal activa en
muchos escalones); no vale para señales lentas o de pocos escalones.

**Fase** (`ruido_fase`): modelo de Leeson
`L(Δf) = 10·log{(F·k·T/2Ps)·[1 + (f0/(2·QL·Δf))²]·(1 + fc/Δf)}` y el
**jitter** rms integrando la banda lateral simple de `f1` a `f2`:
`σφ² = 2·∫ 10^(L/10) df`, `σt = σφ/(2π·f0)`. La integral se hace cerrada
(el integrando es un polinomio en 1/Δf) y se contrasta con Simpson en log f
con n y 2n intervalos. Es un modelo (Leeson), no una simulación del oscilador.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota

#: constante de Boltzmann (J/K, exacta desde 2019)
K_B = Decimal("1.380649E-23")
#: muestras por escalón de la rampa del segundo camino (par)
M_RAMPA = 64


def _d(x, que: str) -> Decimal:
    try:
        v = Decimal(str(x))
    except Exception:
        raise EntradaInvalida(f"{que}: no es un número") from None
    if not v.is_finite():
        raise EntradaInvalida(f"{que}: no es finito")
    return v


def _db10(x: Decimal) -> Decimal:
    return 10 * x.ln() / Decimal(10).ln()


def _cuantiza(x: Fraction) -> int:
    """Cuantizador por redondeo (la mitad, hacia arriba), escalón 1."""
    return (x + Fraction(1, 2)).__floor__()


def _error_rampa(escalones: int = 8) -> Fraction:
    """Media exacta de e² (en unidades de q²) del cuantizador sobre una rampa
    de `escalones` escalones con `M_RAMPA` muestras equiespaciadas cada uno
    (intervalo semiabierto, sin repetir bordes)."""
    m = M_RAMPA
    acc = Fraction(0)
    total = escalones * m
    for j in range(total):
        x = Fraction(j, m) - Fraction(escalones, 2)
        e = x - _cuantiza(x)
        acc += e * e
    return acc / total


def cuantizacion(bits, vfs, fs=None, banda=None, senal_rms=None,
                 ruido_circuito_rms=None) -> dict:
    with con_precision():
        if isinstance(bits, bool) or int(bits) != Decimal(str(bits)) or not 1 <= int(bits) <= 32:
            raise EntradaInvalida("cuantización: bits entero de 1 a 32")
        b = int(bits)
        v = _d(vfs, "Vfs")
        if v <= 0:
            raise EntradaInvalida("cuantización: Vfs > 0")
        q = v / Decimal(2) ** b
        e_rms = q / Decimal(12).sqrt()
        snr = Decimal("6.02") * b + Decimal("1.76")
        en_banda = e_rms
        ganancia_os = Decimal(0)
        if (fs is None) != (banda is None):
            raise EntradaInvalida("cuantización: fs y banda juntas o ninguna")
        if fs is not None:
            f_s, bw = _d(fs, "fs"), _d(banda, "banda")
            if not 0 < bw <= f_s / 2:
                raise EntradaInvalida("cuantización: 0 < banda ≤ fs/2")
            en_banda = e_rms * (2 * bw / f_s).sqrt()
            ganancia_os = _db10(f_s / (2 * bw))
        # segundo camino: la rampa exacta
        medio = _error_rampa()
        m = M_RAMPA
        esperado = Fraction(1, 12) * (1 + Fraction(2, m * m))
        if medio != esperado:
            raise InvarianteRota(f"cuantización: la rampa da {medio}·q², no {esperado}·q²")
        out = {"q": q, "e_rms": e_rms, "e_rms_banda": en_banda,
               "snr_ideal_db": snr + ganancia_os,
               "segundo_camino": f"rampa de {m} muestras por escalón: ⟨e²⟩ = "
                                 f"{float(medio):.6g}·q² (→ q²/12)",
               "hipotesis": "error uniforme e incorrelado (señal activa en muchos escalones)"}
        señal = _d(senal_rms, "señal") if senal_rms is not None else \
            v / 2 / Decimal(2).sqrt()            # senoide a fondo de escala
        total = en_banda
        if ruido_circuito_rms is not None:
            rc = _d(ruido_circuito_rms, "ruido del circuito")
            total = (en_banda * en_banda + rc * rc).sqrt()
            out["total_rms"] = total
        sinad = 20 * (señal / total).ln() / Decimal(10).ln()
        out["sinad_db"] = sinad
        out["enob"] = (sinad - Decimal("1.76")) / Decimal("6.02")
        return out


def ruido_fase(f0, ql, ps, nf_db="3", fc="0", t="290", delta_f=None,
               f1=None, f2=None) -> dict:
    with con_precision():
        F0, Q, P = _d(f0, "f0"), _d(ql, "QL"), _d(ps, "Ps")
        Fc, T = _d(fc, "fc"), _d(t, "T")
        F = Decimal(10) ** (_d(nf_db, "NF") / 10)
        if min(F0, Q, P, T) <= 0 or Fc < 0:
            raise EntradaInvalida("ruido de fase: f0, QL, Ps, T > 0 y fc ≥ 0")
        A = F * K_B * T / (2 * P)
        a = F0 / (2 * Q)

        def ele(df: Decimal) -> Decimal:
            return A * (1 + (a / df) ** 2) * (1 + Fc / df)
        out: dict = {"modelo": "Leeson", "L_dBc_Hz": []}
        for df in (delta_f or ["1e3", "1e4", "1e5", "1e6"]):
            dfd = _d(df, "Δf")
            if dfd <= 0:
                raise EntradaInvalida("ruido de fase: Δf > 0")
            out["L_dBc_Hz"].append((dfd, _db10(ele(dfd))))
        if (f1 is None) != (f2 is None):
            raise EntradaInvalida("ruido de fase: f1 y f2 juntas o ninguna")
        if f1 is not None:
            x1, x2 = _d(f1, "f1"), _d(f2, "f2")
            if not 0 < x1 < x2:
                raise EntradaInvalida("ruido de fase: 0 < f1 < f2")
            cerrada = A * ((x2 - x1) + Fc * (x2 / x1).ln() + a * a * (1 / x1 - 1 / x2)
                           + a * a * Fc / 2 * (1 / (x1 * x1) - 1 / (x2 * x2)))

            def simpson(n: int) -> Decimal:
                # en u = ln f: ∫ L(f) df = ∫ L(e^u)·e^u du
                u1, u2 = x1.ln(), x2.ln()
                h = (u2 - u1) / n
                acc = Decimal(0)
                for k in range(n + 1):
                    u = u1 + k * h
                    f = u.exp()
                    w = 1 if k in (0, n) else (4 if k % 2 else 2)
                    acc += w * ele(f) * f
                return acc * h / 3
            s1, s2 = simpson(400), simpson(800)
            if abs(s2 - cerrada) > abs(cerrada) * Decimal("1e-6") or \
                    abs(s2 - cerrada) > abs(s1 - cerrada):
                raise InvarianteRota(f"ruido de fase: Simpson ({s1}, {s2}) no converge a la "
                                     f"integral cerrada {cerrada}")
            sigma_phi = (2 * cerrada).sqrt()
            from academic_core.domain.circuits.math.trig import decimal_pi
            out.update({"integral_ssb": cerrada, "sigma_fase_rad": sigma_phi,
                        "jitter_s": sigma_phi / (2 * decimal_pi() * F0),
                        "banda": (x1, x2),
                        "segundo_camino": f"Simpson en log f: n=400 → {s1}, n=800 → {s2}"})
        return out


__all__ = ["cuantizacion", "ruido_fase", "K_B", "M_RAMPA"]
