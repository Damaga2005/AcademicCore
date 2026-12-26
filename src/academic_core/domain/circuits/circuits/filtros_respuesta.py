# SPDX-License-Identifier: MIT
"""Lo que hace un filtro ya diseñado, con detalle para dibujarlo y juzgarlo: ideal, con los valores de la serie y montado
con op-amps de GBW finita.

``filtros.disena_filtro`` comprueba el diseño en unos pocos puntos; aquí se muestrea la curva entera, se buscan los
cortes de −3 dB y se mide cada banda contra lo pedido. El muestreo es evidencia en esos puntos, no una demostración."""

from __future__ import annotations

import random
from dataclasses import dataclass, replace
from decimal import Decimal

from academic_core.domain.circuits.circuits import filtros as F
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.circuits.circuits.filtros_aprox import prototipo
from academic_core.domain.circuits.circuits.filtros_mna_s import MnaS
from academic_core.domain.circuits.circuits.filtros_topologias import OpAmpReal, tf_de_componentes
from academic_core.domain.circuits.control.response import step_response
from academic_core.domain.circuits.math.decimal_complex import DecimalComplex

#: El «3 dB» de los libros: la mitad de la potencia.
DB3 = F._DB3
#: Holgura al comparar con lo pedido: la de ``filtros``.
_TOL = Decimal("1e-7")
_ORDEN_MAX = 10


@dataclass(frozen=True)
class Banda:
    """La peor atenuación (dB) en las bandas de paso y de rechazo y si llega a lo pedido. ``pico``: lo que la de paso sube de ganancia 1.

    Lo pedido son atenuaciones, así que un pico no hace incumplir: por eso se da aparte."""

    paso: Decimal
    rechazo: Decimal
    pico: Decimal
    cumple: bool


def limite_paso(filtro: F.Filtro) -> Decimal:
    """Bessel se normaliza a −3 dB en ``f_p``: la ``A_p`` pedida no le cambia nada."""
    return DB3 if filtro.tipo == "bessel" else filtro.ap_db


def bordes(filtro: F.Filtro) -> tuple:
    return tuple(sorted(f for f in ((filtro.fp,) if filtro.respuesta == "paso_todo" else (filtro.fp, filtro.fs, filtro.fp2, filtro.fs2)) if f is not None))


def respuesta(filtro: F.Filtro, puntos: int = 200, decadas: Decimal = Decimal(10)) -> tuple:
    """``PuntoBode`` (dB, fase y retardo) desde el primer borde entre ``decadas`` hasta el último por ``decadas``; los bordes, incluidos."""
    with con_precision():
        todos = bordes(filtro)
        k = F._lider(filtro.tf)
        curva = list(F._respuesta_bode(filtro.tf, filtro.ceros, filtro.polos, k, todos[0] * 100 / decadas, todos[-1] * decadas / 10, puntos))
        for f in todos:
            curva += F._respuesta_bode(filtro.tf, filtro.ceros, filtro.polos, k, f * 100, f / 10, 1)
        salida, vueltas, antes = [], 0, None
        for p in sorted({p.frecuencia: p for p in curva}.values(), key=lambda p: p.frecuencia):
            if antes is None:                                             # se empieza entre −180 y 180
                vueltas = -int((p.fase_deg / 360).to_integral_value())
            elif abs(p.fase_deg - antes) > 270:      # un cero a la derecha cruza el corte de atan2; el salto de un cero en jω es de 180
                vueltas += -1 if p.fase_deg > antes else 1
            antes = p.fase_deg
            salida.append(replace(p, fase_deg=p.fase_deg + 360 * vueltas))
        return tuple(salida)


def montado(filtro: F.Filtro, etapas: tuple | None = None, opamp: OpAmpReal | None = None) -> tuple:
    """Los ``(num, den)`` de cada etapa, con esas piezas (las de diseño si no se dan) y ese op-amp (ideal si no se da).

    Con op-amps reales es la función de red del circuito de la etapa. El macromodelo sale por una fuente ideal, así que
    una etapa no carga a la anterior y la cascada es el producto."""
    if opamp is not None and opamp.ro is not None:
        raise EntradaInvalida("Con resistencia de salida las etapas se cargan entre sí: no vale el producto")
    salida = []
    with con_precision():
        for e in filtro.etapas if etapas is None else etapas:
            if opamp is None:
                salida.append((e.tf.num.coeffs, e.tf.den.coeffs))
            else:
                salida.append(MnaS(F.circuito_etapa(e, opamp, bias=True)).funcion_de_red("out", escala=F._w(e.f0)))
    return tuple(salida)


