# SPDX-License-Identifier: MIT
"""CI-13 ola 5: preguntas sobre gráficas y esquemas (§15.1, §15.4.4).

- ``grafica-asintotica``: Bode asintótico por quiebros. Pendientes por tramo
  (múltiplos de ±20 dB/década, comparación exacta) y frecuencias de quiebro
  con tolerancia **logarítmica** (1/3 de década por defecto, §15.4.4),
  comparada en ``Fraction`` sin logaritmos. 50 % pendientes, 50 % quiebros,
  con crédito por elemento si el número de quiebros coincide.
- ``grafica``: lectura de un punto con **zona de acierto**. ``plano: bode``
  (frecuencia con tolerancia relativa y valor en dB o grados con tolerancia
  absoluta) o ``plano: complejo`` (Smith/Nyquist: zona circular de radio
  ``radio`` × ``escala``). Todo o nada; las notas dicen qué eje falla.
- ``trazado``: forma de onda de un nodo. El alumno da puntos ``t:valor`` (una
  poligonal) y se evalúa por interpolación lineal en ``Fraction`` en los
  instantes de control del ejercicio, incluidos el valor inicial y el final.
  Crédito por punto de control.
- ``etiquetado-de-esquema``: elemento o nodo señalado, como referencia
  (``R2``, ``N3``). Modo ``uno`` (cualquiera de los correctos) o ``todos``
  (aciertos menos fallos, sobre el total).

Lo que **no** se hace: no hay lienzo ni clic (la UI entrega la referencia ya
resuelta como texto); la poligonal del alumno es una aproximación lineal de la
forma de onda, no se contrasta con el motor.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.exercises.respuesta import RespuestaIlegible, lee
from academic_core.domain.circuits.exercises.tipos import (
    Resultado, _Invalido, _sobran,
)
from academic_core.domain.circuits.exercises.tolerancias import (
    ToleranciaInvalida, lee_tolerancia,
)
from academic_core.domain.circuits.exercises.transferencia import lee_raices, lee_secciones_gen
from academic_core.domain.circuits.units import UnitError, parse_unit

MAX_ELEMENTOS = 12
_PREF = {"": 0, "p": -12, "n": -9, "u": -6, "µ": -6, "m": -3, "k": 3, "M": 6, "G": 9}
_UNI_F = re.compile(r"^(.*?)\s*(?:([pnuµmkMG]?)(rad/s|Hz|hz))?\s*$")


def _fmt(x: Fraction) -> str:
    return f"{Decimal(x.numerator) / Decimal(x.denominator):.6g}"


def _frac_tol(txt, defecto: str, donde: str) -> Fraction:
    """Fracción de década «1/3», «0.5»."""
    try:
        t = Fraction(str(txt if txt is not None else defecto).strip().replace(",", "."))
    except (ValueError, ZeroDivisionError):
        raise _Invalido(f"{donde}: tolerancia en décadas ilegible {txt!r}") from None
    if not 0 < t <= 3 or t.denominator > 12:
        raise _Invalido(f"{donde}: tolerancia en décadas fuera de (0, 3] o con denominador > 12")
    return t


def en_decadas(a: Fraction, e: Fraction, t: Fraction) -> bool:
    """``|log10(a/e)| ≤ t`` exacto: (a/e)^q ≤ 10^p y su inverso, con t = p/q."""
    if a <= 0 or e <= 0:
        return False
    r = a / e
    if r < 1:
        r = 1 / r
    return r ** t.denominator <= 10 ** t.numerator


def lee_frecuencia(txt: str, unidad: str) -> Fraction:
    m = _UNI_F.match(txt.strip().replace("\u03bc", "\u00b5"))
    cuerpo, pref, uni = m.groups() if m else (txt, None, None)
    if uni is not None and uni.lower() != ("hz" if unidad == "Hz" else "rad/s"):
        raise RespuestaIlegible(f"las frecuencias van en {unidad}, no en {uni}")
    r = lee(cuerpo)
    if r.unidad is not None or r.especial is not None:
        raise RespuestaIlegible(f"unidad inesperada en {txt!r}: se espera {unidad}")
    v = Fraction(r.valor)
    if pref:
        v *= Fraction(10) ** _PREF[pref]
    if v <= 0:
        raise RespuestaIlegible(f"frecuencia no positiva {txt!r}")
    return v


def _lista(txt: str, lector, nombre: str) -> list:
    t = txt.strip()
    if re.search(r"\d,\d", t):
        raise RespuestaIlegible("coma entre dígitos: la coma separa elementos; usa punto decimal")
    partes = [p.strip() for p in re.split(r"[;,]", t)] if t else []
    if any(not p for p in partes):
        raise RespuestaIlegible(f"{nombre}: elemento vacío en la lista")
    if len(partes) > MAX_ELEMENTOS:
        raise RespuestaIlegible(f"{nombre}: más de {MAX_ELEMENTOS} elementos")
    return [lector(p) for p in partes]


# ---------------------------------------------------------------------------
# grafica-asintotica
# ---------------------------------------------------------------------------

def _pendiente(txt: str) -> int:
    t = re.sub(r"(?i)\s*db\s*/\s*(dec|decada|década)\s*$", "", txt.strip().replace("−", "-"))
    if not re.fullmatch(r"[+-]?\d+(?:\.0+)?", t):
        raise RespuestaIlegible(f"pendiente ilegible {txt!r}: un entero en dB/década")
    return int(Fraction(t))


@dataclass(frozen=True)
class ObjetivoAsintotica:
    id: str
    puntos: Decimal
    pista: str
    quiebros: tuple          # Fraction ascendentes
    pendientes: tuple        # int, len = len(quiebros) + 1
    unidad: str
    tol: Fraction            # décadas
    tipo: str = "grafica-asintotica"

    def _esperado(self) -> str:
        return ("quiebros = " + ", ".join(_fmt(q) for q in self.quiebros)
                + "; pendientes = " + ", ".join(str(p) for p in self.pendientes))

    def corrige(self, texto, _env) -> Resultado:
        esp = self._esperado()
        try:
            sec = lee_secciones_gen(texto, {"quiebros": ("quiebro", "quiebros", "frecuencias"),
                                            "pendientes": ("pendiente", "pendientes")})
            if "quiebros" not in sec or "pendientes" not in sec:
                raise RespuestaIlegible("hacen falta «quiebros =» y «pendientes =»")
            qs = _lista(sec["quiebros"], lambda p: lee_frecuencia(p, self.unidad), "quiebros")
            ps = _lista(sec["pendientes"], _pendiente, "pendientes")
        except RespuestaIlegible as e:
            return Resultado("ilegible", Fraction(0), (str(e),), esp)
        notas = []
        if qs != sorted(qs):
            qs = sorted(qs)
            notas.append("quiebros reordenados de menor a mayor")
        n = len(self.quiebros)
        f_q = Fraction(0)
        if len(qs) != n:
            notas.append(f"quiebros: {len(qs)} dados, {n} esperados")
        else:
            bien = sum(en_decadas(a, e, self.tol) for a, e in zip(qs, self.quiebros))
            f_q = Fraction(bien, n) if n else Fraction(1)
            if bien < n:
                notas.append(f"quiebros: {n - bien} fuera de {self.tol} de década")
        f_p = Fraction(0)
        if len(ps) != n + 1:
            notas.append(f"pendientes: {len(ps)} dadas, {n + 1} tramos")
        else:
            bien = sum(a == e for a, e in zip(ps, self.pendientes))
            f_p = Fraction(bien, n + 1)
            if bien < n + 1:
                notas.append(f"pendientes: {n + 1 - bien} tramos distintos")
            if any(p % 20 for p in ps):
                notas.append("las pendientes asintóticas son múltiplos de 20 dB/década")
        frac = (f_q + f_p) / 2 if n else f_p
        estado = "correcto" if frac == 1 else "incorrecto" if frac == 0 else "parcial"
        return Resultado(estado, frac, tuple(notas), esp)


def _carga_asintotica(o: dict, base: dict, donde: str) -> ObjetivoAsintotica:
    _sobran(o, {"id", "tipo", "puntos", "pista", "quiebros", "pendientes", "unidad", "tol"}, donde)
    unidad = o.get("unidad", "Hz")
    if unidad not in ("Hz", "rad/s"):
        raise _Invalido(f"{donde}: unidad debe ser Hz o rad/s")
    if not isinstance(o.get("quiebros"), list) or not isinstance(o.get("pendientes"), list):
        raise _Invalido(f"{donde}: quiebros y pendientes deben ser listas")
    try:
        qs = [lee_frecuencia(str(q), unidad) for q in o["quiebros"]]
        ps = [_pendiente(str(p)) for p in o["pendientes"]]
    except RespuestaIlegible as e:
        raise _Invalido(f"{donde}: {e}") from None
    if len(qs) > MAX_ELEMENTOS or any(a >= b for a, b in zip(qs, qs[1:])):
        raise _Invalido(f"{donde}: quiebros estrictamente crecientes (máximo {MAX_ELEMENTOS})")
    if len(ps) != len(qs) + 1:
        raise _Invalido(f"{donde}: hacen falta {len(qs) + 1} pendientes")
    if any(p % 20 for p in ps):
        raise _Invalido(f"{donde}: pendientes múltiplos de 20 dB/década")
    if any(a == b for a, b in zip(ps, ps[1:])):
        raise _Invalido(f"{donde}: dos tramos seguidos con la misma pendiente no tienen quiebro")
    tol = _frac_tol(o.get("tol"), "1/3", donde)
    return ObjetivoAsintotica(base["id"], base["puntos"], base["pista"], tuple(qs), tuple(ps),
                              unidad, tol)


# ---------------------------------------------------------------------------
# grafica (lectura de un punto)
# ---------------------------------------------------------------------------

def lee_complejo(txt: str) -> tuple:
    raices = lee_raices(txt)
    if len(raices) != 1 or "±" in txt or "+-" in txt:
        raise RespuestaIlegible("se espera un único número complejo")
    return raices[0]


@dataclass(frozen=True)
class ObjetivoGrafica:
    id: str
    puntos: Decimal
    pista: str
    plano: str
    x: Fraction              # bode: frecuencia; complejo: parte real
    y: Fraction              # bode: valor; complejo: parte imaginaria
    unidad_x: str
    unidad_y: str            # "dB", "°" (bode)
    tol_x: Fraction          # relativa (bode)
    tol_y: Fraction          # absoluta (bode)
    radio: Fraction          # absoluto (complejo)
    tipo: str = "grafica"

    def _esperado(self) -> str:
        if self.plano == "bode":
            return f"f = {_fmt(self.x)} {self.unidad_x}; y = {_fmt(self.y)} {self.unidad_y}"
        return f"{_fmt(self.x)}{'+' if self.y >= 0 else '-'}j{_fmt(abs(self.y))}"

    def corrige(self, texto, _env) -> Resultado:
        esp = self._esperado()
        try:
            if self.plano == "complejo":
                if not isinstance(texto, str) or not texto.strip():
                    raise RespuestaIlegible("respuesta vacía")
                re_, im = lee_complejo(texto)
                dr, di = re_ - self.x, im - self.y
                ok = dr * dr + di * di <= self.radio * self.radio
                notas = [] if ok else ["fuera de la zona de acierto"]
                return Resultado("correcto" if ok else "incorrecto", Fraction(int(ok)),
                                 tuple(notas), esp)
            sec = lee_secciones_gen(texto, {"x": ("f", "x", "frecuencia"),
                                            "y": ("y", "valor", "ganancia", "fase", "modulo")})
            if "x" not in sec or "y" not in sec:
                raise RespuestaIlegible("hacen falta «f =» y «y =»")
            fx = lee_frecuencia(sec["x"], self.unidad_x)
            rv = lee(sec["y"])
            esperada = "dB" if self.unidad_y == "dB" else "deg"
            if rv.especial not in (esperada, None) or rv.unidad is not None:
                raise RespuestaIlegible(f"y va en {self.unidad_y}")
            vy = Fraction(rv.valor)
        except RespuestaIlegible as e:
            return Resultado("ilegible", Fraction(0), (str(e),), esp)
        notas = []
        ok_x = abs(fx - self.x) <= self.tol_x * self.x
        d = vy - self.y
        if self.unidad_y == "°":
            d = (d + 180) % 360 - 180
        ok_y = abs(d) <= self.tol_y
        if not ok_x:
            notas.append("frecuencia fuera de la zona de acierto")
        if not ok_y:
            notas.append("valor fuera de la zona de acierto")
        ok = ok_x and ok_y
        return Resultado("correcto" if ok else "incorrecto", Fraction(int(ok)), tuple(notas), esp)


def _carga_grafica(o: dict, base: dict, donde: str) -> ObjetivoGrafica:
    _sobran(o, {"id", "tipo", "puntos", "pista", "plano", "esperado", "unidad_x", "unidad_y",
                "tol_x", "tol_y", "radio", "escala"}, donde)
    plano = o.get("plano")
    if plano not in ("bode", "complejo"):
        raise _Invalido(f"{donde}: plano debe ser bode o complejo")
    if plano == "complejo":
        if set(o) & {"unidad_x", "unidad_y", "tol_x", "tol_y"}:
            raise _Invalido(f"{donde}: campos de bode en un plano complejo")
        try:
            x, y = lee_complejo(str(o.get("esperado", "")))
            rel = lee_tolerancia(o.get("radio", "5%"), "grafica")
            escala = Fraction(str(o.get("escala", 1)))
        except (RespuestaIlegible, ToleranciaInvalida, ValueError) as e:
            raise _Invalido(f"{donde}: {e}") from None
        if rel.relativa is None or escala <= 0:
            raise _Invalido(f"{donde}: radio relativo (en %) y escala positiva")
        return ObjetivoGrafica(base["id"], base["puntos"], base["pista"], plano, x, y, "", "",
                               Fraction(0), Fraction(0), Fraction(rel.relativa) * escala)
    if set(o) & {"radio", "escala"}:
        raise _Invalido(f"{donde}: campos de plano complejo en un bode")
    ux = o.get("unidad_x", "Hz")
    uy = o.get("unidad_y", "dB")
    if ux not in ("Hz", "rad/s") or uy not in ("dB", "°"):
        raise _Invalido(f"{donde}: unidad_x Hz|rad/s y unidad_y dB|°")
    e = o.get("esperado")
    if not isinstance(e, dict) or set(e) != {"x", "y"}:
        raise _Invalido(f"{donde}: esperado debe ser {{x, y}}")
    try:
        x = lee_frecuencia(str(e["x"]), ux)
        ry = lee(str(e["y"]))
        if ry.unidad is not None or ry.especial not in (None, "dB" if uy == "dB" else "deg"):
            raise RespuestaIlegible(f"y debe ir en {uy}")
        tx = lee_tolerancia(o.get("tol_x", "5%"), "grafica")
        ty = lee_tolerancia(o.get("tol_y", ""), "db" if uy == "dB" else "fase")
    except (RespuestaIlegible, ToleranciaInvalida) as ex:
        raise _Invalido(f"{donde}: {ex}") from None
    if tx.relativa is None:
        raise _Invalido(f"{donde}: tol_x debe ser relativa (en %)")
    return ObjetivoGrafica(base["id"], base["puntos"], base["pista"], plano, x,
                           Fraction(ry.valor), ux, uy, Fraction(tx.relativa),
                           Fraction(ty.absoluta), Fraction(0))


# ---------------------------------------------------------------------------
# trazado
# ---------------------------------------------------------------------------

def interpola(poligonal: list, t: Fraction):
    """Valor de la poligonal (t crecientes) en ``t``; ``None`` fuera de su rango."""
    if not poligonal or t < poligonal[0][0] or t > poligonal[-1][0]:
        return None
    for (t0, v0), (t1, v1) in zip(poligonal, poligonal[1:]):
        if t0 <= t <= t1:
            return v0 + (v1 - v0) * (t - t0) / (t1 - t0)
    return poligonal[0][1]      # un solo punto y t igual a él


def _cantidad(txt: str, unidad: str) -> Fraction:
    """``txt`` con la unidad declarada (o sin unidad, que se supone), en base."""
    r = lee(txt)
    if r.especial is not None:
        raise RespuestaIlegible(f"unidad inesperada en {txt!r}")
    u = parse_unit(unidad)
    if r.unidad is None:
        return Fraction(r.valor) * Fraction(u.factor) if not r.prefijo else Fraction(r.valor)
    if r.unidad.dimension != u.dimension:
        raise RespuestaIlegible(f"{txt!r}: se espera {u.display}")
    return Fraction(r.a_base())


@dataclass(frozen=True)
class ObjetivoTrazado:
    id: str
    puntos: Decimal
    pista: str
    control: tuple           # (nombre, t, v, tol_abs) en base
    unidad_t: str
    unidad_v: str
    tipo: str = "trazado"

    def _esperado(self) -> str:
        return "; ".join(f"{n}: t = {_fmt(t)} → {_fmt(v)} ± {_fmt(tol)}"
                         for n, t, v, tol in self.control)

    def corrige(self, texto, _env) -> Resultado:
        esp = self._esperado()
        try:
            if not isinstance(texto, str) or not texto.strip():
                raise RespuestaIlegible("respuesta vacía")
            if len(texto) > 8000:
                raise RespuestaIlegible("respuesta demasiado larga")
            poli = []
            for trozo in re.split(r"[;\n]", texto):
                if not trozo.strip():
                    continue
                if trozo.count(":") != 1:
                    raise RespuestaIlegible(f"se espera «t:valor» en {trozo.strip()!r}")
                a, b = trozo.split(":")
                poli.append((_cantidad(a.strip(), self.unidad_t), _cantidad(b.strip(), self.unidad_v)))
            if len(poli) < 2:
                raise RespuestaIlegible("hacen falta al menos 2 puntos")
            if len(poli) > 200:
                raise RespuestaIlegible("más de 200 puntos")
            if any(t1 <= t0 for (t0, _), (t1, _) in zip(poli, poli[1:])):
                raise RespuestaIlegible("los instantes deben ser estrictamente crecientes")
        except (RespuestaIlegible, UnitError) as e:
            return Resultado("ilegible", Fraction(0), (str(e),), esp)
        notas = []
        bien = 0
        for nombre, t, v, tol in self.control:
            y = interpola(poli, t)
            if y is None:
                notas.append(f"{nombre}: la curva no cubre t = {_fmt(t)}")
            elif abs(y - v) <= tol:
                bien += 1
            else:
                notas.append(f"{nombre}: en t = {_fmt(t)} das {_fmt(y)} y se esperaba "
                             f"{_fmt(v)} ± {_fmt(tol)}")
        frac = Fraction(bien, len(self.control))
        estado = "correcto" if frac == 1 else "incorrecto" if frac == 0 else "parcial"
        return Resultado(estado, frac, tuple(notas), esp)


def _carga_trazado(o: dict, base: dict, donde: str) -> ObjetivoTrazado:
    _sobran(o, {"id", "tipo", "puntos", "pista", "unidad_t", "unidad_v", "inicial", "final",
                "puntos_control", "tol"}, donde)
    ut, uv = o.get("unidad_t", "s"), o.get("unidad_v")
    try:
        if parse_unit(ut).dimension != parse_unit("s").dimension:
            raise ValueError
        if not isinstance(uv, str):
            raise ValueError
        parse_unit(uv)
    except (UnitError, ValueError):
        raise _Invalido(f"{donde}: unidad_t debe ser de tiempo y unidad_v una unidad conocida") from None
    try:
        tol = lee_tolerancia(o.get("tol", ""), "grafica")
    except ToleranciaInvalida as e:
        raise _Invalido(f"{donde}: {e}") from None
    if tol.absoluta is not None and tol.dimension != parse_unit(uv).dimension:
        raise _Invalido(f"{donde}: la tolerancia absoluta tiene otra dimensión")
    crudos = []
    for k in ("inicial", "final"):
        if not isinstance(o.get(k), dict):
            raise _Invalido(f"{donde}: falta {k} ({{t, v}})")
        crudos.append((k, o[k]))
    extra = o.get("puntos_control") or []
    if not isinstance(extra, list) or len(extra) > MAX_ELEMENTOS:
        raise _Invalido(f"{donde}: puntos_control debe ser una lista corta")
    crudos += [(f"punto {i + 1}", p) for i, p in enumerate(extra)]
    control = []
    for nombre, p in crudos:
        if not isinstance(p, dict) or not set(p) <= {"t", "v", "tol"} or not {"t", "v"} <= set(p):
            raise _Invalido(f"{donde}: {nombre}: {{t, v, tol?}}")
        try:
            t = _cantidad(str(p["t"]), ut)
            v = _cantidad(str(p["v"]), uv)
            tl = lee_tolerancia(p.get("tol", o.get("tol", "")), "grafica") if "tol" in p else tol
        except (RespuestaIlegible, ToleranciaInvalida, UnitError) as e:
            raise _Invalido(f"{donde}: {nombre}: {e}") from None
        if tl.relativa is not None:
            if v == 0:
                raise _Invalido(f"{donde}: {nombre}: tolerancia relativa con valor nulo; "
                                "declara una absoluta")
            ta = Fraction(tl.relativa) * abs(v)
        else:
            if tl.dimension != parse_unit(uv).dimension:
                raise _Invalido(f"{donde}: {nombre}: tolerancia de otra dimensión")
            ta = Fraction(tl.absoluta)
        control.append((nombre, t, v, ta))
    ts = [c[1] for c in control]
    if len(set(ts)) != len(ts):
        raise _Invalido(f"{donde}: dos puntos de control en el mismo instante")
    if control[0][1] >= control[1][1]:
        raise _Invalido(f"{donde}: el instante inicial debe ser anterior al final")
    if any(not control[0][1] <= t <= control[1][1] for t in ts[2:]):
        raise _Invalido(f"{donde}: los puntos de control van entre el inicial y el final")
    return ObjetivoTrazado(base["id"], base["puntos"], base["pista"], tuple(control), ut, uv)


# ---------------------------------------------------------------------------
# etiquetado-de-esquema
# ---------------------------------------------------------------------------

_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_]{0,15}$")


@dataclass(frozen=True)
class ObjetivoEtiquetado:
    id: str
    puntos: Decimal
    pista: str
    universo: frozenset      # refs en mayúsculas (vacío: no se comprueba)
    correctos: frozenset
    modo: str
    tipo: str = "etiquetado-de-esquema"

    def corrige(self, texto, _env) -> Resultado:
        esp = ", ".join(sorted(self.correctos))
        try:
            if not isinstance(texto, str) or not texto.strip():
                raise RespuestaIlegible("respuesta vacía")
            if len(texto) > 120:
                raise RespuestaIlegible("respuesta demasiado larga")
            dados = [p.strip().upper() for p in re.split(r"[;,\s]+", texto.strip()) if p.strip()]
            if any(not _REF.match(p) for p in dados):
                raise RespuestaIlegible("referencia ilegible")
            if len(set(dados)) != len(dados):
                raise RespuestaIlegible("referencia repetida")
            if self.universo and set(dados) - self.universo:
                raise RespuestaIlegible(
                    f"{', '.join(sorted(set(dados) - self.universo))} no está en el esquema")
            if self.modo == "uno" and len(dados) != 1:
                raise RespuestaIlegible("se pide un solo elemento")
        except RespuestaIlegible as e:
            return Resultado("ilegible", Fraction(0), (str(e),), esp)
        aciertos = len(set(dados) & self.correctos)
        fallos = len(dados) - aciertos
        if self.modo == "uno":
            frac = Fraction(aciertos)
        else:
            frac = max(Fraction(0), Fraction(aciertos - fallos, len(self.correctos)))
        notas = []
        if fallos:
            notas.append(f"{fallos} elemento(s) no son los pedidos")
        if self.modo == "todos" and aciertos < len(self.correctos):
            notas.append(f"faltan {len(self.correctos) - aciertos} elemento(s)")
        estado = "correcto" if frac == 1 else "incorrecto" if frac == 0 else "parcial"
        return Resultado(estado, frac, tuple(notas), esp)


def _carga_etiquetado(o: dict, base: dict, donde: str) -> ObjetivoEtiquetado:
    _sobran(o, {"id", "tipo", "puntos", "pista", "universo", "correctos", "modo"}, donde)
    modo = o.get("modo", "uno")
    if modo not in ("uno", "todos"):
        raise _Invalido(f"{donde}: modo debe ser uno o todos")

    def refs(campo):
        v = o.get(campo)
        if v is None and campo == "universo":
            return frozenset()
        if not isinstance(v, list) or not v or any(
                not isinstance(r, str) or not _REF.match(r) for r in v):
            raise _Invalido(f"{donde}: {campo} debe ser una lista de referencias")
        out = frozenset(r.upper() for r in v)
        if len(out) != len(v):
            raise _Invalido(f"{donde}: {campo} con referencias repetidas")
        return out
    universo, correctos = refs("universo"), refs("correctos")
    if universo and not correctos <= universo:
        raise _Invalido(f"{donde}: hay correctos que no están en el universo")
    if universo and correctos == universo:
        raise _Invalido(f"{donde}: todo el esquema es correcto; no hay nada que señalar")
    if modo == "uno" and len(correctos) == 0:
        raise _Invalido(f"{donde}: sin correctos")
    return ObjetivoEtiquetado(base["id"], base["puntos"], base["pista"], universo, correctos, modo)


def carga(tipo: str, o: dict, base: dict, donde: str):
    if tipo == "grafica-asintotica":
        return _carga_asintotica(o, base, donde)
    if tipo == "grafica":
        return _carga_grafica(o, base, donde)
    if tipo == "trazado":
        return _carga_trazado(o, base, donde)
    if tipo == "etiquetado-de-esquema":
        return _carga_etiquetado(o, base, donde)
    raise _Invalido(f"{donde}: tipo {tipo!r}")  # pragma: no cover
