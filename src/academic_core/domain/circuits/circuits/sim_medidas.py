# SPDX-License-Identifier: MIT
"""CI-6 §8.5 / §8.9.4: medidas de una forma de onda (equivalente a `.meas`).

Familia «tiempo» de §8.9.4 sobre muestras `(t, y)` (Decimal), con
interpolación lineal entre muestras para los cruces:

* nivel: pico, valle, pico a pico, media, RMS verdadero, media rectificada,
  factor de cresta (pico absoluto / RMS) y de forma (RMS / media rectificada);
* flancos: `tr` (10–90 %), `tf` (90–10 %), `td` (de `t0` al 50 %), `tpd`
  (50 % de la entrada al 50 % de la salida), `tsettle` (último instante fuera
  de la banda ±2 % o ±5 % del valor final), sobreoscilación e
  infraoscilación;
* periódicas: periodo y frecuencia por los cruces de subida por el nivel
  medio (media de los periodos completos), duty (fracción del periodo por
  encima del nivel medio);
* `SR` (máx |dy/dt| entre muestras);
* energía y potencia media: `∫ v·i dt` (trapecio) con la corriente dada, o
  `∫ v²/R dt` con la resistencia dada.

Lo que no tiene sentido en la onda (sin flanco, menos de dos periodos…) no
sale: no se inventa. Las interpolaciones y la regla del trapecio tienen el
error de muestreo de siempre (O(h²)); lo dicen las pruebas.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


def _cruces(xs, ys, nivel, sentido="ambos", desde=None):
    out = []
    for i in range(1, len(ys)):
        if desde is not None and xs[i] < desde:
            continue
        a, b = ys[i - 1] - nivel, ys[i] - nivel
        if a == b or a * b > 0 or (a == 0 and i > 1):
            continue
        if b == 0 and i < len(ys) - 1 and (ys[i + 1] - nivel) * a > 0:
            continue                                   # toca y vuelve: no cruza
        sube = b > a
        if (sentido == "sube" and not sube) or (sentido == "baja" and sube):
            continue
        f = (nivel - ys[i - 1]) / (ys[i] - ys[i - 1])
        out.append(xs[i - 1] + f * (xs[i] - xs[i - 1]))
    return out


def _trapecio(xs, fs) -> Decimal:
    return sum(((xs[i] - xs[i - 1]) * (fs[i] + fs[i - 1]) / 2
                for i in range(1, len(xs))), Decimal(0))


def mide_completo(xs, ys, *, t0=None, entrada=None, banda=Decimal("0.02"),
                  corriente=None, r_carga=None) -> dict:
    """Medidas §8.9.4 de la onda `ys(xs)`. `t0`: instante del estímulo para
    `td`; `entrada`: muestras de la entrada (mismos `xs`) para `tpd`;
    `banda`: 0,02 o 0,05 para `tsettle`; `corriente` o `r_carga` para energía
    y potencia media."""
    xs = [Decimal(x) for x in xs]
    ys = [Decimal(y) for y in ys]
    n = len(ys)
    if n < 2 or len(xs) != n:
        raise EntradaInvalida("medidas: hacen falta al menos 2 muestras parejas")
    if any(xs[i] <= xs[i - 1] for i in range(1, n)):
        raise EntradaInvalida("medidas: los instantes deben crecer")
    banda = Decimal(banda)
    if not 0 < banda < 1:
        raise EntradaInvalida("medidas: la banda de asentamiento va en tanto por uno")
    T = xs[-1] - xs[0]
    pico, valle = max(ys), min(ys)
    media = _trapecio(xs, ys) / T
    rms = (_trapecio(xs, [y * y for y in ys]) / T).sqrt()
    rect = _trapecio(xs, [abs(y) for y in ys]) / T
    out: dict = {"pico": pico, "valle": valle, "pico_a_pico": pico - valle,
                 "media": media, "rms": rms, "media_rectificada": rect}
    if rms > 0:
        out["factor_cresta"] = max(abs(pico), abs(valle)) / rms
    if rect > 0:
        out["factor_forma"] = rms / rect
    out["sr"] = max(abs((ys[i] - ys[i - 1]) / (xs[i] - xs[i - 1])) for i in range(1, n))

    # flancos respecto al valor inicial y final (respuesta a un escalón)
    base, final = ys[0], ys[-1]
    amp = final - base
    if amp != 0:
        sentido = "sube" if amp > 0 else "baja"
        t10 = _cruces(xs, ys, base + amp / 10, sentido)
        t90 = _cruces(xs, ys, base + amp * 9 / 10, sentido)
        if t10 and t90 and t90[0] > t10[0]:
            out["tr"] = t90[0] - t10[0]
        t50 = _cruces(xs, ys, base + amp / 2, sentido)
        if t50:
            out["t50"] = t50[0]
            if t0 is not None:
                out["td"] = t50[0] - Decimal(t0)
        lim = abs(amp) * banda
        fuera = [xs[i] for i in range(n) if abs(ys[i] - final) > lim]
        if fuera and fuera[-1] < xs[-1]:
            k = xs.index(fuera[-1])
            # cruce interpolado del borde de la banda tras la última muestra fuera
            borde = final + (lim if ys[k] > final else -lim)
            f = (borde - ys[k]) / (ys[k + 1] - ys[k])
            out["tsettle"] = xs[k] + f * (xs[k + 1] - xs[k]) - (Decimal(t0) if t0 is not None
                                                               else xs[0])
        elif not fuera:
            out["tsettle"] = Decimal(0)
        if amp > 0:
            out["sobreoscilacion"] = max(Decimal(0), (pico - final) / amp)
            tp = xs[ys.index(pico)]
            despues = [y for x, y in zip(xs, ys) if x >= tp]
            out["infraoscilacion"] = max(Decimal(0), (final - min(despues)) / amp)
        else:
            out["sobreoscilacion"] = max(Decimal(0), (final - valle) / -amp)
            tv = xs[ys.index(valle)]
            despues = [y for x, y in zip(xs, ys) if x >= tv]
            out["infraoscilacion"] = max(Decimal(0), (max(despues) - final) / -amp)
    # tf: el primer flanco de bajada entre los niveles alto y bajo de la onda
    if pico > valle:
        hi = valle + (pico - valle) * 9 / 10
        lo = valle + (pico - valle) / 10
        b90 = _cruces(xs, ys, hi, "baja")
        if b90:
            b10 = _cruces(xs, ys, lo, "baja", desde=b90[0])
            if b10:
                out["tf"] = b10[0] - b90[0]
        # periódicas, por el nivel medio entre pico y valle
        medio = (pico + valle) / 2
        sub = _cruces(xs, ys, medio, "sube")
        baj = _cruces(xs, ys, medio, "baja")
        if len(sub) >= 2:
            periodos = [b - a for a, b in zip(sub, sub[1:])]
            per = sum(periodos, Decimal(0)) / len(periodos)
            out["periodo"] = per
            out["frecuencia"] = 1 / per
            altos = []
            for a, b in zip(sub, sub[1:]):
                caida = [t for t in baj if a < t < b]
                if caida:
                    altos.append((caida[0] - a) / (b - a))
            if altos:
                out["duty"] = sum(altos, Decimal(0)) / len(altos)
    if entrada is not None:
        ent = [Decimal(v) for v in entrada]
        if len(ent) != n:
            raise EntradaInvalida("medidas: la entrada no tiene las mismas muestras")
        a_e = ent[-1] - ent[0]
        if a_e != 0 and amp != 0:
            te = _cruces(xs, ent, ent[0] + a_e / 2, "sube" if a_e > 0 else "baja")
            ts = _cruces(xs, ys, base + amp / 2, "sube" if amp > 0 else "baja")
            if te and ts:
                out["tpd"] = ts[0] - te[0]
    if corriente is not None or r_carga is not None:
        if corriente is not None:
            ii = [Decimal(v) for v in corriente]
            if len(ii) != n:
                raise EntradaInvalida("medidas: la corriente no tiene las mismas muestras")
            p = [v * i for v, i in zip(ys, ii)]
        else:
            r = Decimal(r_carga)
            if r <= 0:
                raise EntradaInvalida("medidas: la resistencia de carga debe ser > 0")
            p = [v * v / r for v in ys]
        e = _trapecio(xs, p)
        out["energia"] = e
        out["potencia_media"] = e / T
    return out


__all__ = ["mide_completo"]