def _modulo2(coefs: tuple, w: Decimal) -> Decimal:
    """``|P(jω)|²`` con aritmética real: potencias pares e impares por separado."""
    partes = [Decimal(0), Decimal(0)]
    for k, c in enumerate(reversed(coefs)):
        partes[k % 2] += (c if k % 4 < 2 else -c) * w ** k
    return partes[0] ** 2 + partes[1] ** 2


def atenuacion(filtro: F.Filtro, frecuencias: tuple, factores: tuple | None = None) -> tuple:
    """Atenuación (dB) en cada frecuencia, con la ganancia de ajuste puesta. ``factores`` es lo que da ``montado``."""
    with con_precision():
        factores = montado(filtro) if factores is None else factores
        salida = []
        for f in frecuencias:
            h2, w = filtro.ajuste ** 2, F._w(f)
            for num, den in factores:
                h2 *= _modulo2(num, w) / _modulo2(den, w)
            salida.append(-F._db(h2) / 2)
        return tuple(salida)


def bandas(filtro: F.Filtro, factores: tuple | None = None, ap_db: Decimal | None = None, as_db: Decimal | None = None, lejos: Decimal | None = None, puntos: int = 40) -> Banda:
    """Las bandas de lo pedido, medidas en ``puntos`` por tramo y en los bordes, contra ``ap_db`` y ``as_db`` (las de diseño si no se dan).

    ``lejos``: hasta cuántas veces el último borde se mira en las bandas que siguen hasta el infinito, y hasta qué parte
    del primero en las que llegan a la continua. Con op-amps reales, más allá manda el op-amp y no el filtro."""
    if filtro.respuesta == "paso_todo":
        raise EntradaInvalida("Un paso todo no tiene bandas que medir")
    with con_precision():
        factores = montado(filtro) if factores is None else factores
        paso, rechazo = F._bandas(filtro.respuesta, filtro.fp, filtro.fs, filtro.fp2, filtro.fs2)
        if lejos is not None:
            todos = bordes(filtro)
            bajo, alto = todos[0] / lejos, todos[-1] * lejos
            paso, rechazo = (tuple((max(a, bajo), min(b, alto)) for a, b in tramos) for tramos in (paso, rechazo))

        def medidas(tramos):
            return atenuacion(filtro, tuple(f for a, b in tramos for f in (a, *F._geomspace(a, b, puntos)[1:-1], b)), factores)
        en_paso = medidas(paso)
        peor_paso, peor_rechazo = max(en_paso), min(medidas(rechazo))
        limite = limite_paso(filtro) if ap_db is None or filtro.tipo == "bessel" else ap_db
        return Banda(peor_paso, peor_rechazo, max(Decimal(0), -min(en_paso)), peor_paso <= limite + _TOL and peor_rechazo >= (filtro.as_db if as_db is None else as_db) - _TOL)


@dataclass(frozen=True)
class Tirada:
    """Muchas unidades montadas con piezas de tolerancia: cuántas cumplen, la peor y entre qué curvas caen todas."""

    unidades: int
    cumplen: int
    paso: Decimal
    rechazo: Decimal
    pico: Decimal
    frecuencias: tuple
    menor: tuple
    mayor: tuple


def fabrica(filtro: F.Filtro, etapas: tuple | None, tol_r: Decimal, tol_c: Decimal, ap_db: Decimal | None = None, as_db: Decimal | None = None,
            unidades: int = 200, semilla: int = 1, curva: int = 60) -> Tirada:
    """Cada pieza al azar dentro de su tolerancia (reparto uniforme, op-amps ideales), juzgada en los bordes y en 10 puntos por tramo."""
    if filtro.respuesta == "paso_todo":
        raise EntradaInvalida("Un paso todo no tiene bandas que medir")
    if not 1 <= unidades <= 2000 or min(tol_r, tol_c) < 0 or max(tol_r, tol_c) >= 1:
        raise EntradaInvalida("Se fabrican de 1 a 2000 unidades y con tolerancias de 0 a menos del 100 %")
    etapas = filtro.etapas if etapas is None else etapas
    azar, tolerancia = random.Random(semilla), {"R": tol_r, "C": tol_c}
    with con_precision():
        paso, rechazo = F._bandas(filtro.respuesta, filtro.fp, filtro.fs, filtro.fp2, filtro.fs2)
        en_paso, en_rechazo = (tuple(f for a, b in tramos for f in (a, *F._geomspace(a, b, 10)[1:-1], b)) for tramos in (paso, rechazo))
        todos = bordes(filtro)
        dibujo = tuple(sorted({*F._geomspace(todos[0] / 10, todos[-1] * 10, curva), *todos}))
        limite = limite_paso(filtro) if ap_db is None or filtro.tipo == "bessel" else ap_db
        suelo = filtro.as_db if as_db is None else as_db
        cumplen, peor_paso, peor_rechazo, pico, menor, mayor = 0, None, None, Decimal(0), None, None
        for _ in range(unidades):
            factores = []
            for e in etapas:
                piezas = {n: v * (1 + Decimal(repr(azar.uniform(-1.0, 1.0))) * tolerancia.get(n[0], Decimal(0))) for n, v, _u in e.componentes}
                tf = tf_de_componentes(e.topologia, piezas, e.extra)
                factores.append((tf.num.coeffs, tf.den.coeffs))
            medidas = atenuacion(filtro, en_paso + en_rechazo + dibujo, tuple(factores))
            p, r, linea = max(medidas[:len(en_paso)]), min(medidas[len(en_paso):len(en_paso) + len(en_rechazo)]), medidas[len(en_paso) + len(en_rechazo):]
            pico = max(pico, -min(medidas[:len(en_paso)]))
            cumplen += p <= limite + _TOL and r >= suelo - _TOL
            peor_paso, peor_rechazo = (p, r) if peor_paso is None else (max(p, peor_paso), min(r, peor_rechazo))
            menor, mayor = (linea, linea) if menor is None else (tuple(map(min, menor, linea)), tuple(map(max, mayor, linea)))
        return Tirada(unidades, cumplen, peor_paso, peor_rechazo, pico, dibujo, menor, mayor)


