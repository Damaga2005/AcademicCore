# SPDX-License-Identifier: MIT
"""CI-7 ola 18 (§8.10): importar medidas reales (CSV) y compararlas.

El §8.10 pide que el alumno pueda «importar medidas reales (CSV) y comparar con
la simulación, con desviación y diagnóstico guiado ("8 % de discrepancia en
ganancia sugiere tolerancia de R o carga del osciloscopio")».

* :func:`importa_medidas` lee un CSV de dos columnas ``nombre[unidad]``
  (``f[Hz],H[dB]``, ``t[s],v[V]``…), con coma y punto decimal o con punto y
  coma y coma decimal (la hoja de cálculo en español), o el CSV de las
  gráficas (``x,curva,y``) eligiendo la curva. Rehúsa lo que no entiende
  (``EntradaInvalida``): nada de NaN, de x repetidas o de celdas vacías.
* :func:`compara_medidas` interpola la traza simulada en cada x medida
  (lineal en x, o en log₁₀ x si ``escala_log``) y da la desviación por punto:
  en dB, la diferencia en dB; en magnitudes lineales, la relativa (``None`` si
  la simulada es 0, no se inventa) y la absoluta. Los puntos fuera del rango
  simulado se cuentan aparte, no se comparan.
* :func:`diagnostico` aplica **reglas declaradas** sobre esas desviaciones y
  devuelve **sugerencias**, nunca causas probadas: el mismo patrón puede venir
  de varias causas y la regla lo dice.

Reglas (umbrales en :data:`UMBRALES`):

1. todo dentro de ``±concuerda`` → concuerda;
2. relativa casi constante (dispersión pequeña frente a la media) → error de
   ganancia: tolerancia de R o carga resistiva de un instrumento; se da la
   ``R_th`` que daría ese error con un voltímetro de 10 MΩ;
3. la medida cae cada vez más con la frecuencia → un polo de más (sonda,
   cable, ancho de banda del instrumento); se estima ``f_p`` ajustando
   ``|1/(1 + j f/f_p)|`` punto a punto (mediana) y, con ``r_th``, la C;
4. desviación absoluta casi constante y relativa no → *offset*;
5. media cero y dispersión → ruido o resolución;
6. nada de lo anterior → sin patrón reconocido.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, localcontext

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

_PI = Decimal("3.14159265358979323846264338327950288419716939937510")
_CIFRAS = 40

#: Umbrales de las reglas del diagnóstico (relativos salvo que se diga).
UMBRALES = {
    "concuerda": Decimal("0.01"),        # ±1 %
    "dispersion_ganancia": Decimal("0.25"),  # σ/|media| máx. para «constante»
    "caida_minima": Decimal("0.03"),     # la caída a alta f debe superar el 3 %
    "dispersion_offset": Decimal("0.25"),    # σ_abs/|media_abs| máx.
    "ruido_media": Decimal("0.2"),       # |media|/σ máx. para «media cero»
}

#: Resistencia de entrada con la que se da la R_th equivalente (§8.10).
R_VOLTIMETRO = Decimal("10000000")

_CABECERA = re.compile(r"^\s*([^\[\]]+?)\s*(?:\[([^\[\]]*)\])?\s*$")


@dataclass(frozen=True)
class MedidaReal:
    x_nombre: str
    x_unidad: str
    y_nombre: str
    y_unidad: str
    puntos: tuple            # ((x, y), ...) Decimal, x estrictamente creciente
    avisos: tuple = ()


@dataclass(frozen=True)
class FilaComparada:
    x: Decimal
    medida: Decimal
    simulada: Decimal
    absoluta: Decimal            # medida − simulada (en dB si la y es dB)
    relativa: object             # Decimal | None: medida/simulada − 1 (en dB: 10^(Δ/20) − 1)


@dataclass(frozen=True)
class Comparacion:
    filas: tuple
    fuera_de_rango: tuple        # x medidas fuera de la traza simulada
    en_db: bool
    escala_log: bool
    unidad: str

    @property
    def relativas(self) -> tuple:
        return tuple(f.relativa for f in self.filas if f.relativa is not None)


@dataclass(frozen=True)
class Sugerencia:
    regla: str                   # "concuerda" | "ganancia" | "polo" | "offset" | "ruido" | "sin_patron"
    texto: str
    datos: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# importar
# ---------------------------------------------------------------------------

def _num(celda: str, decimal_coma: bool, fila: int) -> Decimal:
    texto = celda.strip().replace("−", "-")
    if decimal_coma:
        texto = texto.replace(".", "").replace(",", ".") if "," in texto else texto
    try:
        valor = Decimal(texto)
    except InvalidOperation:
        raise EntradaInvalida(f"medidas: la fila {fila} tiene «{celda}», que no es un número")
    if not valor.is_finite():
        raise EntradaInvalida(f"medidas: la fila {fila} tiene un valor no finito ({celda})")
    return valor


def _cabecera(celda: str) -> tuple:
    m = _CABECERA.match(celda)
    if not m or not m.group(1):
        raise EntradaInvalida(f"medidas: cabecera «{celda}»: se espera nombre[unidad]")
    return m.group(1), (m.group(2) or "").strip()


def importa_medidas(texto: str, curva: str | None = None) -> MedidaReal:
    """Las medidas de un CSV (ver el módulo). ``curva`` elige en ``x,curva,y``."""
    if not isinstance(texto, str) or not texto.strip():
        raise EntradaInvalida("medidas: el CSV está vacío")
    lineas = [l for l in texto.splitlines()
              if l.strip() and not l.lstrip().startswith("#")]
    if not lineas:
        raise EntradaInvalida("medidas: el CSV no tiene filas")
    punto_y_coma = ";" in lineas[0]
    filas = list(csv.reader(io.StringIO("\n".join(lineas)),
                            delimiter=";" if punto_y_coma else ","))
    cab = [c.strip() for c in filas[0]]
    avisos = []
    if cab == ["x", "curva", "y"]:
        nombres = sorted({f[1] for f in filas[1:] if len(f) == 3})
        if curva is None:
            if len(nombres) != 1:
                raise EntradaInvalida(
                    f"medidas: el CSV tiene las curvas {nombres}: elige una")
            curva = nombres[0]
        if curva not in nombres:
            raise EntradaInvalida(f"medidas: no hay ninguna curva {curva!r}")
        datos = [(f[0], f[2]) for f in filas[1:] if len(f) == 3 and f[1] == curva]
        if any(len(f) != 3 for f in filas[1:]):
            raise EntradaInvalida("medidas: alguna fila no tiene 3 columnas")
        (xn, xu), (yn, yu) = ("x", ""), (curva, "")
        avisos.append("CSV de gráfica: sin unidades en la cabecera")
    else:
        if len(cab) != 2:
            raise EntradaInvalida(
                f"medidas: se esperan 2 columnas nombre[unidad], hay {len(cab)}")
        (xn, xu), (yn, yu) = _cabecera(cab[0]), _cabecera(cab[1])
        datos = []
        for i, f in enumerate(filas[1:], start=2):
            if len(f) != 2:
                raise EntradaInvalida(f"medidas: la fila {i} no tiene 2 columnas")
            datos.append((f[0], f[1]))
    puntos = [(_num(x, punto_y_coma, i), _num(y, punto_y_coma, i))
              for i, (x, y) in enumerate(datos, start=2)]
    if not puntos:
        raise EntradaInvalida("medidas: no hay ningún punto")
    ordenados = sorted(puntos)
    if ordenados != puntos:
        avisos.append("las filas no venían ordenadas por x: se ordenan")
    for (xa, _), (xb, _) in zip(ordenados, ordenados[1:]):
        if xa == xb:
            raise EntradaInvalida(f"medidas: la x {xa} está repetida")
    return MedidaReal(xn, xu, yn, yu, tuple(ordenados), tuple(avisos))


# ---------------------------------------------------------------------------
# comparar
# ---------------------------------------------------------------------------

def _interpola(xs, ys, x, log):
    if log:
        lx = x.ln()
    for i in range(1, len(xs)):
        if xs[i - 1] <= x <= xs[i]:
            if xs[i] == x:
                return ys[i]
            if log:
                la, lb = xs[i - 1].ln(), xs[i].ln()
                t = (lx - la) / (lb - la)
            else:
                t = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            return ys[i - 1] + t * (ys[i] - ys[i - 1])
    return None


def compara_medidas(medida: MedidaReal, simulada, *, en_db: bool = False,
                    escala_log: bool = False, unidad_simulada: str | None = None
                    ) -> Comparacion:
    """La desviación de cada medida frente a la traza ``simulada`` ``((x, y), …)``."""
    if unidad_simulada is not None and medida.y_unidad and \
            medida.y_unidad != unidad_simulada:
        raise EntradaInvalida(
            f"medidas en {medida.y_unidad!r} y simulación en {unidad_simulada!r}: "
            "no se comparan unidades distintas")
    pares = sorted((Decimal(str(x)), Decimal(str(y))) for x, y in simulada)
    if len(pares) < 1:
        raise EntradaInvalida("simulación sin puntos")
    for (xa, _), (xb, _) in zip(pares, pares[1:]):
        if xa == xb:
            raise EntradaInvalida(f"simulación con la x {xa} repetida")
    xs, ys = [p[0] for p in pares], [p[1] for p in pares]
    if escala_log and xs[0] <= 0:
        raise EntradaInvalida("escala logarítmica con x ≤ 0 en la simulación")
    filas, fuera = [], []
    with localcontext() as ctx:
        ctx.prec = _CIFRAS
        for x, m in medida.puntos:
            if (escala_log and x <= 0) or x < xs[0] or x > xs[-1]:
                fuera.append(x)
                continue
            s = ys[0] if len(xs) == 1 else _interpola(xs, ys, x, escala_log)
            absoluta = m - s
            if en_db:
                relativa = Decimal(10) ** (absoluta / 20) - 1
            else:
                relativa = None if s == 0 else m / s - 1
            filas.append(FilaComparada(x, m, s, absoluta, relativa))
    return Comparacion(tuple(filas), tuple(fuera), en_db, escala_log,
                       unidad_simulada or medida.y_unidad)


# ---------------------------------------------------------------------------
# diagnosticar
# ---------------------------------------------------------------------------

def _media(v):
    return sum(v, Decimal(0)) / len(v)


def _sigma(v):
    if len(v) < 2:
        return Decimal(0)
    m = _media(v)
    return (sum(((x - m) ** 2 for x in v), Decimal(0)) / (len(v) - 1)).sqrt()


def _pct(x):
    return f"{float(x) * 100:+.3g} %"


def diagnostico(comp: Comparacion, *, r_th=None) -> tuple:
    """Sugerencias (reglas del módulo) sobre una :class:`Comparacion`.

    ``r_th`` (Ω, opcional) es la resistencia de Thévenin del punto medido:
    con ella la regla del polo da la capacidad equivalente.
    """
    if not comp.filas:
        return (Sugerencia("sin_patron", "no hay ningún punto comparable "
                           "(todas las medidas caen fuera de la simulación)"),)
    u = UMBRALES
    with localcontext() as ctx:
        ctx.prec = _CIFRAS
        rel = list(comp.relativas)
        absolutas = [f.absoluta for f in comp.filas]
        if rel and all(abs(r) <= u["concuerda"] for r in rel):
            return (Sugerencia("concuerda",
                               f"las {len(rel)} medidas concuerdan con la simulación "
                               f"dentro de ±{float(u['concuerda']) * 100:g} %",
                               {"max": max(abs(r) for r in rel)}),)
        salida = []
        # 3. polo de más: la caída crece con x (solo en frecuencia, escala log)
        if comp.escala_log and len(rel) >= 3:
            ordenadas = [f for f in comp.filas if f.relativa is not None]
            caidas = [-f.relativa for f in ordenadas]
            crece = all(b >= a - Decimal("1e-12") for a, b in zip(caidas, caidas[1:]))
            if crece and caidas[-1] > u["caida_minima"] and caidas[-1] > 2 * abs(caidas[0]):
                estimas = []
                for f in ordenadas:
                    cociente = 1 + f.relativa            # |m/s|
                    if 0 < cociente < 1 and (1 - cociente) > u["caida_minima"] / 3:
                        estimas.append(f.x / ((1 / cociente ** 2) - 1).sqrt())
                if estimas:
                    estimas.sort()
                    fp = estimas[len(estimas) // 2]
                    datos = {"f_p": fp, "estimas": len(estimas)}
                    texto = (f"la medida cae con la frecuencia ({_pct(-caidas[-1])} en "
                             f"{comp.filas[-1].x} Hz): sugiere un polo de más hacia "
                             f"{float(fp):.4g} Hz, p. ej. la capacidad de la sonda o "
                             "del cable (×1 ≈ 100 pF) o el ancho de banda del instrumento")
                    if r_th is not None and Decimal(r_th) > 0:
                        c = 1 / (2 * _PI * fp * Decimal(r_th))
                        datos["c"] = c
                        texto += (f"; con R_th = {r_th} Ω equivale a "
                                  f"C ≈ {float(c):.3g} F en el punto medido")
                    salida.append(Sugerencia("polo", texto, datos))
                    return tuple(salida)
        # 2. error de ganancia constante
        if rel:
            m, s = _media(rel), _sigma(rel)
            if abs(m) > u["concuerda"] and s <= u["dispersion_ganancia"] * abs(m):
                datos = {"media": m, "sigma": s}
                texto = (f"discrepancia de ganancia casi constante de {_pct(m)}: "
                         "sugiere la tolerancia de las resistencias o la carga "
                         "resistiva de un instrumento")
                if m < 0:
                    rth = -m * R_VOLTIMETRO / (1 + m)
                    datos["r_th_equivalente"] = rth
                    texto += (f" (con un voltímetro de 10 MΩ ese error sale de "
                              f"R_th ≈ {float(rth):.3g} Ω)")
                salida.append(Sugerencia("ganancia", texto, datos))
                return tuple(salida)
        # 4. offset: absoluta constante, relativa no
        ma, sa = _media(absolutas), _sigma(absolutas)
        if ma != 0 and sa <= u["dispersion_offset"] * abs(ma):
            unidad = "dB" if comp.en_db else comp.unidad
            return (Sugerencia("offset",
                               f"desplazamiento casi constante de {float(ma):+.4g} {unidad}: "
                               "sugiere un offset (de la fuente, del instrumento o "
                               "del acoplo DC/AC)", {"media": ma, "sigma": sa}),)
        # 5. ruido: media pequeña frente a la dispersión
        if sa > 0 and abs(ma) <= u["ruido_media"] * sa:
            return (Sugerencia("ruido",
                               f"desviaciones sin sesgo (media {float(ma):+.3g}, "
                               f"σ {float(sa):.3g}): sugiere ruido de medida o la "
                               "resolución del instrumento", {"media": ma, "sigma": sa}),)
    return (Sugerencia("sin_patron",
                       "sin patrón reconocido: revisa el montaje y los valores "
                       "de los componentes"),)


def texto_diagnostico(comp: Comparacion, sugerencias) -> str:
    """Resumen verbal: puntos comparados, peor desviación y sugerencias."""
    partes = [f"{len(comp.filas)} medidas comparadas"]
    if comp.fuera_de_rango:
        partes.append(f"{len(comp.fuera_de_rango)} fuera del rango simulado")
    rel = comp.relativas
    if rel:
        peor = max(rel, key=abs)
        partes.append(f"peor desviación {_pct(peor)}")
    lineas = [" · ".join(partes)]
    lineas += [f"• {s.texto}" for s in sugerencias]
    lineas.append("(sugerencias por reglas declaradas, no causas probadas)")
    return "\n".join(lineas)
