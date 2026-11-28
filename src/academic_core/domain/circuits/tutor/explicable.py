# SPDX-License-Identifier: MIT
"""CI-14 (§16.1): lo que se explica. Una vista común de las trazas del laboratorio.

La explicación **sale de la traza del motor**, no de texto libre. El laboratorio tiene tres
orígenes de traza y este módulo los lleva a una sola forma (``Explicable``) **sin recalcular
nada**; solo copia y da formato:

- ``desde_informe_dc``: ``InformeDC`` de ``circuits/solver.py`` (nodos, mallas, MNA, Thevenin,
  Norton, superposición, Millman, serie/paralelo) con su ``Traza`` de §4 y su sello.
- ``desde_resultado``: ``Resultado`` de las calculadoras (CI-8/CI-9: BJT, MOS, diodo, línea,
  filtros, transitorio, convertidores…) con su ``Traza`` y su sello.
- ``desde_e0`` (en ``application/circuits_tutor_e0.py``, porque el dominio de circuitos no importa la capa de
  trazas E0): ``ExecutionTrace`` de E0 (AC, transitorio, Newton, GUM, Routh, reflexión…).

Todo lo que se muestra al alumno sale de aquí; ``contexto()`` devuelve lo que el verificador de
cifras acepta como «dicho por el motor».
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction

from academic_core.domain.circuits.tutor.cifras import Contexto

VERIFICADO, NUMERICO, NO_VERIFICADO, NINGUNO = "verificado", "numerico", "no_verificado", "ninguno"
SELLOS = (VERIFICADO, NUMERICO, NO_VERIFICADO, NINGUNO)
MAX_PASOS = 400


class ExplicableInvalido(ValueError):
    pass


@dataclass(frozen=True)
class PasoE:
    n: int
    fase: str
    metodo: str
    regla: str
    antes: str = ""
    despues: str = ""
    sustitucion: str = ""
    motivo: str = ""
    motivo_no: str = ""
    hipotesis: tuple = ()          # ((texto, estado), …)
    comprobacion: str = ""
    unidades: str = ""


@dataclass(frozen=True)
class ResultadoE:
    nombre: str
    valor: str          # exacto (Decimal / fracción como texto) tal como lo dio el motor
    unidad: str = ""
    mostrar: str = ""   # lo que se enseña: ≤ 4 cifras y prefijo SI


@dataclass(frozen=True)
class SelloE:
    veredicto: str
    segundo_camino: str = ""
    detalle: str = ""

    def __post_init__(self):
        if self.veredicto not in SELLOS:
            raise ExplicableInvalido(f"sello desconocido {self.veredicto!r}")


@dataclass(frozen=True)
class Explicable:
    fuente: str                     # informe-dc | resultado | e0
    operacion: str
    titulo: str
    metodo: str
    pasos: tuple
    resultados: tuple
    hipotesis: tuple                # ((texto, estado), …)
    sello: SelloE
    validez: str = ""
    convenciones: tuple = ()        # ((clave, valor), …)
    digest: str = ""
    componentes: tuple = ()         # referencias de componente/nodo citadas por el motor

    def __post_init__(self):
        if not self.pasos:
            raise ExplicableInvalido("una explicación sin pasos no es una explicación")
        if len(self.pasos) > MAX_PASOS:
            raise ExplicableInvalido(f"más de {MAX_PASOS} pasos")

    def contexto(self) -> Contexto:
        """Todo lo que el motor dijo: números, nombres y unidades (para el verificador)."""
        c = Contexto()
        for r in self.resultados:
            c.anade_texto(f"{r.nombre} = {r.valor} {r.unidad}")
            c.anade_texto(r.mostrar)
            c.anade_numero(r.valor, r.unidad or None)
        for p in self.pasos:
            for t in (p.fase, p.metodo, p.regla, p.antes, p.despues, p.sustitucion, p.motivo,
                      p.motivo_no, p.comprobacion, p.unidades):
                c.anade_texto(t)
            for h, e in p.hipotesis:
                c.anade_texto(h)
        for h, _e in self.hipotesis:
            c.anade_texto(h)
        for t in (self.titulo, self.metodo, self.validez, self.sello.segundo_camino,
                  self.sello.detalle, self.operacion):
            c.anade_texto(t)
        for k, v in self.convenciones:
            c.anade_texto(f"{k}: {v}")
        for x in self.componentes:
            c.nombres.add(x)
        return c

    @property
    def verificada(self) -> bool:
        return self.sello.veredicto in (VERIFICADO, NUMERICO)


# -- formato ------------------------------------------------------------------------------------

def _dec(x) -> Decimal | None:
    try:
        if isinstance(x, Fraction):
            with localcontext() as ctx:
                ctx.prec = 60
                return Decimal(x.numerator) / Decimal(x.denominator)
        if isinstance(x, bool):
            return None
        return x if isinstance(x, Decimal) else Decimal(str(x))
    except Exception:  # noqa: BLE001 - un valor que no es número no se formatea
        return None


def muestra(valor, unidad: str = "", cifras: int = 4) -> str:
    """El valor como se enseña: ≤ ``cifras`` cifras, prefijo SI, punto decimal. Un valor que no
    es número se devuelve como texto. Nunca añade cifras que el valor no tenga."""
    d = _dec(valor)
    if d is None or not d.is_finite():
        return str(valor)
    u = {"ohm": "Ω"}.get(unidad, unidad)
    if u in ("V", "A", "W", "F", "H", "Hz", "Ω", "s", "S", "J"):
        from academic_core.domain.circuits.circuits.prefijos_si import valor_ingenieria
        from academic_core.domain.circuits.units import Quantity, parse_unit
        try:
            t = valor_ingenieria(Quantity(d, parse_unit("ohm" if u == "Ω" else u)), cifras)
            return t.replace(",", ".").replace("−", "-").replace("≈", "").strip()
        except Exception:  # noqa: BLE001 - cae al formato simple
            pass
    if d == 0:
        return f"0 {u}".strip() if u and u != "1" else "0"
    with localcontext() as ctx:
        ctx.prec = cifras
        r = +d
    t = format(r.normalize(), "f") if abs(r) >= Decimal("1e-4") and abs(r) < Decimal("1e9") else format(r, "e")
    return f"{t} {u}".strip() if u and u != "1" else t


def _hip(h) -> tuple:
    """(texto, estado) de una hipótesis de §4 (objeto ``Hipotesis``) o de un texto suelto."""
    if hasattr(h, "texto") and hasattr(h, "estado"):
        return (str(h.texto), str(h.estado))
    return (str(h), "SUPUESTA")


def _sello_pasos(s) -> SelloE:
    """Sello de `pasos.Sello` o de `contrato.Sello`; ``None`` → ninguno (honesto)."""
    if s is None:
        return SelloE(NINGUNO, "", "el motor no dejó sello de segundo camino")
    seg = getattr(s, "metodo_2", None) or getattr(s, "metodo", "") or ""
    det = getattr(s, "detalle", "") or ""
    v = str(getattr(s, "veredicto", ""))
    if v == "verificado":
        return SelloE(VERIFICADO, seg, det)
    if v == "numerico":
        return SelloE(NUMERICO, seg, det)
    return SelloE(NO_VERIFICADO, seg, det or f"veredicto {v}")


def _digest(*partes) -> str:
    return hashlib.sha256("\n".join(str(p) for p in partes).encode()).hexdigest()[:16]


# -- adaptadores -----------------------------------------------------------------------------

def desde_informe_dc(inf) -> Explicable:
    """``InformeDC`` (``circuits/solver.resolver_dc``)."""
    pasos = []
    for k, p in enumerate(inf.traza.pasos, start=1):
        pasos.append(PasoE(k, p.fase, p.metodo, p.regla, p.antes, p.despues, p.sustitucion,
                           p.motivo, p.motivo_no, tuple(_hip(h) for h in p.hipotesis),
                           p.comprobacion, p.unidades))
    res = []
    for n in sorted(inf.solucion.tensiones):
        v = inf.solucion.tensiones[n]
        res.append(ResultadoE(f"V({n})", str(_dec(v)), "V", muestra(v, "V")))
    for ref in sorted(inf.solucion.corrientes):
        v = inf.solucion.corrientes[ref]
        res.append(ResultadoE(f"I({ref})", str(_dec(v)), "A", muestra(v, "A")))
    for k, v in sorted(inf.equivalente.items()):
        d = _dec(v)
        res.append(ResultadoE(str(k), str(d if d is not None else v), "", muestra(v)))
    hips = tuple(_hip(h) for h in inf.hipotesis)
    comp = tuple(sorted({*inf.solucion.tensiones, *inf.solucion.corrientes}))
    return Explicable("informe-dc", f"dc:{inf.objetivo}", f"Resolución DC ({inf.objetivo})",
                      inf.metodo, tuple(pasos), tuple(res), hips, _sello_pasos(inf.sello),
                      "red lineal resistiva en continua", (), inf.digest, comp)


def desde_transitorio(sol, traza) -> Explicable:
    """``SolucionTransitorio`` de ``circuits/transitorio.solve_transitorio`` (§4.7) con la ``Traza``
    que se le pasó. El sello es **numérico**: el solver contrasta cada tramo con el transitorio
    numérico y, si se aparta, no devuelve la solución; si no hubo paso VERIFY, no hay sello."""
    pasos = tuple(PasoE(k, p.fase, p.metodo, p.regla, p.antes, p.despues, p.sustitucion,
                        p.motivo, p.motivo_no, tuple(_hip(h) for h in p.hipotesis),
                        p.comprobacion, p.unidades)
                  for k, p in enumerate(traza.pasos, start=1))
    u = sol.unidad_x
    res = []
    for k, tr in enumerate(sol.tramos):
        sufijo = f" (tramo {k})" if len(sol.tramos) > 1 else ""
        for nombre, v, un in ((f"x(0+){sufijo}", tr.x0, u), (f"x(∞){sufijo}", tr.xinf, u),
                              (f"τ{sufijo}", tr.tau, "s")):
            d = _dec(v)
            res.append(ResultadoE(nombre, str(d if d is not None else v), un, muestra(v, un)))
        f = tr.formula.split("=", 1)[1].strip() if tr.formula.startswith("x(t) =") else tr.formula
        res.append(ResultadoE(f"x(t){sufijo}", f, "", f))
    verif = [p for p in traza.pasos if p.fase == "VERIFY"]
    sello = (SelloE(NUMERICO, "transitorio numérico (TR) del mismo circuito",
                    "; ".join(f"{p.regla}: {p.despues}" for p in verif))
             if verif else SelloE(NINGUNO, "", "el solver no dejó paso de verificación"))
    return Explicable("transitorio", f"transitorio:{sol.elemento}",
                      f"Transitorio de {sol.elemento}", "TRES_CONSTANTES", pasos, tuple(res), (),
                      sello, "un almacenador (o grupo reducible) y excitación DC a tramos", (),
                      traza.digest(), (sol.elemento,))


def desde_fasorial(inf) -> Explicable:
    """``InformeFasorial`` de ``circuits/fasores.solve_fasorial`` (régimen permanente sinusoidal):
    tensiones y corrientes como módulo y fase (rad, como las da el motor) y potencias P y Q por
    rama, con las **convenciones que el solver declaró** (amplitud y exponencial)."""
    pasos = tuple(PasoE(k, p.fase, p.metodo, p.regla, p.antes, p.despues, p.sustitucion,
                        p.motivo, p.motivo_no, tuple(_hip(h) for h in p.hipotesis),
                        p.comprobacion, p.unidades)
                  for k, p in enumerate(inf.traza.pasos, start=1))
    if not pasos:
        raise ExplicableInvalido("el informe fasorial no trae pasos")
    res = []
    for n in sorted(inf.tensiones):
        if n == "0":
            continue
        m, f = inf.tensiones[n]
        res.append(ResultadoE(f"|V({n})|", str(_dec(m)), "V", muestra(m, "V")))
        res.append(ResultadoE(f"arg V({n})", str(_dec(f)), "rad", muestra(f, "rad")))
    for ref in sorted(inf.corrientes):
        m, f = inf.corrientes[ref]
        res.append(ResultadoE(f"|I({ref})|", str(_dec(m)), "A", muestra(m, "A")))
        res.append(ResultadoE(f"arg I({ref})", str(_dec(f)), "rad", muestra(f, "rad")))
    for ref in sorted(inf.potencias):
        pp, qq = inf.potencias[ref]
        res.append(ResultadoE(f"P({ref})", str(_dec(pp)), "W", muestra(pp, "W")))
        res.append(ResultadoE(f"Q({ref})", str(_dec(qq)), "var", muestra(qq, "var")))
    comp = tuple(sorted({*inf.corrientes, *(n for n in inf.tensiones if n != "0")}))
    return Explicable("fasorial", f"fasorial:{inf.frecuencia}", f"Régimen sinusoidal a {inf.frecuencia}",
                      "FASORES", pasos, tuple(res), (), _sello_pasos(inf.sello),
                      "circuito lineal en régimen permanente sinusoidal",
                      tuple(sorted((str(k), str(v)) for k, v in inf.convenciones.items())),
                      inf.digest or inf.traza.digest(), comp)


def desde_resultado(r) -> Explicable:
    """``Resultado`` de una calculadora (``circuits/contrato.py``)."""
    pasos = []
    for k, p in enumerate(r.traza.pasos, start=1):
        # 2026-11-27: la etiqueta del paso («comprobación de la hipótesis») se perdía y el título
        # era solo la regla («bjt-q»), igual en todos los pasos de la calculadora
        titulo = f"{p.regla}: {p.etiqueta}" if getattr(p, "etiqueta", "") else p.regla
        pasos.append(PasoE(k, "CALC", r.id, titulo, p.antes, p.despues,
                           r.sustitucion if k == 1 else "", p.motivo, "", (), "", r.unidades))
    if not pasos:
        raise ExplicableInvalido("el resultado no trae pasos")
    res = []
    v = r.valor
    items = v.items() if isinstance(v, dict) else [("valor", v)]
    for nombre, val in items:
        d = _dec(val)
        if d is not None and not isinstance(val, str):
            unidad = "" if isinstance(v, dict) else r.unidades
            res.append(ResultadoE(str(nombre), str(d), unidad, muestra(val, unidad)))
        else:
            res.append(ResultadoE(str(nombre), str(val), "", str(val)))
    s = r.sello
    ver = {"verificado": VERIFICADO}.get(str(s.veredicto), NO_VERIFICADO)
    sello = SelloE(ver, s.metodo, s.detalle if ver == VERIFICADO else
                   f"{s.veredicto}: {s.detalle}".strip(": "))
    return Explicable("resultado", r.id, r.id, r.id, tuple(pasos), tuple(res),
                      tuple((str(h), "SUPUESTA") for h in r.hipotesis), sello, r.validez,
                      tuple(r.convenciones), r.digest, ())


# -- sobre el esquema (§16.3) -------------------------------------------------------------------

def elementos_citados(p: PasoE, referencias, nudos) -> tuple:
    """(referencias de componente, nodos) que el paso ``p`` nombra, para pintarlos en el esquema.
    Solo coincidencias exactas de palabra (distingue mayúsculas): ``R1`` no encaja con ``R10``."""
    import re
    texto = " ".join((p.regla, p.antes, p.despues, p.sustitucion, p.motivo, p.comprobacion))
    palabras = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", texto[:20_000]))
    palabras |= {m for m in re.findall(r"\(([A-Za-z0-9_]+)\)", texto[:20_000])}
    refs = tuple(sorted(r for r in referencias if r in palabras))
    nets = tuple(sorted(n for n in nudos if n in palabras and n not in refs))
    return refs, nets