def cortes(filtro: F.Filtro, curva: tuple | None = None) -> tuple:
    """Las frecuencias donde ``|H|`` cruza −3 dB respecto de 1, por bisección entre puntos de la curva."""
    with con_precision():
        def exceso(f):
            return F._atenuacion(filtro.tf, f) - DB3
        salida = []
        puntos = [p.frecuencia for p in (curva or respuesta(filtro))]
        antes = exceso(puntos[0])
        for a, b in zip(puntos, puntos[1:]):
            ahora = exceso(b)
            if antes == 0:
                salida.append(a)
            elif antes * ahora < 0:
                bajo, alto, signo = a, b, antes > 0
                for _ in range(80):
                    medio = (bajo + alto) / 2
                    if (exceso(medio) > 0) == signo:
                        bajo = medio
                    else:
                        alto = medio
                salida.append((bajo + alto) / 2)
            antes = ahora
        return tuple(salida)


def escalon(filtro: F.Filtro, puntos: int = 160) -> tuple:
    """``(t, v)`` de la respuesta al escalón unidad, hasta algo después de asentarse. Vacío si control no la da."""
    with con_precision():
        m = filtro.metricas
        final = m.tiempo_asentamiento * Decimal("1.5") if m.tiempo_asentamiento else 6 / min(-p.re for p in filtro.polos)
        tiempos = tuple(final * i / (puntos - 1) for i in range(puntos))
        try:
            return tuple(zip(tiempos, step_response(filtro.tf, tiempos).values, strict=True))
        except (ValueError, ArithmeticError):
            return ()


def selectividad(respuesta_: str, fp: Decimal, fs: Decimal, fp2: Decimal | None = None, fs2: Decimal | None = None) -> Decimal:
    """``Ω_s`` del prototipo paso bajo: dónde cae el borde de rechazo que más aprieta."""
    with con_precision():
        if respuesta_ == "paso_bajo":
            return fs / fp
        if respuesta_ == "paso_alto":
            return fp / fs
        f02, ancho = fp * fp2, fp2 - fp
        if respuesta_ == "paso_banda":
            return min(abs(f * f - f02) / (ancho * f) for f in (fs, fs2))
        return min(ancho * f / abs(f02 - f * f) for f in (fs, fs2) if f * f != f02)


def orden_bessel(as_db: Decimal, omega_s: Decimal) -> int:
    """El menor orden de Bessel (−3 dB en ``Ω = 1``) que atenúa ``as_db`` en ``Ω_s``. No hay fórmula: se prueban hasta 10.

    Con el orden, la caída de un Bessel tiende a la de una gaussiana, así que subirlo no llega a cualquier ``A_s``."""
    with con_precision():
        for n in range(1, _ORDEN_MAX + 1):
            h = DecimalComplex(Decimal(1), Decimal(0))
            for p in prototipo("bessel", n, DB3, as_db, omega_s).polos:
                h = h * p / (p - DecimalComplex(Decimal(0), omega_s))
            caida = -F._db(h.modulus())
            if caida >= as_db:
                return n
    raise EntradaInvalida(f"Un Bessel de orden {_ORDEN_MAX} se queda en {caida:.1f} dB en el borde de rechazo: pide menos A_s o separa más las bandas")


__all__ = ["DB3", "Banda", "Tirada", "atenuacion", "bandas", "bordes", "cortes", "escalon", "fabrica", "limite_paso", "montado", "orden_bessel", "respuesta", "selectividad"]
