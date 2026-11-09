# SPDX-License-Identifier: MIT
"""§6.4 / §6.6.5 (TR-S-1): el grafo de VALORES SIMBÓLICOS del transformado en `s`.

La ola 4 de CI-3 dibujaba el transformado en un `s` **real** con valores
numéricos (`s·L = 0.08 Ω`): en un `s` real toda impedancia es una resistencia y
se dibuja con sus valores exactos. Faltaba la **vista simbólica** —la etiqueta
del **símbolo**—: `s*L1`, `1/(s*C1)`, `V1/s`, con `s` como variable, no como
número. Esa vista pide el **grafo de valores simbólicos** de §6.4 (`GElement`
con `params` simbólicos), que todavía no existía: aquí se construye, en versión
«circuit-symbolic/1» y limitado a lo que el modo M6 necesita (elementos con su
etiqueta, su **procedencia** y su **regla**).

**Honestidad del dibujo (§6.4, T6-2).** El grafo **no** es una copia paralela:
se deriva del **mismo** transformado numérico que resuelve el motor
(:func:`laplace_circuito.circuito_en_s`) —se corre una vez para fijar la
topología y las **refs**— y cada elemento recibe su etiqueta simbólica con el
formato del §4.11 (:func:`simbolico.texto`). Un **segundo camino exacto** lo
certifica: al sustituir en cada etiqueta `s = σ` (real) y cada símbolo por su
valor, la etiqueta da **exactamente** el valor del elemento del transformado
numérico en ese `σ`; si en algún punto no cuadra, el grafo se **declara** y no
se dibuja.

**Alcance honesto.** Elementos `R`, `L`, `C`, `V` e `I` y, desde el 2026-11-07,
las dependientes `E`, `G`, `H`, `F`, el op-amp ideal `O` y el transformador
ideal `T` (su ganancia o razón no depende de `s`: la etiqueta es su símbolo; el
op-amp ideal no tiene valor que comprobar). Cuando `H` o `F` miden la corriente
de una L o un C, el transformado lleva un amperímetro de 0 V atribuido a ese
almacenador. Lo demás (diodos, transistores) se **declara** `UNSUPPORTED`
(«eso es CI-9/CI-5»). El grafo completo de §6.4 (nudos fusionados,
`equivalences`, fantasma, contexto con punto Q) sigue siendo trabajo futuro: lo
que aquí llega es el **grafo de valores**, que es lo que el dibujo simbólico
pide. Sin Qt.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import simbolico as S
from academic_core.domain.circuits.circuits.laplace_circuito import (
    TIPOS, TIPOS_DEPENDIENTES, circuito_en_s,
)

#: parámetros de control que el dibujo conserva (no son pines)
_CONTROL = ("cp", "cn", "control_ref")

#: los mismos puntos reales de `s` con que §4.12 contrasta el transformado
PUNTOS_S = (Fraction(1, 80), Fraction(1, 8), Fraction(8), Fraction(800))
#: tolerancia relativa del contraste (como §4.12)
TOLERANCIA = Fraction(1, 10 ** 12)

#: la familia de la tabla §6.6.5 a la que pertenece el modo
FAMILIA = "M6"


@dataclass(frozen=True)
class ElementoSimbolico:
    """Un elemento del transformado con su etiqueta **simbólica** y su origen.

    ``expr`` es el árbol del §4.11 del que sale ``etiqueta`` (``texto(expr)``);
    ``origen`` es la ref del elemento del esquema original que lo produjo y
    ``regla`` la clave del catálogo (§6.6.5).
    """

    ref: str
    tipo: str
    etiqueta: str
    expr: object
    pines: dict
    origen: str
    regla: str = "TR-S-1"
    #: dependientes: los parámetros de control (cp/cn o control_ref)
    parametros: dict = field(default_factory=dict)


@dataclass(frozen=True)
class GrafoSimbolico:
    """El grafo de valores simbólicos del transformado (versión del formato).

    Inmutable, determinista y serializable; lo consume el dibujo (etiquetas) y
    lo certifica el segundo camino exacto (``comprobacion``/``puntos``).
    """

    elementos: tuple
    modo: str = FAMILIA
    contexto: dict = field(default_factory=dict)
    comprobacion: str = ""
    puntos: int = 0
    version: str = "circuit-symbolic/1"

    def etiquetas(self) -> dict:
        """``{ref: etiqueta}`` de todo el grafo (lo que pinta el esquema)."""
        return {e.ref: e.etiqueta for e in self.elementos}

    def por(self, ref: str) -> "ElementoSimbolico | None":
        return next((e for e in self.elementos if e.ref == ref), None)

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "modo": self.modo,
            "contexto": dict(self.contexto),
            "comprobacion": self.comprobacion,
            "puntos": self.puntos,
            "elementos": [
                {"ref": e.ref, "tipo": e.tipo, "etiqueta": e.etiqueta,
                 "pines": dict(e.pines), "origen": e.origen, "regla": e.regla,
                 **({"parametros": dict(e.parametros)} if e.parametros else {})}
                for e in self.elementos
            ],
        }


# --------------------------------------------------------------------------- #
# Símbolos: cada elemento se llama como su ref; cada c.i. lleva su nombre
# --------------------------------------------------------------------------- #

def _sym_v(ref: str) -> str:
    return f"v_{ref}(0⁻)"


def _sym_i(ref: str) -> str:
    return f"i_{ref}(0⁻)"


def _tabla_valores(circuito: Circuit, iniciales: dict, sigma: Fraction) -> dict:
    """``símbolo -> Fraction`` para evaluar las etiquetas en ``s = sigma``."""
    tabla: dict = {"s": Fraction(sigma)}
    por_ref = {c.ref: c for c in circuito.components}
    for c in circuito.components:
        if c.value is not None:
            tabla[c.ref] = Fraction(c.value.to_base())
    for ref, valor in (iniciales or {}).items():
        oc = por_ref.get(str(ref).upper())
        if oc is None:
            continue
        clave = _sym_i(oc.ref) if oc.type.upper() == "L" else _sym_v(oc.ref)
        tabla[clave] = Fraction(valor)
    return tabla


def _expresion(oc: Component, dibujado: Component, sims: dict, valores: dict,
               escalon: bool):
    """La etiqueta simbólica de UN elemento del transformado (TR-S-1).

    ``oc`` es el elemento del esquema original, ``dibujado`` el del transformado
    (dice si su impedancia es R, o si es la fuente de una c.i.).
    """
    t = oc.type.upper()
    if t == "R":
        return S._impedancia(oc, "R", sims, valores)
    if t in ("E", "G", "H", "F", "T"):
        return S.Valor(oc.ref)      # ganancia o razón: no depende de s
    if t == "O":
        return S.Valor("ideal")     # nulador: sin valor (no se evalúa)
    if t in ("L", "C") and dibujado.type.upper() == "V":
        return S.Valor("0", Fraction(0))   # amperímetro de la corriente de control
    if t == "L":
        if dibujado.type.upper() == "R":
            return S._impedancia(oc, "L", sims, valores)         # s·L
        return S.Cociente(S.Neg(S.Valor(_sym_i(oc.ref))), S.Valor("s"))  # −i(0⁻)/s
    if t == "C":
        if dibujado.type.upper() == "R":
            return S._impedancia(oc, "C", sims, valores)         # 1/(s·C)
        return S.Producto(S.Valor(oc.ref), S.Valor(_sym_v(oc.ref)))      # C·v(0⁻)
    # V, I: la fuente DC es un escalón (V₀/s) salvo que se pida lo contrario
    if escalon:
        return S.Cociente(S.Valor(oc.ref), S.Valor("s"))
    return S.Valor(oc.ref)


# --------------------------------------------------------------------------- #
# Construcción y certificación
# --------------------------------------------------------------------------- #

def _coincide(a: Fraction, b: Fraction) -> bool:
    if a == b:
        return True
    m = max(abs(a), abs(b))
    return m != 0 and abs(a - b) / m <= TOLERANCIA


def _verifica(circuito: Circuit, iniciales: dict, escalon: bool,
              elementos: tuple) -> tuple:
    """El segundo camino: las etiquetas dan el transformado EXACTO en cada σ."""
    for sigma in PUNTOS_S:
        chk = circuito_en_s(circuito, sigma, iniciales, escalon)
        por = {c.ref: c for c in chk.components}
        if set(por) != {e.ref for e in elementos}:
            return False, (f"la forma del transformado cambió en s="
                           f"{S._num(sigma)}")
        tabla = _tabla_valores(circuito, iniciales, sigma)
        for e in elementos:
            if por[e.ref].value is None:
                if e.tipo != "O":   # solo el op-amp ideal no lleva valor
                    return False, f"{e.ref} sin valor en el transformado"
                continue
            dado = S.evalua(e.expr, tabla)
            esperado = Fraction(por[e.ref].value.to_base())
            if not _coincide(dado, esperado):
                return False, (f"{e.ref} = {e.etiqueta} no da el valor del "
                               f"transformado en s={S._num(sigma)}: "
                               f"{S._num(dado)} frente a {S._num(esperado)}")
    return True, (f"las etiquetas dan el transformado exacto en "
                  f"{len(PUNTOS_S)} punto(s) reales de s")


def construye_laplace(circuito: Circuit, iniciales: dict, escalon: bool = True
                      ) -> tuple:
    """El grafo simbólico del transformado, o ``(None, motivo)`` si no se cubre.

    ``iniciales`` son las condiciones ya normalizadas (``ref -> Fraction`` en
    unidades base), como las deja :func:`dibujo._inicial_en_s`.
    """
    fuera = sorted({c.type.upper() for c in circuito.components
                    if c.type.upper() not in TIPOS + TIPOS_DEPENDIENTES})
    if fuera:
        return None, (f"el transformado a s cubre R, L, C, V, I, E, G, H, F, O "
                      f"y T; fuera: {', '.join(fuera)} (eso es CI-9/CI-5)")
    try:
        # 1. topología y refs del MISMO transformado que resuelve el motor,
        #    y la procedencia de cada ref nueva (la c.i. que la engendró)
        registro: list = []

        def recoge(_foto, ref, _antes, _despues, _motivo, _regla, destinos):
            registro.append((ref, tuple(destinos)))

        chk = circuito_en_s(circuito, PUNTOS_S[2], iniciales, escalon,
                            emitir=recoge)
    except Exception as exc:  # noqa: BLE001 - lo que el motor rechaza se declara
        return None, str(exc)

    origen = {c.ref: c.ref for c in circuito.components}
    for ref, destinos in registro:
        for d in destinos:
            origen[d] = ref
    por_ref = {c.ref: c for c in circuito.components}
    sims = {c.ref: c.ref for c in circuito.components
            if c.type.upper() in ("R", "L", "C")}
    valores: dict = {}

    elementos = []
    for x in chk.components:
        o = origen.get(x.ref, x.ref)
        oc = por_ref.get(o, x)
        expr = _expresion(oc, x, sims, valores, escalon)
        control = {k: v for k, v in (x.parameters or {}).items() if k in _CONTROL}
        elementos.append(ElementoSimbolico(
            x.ref, x.type.upper(), S.texto(expr), expr, dict(x.pins), o,
            parametros=control))
    elementos = tuple(elementos)

    ok, texto = _verifica(circuito, iniciales, escalon, elementos)
    if not ok:
        return None, texto
    contexto = {
        "s": "variable",
        "escalon": bool(escalon),
        "iniciales": {str(k).upper(): S._num(Fraction(v))
                      for k, v in (iniciales or {}).items()},
    }
    return GrafoSimbolico(elementos, FAMILIA, contexto, texto, len(PUNTOS_S)), ""


def agrupa_por_origen(grafo: GrafoSimbolico) -> list:
    """``[(ref_original, [elementos...]), ...]`` conservando el orden."""
    grupos: list = []
    for e in grafo.elementos:
        if grupos and grupos[-1][0] == e.origen:
            grupos[-1][1].append(e)
        else:
            grupos.append((e.origen, [e]))
    return grupos


def circuito_de_dibujo(grafo: GrafoSimbolico, nombre: str,
                       elementos=None) -> Circuit:
    """Un ``Circuit`` para el esquema: la MISMA topología con la etiqueta simbólica.

    Los elementos van sin ``value`` (la etiqueta vive en ``parameters``): el
    dibujo de §6.9 pinta el símbolo y, debajo, el texto de ``parameters``.
    """
    lista = list(grafo.elementos if elementos is None else elementos)
    c = Circuit(nombre)
    for e in lista:
        c.add(Component(e.ref, e.tipo, None, dict(e.pines),
                        {"simbolico": e.etiqueta, **e.parametros},
                        {"origen": e.origen, "regla": e.regla}))
    return c


__all__ = [
    "ElementoSimbolico", "GrafoSimbolico", "FAMILIA", "PUNTOS_S", "TOLERANCIA",
    "agrupa_por_origen", "construye_laplace", "circuito_de_dibujo",
]
