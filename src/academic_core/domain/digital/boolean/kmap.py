# SPDX-License-Identifier: MIT
"""Mapas de Karnaugh de 2 a 6 variables (DL-2, §5.3).

Disposición (la de MIT 6.004 y la mayoría de libros):

- Columnas: las primeras variables (``AB`` en 3 y 4 variables), en código Gray.
- Filas: las siguientes (``C`` o ``CD``), en código Gray.
- 5 y 6 variables: **mapas apilados** de 4×4, uno por valor de la(s) primera(s)
  variable(s) (``A`` en 5; ``AB`` en Gray en 6). La misma celda en dos mapas
  vecinos es adyacente (se avisa al dibujarlo).

Los grupos son cubos (:class:`~qm.Implicante`): un conjunto de celdas es un grupo
válido de Karnaugh **si y solo si** forma un cubo, lo que incluye los grupos que
dan la vuelta por los bordes. Los grupos del alumno se revisan con
:func:`revisar_grupos`; la solución mínima sale de Quine-McCluskey (``qm``).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from academic_core.domain.digital.boolean.expr import to_text
from academic_core.domain.digital.boolean.qm import (
    Implicante,
    ResultadoQM,
    coste_de,
    implicante_de_celdas,
    quine_mccluskey,
)
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import lineas as _lineas
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.bool.kmap.w.ceros_parentesis": " (ceros)",
    "dd.bool.kmap.w.unos": "unos",
    "dd.bool.kmap.w.ceros": "ceros",
    "dd.bool.kmap.w.vale": "vale",
    "dd.bool.kmap.w.valen": "valen",
    "dd.bool.kmap.mapas_karnaugh_van_variables": "los mapas de Karnaugh van de {min_variables_k} a {max_variables_k} "
                                                 "variables",
    "dd.bool.kmap.nombres_valores_longitud_incorrecta": "nombres o valores con longitud incorrecta",
    "dd.bool.kmap.cada_celda_vale_0": "cada celda vale 0, 1 o X",
    "dd.bool.kmap.dos_mapas_apilados_uno": "Dos mapas apilados (uno por valor de {v}): la misma celda en los dos mapas "
                                           "es adyacente.",
    "dd.bool.kmap.cuatro_mapas_apilados_gray": "Cuatro mapas apilados en Gray por {v} (00, 01, 11, 10): la misma celda "
                                               "en mapas vecinos es adyacente, y el primero con el último.",
    "dd.bool.kmap.mapas_karnaugh_van_variables_2": "los mapas de Karnaugh van de {min_variables_k} a {max_variables_k} "
                                                   "variables",
    "dd.bool.kmap.celda_no_puede_ser": "una celda no puede ser 1 e indiferente a la vez",
    "dd.bool.kmap.indice_fuera_rango": "índice fuera de rango: {i}",
    "dd.bool.kmap.ninguna_variable_cambia_grupo": "ninguna variable cambia: el grupo es una sola celda",
    "dd.bool.kmap.cambia_dentro_grupo_elimina": "{v} cambia dentro del grupo y se elimina",
    "dd.bool.kmap.cambian_dentro_grupo_eliminan": "{v} y {v2} cambian dentro del grupo y se eliminan",
    "dd.bool.kmap.usa_indiferente": "; usa el indiferente {v}",
    "dd.bool.kmap.usa_indiferentes": "; usa los indiferentes {v}",
    "dd.bool.kmap.tiene_celdas_fuera_mapa": "tiene celdas fuera del mapa (0 a {v})",
    "dd.bool.kmap.tiene_celdas_tamano_debe": "tiene {n} celdas: el tamaño debe ser potencia de 2",
    "dd.bool.kmap.sus_celdas_no_forman": "sus celdas no forman un rectángulo de Karnaugh (recuerda que los bordes "
                                         "opuestos se tocan)",
    "dd.bool.kmap.solo_cubre_indiferentes_no": "solo cubre indiferentes: no hace falta",
    "dd.bool.kmap.no_maximal_puede_ampliar": "no es maximal: se puede ampliar a las celdas {v} → {v2}",
    "dd.bool.kmap.faltan_cubrir": "Faltan por cubrir {v} {v2}.",
    "dd.bool.kmap.grupo_sobra_sus_ya": "El grupo {k} sobra: sus {v} ya están cubiertos por otros grupos.",
    "dd.bool.kmap.cobertura_minima_f": "Cobertura mínima: F = {expresion} ({v}).",
    "dd.bool.kmap.cobertura_correcta_pero_no": "La cobertura es correcta pero no mínima ({v}); el mínimo tiene {v2}: F "
                                               "= {v3}.",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.bool.kmap.a.grupo_celdas": "Grupo {numero}{que}: celdas {v} → {term} ({motivo}{extra})",
    "dd.bool.kmap.a.esta_vacio": "está vacío",
    "dd.bool.kmap.a.incluye": "incluye {v} {v2}, que {v3} {prohibido}",
    "dd.bool.kmap.a.celda": "la celda",
    "dd.bool.kmap.a.celdas": "las celdas",
    # añadidas con el convertidor (DL-13 corte 21)
}
registrar(TEXTOS)

MIN_VARIABLES_K, MAX_VARIABLES_K = 2, 6
UNO, CERO, INDIF = "1", "0", "X"


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_KMAP: {msg}"), msg)


def _gray(k: int) -> tuple[int, ...]:
    return tuple(i ^ (i >> 1) for i in range(1 << k))


def _bits(code: int, k: int) -> str:
    return format(code, f"0{k}b") if k else ""


@dataclass(frozen=True)
class MapaK:
    n: int
    nombres: tuple[str, ...]
    valores: tuple[str, ...]      # por índice de fila: "0", "1" o "X"

    def __post_init__(self):
        if not MIN_VARIABLES_K <= self.n <= MAX_VARIABLES_K:
            raise _bad(_m("dd.bool.kmap.mapas_karnaugh_van_variables", min_variables_k=_v(MIN_VARIABLES_K),
                          max_variables_k=_v(MAX_VARIABLES_K)))
        if len(self.nombres) != self.n or len(self.valores) != 1 << self.n:
            raise _bad(_m("dd.bool.kmap.nombres_valores_longitud_incorrecta"))
        if any(v not in (UNO, CERO, INDIF) for v in self.valores):
            raise _bad(_m("dd.bool.kmap.cada_celda_vale_0"))

    # -- disposición -----------------------------------------------------------------
    @property
    def k_sub(self) -> int:
        return max(0, self.n - 4)

    @property
    def k_col(self) -> int:
        return (self.n - self.k_sub + 1) // 2

    @property
    def k_fil(self) -> int:
        return self.n - self.k_sub - self.k_col

    @property
    def vars_sub(self) -> tuple[str, ...]:
        return self.nombres[:self.k_sub]

    @property
    def vars_col(self) -> tuple[str, ...]:
        return self.nombres[self.k_sub:self.k_sub + self.k_col]

    @property
    def vars_fil(self) -> tuple[str, ...]:
        return self.nombres[self.k_sub + self.k_col:]

    def indice(self, sub: int, fila: int, col: int) -> int:
        s, c, f = _gray(self.k_sub)[sub], _gray(self.k_col)[col], _gray(self.k_fil)[fila]
        return (s << (self.k_col + self.k_fil)) | (c << self.k_fil) | f

    def posicion(self, i: int) -> tuple[int, int, int]:
        f = i & ((1 << self.k_fil) - 1)
        c = (i >> self.k_fil) & ((1 << self.k_col) - 1)
        s = i >> (self.k_col + self.k_fil)
        return _gray(self.k_sub).index(s), _gray(self.k_fil).index(f), _gray(self.k_col).index(c)

    @property
    def submapas(self) -> int:
        return 1 << self.k_sub

    @property
    def filas(self) -> int:
        return 1 << self.k_fil

    @property
    def columnas(self) -> int:
        return 1 << self.k_col

    def etiqueta_sub(self, s: int) -> str:
        if not self.k_sub:
            return ""
        return f"{''.join(self.vars_sub)} = {_bits(_gray(self.k_sub)[s], self.k_sub)}"

    def etiquetas_col(self) -> tuple[str, ...]:
        return tuple(_bits(c, self.k_col) for c in _gray(self.k_col))

    def etiquetas_fil(self) -> tuple[str, ...]:
        return tuple(_bits(f, self.k_fil) for f in _gray(self.k_fil))

    @property
    def aviso(self) -> str:
        if self.n == 5:
            return (_m("dd.bool.kmap.dos_mapas_apilados_uno", v=_v(self.nombres[0])))
        if self.n == 6:
            return (_m("dd.bool.kmap.cuatro_mapas_apilados_gray", v=_v(''.join(self.vars_sub))))
        return ""

    def celdas_de(self, imp: Implicante) -> tuple[int, ...]:
        return imp.minterminos()

    def texto(self, grupos: Sequence[Implicante] = (), letras: str | None = None) -> str:
        """Mapa en texto; con grupos, cada celda lleva las letras de los grupos que la cubren
        (``letras[i]`` para el grupo ``i``; por defecto a, b, c…)."""
        letras = letras or "abcdefghijklmnopqrstuvwxyz"
        cab_c, cab_f = "".join(self.vars_col), "".join(self.vars_fil)
        w = max(3, self.k_col + 1, len(grupos) + 2)
        out = []
        for s in range(self.submapas):
            if self.k_sub:
                out.append(self.etiqueta_sub(s))
            out.append(f"{cab_f:>{max(2, self.k_fil + 1)}}\\{cab_c}")
            out.append(" " * (max(2, self.k_fil + 1) + 1)
                       + "".join(f"{e:^{w}}" for e in self.etiquetas_col()))
            for f, ef in enumerate(self.etiquetas_fil()):
                celdas = []
                for c in range(self.columnas):
                    i = self.indice(s, f, c)
                    marca = "".join(letras[g] for g, imp in enumerate(grupos) if imp.cubre(i))
                    celdas.append(f"{self.valores[i] + marca:^{w}}")
                out.append(f"{ef:>{max(2, self.k_fil + 1)}} " + "".join(celdas))
            out.append("")
        if self.aviso:                  # el aviso va al final: ``rstrip`` no cambiaría nada
            out.append(self.aviso)
            return _lineas(out)
        return "\n".join(out).rstrip()

    # -- datos -----------------------------------------------------------------------
    def unos(self) -> tuple[int, ...]:
        return tuple(i for i, v in enumerate(self.valores) if v == UNO)

    def ceros(self) -> tuple[int, ...]:
        return tuple(i for i, v in enumerate(self.valores) if v == CERO)

    def indiferentes(self) -> tuple[int, ...]:
        return tuple(i for i, v in enumerate(self.valores) if v == INDIF)

    def resolver(self, forma: str = "sop", criterio: str = "literales",
                 not_gratis: bool = True) -> ResultadoQM:
        return quine_mccluskey(self.n, self.unos(), self.indiferentes(), nombres=self.nombres,
                               forma=forma, criterio=criterio, not_gratis=not_gratis)


def mapa(nombres: Sequence[str], unos: Iterable[int], indiferentes: Iterable[int] = ()) -> MapaK:
    nombres = tuple(nombres)
    n = len(nombres)
    if not MIN_VARIABLES_K <= n <= MAX_VARIABLES_K:
        raise _bad(_m("dd.bool.kmap.mapas_karnaugh_van_variables_2", min_variables_k=_v(MIN_VARIABLES_K),
                      max_variables_k=_v(MAX_VARIABLES_K)))
    vals = [CERO] * (1 << n)
    u, d = set(unos), set(indiferentes)
    if u & d:
        raise _bad(_m("dd.bool.kmap.celda_no_puede_ser"))
    for i in u | d:
        if not 0 <= i < 1 << n:
            raise _bad(_m("dd.bool.kmap.indice_fuera_rango", i=_v(i)))
    for i in u:
        vals[i] = UNO
    for i in d:
        vals[i] = INDIF
    return MapaK(n, nombres, tuple(vals))


# -- explicación de grupos -------------------------------------------------------------

def explicar_grupo(m: MapaK, imp: Implicante, numero: int, forma: str = "sop") -> str:
    celdas = imp.minterminos()
    elim = imp.eliminadas(m.nombres)
    term = to_text(imp.expr(m.nombres, forma))
    if not elim:
        motivo = _m("dd.bool.kmap.ninguna_variable_cambia_grupo")
    elif len(elim) == 1:
        motivo = _m("dd.bool.kmap.cambia_dentro_grupo_elimina", v=_v(elim[0]))
    else:
        motivo = _m("dd.bool.kmap.cambian_dentro_grupo_eliminan", v=_v(', '.join(elim[:-1])), v2=_v(elim[-1]))
    xs = [c for c in celdas if m.valores[c] == INDIF]
    extra = ""
    if xs:
        extra = (_m("dd.bool.kmap.usa_indiferente", v=_v(xs[0])) if len(xs) == 1 else
                 _m("dd.bool.kmap.usa_indiferentes", v=_v(', '.join(map(str, xs)))))
    que = "" if forma == "sop" else _m("dd.bool.kmap.w.ceros_parentesis")
    return _m("dd.bool.kmap.a.grupo_celdas", numero=_v(numero), que=_v(que), v=_v(', '.join(map(str, celdas))),
              term=_v(term), motivo=_v(motivo), extra=_v(extra))


def explicar_solucion(m: MapaK, res: ResultadoQM, indice: int = 0) -> tuple[str, ...]:
    s = res.soluciones[indice]
    return tuple(explicar_grupo(m, p, i, res.forma) for i, p in enumerate(s.implicantes, 1))


# -- revisión de los grupos del alumno -------------------------------------------------

@dataclass(frozen=True)
class Diagnostico:
    numero: int
    celdas: tuple[int, ...]
    valido: bool
    implicante: Implicante | None
    mensajes: tuple[str, ...]


@dataclass(frozen=True)
class Revision:
    grupos: tuple[Diagnostico, ...]
    sin_cubrir: tuple[int, ...]
    sobran: tuple[int, ...]           # números de grupo redundantes
    correcta: bool                    # cubre todo, sin errores, sin grupos que sobran
    minima: bool | None               # None si no es correcta
    mensajes: tuple[str, ...]
    expresion: str | None


def revisar_grupos(m: MapaK, grupos: Sequence[Iterable[int]], forma: str = "sop",
                   criterio: str = "literales") -> Revision:
    """Valida los grupos dibujados por el alumno (§5.3)."""
    objetivo, prohibido = (UNO, CERO) if forma == "sop" else (CERO, UNO)
    diags: list[Diagnostico] = []
    total = 1 << m.n
    sol = m.resolver(forma, criterio)
    primos = set(sol.primos)
    for k, g in enumerate(grupos, 1):
        cs = tuple(sorted(set(g)))
        msgs: list[str] = []
        imp = None
        if not cs:
            msgs.append(_m("dd.bool.kmap.a.esta_vacio"))
        elif any(not isinstance(c, int) or not 0 <= c < total for c in cs):
            msgs.append(_m("dd.bool.kmap.tiene_celdas_fuera_mapa", v=_v(total - 1)))
        else:
            if len(cs) & (len(cs) - 1):
                msgs.append(_m("dd.bool.kmap.tiene_celdas_tamano_debe", n=_v(len(cs))))
            imp = implicante_de_celdas(m.n, cs)
            if imp is None and not msgs:
                msgs.append(_m("dd.bool.kmap.sus_celdas_no_forman"))
            malas = [c for c in cs if m.valores[c] == prohibido]
            if malas:
                msgs.append(_m("dd.bool.kmap.a.incluye",
                               v=_v(_m("dd.bool.kmap.a.celda") if len(malas) == 1 else _m("dd.bool.kmap.a.celdas")),
                               v2=_v(', '.join(map(str, malas))),
                               v3=_m("dd.bool.kmap.w.vale") if len(malas) == 1 else _m("dd.bool.kmap.w.valen"),
                               prohibido=_v(prohibido)))
            elif imp is not None and all(m.valores[c] == INDIF for c in cs):
                msgs.append(_m("dd.bool.kmap.solo_cubre_indiferentes_no"))
            elif imp is not None and imp not in primos:
                mayor = next(p for p in sorted(primos, key=lambda p: -len(p.minterminos()))
                             if p.contiene(imp))
                msgs.append(_m("dd.bool.kmap.no_maximal_puede_ampliar", v=_v(', '.join(map(str, mayor.minterminos()))),
                               v2=_v(to_text(mayor.expr(m.nombres, forma)))))
                imp_ok = True  # válido pero mejorable
                diags.append(Diagnostico(k, cs, imp_ok, imp, tuple(msgs)))
                continue
        diags.append(Diagnostico(k, cs, not msgs, imp if not msgs else None, tuple(msgs)))

    validos = [d for d in diags if d.valido]
    objetivos = [i for i, v in enumerate(m.valores) if v == objetivo]
    cubiertas = {c for d in validos for c in d.celdas}
    sin = tuple(c for c in objetivos if c not in cubiertas)
    sobran = []
    for d in reversed(validos):   # el último grupo dibujado es el primero en sobrar
        otros = {c for e in validos if e is not d and e.numero not in sobran for c in e.celdas}
        if all(c in otros for c in d.celdas if m.valores[c] == objetivo):
            sobran.append(d.numero)
    sobran.sort()
    mensajes: list[str] = []
    if sin:
        mensajes.append(_m("dd.bool.kmap.faltan_cubrir",
                           v=_v(_m("dd.bool.kmap.a.celda") if len(sin) == 1 else _m("dd.bool.kmap.a.celdas")),
                           v2=_v(', '.join(map(str, sin)))))
    for k in sobran:
        mensajes.append(_m("dd.bool.kmap.grupo_sobra_sus_ya", k=_v(k),
                           v=_m("dd.bool.kmap.w.unos") if forma == 'sop' else _m("dd.bool.kmap.w.ceros")))
    errores = [d for d in diags if not d.valido]
    no_max = [d for d in diags if d.valido and d.mensajes]
    correcta = not errores and not sin and not sobran
    minima = None
    expresion = None
    if not errores and not sin:
        imps = [d.implicante for d in validos]
        c = coste_de(imps, forma)
        best = sol.minima.coste
        from academic_core.domain.digital.boolean.expr import and_, or_
        e = (or_ if forma == "sop" else and_)(*(p.expr(m.nombres, forma) for p in imps))
        expresion = to_text(e)
        if correcta:
            minima = c.clave(criterio) == best.clave(criterio) and not no_max
            if minima:
                mensajes.append(_m("dd.bool.kmap.cobertura_minima_f", expresion=_v(expresion), v=_v(c.texto())))
            else:
                mensajes.append(_m("dd.bool.kmap.cobertura_correcta_pero_no", v=_v(c.texto()), v2=_v(best.texto()),
                                   v3=_v(sol.minima.texto())))
    return Revision(tuple(diags), sin, tuple(sobran), correcta, minima, tuple(mensajes), expresion)
