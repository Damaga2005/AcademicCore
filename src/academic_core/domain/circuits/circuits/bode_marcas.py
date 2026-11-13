# SPDX-License-Identifier: MIT
"""CI-7 (reapertura, §8.9.1): las marcas del Bode del laboratorio.

El §8.9.1 pide en el Bode **MF/MG**, **GBW** y la **referencia de
−20 dB/déc**, además del −3 dB que ya tenía la vista. Estas marcas se sacan de
la **traza** (``BodeData``: frecuencia, dB y fase desenvuelta), no del solver
(§8.9.2: toda gráfica sale de la traza), así que valen igual para datos
simulados, analíticos o medidos.

Método (declarado): cada cruce se busca entre dos muestras consecutivas y se
**interpola linealmente en log₁₀ f** (dB y fase son casi rectas en log f entre
muestras próximas). La exactitud depende de la densidad de la rejilla: con
pocas muestras por década el cruce es aproximado. Cuando se tiene ``H(jω)``
evaluable, ``sim_ac.metricas`` refina por bisección sobre el motor; esto es lo
que la vista puede hacer con la traza sola.

* ``f_3db``: primer cruce de ``G0 − 3 dB`` (``G0`` = dB de la primera muestra).
* ``GBW = 10^(G0/20)·f_3db``: producto ganancia-ancho de banda de un paso bajo
  con polo dominante. En otra forma de respuesta el número se da pero se avisa.
* Referencia **−20 dB/déc**: ``20·log₁₀(GBW/f)``, la asíntota de un polo
  dominante; corta 0 dB en ``f = GBW``.
* ``f_unidad``: primer cruce de 0 dB.
* **MF** ``= 180° + ∠T(f_unidad)`` y **MG** ``= −|T(f_180)|dB`` con ``f_180`` el
  primer cruce de la fase desenvuelta por −180°. Solo tienen sentido para la
  **ganancia de lazo** ``T(jω)``: sin ``es_lazo`` no se calculan y se dice.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, localcontext

_PI = Decimal("3.14159265358979323846264338327950288419716939937510")
_GRADOS = Decimal(180) / _PI


@dataclass(frozen=True)
class MarcasBode:
    g0_db: object = None          # Decimal | None
    f_3db: object = None
    gbw: object = None
    f_unidad: object = None
    margen_fase: object = None    # grados
    f_180: object = None
    margen_ganancia_db: object = None
    referencia: tuple = ()        # ((f, dB), ...) de 20·log10(GBW/f)
    es_lazo: bool = False
    avisos: tuple = field(default_factory=tuple)
    metodo: str = "interpolación lineal en log10 f entre muestras de la traza"


def _log10(x: Decimal) -> Decimal:
    return x.log10()


def _interp(f_a, y_a, f_b, y_b, nivel):
    """f donde la recta (log f, y) entre a y b vale ``nivel``."""
    if y_b == y_a:
        return f_a
    t = (nivel - y_a) / (y_b - y_a)
    la, lb = _log10(f_a), _log10(f_b)
    return Decimal(10) ** (la + t * (lb - la))


def _valor_en(fs, ys, f):
    """y interpolado en log f (``f`` dentro de la rejilla)."""
    lf = _log10(f)
    for i in range(1, len(fs)):
        if fs[i - 1] <= f <= fs[i]:
            la, lb = _log10(fs[i - 1]), _log10(fs[i])
            if lb == la:
                return ys[i]
            t = (lf - la) / (lb - la)
            return ys[i - 1] + t * (ys[i] - ys[i - 1])
    return None


def _primer_cruce(fs, ys, nivel):
    for i in range(1, len(ys)):
        a, b = ys[i - 1] - nivel, ys[i] - nivel
        if a == 0:
            return fs[i - 1]
        if a * b < 0 or b == 0:
            return _interp(fs[i - 1], ys[i - 1], fs[i], ys[i], nivel)
    return None


def marcas_bode(bode, *, es_lazo: bool = False, n_referencia: int = 2) -> MarcasBode:
    """Las marcas de un ``BodeData`` (o de cualquier objeto con ``points``).

    La referencia es una recta en (log f, dB): bastan sus dos extremos
    (``n_referencia = 2``, lo que pinta la vista y lo que sale en la tabla de
    datos); más puntos solo sirven para comprobarla.
    """
    avisos = []
    fs, mags, fases = [], [], []
    for p in getattr(bode, "points", ()) or ():
        f = getattr(p, "frequency_hz", None)
        db = getattr(p, "db", None)
        if f is None or db is None:
            continue
        f = Decimal(str(f))
        if f <= 0:
            continue
        fs.append(f)
        mags.append(Decimal(str(db)))
        fase = getattr(p, "unwrapped_rad", None)
        fases.append(None if fase is None else Decimal(str(fase)) * _GRADOS)
    if len(fs) < 2:
        return MarcasBode(es_lazo=es_lazo, avisos=(
            "menos de dos muestras con frecuencia > 0 y dB: no hay marcas",))
    if any(b <= a for a, b in zip(fs, fs[1:])):
        return MarcasBode(es_lazo=es_lazo, avisos=(
            "las frecuencias no son estrictamente crecientes: no hay marcas",))
    with localcontext() as ctx:
        ctx.prec = 40
        g0 = mags[0]
        f3 = _primer_cruce(fs, mags, g0 - 3)
        gbw = None
        referencia = ()
        if f3 is None:
            avisos.append("la magnitud no cae 3 dB en el barrido: sin f−3dB ni GBW")
        else:
            gbw = (Decimal(10) ** (g0 / 20)) * f3
            if max(mags) - g0 > Decimal("0.01"):
                avisos.append("la magnitud sube por encima de G0: no es un paso "
                              "bajo de polo dominante y el GBW es solo |H(f0)|·f−3dB")
            n = max(2, n_referencia)
            la, lb = _log10(fs[0]), _log10(fs[-1])
            pts = []
            for k in range(n):
                f = Decimal(10) ** (la + (lb - la) * Decimal(k) / Decimal(n - 1))
                pts.append((f, 20 * _log10(gbw / f)))
            referencia = tuple(pts)
        f1 = _primer_cruce(fs, mags, Decimal(0))
        mf = f180 = mg = None
        if es_lazo:
            if any(x is None for x in fases):
                avisos.append("falta la fase en alguna muestra: sin MF/MG")
            else:
                if f1 is None:
                    avisos.append("|T| no cruza 0 dB en el barrido: sin MF")
                else:
                    mf = 180 + _valor_en(fs, fases, f1)
                    while mf > 180:
                        mf -= 360
                    while mf <= -180:
                        mf += 360
                f180 = _primer_cruce(fs, fases, Decimal(-180))
                if f180 is None:
                    avisos.append("la fase no cruza −180° en el barrido: sin MG "
                                  "(infinito si nunca lo cruza)")
                else:
                    mg = -_valor_en(fs, mags, f180)
        else:
            avisos.append("MF/MG solo valen para la ganancia de lazo T(jω): "
                          "marca «es ganancia de lazo» si lo es")
        return MarcasBode(g0, f3, gbw, f1, mf, f180, mg, referencia, es_lazo,
                          tuple(avisos))


def texto_marcas(m: MarcasBode) -> str:
    """Resumen verbal (§17.7: nunca solo en la gráfica)."""
    def g(x, u=""):
        return "—" if x is None else f"{float(x):.6g}{u}"
    partes = [f"f−3dB = {g(m.f_3db, ' Hz')}", f"GBW = {g(m.gbw, ' Hz')}",
              f"f(0 dB) = {g(m.f_unidad, ' Hz')}"]
    if m.es_lazo:
        partes += [f"MF = {g(m.margen_fase, '°')}",
                   f"MG = {g(m.margen_ganancia_db, ' dB')}"
                   + ("" if m.f_180 is None else f" (en {g(m.f_180, ' Hz')})")]
    texto = " · ".join(partes)
    if m.avisos:
        texto += "\n" + "; ".join(m.avisos)
    return texto
