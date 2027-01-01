# SPDX-License-Identifier: MIT
"""Quine-McCluskey y método de Petrick (DL-2, §5.4): mínimo **certificado**.

Entrada: número de variables, índices de los unos y de los indiferentes (``X``).
Salida (:class:`ResultadoQM`):

1. **Tabulación** por número de unos; se combinan pares que difieren en un bit y
   se marca ``✓`` lo combinado. Lo no combinado son los **implicantes primos**.
2. **Tabla de cobertura** (primos frente a unos; los indiferentes no son
   columnas). Reducciones, cada una registrada como paso:

   - **esenciales**: la única fila que cubre una columna;
   - **dominancia de columnas**: si toda fila que cubre ``b`` cubre también ``a``,
     ``a`` sobra (exacta: no cambia el conjunto de coberturas);
   - **dominancia de filas**: solo cuando el coste es aditivo por término
     (``literales``, ``terminos``) y la fila dominada cuesta **estrictamente**
     más. Con empate de coste no se quita, para no perder soluciones mínimas.

3. **Petrick** sobre lo que queda (el «núcleo cíclico»): producto de sumas,
   expandido con absorción. Da todas las coberturas irredundantes. Si pasa de
   ``MAX_PETRICK_ESCRITO`` productos (demasiados para escribirlos), el núcleo se resuelve por
   **ramificación y poda** exacta (``_cobertura_minima``, DL-13): solo se descartan
   ramas cuya cota inferior ya supera la mejor clave, así que da las mismas coberturas
   mínimas que Petrick (hasta ``MAX_SOLUCIONES``; si se recorta la lista, el mínimo
   sigue certificado y ``todas_las_soluciones`` es falso).
4. **Todas las soluciones mínimas** según el criterio de coste (§5.4): todas las
   coberturas con la clave mínima, ordenadas de forma determinista.

Por qué es exacto: con estos costes una cobertura mínima usa solo primos (un
implicante no primo tiene más literales y las mismas o más variables negadas) y
es irredundante (quitar un término nunca sube el coste; cada clave incluye un
componente que crece con cada término). Petrick enumera **todas** las
coberturas irredundantes del núcleo, y las reducciones aplicadas no eliminan
ninguna cobertura de coste mínimo; la ramificación y poda recorre todas las
coberturas salvo las que su cota demuestra más caras (con los criterios de literales
y de términos, la cota incluye la relajación lagrangiana de la cobertura, que toda
cobertura respeta, y solo poda con desigualdad estricta). Si se supera el tope de la
poda (``tope_nodos``), el resultado se marca **no certificado** (falla cerrado) y
se da una cobertura voraz verificada.

Solver entero opcional (DL-13 corte 25): con los criterios de literales y de términos,
si ``scipy`` está instalado (``pip install scipy``; no se declara como extra porque
la regla D10 del proyecto, `test_circuits_ci16_dependencias.py`, no admite ``scipy`` entre las
dependencias de la aplicación), el núcleo cíclico se resuelve antes con
programación lineal entera (HiGHS, :func:`_cobertura_highs`). Su solución se verifica con
el motor y se usa como cota de la ramificación y poda, que así suele demostrar el mínimo
por sí misma y lista los empates. Si la poda supera su tope, el mínimo queda certificado
solo por HiGHS (``certificado_por == "highs"``, con una solución y ``todas_las_soluciones``
falso), y solo si HiGHS informa de óptimo con hueco cero. Sin ``scipy`` todo es como antes.

Producto de sumas (``forma="pos"``): se minimizan los **ceros** (la función
complementada) y cada implicante se lee como suma con las variables negadas
donde el bit vale 1, igual que un maxitérmino.

Multisalida (§4.9): :func:`qm_multisalida`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from itertools import combinations, product

from academic_core.domain.digital.boolean.expr import (
    BoolExpr,
    Const,
    Not,
    Var,
    and_,
    or_,
    to_text,
)
from academic_core.domain.digital.control import Cancelado, comprobar
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import error as _err
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import lineas as _lineas
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import palabra as _palabra
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.bool.qm.mas_implicantes_primos_demasiado": "más de {max_primos} implicantes primos: demasiado grande para "
                                                   "Quine-McCluskey exacto",
    "dd.bool.qm.soluciones_minimas": "; {k} soluciones mínimas",
    "dd.bool.qm.listan_soluciones_minimas_puede": "; se listan {k} soluciones mínimas y puede haber más",
    "dd.bool.qm.minima_certificada_quine_mccluskey": "✔ Mínima certificada (Quine-McCluskey + Petrick, {v}{extra})",
    "dd.bool.qm.minima_certificada_highs": "✔ Mínima certificada ({v}; demostrada con programación lineal entera, "
                                           "HiGHS; se lista una solución y puede haber más)",
    "dd.bool.qm.poda_supera_tope_highs": "La ramificación y poda supera el tope de {v} nodos; el mínimo lo demuestra la "
                                         "programación lineal entera (HiGHS) y el motor verifica la cobertura.",
    "dd.bool.qm.highs_demuestra_poda_confirma": "La programación lineal entera (HiGHS) da una cobertura de partida; la "
                                                "ramificación y poda demuestra que es mínima y busca los empates.",
    "dd.bool.qm.verificada_no_certificada_como": "✔ Verificada · ⚠ no certificada como mínima (se superó el tope de "
                                                 "Petrick)",
    "dd.bool.qm.no_hay_unos_cubrir": "(no hay unos que cubrir)",
    "dd.bool.qm.quine_mccluskey_sobre_m": "Quine-McCluskey sobre los {nombre}: m({v})",
    "dd.bool.qm.indiferentes_tomados_como_1": "; indiferentes tomados como 1: {v}",
    "dd.bool.qm.quine_mccluskey_admite_1": "Quine-McCluskey admite de 1 a {max_variables_qm} variables",
    "dd.bool.qm.indice_fila_fuera_rango": "índice de fila fuera de rango: {x}",
    "dd.bool.qm.metodo_petrick_sobre_nucleo": "Método de Petrick sobre el núcleo cíclico:",
    "dd.bool.qm.supera_tope_productos_sin": "Se supera el tope de {tope} productos: sin certificado.",
    "dd.bool.qm.forma_desconocida_sop_pos": "forma desconocida {forma} (sop o pos)",
    "dd.bool.qm.criterio_desconocido": "criterio desconocido {criterio}: {v}",
    "dd.bool.qm.hace_falta_nombre_variable": "hace falta un nombre por variable",
    "dd.bool.qm.primos_solo_cubren_indiferentes": "Primos que solo cubren indiferentes (no entran en la tabla): ",
    "dd.bool.qm.unica_fila_columna_cubre": "{v} = {v2} es {tipo}: única fila de la columna {v3}; cubre {v4}",
    "dd.bool.qm.columna_dominada_toda_fila": "Columna {a} dominada por la {b} (toda fila que cubre {b2} cubre {a2}): "
                                             "se quita {a3}",
    "dd.bool.qm.fila_dominada_cubre_lo": "Fila {v} dominada por {v2} (cubre lo mismo o menos y cuesta más): se quita "
                                         "{v3}",
    "dd.bool.qm.demasiados_productos_escribirlos_buscan": "Demasiados productos para escribirlos: se buscan las "
                                                          "coberturas mínimas por ramificación y poda (exacta: solo "
                                                          "descarta ramas que ya cuestan más que la mejor).",
    "dd.bool.qm.ramificacion_poda_supera_tope": "La ramificación y poda supera el tope de {v} nodos: sin certificado.",
    "dd.bool.qm.busqueda_minimo_cancelada": "búsqueda del mínimo cancelada",
    "dd.bool.qm.implicante_cubre_cero": "un implicante cubre un cero",
    "dd.bool.qm.cobertura_deja_unos_sin": "la cobertura deja unos sin cubrir",
    "dd.bool.qm.quine_mccluskey_multisalida_implicantes": "Quine-McCluskey multisalida: implicantes primos de cada "
                                                          "producto de funciones",
    "dd.bool.qm.coste_comparticion_puertas_entradas": "Coste con compartición: {pc} puertas, {ec} entradas; sin "
                                                      "compartir: {ps} puertas, {es} entradas",
    "dd.bool.qm.minimo_certificado_modelo_puertas": "✔ Mínimo certificado del modelo (puertas, luego entradas)",
    "dd.bool.qm.multisalida_1_funciones": "multisalida: de 1 a {max_salidas} funciones",
    "dd.bool.qm.nombres_salida_repetidos": "nombres de salida repetidos",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.bool.qm.b2.indice_no_puede_ser": "un índice no puede ser a la vez 1 e indiferente: ",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.bool.qm.a.minimo_literales_desempate_terminos": "mínimo de literales (desempate: términos)",
    "dd.bool.qm.a.minimo_terminos_desempate_literales": "mínimo de términos (desempate: literales)",
    "dd.bool.qm.a.minimo_puertas_desempate_entradas": "mínimo de puertas (desempate: entradas)",
    "dd.bool.qm.a.minimo_entradas_puerta_desempate": "mínimo de entradas de puerta (desempate: puertas)",
    "dd.bool.qm.a.minimo_puertas_entradas": "mínimo de puertas + entradas",
    "dd.bool.qm.a.terminos_literales_puertas_entradas": "{terminos} términos, {literales} literales, {puertas} "
                                                        "puertas, {entradas} entradas",
    "dd.bool.qm.a.incluye_not": " (incluye {nots} NOT)",
    "dd.bool.qm.a.ceros_producto_sumas": "ceros (producto de sumas)",
    "dd.bool.qm.a.implicantes_primos": "Implicantes primos: ",
    "dd.bool.qm.a.tabla_cobertura_esencial": "Tabla de cobertura (* = esencial):",
    "dd.bool.qm.a.mas_productos": "Más de {tope} productos.",
    "dd.bool.qm.a.tras_multiplicar_absorber": "   (tras multiplicar y absorber)",
    "dd.bool.qm.a.esencial_tabla_reducida": "esencial en la tabla reducida",
    "dd.bool.qm.a.terminos_compartidos": "Términos compartidos: ",
    "dd.bool.qm.a.no_certificado_supero_tope": "⚠ No certificado: se superó el tope de combinaciones",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.bool.qm.b.columna": "Columna {numero}:",
    "dd.bool.qm.b.unos": "  {u} unos:",
    "dd.bool.qm.b.indiferentes_d": ", indiferentes d({v})",
    "dd.bool.qm.b.solucion_f": "Solución {i}: F = {v}   ({v2}{d})",
}
registrar(TEXTOS)

MAX_VARIABLES_QM = 12
MAX_PRIMOS = 4000
MAX_PETRICK = 20000          # productos vivos de Petrick (multisalida)
MAX_PETRICK_ESCRITO = 300    # una salida: más productos → ramificación y poda
MAX_NODOS = 600_000          # nodos de la ramificación y poda (≈10 s); más → sin certificado
MAX_NODOS_LAG = 40_000       # … con la cota lagrangiana (nodos de ~0,15-1 ms: ≈7-40 s)
LAG_RAIZ = 2000              # iteraciones del subgradiente en la raíz (cota lagrangiana)
LAG_NODO = 60                # … y en cada nodo, desde los multiplicadores del padre
LAG_PASO = 2                 # paso inicial del subgradiente (se reduce a la mitad al estancarse)
LAG_ESCALA = 1 << 16         # multiplicadores en enteros de 1/65 536 (el paquete no usa float)
DOMINANCIA_EN_NODOS = True   # DL-13 corte 17: dominancia de filas en cada nodo (literales, términos)
MAX_NODOS_CON_HIGHS = 3_000    # tope de la poda cuando HiGHS ya ha demostrado el mínimo (solo empates)
HIGHS_SEGUNDOS = 10            # tiempo máximo del solver entero opcional
MAX_SOLUCIONES = 64          # soluciones mínimas que se listan en la ramificación y poda
MAX_COMBINACIONES = 200000   # multisalida: combinaciones de coberturas por salida
MAX_SALIDAS = 4

CRITERIOS = {
    "literales": _m("dd.bool.qm.a.minimo_literales_desempate_terminos"),
    "terminos": _m("dd.bool.qm.a.minimo_terminos_desempate_literales"),
    "puertas": _m("dd.bool.qm.a.minimo_puertas_desempate_entradas"),
    "entradas": _m("dd.bool.qm.a.minimo_entradas_puerta_desempate"),
    "ponderado": _m("dd.bool.qm.a.minimo_puertas_entradas"),
}
_ADITIVOS = ("literales", "terminos")
FORMAS = ("sop", "pos")


#: cancelación (DL-13): la misma excepción que el control común del laboratorio digital
QMCancelado = Cancelado


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_FUNCTION: {msg}"), msg)


def _pop(x: int) -> int:
    return x.bit_count()


# -- implicantes -----------------------------------------------------------------------

@dataclass(frozen=True, order=True)
class Implicante:
    """Cubo: ``valor`` son los bits fijos (0 en las posiciones con guion)."""

    n: int
    valor: int
    guiones: int

    def cubre(self, m: int) -> bool:
        return (m & ~self.guiones) == self.valor

    def contiene(self, otro: Implicante) -> bool:
        return (otro.guiones | self.guiones) == self.guiones and self.cubre(otro.valor)

    def minterminos(self) -> tuple[int, ...]:
        out, s = [], self.guiones
        while True:
            out.append(self.valor | s)
            if s == 0:
                break
            s = (s - 1) & self.guiones
        return tuple(sorted(out))

    @property
    def literales(self) -> int:
        return self.n - _pop(self.guiones)

    @property
    def patron(self) -> str:
        """``1-0-``: variable de más peso a la izquierda."""
        out = []
        for k in range(self.n):
            bit = 1 << (self.n - 1 - k)
            out.append("-" if self.guiones & bit else ("1" if self.valor & bit else "0"))
        return "".join(out)

    def literales_de(self, nombres: Sequence[str], forma: str = "sop"
                     ) -> tuple[tuple[str, bool], ...]:
        """(variable, negada) de cada literal, en el orden de ``nombres``."""
        out = []
        for k, v in enumerate(nombres):
            bit = 1 << (self.n - 1 - k)
            if self.guiones & bit:
                continue
            uno = bool(self.valor & bit)
            out.append((v, (not uno) if forma == "sop" else uno))
        return tuple(out)

    def negadas(self, forma: str = "sop") -> int:
        """Máscara de las variables que aparecen negadas."""
        fijos = ~self.guiones & ((1 << self.n) - 1)
        return fijos & ~self.valor if forma == "sop" else fijos & self.valor

    def expr(self, nombres: Sequence[str], forma: str = "sop") -> BoolExpr:
        lits = [Not(Var(v)) if neg else Var(v) for v, neg in self.literales_de(nombres, forma)]
        return and_(*lits) if forma == "sop" else or_(*lits)

    def eliminadas(self, nombres: Sequence[str]) -> tuple[str, ...]:
        return tuple(v for k, v in enumerate(nombres) if self.guiones & (1 << (self.n - 1 - k)))


def implicante_de_celdas(n: int, celdas: Iterable[int]) -> Implicante | None:
    """El cubo que forman exactamente esas celdas, o ``None`` si no forman uno."""
    cs = set(celdas)
    if not cs:
        return None
    y, o = (1 << n) - 1, 0
    for c in cs:
        y &= c
        o |= c
    g = y ^ o
    imp = Implicante(n, y, g)
    return imp if len(cs) == 1 << _pop(g) and all(imp.cubre(c) for c in cs) else None


# -- coste -----------------------------------------------------------------------------

@dataclass(frozen=True)
class CosteQM:
    terminos: int
    literales: int
    puertas: int
    entradas: int
    nots: int

    def clave(self, criterio: str) -> tuple[int, ...]:
        if criterio == "literales":
            return (self.literales, self.terminos)
        if criterio == "terminos":
            return (self.terminos, self.literales)
        if criterio == "puertas":
            return (self.puertas, self.entradas, self.literales)
        if criterio == "entradas":
            return (self.entradas, self.puertas, self.literales)
        return (self.puertas + self.entradas, self.literales)

    def texto(self) -> str:
        s = (_m("dd.bool.qm.a.terminos_literales_puertas_entradas", terminos=_v(self.terminos),
                literales=_v(self.literales), puertas=_v(self.puertas), entradas=_v(self.entradas)))
        return _junto(s, _m("dd.bool.qm.a.incluye_not", nots=_v(self.nots)) if self.nots else "")


def coste_de(imps: Iterable[Implicante], forma: str = "sop", not_gratis: bool = True) -> CosteQM:
    """Coste de una realización a dos niveles (AND-OR para SOP, OR-AND para POS).

    Puertas del primer nivel: un término de 2 o más literales; los de 1 literal van
    directos al segundo nivel. Segundo nivel: una puerta si hay 2 o más términos.
    Con ``not_gratis=False`` se cuenta un NOT por variable que aparezca negada.
    """
    imps = list(imps)
    t = len(imps)
    lits = sum(i.literales for i in imps)
    anchos = [i for i in imps if i.literales >= 2]
    neg = 0
    for i in imps:
        neg |= i.negadas(forma)
    nots = 0 if not_gratis else _pop(neg)
    puertas = len(anchos) + (1 if t >= 2 else 0) + nots
    entradas = sum(i.literales for i in anchos) + (t if t >= 2 else 0) + nots
    return CosteQM(t, lits, puertas, entradas, nots)


# -- tabulación ------------------------------------------------------------------------

@dataclass(frozen=True)
class FilaTabulacion:
    imp: Implicante
    minterminos: tuple[int, ...]
    combinado: bool


@dataclass(frozen=True)
class Columna:
    """Una columna de la tabulación: grupos por número de unos."""

    numero: int
    grupos: tuple[tuple[int, tuple[FilaTabulacion, ...]], ...]


def _tabular(n: int, iniciales: Sequence[int]) -> tuple[list[Columna], list[Implicante]]:
    actual: set[tuple[int, int]] = {(m, 0) for m in iniciales}
    bits_n = tuple(1 << b for b in range(n))
    columnas: list[Columna] = []
    primos: list[Implicante] = []
    k = 0
    while actual:
        comprobar()
        combinados: set[tuple[int, int]] = set()
        nuevos: set[tuple[int, int]] = set()
        por_clave: dict[tuple[int, int], list[int]] = {}
        for v, g in actual:
            por_clave.setdefault((g, v.bit_count()), []).append(v)
        for (g, u), lista in por_clave.items():
            vecinos = por_clave.get((g, u + 1))
            if not vecinos:
                continue
            comprobar()
            arriba = set(vecinos)
            for av in lista:
                for bit in bits_n:
                    if (av & bit) or (g & bit):
                        continue
                    bv = av | bit
                    if bv in arriba:
                        nuevos.add((av, g | bit))
                        combinados.add((av, g))
                        combinados.add((bv, g))
        filas_p = []
        for v, g in actual:
            imp = Implicante(n, v, g)
            mts = imp.minterminos()
            filas_p.append((mts, g, v.bit_count(), imp, (v, g) in combinados))
        filas_p.sort(key=lambda t: (t[0], t[1]))
        grupos: dict[int, list[FilaTabulacion]] = {}
        for mts, _g, pop_v, imp, comb in filas_p:
            grupos.setdefault(pop_v, []).append(FilaTabulacion(imp, mts, comb))
            if not comb:
                primos.append(imp)
        columnas.append(Columna(k + 1, tuple((u, tuple(f)) for u, f in sorted(grupos.items()))))
        if len(primos) > MAX_PRIMOS:
            raise _bad(_m("dd.bool.qm.mas_implicantes_primos_demasiado", max_primos=_v(MAX_PRIMOS)))
        actual = nuevos
        k += 1
    return columnas, primos


# -- resultado -------------------------------------------------------------------------

@dataclass(frozen=True)
class Solucion:
    implicantes: tuple[Implicante, ...]
    coste: CosteQM
    expr: BoolExpr
    indiferentes_a_1: tuple[int, ...]   # indiferentes que la solución toma como 1

    def texto(self) -> str:
        return to_text(self.expr)


@dataclass(frozen=True)
class ResultadoQM:
    n: int
    nombres: tuple[str, ...]
    forma: str
    unos: tuple[int, ...]           # en POS: los ceros de la función
    indiferentes: tuple[int, ...]
    criterio: str
    not_gratis: bool
    columnas: tuple[Columna, ...]
    primos: tuple[Implicante, ...]
    etiquetas: dict = field(compare=False)        # Implicante → «P3»
    esenciales: tuple[Implicante, ...] = ()
    pasos: tuple[str, ...] = ()
    petrick: tuple[str, ...] = ()
    soluciones: tuple[Solucion, ...] = ()
    certificado: bool = True
    #: falso si puede haber más soluciones mínimas que las listadas (el mínimo sigue
    #: certificado: solo se dejó de enumerar empates)
    todas_las_soluciones: bool = True
    #: quién demuestra el mínimo: «propio» (Petrick o ramificación y poda) o «highs»
    #: (programación lineal entera externa, DL-13 corte 25)
    certificado_por: str = "propio"

    @property
    def minima(self) -> Solucion:
        return self.soluciones[0]

    @property
    def sello(self) -> str:
        if self.certificado and self.certificado_por == "highs":
            return _m("dd.bool.qm.minima_certificada_highs", v=_v(CRITERIOS[self.criterio]))
        if self.certificado:
            k = len(self.soluciones)
            extra = _m("dd.bool.qm.soluciones_minimas", k=_v(k)) if k > 1 else ""
            if not self.todas_las_soluciones:
                extra = _m("dd.bool.qm.listan_soluciones_minimas_puede", k=_v(k))
            return _m("dd.bool.qm.minima_certificada_quine_mccluskey", v=_v(CRITERIOS[self.criterio]), extra=_v(extra))
        return _m("dd.bool.qm.verificada_no_certificada_como")

    def tabulacion_texto(self) -> str:
        out = []
        for col in self.columnas:
            out.append(_m("dd.bool.qm.b.columna", numero=_v(col.numero)))
            for u, filas in col.grupos:
                out.append(_m("dd.bool.qm.b.unos", u=_v(u)))
                for f in filas:
                    ms = ",".join(str(m) for m in f.minterminos)
                    out.append(f"    m({ms})  {f.imp.patron}  {'✓' if f.combinado else '← primo'}")
        return _lineas(out)

    def tabla_cobertura_texto(self) -> str:
        cols = [m for m in self.unos]
        if not cols:
            return _m("dd.bool.qm.no_hay_unos_cubrir")
        w = max(len(str(c)) for c in cols)
        cab = " " * 14 + " ".join(str(c).rjust(w) for c in cols)
        out = [cab]
        for p in self.primos:
            marca = "*" if p in self.esenciales else " "
            fila = " ".join(("X" if p.cubre(c) else ".").rjust(w) for c in cols)
            out.append(f"{marca}{self.etiquetas[p]:<4}{p.patron:<9}{fila}")
        return _lineas(out)

    def explicacion(self) -> str:
        """Bloque «como en un libro de texto»: tabulación, cobertura, Petrick, soluciones."""
        nombre = "unos" if self.forma == "sop" else _m("dd.bool.qm.a.ceros_producto_sumas")
        partes = [_junto(_m("dd.bool.qm.quine_mccluskey_sobre_m", nombre=_v(nombre),
                            v=_v(','.join(map(str, self.unos)))), _m("dd.bool.qm.b.indiferentes_d",
                                                                                                                              v=_v(','.join(map(str,
                                                                                                                                                self.indiferentes))))
                     if self.indiferentes else ""),
                  "", self.tabulacion_texto(), "",
                  _junto(_m("dd.bool.qm.a.implicantes_primos"), ", ".join(
                      f"{self.etiquetas[p]} = {to_text(p.expr(self.nombres, self.forma))}"
                      for p in self.primos)),
                  "", _m("dd.bool.qm.a.tabla_cobertura_esencial"), self.tabla_cobertura_texto(), ""]
        partes += list(self.pasos)
        if self.petrick:
            partes += ["", *self.petrick]
        partes.append("")
        for i, s in enumerate(self.soluciones, 1):
            d = (_m("dd.bool.qm.indiferentes_tomados_como_1", v=_v(', '.join(map(str, s.indiferentes_a_1))))
                 if self.indiferentes else "")
            partes.append(_m("dd.bool.qm.b.solucion_f", i=_v(i), v=_v(s.texto()), v2=_v(s.coste.texto()), d=_v(d)))
        partes.append(self.sello)
        return _lineas(partes)


def _check(n: int, unos: Iterable[int], indif: Iterable[int]) -> tuple[tuple[int, ...], tuple[int, ...]]:
    if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= MAX_VARIABLES_QM:
        raise _bad(_m("dd.bool.qm.quine_mccluskey_admite_1", max_variables_qm=_v(MAX_VARIABLES_QM)))
    u, d = tuple(sorted(set(unos))), tuple(sorted(set(indif)))
    for x in u + d:
        if not isinstance(x, int) or not 0 <= x < (1 << n):
            raise _bad(_m("dd.bool.qm.indice_fila_fuera_rango", x=_campo(x, repr)))
    if set(u) & set(d):
        raise _bad(_junto(_m("dd.bool.qm.b2.indice_no_puede_ser"), ", ".join(map(str, sorted(set(u) & set(d))))))
    return u, d


def _petrick(columnas: dict[int, frozenset], etiqueta, tope: int | None = None
             ) -> tuple[list[frozenset], list[str], bool]:
    """Expansión de Petrick con absorción. Devuelve (productos, texto, completo)."""
    clausulas = sorted({c for c in columnas.values()}, key=lambda c: (len(c), sorted(map(etiqueta, c))))
    texto = [_m("dd.bool.qm.metodo_petrick_sobre_nucleo"),
             "P = " + "".join("(" + " + ".join(sorted(map(etiqueta, c))) + ")" for c in clausulas)]
    productos: set[frozenset] = {frozenset()}
    for cl in clausulas:
        nuevo: set[frozenset] = set()
        for i, p in enumerate(productos):
            if not i & 1023:
                comprobar()
            if p & cl:
                nuevo.add(p)
            else:
                for r in cl:
                    nuevo.add(p | {r})
        # absorción: X + XY = X
        orden = sorted(nuevo, key=len)
        vivos: list[frozenset] = []
        for i, p in enumerate(orden):
            if not i & 63:
                comprobar()              # la absorción es cuadrática: punto de cancelación
            if not any(q <= p for q in vivos):
                vivos.append(p)
        productos = set(vivos)
        comprobar()
        tope_ = MAX_PETRICK if tope is None else tope
        if len(productos) > tope_:
            texto.append(_m("dd.bool.qm.supera_tope_productos_sin", tope=_v(tope_))
                         if tope is None else _m("dd.bool.qm.a.mas_productos", tope=_v(tope_)))
            return [], texto, False
    lista = sorted(productos, key=lambda p: (len(p), sorted(map(etiqueta, p))))
    texto.append(_junto("P = ", " + ".join("·".join(sorted(map(etiqueta, p))) for p in lista),
                        _m("dd.bool.qm.a.tras_multiplicar_absorber")))
    return lista, texto, True


def quine_mccluskey(n: int, unos: Iterable[int], indiferentes: Iterable[int] = (), *,
                    nombres: Sequence[str] | None = None, forma: str = "sop",
                    criterio: str = "literales", not_gratis: bool = True,
                    cancelar: Callable[[], bool] | None = None,
                    progreso: Callable[[int], None] | None = None) -> ResultadoQM:
    """Mínimo certificado de la función (todas las soluciones mínimas).

    ``cancelar`` (se consulta durante la búsqueda; si devuelve verdadero se lanza
    :class:`QMCancelado`) y ``progreso`` (recibe los nodos explorados) sirven a la UI
    cuando el núcleo cíclico es grande.

    ``unos`` son los índices donde la función vale 1 (también en ``forma="pos"``:
    los ceros se calculan aquí). Índices con la variable de más peso a la izquierda.
    """
    if forma not in FORMAS:
        raise _bad(_m("dd.bool.qm.forma_desconocida_sop_pos", forma=_campo(forma, repr)))
    if criterio not in CRITERIOS:
        raise _bad(_m("dd.bool.qm.criterio_desconocido", criterio=_campo(criterio, repr), v=_v(', '.join(CRITERIOS))))
    u, d = _check(n, unos, indiferentes)
    nombres = tuple(nombres) if nombres is not None else tuple("ABCDEFGHIJKL"[:n])
    if len(nombres) != n:
        raise _bad(_m("dd.bool.qm.hace_falta_nombre_variable"))
    if forma == "pos":
        tom = set(u) | set(d)
        u = tuple(i for i in range(1 << n) if i not in tom)
    columnas, primos = _tabular(n, sorted(set(u) | set(d)))
    primos = sorted(primos, key=lambda p: (p.minterminos(), p.guiones))
    etiquetas = {p: f"P{i}" for i, p in enumerate(primos, 1)}
    et = etiquetas.__getitem__
    pasos: list[str] = []
    utiles = [p for p in primos if any(p.cubre(m) for m in u)]
    solo_x = [p for p in primos if p not in utiles]
    if solo_x:
        pasos.append(_junto(_m("dd.bool.qm.primos_solo_cubren_indiferentes"), ", ".join(map(et, solo_x))))

    filas: dict[Implicante, set[int]] = {p: {m for m in u if p.cubre(m)} for p in utiles}
    cols: dict[int, set[Implicante]] = {m: {p for p in utiles if p.cubre(m)} for m in u}
    elegidos: list[Implicante] = []
    esenciales: list[Implicante] = []
    ronda = 0

    def fila_coste(p: Implicante) -> tuple[int, int]:
        return (p.literales, 1) if criterio == "literales" else (1, p.literales)

    while cols:
        ronda += 1
        cambio = False
        unicos = sorted({next(iter(rs)) for rs in cols.values() if len(rs) == 1},
                        key=lambda p: et(p))
        if unicos:
            cambio = True
            for p in unicos:
                cubre = sorted(m for m in cols if p in cols[m])
                (esenciales if ronda == 1 else elegidos).append(p)
                tipo = _palabra("esencial") if ronda == 1 else _m("dd.bool.qm.a.esencial_tabla_reducida")
                pasos.append(_m("dd.bool.qm.unica_fila_columna_cubre", v=_v(et(p)),
                                v2=_v(to_text(p.expr(nombres, forma))), tipo=_v(tipo),
                                v3=_v(', '.join(str(m) for m in cubre if len(cols[m]) == 1)),
                                v4=_v(', '.join(map(str, cubre)))))
                for m in cubre:
                    for q in cols.pop(m):
                        filas[q].discard(m)
                filas.pop(p, None)
        # dominancia de columnas
        ms = sorted(cols)
        quitar = set()
        for a in ms:
            for b in ms:
                if a == b or a in quitar or b in quitar:
                    continue
                if cols[b] <= cols[a] and (cols[b] != cols[a] or a > b):
                    quitar.add(a)
                    pasos.append(_m("dd.bool.qm.columna_dominada_toda_fila", a=_v(a), b=_v(b), b2=_v(b), a2=_v(a),
                                    a3=_v(a)))
                    break
        for a in quitar:
            for q in cols.pop(a):
                filas[q].discard(a)
            cambio = True
        # filas vacías y dominancia de filas
        for p in sorted(filas, key=et):
            if not filas[p]:
                filas.pop(p)
                for rs in cols.values():
                    rs.discard(p)
        if criterio in _ADITIVOS:
            ps = sorted(filas, key=et)
            for j in ps:
                if j not in filas:
                    continue
                for i in ps:
                    if i == j or i not in filas:
                        continue
                    if filas[j] <= filas[i] and fila_coste(j) > fila_coste(i):
                        pasos.append(_m("dd.bool.qm.fila_dominada_cubre_lo", v=_v(et(j)), v2=_v(et(i)), v3=_v(et(j))))
                        filas.pop(j)
                        for rs in cols.values():
                            rs.discard(j)
                        cambio = True
                        break
        if not cambio:
            break

    base = esenciales + elegidos
    petrick_txt: list[str] = []
    certificado = True
    todas = True
    por = "propio"
    if cols:
        prods, petrick_txt, completo = _petrick({m: frozenset(rs) for m, rs in cols.items()}, et,
                                                MAX_PETRICK_ESCRITO)
        if completo:
            candidatos = [tuple(base) + tuple(sorted(p, key=et)) for p in prods]
        else:
            voraz = tuple(base) + tuple(_voraz(cols, filas, fila_coste))
            nucleo = {m: frozenset(rs) for m, rs in cols.items()}
            externa = _cobertura_highs(nucleo, criterio, et) if criterio in _ADITIVOS else None
            cota = voraz
            if externa is not None:
                externa = tuple(base) + externa
                _verificar(n, u, d, externa)       # el motor comprueba la cobertura de HiGHS
                if coste_de(externa, forma, not_gratis).clave(criterio) <= \
                        coste_de(voraz, forma, not_gratis).clave(criterio):
                    cota = externa
                else:                              # no puede ser óptima: no se usa
                    externa = None
            hallados, certificado, todas = _cobertura_minima(
                nucleo, tuple(base), cota, forma, criterio, not_gratis, et, cancelar, progreso,
                max_nodos=min(MAX_NODOS_CON_HIGHS, tope_nodos(criterio)) if externa is not None else None)
            petrick_txt.append(_m("dd.bool.qm.demasiados_productos_escribirlos_buscan"))
            if externa is not None and certificado:
                petrick_txt.append(_m("dd.bool.qm.highs_demuestra_poda_confirma"))
            elif externa is not None:
                certificado, todas, por = True, False, "highs"
                hallados = [externa]
                petrick_txt[-1] = _m("dd.bool.qm.poda_supera_tope_highs",
                                     v=_v(min(MAX_NODOS_CON_HIGHS, tope_nodos(criterio))))
            elif not certificado:
                petrick_txt[-1] = _m("dd.bool.qm.ramificacion_poda_supera_tope", v=_v(tope_nodos(criterio)))
            candidatos = hallados if certificado else [voraz]
    else:
        candidatos = [tuple(base)]

    expr_cache: dict[Implicante, BoolExpr] = {}

    def _imp_expr(p: Implicante) -> BoolExpr:
        e = expr_cache.get(p)
        if e is None:
            e = p.expr(nombres, forma)
            expr_cache[p] = e
        return e

    def sol(imps: tuple[Implicante, ...]) -> Solucion:
        imps = tuple(sorted(imps, key=lambda p: (p.minterminos(), p.guiones)))
        if not imps:
            e = Const(0) if forma == "sop" else Const(1)
        elif forma == "sop":
            e = or_(*(_imp_expr(p) for p in imps))
        else:
            e = and_(*(_imp_expr(p) for p in imps))
        dset = sorted({x for x in d for p in imps if p.cubre(x)})
        if forma == "pos":   # en POS un indiferente cubierto por un cero se toma como 0
            dset = sorted(set(d) - set(dset))
        return Solucion(imps, coste_de(imps, forma, not_gratis), e, tuple(dset))

    sols = [sol(c) for c in candidatos]
    best = min(s.coste.clave(criterio) for s in sols)
    finales = sorted({s.implicantes: s for s in sols if s.coste.clave(criterio) == best}.values(),
                     key=lambda s: [(p.minterminos(), p.guiones) for p in s.implicantes])
    for s in finales:   # verificación (falla cerrado si algo no cubre)
        _verificar(n, u, d, s.implicantes)
    return ResultadoQM(n, nombres, forma, u, d, criterio, not_gratis, tuple(columnas),
                       tuple(primos), etiquetas, tuple(esenciales), tuple(pasos),
                       tuple(petrick_txt), tuple(finales), certificado, todas, por)


def _cobertura_highs(cols: dict[int, frozenset], criterio: str, etiqueta
                     ) -> tuple[Implicante, ...] | None:
    """Cobertura mínima del núcleo cíclico por programación lineal entera (HiGHS, de
    ``scipy``), solo si ``scipy`` está instalado. Mismo peso que la cota lagrangiana de
    :func:`_cobertura_minima` (W·primera + segunda componente de la clave, entero).

    Falla cerrado: devuelve ``None`` sin ``scipy``, si HiGHS no termina con óptimo, si el
    hueco no es cero o si su cota dual no demuestra el valor entero hallado. Quien llama
    verifica además la cobertura con el motor (:func:`_verificar`).
    """
    try:
        import numpy as np
        from scipy.optimize import Bounds, LinearConstraint, milp
        from scipy.sparse import csr_matrix
    except ImportError:
        return None
    filas = sorted({p for rs in cols.values() for p in rs}, key=etiqueta)
    if not filas:
        return None
    fid = {p: k for k, p in enumerate(filas)}
    ms = sorted(cols)
    lag_t = criterio == "terminos"
    W = 1 + (sum(p.literales for p in filas) if lag_t else len(filas))
    peso = [W + p.literales if lag_t else W * p.literales + 1 for p in filas]
    fi, co = [], []
    for j, m in enumerate(ms):
        for p in cols[m]:
            fi.append(j)
            co.append(fid[p])
    a = csr_matrix((np.ones(len(fi)), (fi, co)), shape=(len(ms), len(filas)))
    try:
        r = milp(np.array(peso, dtype="float64"), integrality=np.ones(len(filas)),
                 constraints=LinearConstraint(a, lb=1, ub=np.inf), bounds=Bounds(0, 1),
                 options={"mip_rel_gap": 0, "time_limit": HIGHS_SEGUNDOS})
    except Exception:  # noqa: BLE001 — un fallo del solver externo no debe tumbar QM
        return None
    # lo que devuelve el solver se pasa a fracciones exactas (el paquete no usa float)
    gap = getattr(r, "mip_gap", None)
    if r.status != 0 or r.x is None or gap is None or Fraction(gap) != 0:
        return None
    elegidas = tuple(p for p, x in zip(filas, r.x) if 2 * Fraction(x) > 1)
    valor = sum(peso[fid[p]] for p in elegidas)
    dual = getattr(r, "mip_dual_bound", None)
    tol = Fraction(1, 10 ** 6)
    # pesos enteros: el óptimo es entero, y una cota dual > valor − 1 lo demuestra
    if dual is None or not Fraction(dual) > valor - 1 + tol or abs(Fraction(r.fun) - valor) > tol:
        return None
    if any(not cols[m] & set(elegidas) for m in ms):
        return None
    return elegidas


def _cobertura_minima(cols: dict[int, frozenset], base: tuple[Implicante, ...],
                      cota: tuple[Implicante, ...], forma: str, criterio: str,
                      not_gratis: bool, etiqueta, cancelar=None, progreso=None,
                      max_nodos: int | None = None
                      ) -> tuple[list[tuple[Implicante, ...]], bool, bool]:
    """Todas las coberturas de coste mínimo del núcleo cíclico, por ramificación y poda.

    Se ramifica sobre la columna con menos filas: en la rama *i* se toma su fila *i* y
    se prohíben las anteriores, de modo que cada conjunto de filas aparece una sola vez.
    Una rama se poda solo si su **cota inferior** es mayor (estrictamente) que la mejor
    clave conocida, así que se conservan todos los empates. La cota es componente a
    componente (por tanto también lexicográfica): lo ya elegido más, por cada columna de
    un conjunto de columnas sin filas en común (cada una necesitará una fila distinta),
    el término más barato que la cubre. Todas las claves de ``CosteQM.clave`` crecen al
    añadir términos, y el término más barato acota los literales y las entradas de
    cualquier término de esa columna. Devuelve ``(coberturas, completo, todas)``; si se
    supera el tope de nodos (``tope_nodos``), ``completo`` es falso (falla cerrado: sin certificado). Si hay
    ``MAX_SOLUCIONES`` coberturas mínimas, desde entonces solo se buscan coberturas
    **estrictamente** mejores (la poda pasa a ser con «≥»): el mínimo queda igual de
    demostrado, pero ``todas`` es falso si se podó alguna rama que podía empatar (puede
    haber más soluciones mínimas, no es seguro que las haya).

    Con los criterios ``literales`` y ``terminos`` (DL-13 corte 12) la clave es un par y
    se compara como el peso entero W·primera + segunda (W mayor que cualquier incremento
    posible de la segunda: mismo orden). En cada nodo se añade la cota de la relajación
    lagrangiana (subgradiente desde los multiplicadores del padre), con ella se prohíben
    filas (con r la cota sube su coste reducido) y se imponen filas (sin r la cota sube
    −coste reducido), siempre con «>», y una heurística primal propone coberturas que
    solo sirven como cota superior (se valoran con la clave exacta). La cota real se
    calcula en enteros (multiplicadores en unidades de 1/``LAG_ESCALA``): es exacta, y su
    redondeo hacia arriba al entero es exacto también; no hay coma flotante.
    """
    filas = sorted({p for rs in cols.values() for p in rs}, key=etiqueta)
    fid = {p: k for k, p in enumerate(filas)}
    ms = sorted(cols)
    lits = [p.literales for p in filas]
    negs = [p.negadas(forma) for p in filas]
    cubre = [0] * len(filas)                      # fila → máscara de columnas
    col_filas = []                                # columna → máscara de filas
    col_orden = []                                # columna → filas por literales
    for j, m in enumerate(ms):
        mk = 0
        for p in cols[m]:
            mk |= 1 << fid[p]
            cubre[fid[p]] |= 1 << j
        col_filas.append(mk)
        col_orden.append(sorted((fid[p] for p in cols[m]), key=lambda r: (lits[r], r)))
    col_items = [tuple((r, 1 << r, lits[r]) for r in orden) for orden in col_orden]
    fila_cols = [tuple(j for j in range(len(ms)) if (cubre[r] >> j) & 1) for r in range(len(filas))]
    # cota lagrangiana (DL-13): sobre la primera componente de la clave cuando es aditiva
    # por fila (literales o términos); con los demás criterios no se usa.
    # La clave es (literales, términos) o (términos, literales): con W mayor que cualquier
    # incremento posible de la segunda componente, el peso W·primera + segunda de cada fila
    # da el mismo orden que la clave (la cota sobre el peso acota la clave entera).
    lag_t = criterio == "terminos"
    usa_lag = criterio in _ADITIVOS
    W = 1 + (sum(lits) if lag_t else len(filas))
    peso = [W + lits[r] if lag_t else W * lits[r] + 1 for r in range(len(filas))]

    def _tl(k: tuple[int, ...]) -> tuple[int, int]:
        return (k[0], k[1]) if lag_t else (k[1], k[0])

    def comb(t: int, li: int) -> int:
        return W * t + li if lag_t else W * li + t

    ncol = len(ms)

    S = LAG_ESCALA

    def techo(x: int) -> int:            # ⌈x / S⌉, exacto
        return -(-x // S)

    def lagrange(libres: int, prohibidas: int, u: list[int], iters: int,
                 paciencia: int, tope: int) -> tuple[int, list[int], dict[int, int]]:
        """Relajación lagrangiana de la cobertura de las columnas ``libres`` con las filas
        no prohibidas: L(u) = Σ u_j + Σ_r min(0, peso_r − Σ_{j∈r} u_j) ≤ mínimo, para todo
        u ≥ 0 (cada columna necesita al menos una fila). Se mejora ``u`` por subgradiente
        desde los multiplicadores dados (lista vacía: se arranca del coste por columna más
        barato). Todo en enteros de 1/``S``: devuelve la mejor cota (en esa escala; ``techo``
        la lleva al entero), sus multiplicadores y los costes reducidos de las filas.
        ``tope``: incremento (en unidades de peso) que ya alcanza la mejor clave.
        """
        js = []
        filas_n = 0
        resto = libres
        while resto:
            bit = resto & -resto
            resto ^= bit
            j = bit.bit_length() - 1
            js.append(j)
            filas_n |= col_filas[j] & ~prohibidas
        rs, rc, pr = [], [], []
        de_col: list[list[int]] = [[] for _ in range(ncol)]  # columna → filas (índice local)
        while filas_n:
            br = filas_n & -filas_n
            filas_n ^= br
            r = br.bit_length() - 1
            cj = tuple(j for j in fila_cols[r] if (libres >> j) & 1)
            idx_r = len(rs)
            for j in cj:
                de_col[j].append(idx_r)
            rs.append(r)
            rc.append(cj)
            pr.append(peso[r] * S)
        if u:
            u = list(u)
        else:                            # arranque: el coste por columna más barato
            u = [-1] * ncol
            for cj, p in zip(rc, pr):
                l_cj = len(cj)
                x = p // l_cj
                for j in cj:
                    if u[j] < 0 or x < u[j]:
                        u[j] = x
            u = [x if x > 0 else 0 for x in u]
        ug = u.__getitem__
        # costes reducidos y Σu, al día de forma incremental (DL-13 corte 17): en cada paso
        # solo cambian las filas de las columnas cuyo multiplicador se movió
        red = [p - sum(map(ug, cj)) for cj, p in zip(rc, pr)]
        su = sum(map(ug, js))
        # subgradiente g_j = 1 − (filas de coste reducido negativo que cubren j), Σ de los
        # costes negativos y ‖g‖², también al día al cruzar una fila el cero
        g = [0] * ncol
        for j in js:
            g[j] = 1
        neg = 0
        for k, c in enumerate(red):
            if c < 0:
                neg += c
                for j in rc[k]:
                    g[j] -= 1
        norma = 0
        for j in js:
            x = g[j]
            norma += x * x
        mejor_l: int | None = None
        mejor_u, mejor_red = u, []
        mitades = 0                      # el paso es LAG_PASO / 2**mitades
        sin_mejora = 0
        objetivo = (tope + 1) * S
        for _ in range(iters):
            lv = su + neg
            if mejor_l is None or lv > mejor_l:
                mejor_l, mejor_u, mejor_red = lv, list(u), list(red)
                sin_mejora = 0
            else:
                sin_mejora += 1
                if sin_mejora >= paciencia:
                    mitades += 1
                    sin_mejora = 0
            if techo(mejor_l) > tope or mitades > 10:
                break
            if not norma:
                break                    # u óptimo: la cota es exacta
            num = LAG_PASO * (objetivo - lv)
            den = norma << mitades
            pasos_j = [(j, g[j]) for j in js if g[j]]
            for j, gj in pasos_j:
                uj = u[j]
                x = uj + num * gj // den
                if x < 0:
                    x = 0
                dj = x - uj
                if not dj:
                    continue
                u[j] = x
                su += dj
                for k in de_col[j]:
                    c = red[k]
                    nc = c - dj
                    red[k] = nc
                    if c < 0:
                        if nc < 0:
                            neg -= dj
                        else:            # la fila deja de ser negativa
                            neg -= c
                            for jj in rc[k]:
                                gv = g[jj]
                                norma += 2 * gv + 1
                                g[jj] = gv + 1
                    elif nc < 0:         # la fila pasa a ser negativa
                        neg += nc
                        for jj in rc[k]:
                            gv = g[jj]
                            norma += 1 - 2 * gv
                            g[jj] = gv - 1
        assert mejor_l is not None
        return mejor_l, mejor_u, dict(zip(rs, mejor_red))

    def primal(libres: int, red: dict[int, int]) -> int:
        """Heurística lagrangiana: las filas de coste reducido negativo, después la más
        barata por columna nueva cubierta hasta cubrirlo todo, y se quitan las que sobran.
        Solo propone una cobertura (que se comprueba y se valora); no demuestra nada."""
        sel = 0
        falta = libres
        for r, c in red.items():
            if c < 0:
                sel |= 1 << r
                falta &= ~cubre[r]
        while falta:
            r = min(red, key=lambda q: (0, Fraction(peso[q], (cubre[q] & falta).bit_count()), q)
                    if cubre[q] & falta else (1, Fraction(0), q))
            if not cubre[r] & falta:
                return 0
            sel |= 1 << r
            falta &= ~cubre[r]
        for r in sorted((q for q in red if (sel >> q) & 1), key=lambda q: (-peso[q], q)):
            otras = 0
            resto = sel & ~(1 << r)
            while resto:
                b = resto & -resto
                resto ^= b
                otras |= cubre[b.bit_length() - 1]
            if not libres & ~otras:
                sel &= ~(1 << r)
        return sel

    def anotar(elegidos: int, st) -> None:
        if elegidos in hallados:         # ya anotada (la heurística la propuso antes)
            return
        k = clave(*st)
        if k < mejor[0]:
            mejor[0] = k
            hallados.clear()
            sobran[0] = False
        if k == mejor[0]:
            if len(hallados) < MAX_SOLUCIONES:
                hallados[elegidos] = st
            else:
                sobran[0] = True

    def clave(t: int, li: int, anchos: int, lan: int, neg: int) -> tuple[int, ...]:
        nots = 0 if not_gratis else _pop(neg)
        puertas = anchos + (1 if t >= 2 else 0) + nots
        entradas = lan + (t if t >= 2 else 0) + nots
        return CosteQM(t, li, puertas, entradas, nots).clave(criterio)

    neg0 = 0
    for p in base:
        neg0 |= p.negadas(forma)
    anchos0 = [p for p in base if p.literales >= 2]
    st0 = (len(base), sum(p.literales for p in base), len(anchos0),
           sum(p.literales for p in anchos0), neg0)
    mejor = [coste_de(cota, forma, not_gratis).clave(criterio)]
    hallados: dict[int, tuple[int, ...]] = {}
    nodos = [0]
    max_nodos = tope_nodos(criterio) if max_nodos is None else max_nodos
    sobran = [False]
    perdidos = [False]               # filas quitadas con «≤» (dominancia con empate)

    def buscar(elegidos: int, st, libres: int, prohibidas: int, u: list[int]) -> None:
        nodos[0] += 1
        if nodos[0] > max_nodos:
            raise _Tope
        if nodos[0] % 128 == 0:          # cancelar y progreso (cada nodo cuesta ~1 ms)
            if cancelar is not None and cancelar():
                raise QMCancelado(_m("dd.bool.qm.busqueda_minimo_cancelada"))
            if progreso is not None:
                progreso(nodos[0])
            comprobar("qm", nodos[0])    # el control común (UI en un hilo)
        if not libres:
            anotar(elegidos, st)
            return
        # filas obligadas: una columna con una sola fila posible la impone (sin ramificar)
        t, li, anchos, lan, neg = st
        abiertas = []
        resto = libres
        while resto:
            bit = resto & -resto
            resto ^= bit
            j = bit.bit_length() - 1
            disp = col_filas[j] & ~prohibidas
            if not disp:
                return                   # columna sin filas posibles: rama muerta
            if not disp & (disp - 1):    # una sola fila
                r = disp.bit_length() - 1
                a = lits[r] >= 2
                buscar(elegidos | disp,
                       (t + 1, li + lits[r], anchos + a, lan + (lits[r] if a else 0),
                        neg | negs[r]), libres & ~cubre[r], prohibidas, u)
                return
            abiertas.append((disp.bit_count(), j, disp))
        abiertas.sort()
        # dominancia de filas en el nodo (DL-13 corte 17), con los criterios aditivos: si
        # lo que r cubre de lo que falta lo cubre también s y s no cuesta más, toda
        # cobertura con r se puede cambiar por otra con s que no cuesta más. Con «<» se
        # quita r siempre (r no está en ninguna cobertura mínima); con «≤» solo cuando ya
        # no se buscan empates (se busca una estrictamente mejor: el cambio la conserva)
        if usa_lag and DOMINANCIA_EN_NODOS:
            sin_empates = len(hallados) >= MAX_SOLUCIONES
            vivas = 0
            for _c, _j, disp in abiertas:
                vivas |= disp
            dom = 0
            resto = vivas
            while resto:
                br = resto & -resto
                resto ^= br
                r = br.bit_length() - 1
                cov = cubre[r] & libres
                j0 = (cov & -cov).bit_length() - 1
                otras = col_filas[j0] & vivas & ~dom & ~br
                pr_ = peso[r]
                while otras:
                    bs = otras & -otras
                    otras ^= bs
                    q = bs.bit_length() - 1
                    if cov & ~cubre[q]:
                        continue
                    pq = peso[q]
                    if pq < pr_:
                        dom |= br
                        break
                    if sin_empates and pq == pr_ and ((cubre[q] & libres) != cov or q < r):
                        dom |= br
                        # se puede perder un empate, también de una clave mejor que se
                        # encuentre después en este subárbol: «todas» deja de valer
                        perdidos[0] = True
                        break
            if dom:
                nodos[0] -= 1            # el mismo nodo, con menos filas
                buscar(elegidos, st, libres, prohibidas | dom, u)
                return
        elegida = abiertas[0][1]
        # cota inferior, componente a componente:
        # - literales: ascenso dual del problema de cobertura (min Σ literales·x, cada
        #   columna cubierta). Toda solución dual factible acota el mínimo: cada columna,
        #   en orden, toma lo que le queda a la fila más holgada que la cubre;
        # - términos (y puertas y entradas): columnas sin filas en común, cada una
        #   necesita una fila distinta con al menos los literales de su fila más barata.
        holgura: dict[int, int] = {}
        dual = 0
        usadas = 0
        for _c, j, disp in abiertas:
            y = -1
            for r, br, lr in col_items[j]:
                if disp & br:
                    h = holgura.get(r, lr)
                    if y < 0 or h < y:
                        y = h
            if y > 0:
                dual += y
                for r, br, lr in col_items[j]:
                    if disp & br:
                        holgura[r] = holgura.get(r, lr) - y
            if not disp & usadas:
                usadas |= disp
                m = next(lr for _r, br, lr in col_items[j] if disp & br)
                t += 1
                li += m
                if m >= 2:
                    anchos += 1
                    lan += m
        li = max(li, st[1] + dual)
        # - la primera componente (literales o términos), además, con la cota lagrangiana
        #   (más fina que el ascenso dual; los multiplicadores pasan a los hijos)
        lag = 0
        red: dict[int, int] = {}
        if usa_lag:
            raiz = nodos[0] == 1
            tope = comb(*_tl(mejor[0])) - comb(st[0], st[1])
            lag, u, red = lagrange(libres, prohibidas, u, LAG_RAIZ if raiz else LAG_NODO,
                                   50 if raiz else 10, tope)
            sel = primal(libres, red) if raiz or nodos[0] % 64 == 0 else 0
            if sel:
                st_h = st
                for r in range(sel.bit_length()):
                    if (sel >> r) & 1:
                        a = lits[r] >= 2
                        st_h = (st_h[0] + 1, st_h[1] + lits[r], st_h[2] + a,
                                st_h[3] + (lits[r] if a else 0), st_h[4] | negs[r])
                anotar(elegidos | sel, st_h)
            # la mejor clave se recalcula: la heurística la puede haber mejorado
            tope = comb(*_tl(mejor[0])) - comb(st[0], st[1])
            cl = techo(lag)
            if cl > tope or (cl == tope and len(hallados) >= MAX_SOLUCIONES):
                sobran[0] = sobran[0] or cl == tope
                return
            # filas obligadas por coste reducido: sin r la cota sube −red[r] (red[r] < 0); si
            # eso ya supera la mejor clave, toda cobertura que quede la contiene
            sel = 0
            for r, c in red.items():
                if c < 0 and techo(lag - c) > tope:
                    sel |= 1 << r
            if sel:
                st_f = st
                cub = 0
                for r in range(sel.bit_length()):
                    if (sel >> r) & 1:
                        a = lits[r] >= 2
                        st_f = (st_f[0] + 1, st_f[1] + lits[r], st_f[2] + a,
                                st_f[3] + (lits[r] if a else 0), st_f[4] | negs[r])
                        cub |= cubre[r]
                buscar(elegidos | sel, st_f, libres & ~cub, prohibidas, u)
                return
        ci = clave(t, li, anchos, lan, neg)
        if ci > mejor[0] or (ci == mejor[0] and len(hallados) >= MAX_SOLUCIONES):
            sobran[0] = sobran[0] or ci == mejor[0]
            return
        # fijación por coste reducido: con la solución dual ``y``, toda cobertura que use la
        # fila r cuesta al menos lo elegido + Σy + holgura(r) literales (cada columna queda
        # cubierta al menos una vez). Si eso ya supera la mejor clave, r no entra en este
        # subárbol (con «>»: los empates se conservan).
        antes = prohibidas
        candidatas = 0
        for _c, _j, disp in abiertas:
            candidatas |= disp
        while candidatas:
            br = candidatas & -candidatas
            candidatas ^= br
            r = br.bit_length() - 1
            li_r = max(li, st[1] + dual + holgura.get(r, lits[r]))
            if li_r > li and clave(t, li_r, anchos, lan, neg) > mejor[0]:
                prohibidas |= br
            elif red.get(r, 0) > 0 and techo(lag + red[r]) > tope:
                prohibidas |= br         # con r, la cota lagrangiana sube su coste reducido
        if prohibidas != antes:          # con menos filas la cota sube: se reevalúa
            buscar(elegidos, st, libres, prohibidas, u)
            return
        disp = col_filas[elegida] & ~prohibidas
        rs = [r for r in range(disp.bit_length()) if (disp >> r) & 1]
        if red:                          # primero las filas de menor coste reducido
            rs.sort(key=lambda r: (red.get(r, 0), r))
        else:
            rs.sort(key=lambda r: (-(cubre[r] & libres).bit_count(), lits[r], r))
        t, li, anchos, lan, neg = st
        for r in rs:
            a = lits[r] >= 2
            buscar(elegidos | (1 << r),
                   (t + 1, li + lits[r], anchos + a, lan + (lits[r] if a else 0), neg | negs[r]),
                   libres & ~cubre[r], prohibidas, u)
            prohibidas |= 1 << r

    try:
        buscar(0, st0, (1 << len(ms)) - 1, 0, [])
    except _Tope:
        return [], False, True
    out = []
    for mk in hallados:
        elegidos = [filas[r] for r in range(mk.bit_length()) if (mk >> r) & 1]
        out.append(tuple(base) + tuple(sorted(elegidos, key=etiqueta)))
    if perdidos[0] and len(out) < MAX_SOLUCIONES and coste_de(cota, forma, not_gratis).clave(
            criterio) != mejor[0]:
        # se quitaron filas con «≤» y después apareció una clave mejor: se pudieron perder
        # empates de esa clave. Se busca otra vez desde ella (ya demostrada mínima): así la
        # dominancia con «≤» solo actúa cuando ya hay MAX_SOLUCIONES empates del mínimo
        return _cobertura_minima(cols, base, out[0], forma, criterio, not_gratis, etiqueta,
                                 cancelar, progreso, max_nodos)
    return out, True, not sobran[0] and not perdidos[0]


def tope_nodos(criterio: str) -> int:
    """Nodos que se permiten a la ramificación y poda con ese criterio: con la cota
    lagrangiana (literales y términos) cada nodo cuesta más y el tope es menor."""
    return min(MAX_NODOS, MAX_NODOS_LAG) if criterio in _ADITIVOS else MAX_NODOS


class _Tope(Exception):
    """Interno: la ramificación y poda superó ``MAX_NODOS``."""


def _voraz(cols, filas, fila_coste) -> list[Implicante]:
    cols = {m: set(rs) for m, rs in cols.items()}
    out = []
    while cols:
        p = max(filas, key=lambda q: (len(filas[q] & set(cols)), [-x for x in fila_coste(q)],
                                      [-x for x in q.minterminos()]))
        out.append(p)
        for m in list(cols):
            if p in cols[m]:
                del cols[m]
    return out


def _verificar(n: int, unos: Sequence[int], indif: Sequence[int], imps: Sequence[Implicante]) -> None:
    """Cada uno cubierto y ningún cero cubierto; si no, error interno (nunca un falso mínimo)."""
    from academic_core.domain.digital.boolean.canonical import StepVerificationError
    tom = set(unos) | set(indif)
    cubiertos = set()
    for p in imps:
        ms = p.minterminos()
        if any(m not in tom for m in ms):
            raise _err(StepVerificationError, "INTERNAL", _m("dd.bool.qm.implicante_cubre_cero"))
        cubiertos.update(ms)
    if not set(unos) <= cubiertos:
        raise _err(StepVerificationError, "INTERNAL", _m("dd.bool.qm.cobertura_deja_unos_sin"))


def primos_de(n: int, unos: Iterable[int], indiferentes: Iterable[int] = ()) -> tuple[Implicante, ...]:
    """Todos los implicantes primos (la suma de todos es la forma «lenient»)."""
    u, d = _check(n, unos, indiferentes)
    _, ps = _tabular(n, sorted(set(u) | set(d)))
    return tuple(sorted(ps, key=lambda p: (p.minterminos(), p.guiones)))


# -- multisalida (§4.9) ----------------------------------------------------------------

@dataclass(frozen=True)
class ResultadoMulti:
    nombres: tuple[str, ...]
    salidas: tuple[str, ...]
    filas: tuple[tuple[Implicante, frozenset], ...]       # (cubo, salidas en que es implicante)
    usados: tuple[tuple[str, tuple[Implicante, ...]], ...]  # salida → términos
    exprs: tuple[tuple[str, BoolExpr], ...]
    coste_compartido: tuple[int, int]                     # (puertas, entradas)
    coste_separado: tuple[int, int]
    compartidos: tuple[Implicante, ...]
    certificado: bool
    not_gratis: bool

    def explicacion(self) -> str:
        out = [_m("dd.bool.qm.quine_mccluskey_multisalida_implicantes"),
               *(f"  {p.patron}  {to_text(p.expr(self.nombres))}  en {{{', '.join(sorted(t))}}}"
                 for p, t in self.filas), ""]
        for s, e in self.exprs:
            out.append(f"{s} = {to_text(e)}")
        if self.compartidos:
            out.append(_junto(_m("dd.bool.qm.a.terminos_compartidos"), ", ".join(
                to_text(p.expr(self.nombres)) for p in self.compartidos)))
        pc, ec = self.coste_compartido
        ps, es = self.coste_separado
        out.append(_m("dd.bool.qm.coste_comparticion_puertas_entradas", pc=_v(pc), ec=_v(ec), ps=_v(ps), es=_v(es)))
        out.append(_m("dd.bool.qm.minimo_certificado_modelo_puertas") if self.certificado
                   else _m("dd.bool.qm.a.no_certificado_supero_tope"))
        return _lineas(out)


def _coste_multi(asign: Sequence[Sequence[Implicante]], not_gratis: bool) -> tuple[int, int]:
    distintos = {p for ts in asign for p in ts}
    anchos = [p for p in distintos if p.literales >= 2]
    neg = 0
    for p in distintos:
        neg |= p.negadas()
    nots = 0 if not_gratis else _pop(neg)
    puertas = len(anchos) + sum(1 for ts in asign if len(ts) >= 2) + nots
    entradas = (sum(p.literales for p in anchos) + sum(len(ts) for ts in asign if len(ts) >= 2)
                + nots)
    return puertas, entradas


def qm_multisalida(n: int, funciones: Sequence[tuple[str, Iterable[int], Iterable[int]]], *,
                   nombres: Sequence[str] | None = None,
                   not_gratis: bool = True) -> ResultadoMulti:
    """SOP de varias salidas con términos compartidos, mínimo en (puertas, entradas).

    Exacto en este modelo: cada salida usa una cobertura irredundante de sus unos con
    primos multisalida (primos de los productos de funciones); se enumeran todas las
    combinaciones y se toma la de menor coste contando una sola vez cada término
    compartido.
    """
    if not 1 <= len(funciones) <= MAX_SALIDAS:
        raise _bad(_m("dd.bool.qm.multisalida_1_funciones", max_salidas=_v(MAX_SALIDAS)))
    nombres = tuple(nombres) if nombres is not None else tuple("ABCDEFGHIJKL"[:n])
    salidas = tuple(f[0] for f in funciones)
    if len(set(salidas)) != len(salidas):
        raise _bad(_m("dd.bool.qm.nombres_salida_repetidos"))
    datos = [_check(n, f[1], f[2]) for f in funciones]
    k = len(funciones)
    permitido = [set(u) | set(d) for u, d in datos]
    cubos: set[Implicante] = set()
    for r in range(1, k + 1):
        for S in combinations(range(k), r):
            allowed = set.intersection(*(permitido[i] for i in S))
            if not any(m in datos[i][0] for i in S for m in allowed):
                continue
            _, ps = _tabular(n, sorted(allowed))
            cubos.update(ps)
    filas = []
    for c in sorted(cubos, key=lambda p: (p.minterminos(), p.guiones)):
        tag = frozenset(salidas[i] for i in range(k) if set(c.minterminos()) <= permitido[i])
        filas.append((c, tag))
    certificado = True
    opciones: list[list[tuple[Implicante, ...]]] = []
    for i in range(k):
        u = datos[i][0]
        if not u:
            opciones.append([()])
            continue
        cand = [c for c, t in filas if salidas[i] in t and any(c.cubre(m) for m in u)]
        comprobar("multisalida", i)
        prods, _, ok = _petrick({m: frozenset(c for c in cand if c.cubre(m)) for m in u}, str)
        if not ok:
            certificado = False
            prods = [frozenset(quine_mccluskey(n, u, datos[i][1]).minima.implicantes)]
        opciones.append([tuple(sorted(p)) for p in prods])
    total = 1
    for o in opciones:
        total *= len(o)
    if total > MAX_COMBINACIONES:
        certificado = False
        opciones = [sorted(o, key=lambda ts: coste_de(ts).clave("entradas"))[:3] for o in opciones]
    def _vistas(it):                     # punto de cancelación y avance (DL-13)
        for i, a in enumerate(it):
            if not i & 1023:
                comprobar("multisalida", i)
            yield a

    mejor = min(_vistas(product(*opciones)), key=lambda a: (_coste_multi(a, not_gratis),
                                                    [[(p.minterminos(), p.guiones) for p in ts]
                                                     for ts in a]))
    separados = [quine_mccluskey(n, u, d, criterio="puertas", not_gratis=not_gratis).minima
                 for u, d in datos]
    sep = (sum(s.coste.puertas for s in separados), sum(s.coste.entradas for s in separados))
    usados = tuple((salidas[i], tuple(sorted(mejor[i], key=lambda p: (p.minterminos(), p.guiones))))
                   for i in range(k))
    exprs = tuple((s, or_(*(p.expr(nombres) for p in ts)) if ts else Const(0)) for s, ts in usados)
    for i in range(k):
        _verificar(n, datos[i][0], datos[i][1], mejor[i])
    cuenta: dict[Implicante, int] = {}
    for ts in mejor:
        for p in ts:
            cuenta[p] = cuenta.get(p, 0) + 1
    compartidos = tuple(sorted((p for p, c in cuenta.items() if c > 1 and p.literales >= 2),
                               key=lambda p: (p.minterminos(), p.guiones)))
    return ResultadoMulti(nombres, salidas, tuple(filas), usados, exprs,
                          _coste_multi(mejor, not_gratis), sep, compartidos, certificado,
                          not_gratis)
