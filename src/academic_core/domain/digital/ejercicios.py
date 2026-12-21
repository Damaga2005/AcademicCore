# SPDX-License-Identifier: MIT
"""DL-12 §15.3: corrector de ejercicios de tipo «circuito digital» (sin Qt).

El alumno entrega un **circuito** (los ``elements`` y ``wires`` planos del editor) o una
**expresión**. El corrector la compara con la función del enunciado y comprueba las
restricciones, y devuelve un veredicto, un contraejemplo y pistas. Es determinista: el
modelo de lenguaje no califica nunca.

Ejercicio (``digital-exercise/1``, un ``dict``)::

    {"esquema": "digital-exercise/1", "id": "...", "enunciado": "...",
     "variables": ["A", "B", "C"],                      # la de más peso primero
     "salidas": [{"nombre": "F", "unos": [1, 2], "indiferentes": [3]}
                 | {"nombre": "F", "expresion": "A'B + C"}
                 | {"nombre": "F", "tabla": "0110X..."}],     # columna de la tabla, fila 0 primero
     "entrega": "circuito" | "expresion",
     "restricciones": {"tipos": ["NAND"], "max_puertas": 5, "max_fan_in": 2,
                       "max_niveles": 3,                 # solo con entrega «circuito»
                       "forma": "libre" | "sop" | "pos" | "sop_minima" | "pos_minima"},
     "fuente": {...}}                                    # opcional, se conserva tal cual

Reglas (el alcance; lo que no está aquí no se comprueba):

- **Función**: se evalúa la entrega en las 2^n filas y se compara salida a salida, salvo en
  los indiferentes. El contraejemplo es la fila de **menor índice** que difiere (la primera
  salida en el orden del enunciado si hay varias).
- **Circuito**: tiene que pasar el DRC y ser combinacional (``circuit_expr``): un bucle, un
  pin suelto, un biestable o tres estados lo hacen ilegible. Cada entrada se llama como una
  variable del enunciado (puede no usar alguna). Con una salida en el enunciado y una en el
  circuito se emparejan; si no, cada salida del circuito se llama como la del enunciado.
- **Restricciones de circuito** (sobre el circuito aplanado; subcircuitos y bloques ya
  están abiertos en puertas): ``tipos`` permitidos (una NOT es un tipo más: con «solo NAND»
  no vale), ``max_puertas`` (todas, NOT incluidas), ``max_fan_in`` y ``max_niveles``
  (puertas en el camino más largo de una entrada a una salida).
- **Expresión** (una sola salida): ``forma`` ``sop``/``pos`` exige suma de productos o
  producto de sumas de literales; ``sop_minima``/``pos_minima`` además el coste mínimo
  (literales y, a igualdad, términos) del mínimo **certificado** de Quine-McCluskey con los
  indiferentes. Si QM no certifica el mínimo, el veredicto es ``sin_verificar`` (falla
  cerrado), nunca ``correcto``.

Veredictos: ``correcto``; ``incorrecto`` (la función difiere); ``incumple`` (la función es
correcta, alguna restricción no); ``ilegible`` (no se puede evaluar la entrega);
``sin_verificar`` (no se puede decidir una restricción). Con la función mal, las
restricciones incumplidas también se listan.

Pistas (tres niveles, deterministas): 1, qué falla; 2, una fila concreta o la medida frente
al límite; 3, la tabla que se pide o la cota del mínimo. No dan la solución completa.

Lo que **no** hace: equivalencia con estado (circuitos secuenciales), restricciones de
retardo, comparar con la estructura de la solución, ni pistas del modo asistido (§4.5).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from academic_core.domain.digital.boolean.expr import (
    VAR_RE,
    BoolExpr,
    Const,
    evaluate,
    to_text,
    variables,
)
from academic_core.domain.digital.mensajes import Capital as _Capital
from academic_core.domain.digital.mensajes import Compuesto as _Compuesto
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.ejercicios.w.prueba": "Prueba {contra}.",
    "dd.ejercicios.w.combinacion": "combinación",
    "dd.ejercicios.w.combinaciones": "combinaciones",
    "dd.ejercicios.tiene_ser_entero": "{que} tiene que ser un entero ≥ {minimo}",
    "dd.ejercicios.esperaba_lista_indices": "{que}: se esperaba una lista de índices",
    "dd.ejercicios.indice_no_existe_variables": "{que}: el índice {v} no existe con {n} variables",
    "dd.ejercicios.esperaba_objeto": "se esperaba un objeto",
    "dd.ejercicios.esquema_desconocido_espera": "esquema {v} desconocido (se espera {esquema})",
    "dd.ejercicios.claves_desconocidas": "claves desconocidas: {v}",
    "dd.ejercicios.falta_id_texto_1": "falta el id (texto de 1 a 200 caracteres)",
    "dd.ejercicios.enunciado_tiene_ser_texto": "el enunciado tiene que ser texto (máximo 20 000 caracteres)",
    "dd.ejercicios.variables_1": "variables: de 1 a {max_variables}",
    "dd.ejercicios.variables_nombres_validos_sin": "variables: nombres válidos y sin repetir",
    "dd.ejercicios.entrega_circuito_expresion": "entrega {entrega}: «circuito» o «expresion»",
    "dd.ejercicios.salidas_1": "salidas: de 1 a {max_salidas}",
    "dd.ejercicios.cada_salida_nombre_unos": "cada salida: nombre y unos/indiferentes, expresion o tabla",
    "dd.ejercicios.sola_forma_unos_indiferentes": "{v}: una sola forma (unos/indiferentes, expresion o tabla)",
    "dd.ejercicios.nombre_salida_no_valido": "nombre de salida no válido: {nombre}",
    "dd.ejercicios.tabla_son_caracteres_0": "{nombre}: la tabla son {v} caracteres 0, 1 o X",
    "dd.ejercicios.expresion_tiene_ser_texto": "{nombre}: la expresión tiene que ser texto",
    "dd.ejercicios.expresion_usa_variables_no": "{nombre}: la expresión usa variables que no están en el enunciado: {v}",
    "dd.ejercicios.indice_no_puede_ser": "{nombre}: un índice no puede ser uno e indiferente a la vez",
    "dd.ejercicios.nombres_salida_repetidos": "nombres de salida repetidos",
    "dd.ejercicios.restricciones_solo": "restricciones: solo {v}",
    "dd.ejercicios.tipos_lista_no_vacia": "tipos: una lista no vacía de {v}",
    "dd.ejercicios.max_fan_in_menos": "max_fan_in: al menos 2",
    "dd.ejercicios.forma": "forma {forma}: {v}",
    "dd.ejercicios.entrega_expresion_solo_vale": "con entrega «expresion» solo vale la restricción «forma»",
    "dd.ejercicios.entrega_expresion_ejercicios_salida": "la entrega «expresion» es para ejercicios de una salida",
    "dd.ejercicios.restriccion_forma_entrega_expresion": "la restricción «forma» es para la entrega «expresion»",
    "dd.ejercicios.fila_deberia_valer_vale": "con {asign} (fila {fila}), {salida} debería valer {esperado} y vale "
                                             "{dado}",
    "dd.ejercicios.no_puede_corregir": "No se puede corregir: {motivo}",
    "dd.ejercicios.salida_no_coincide_enunciado": "la salida {s} no coincide con el enunciado en {n} {v}",
    "dd.ejercicios.tiene_valer_1_tuya": "{nombre} tiene que valer 1 en {v} (con {v2}); la tuya vale 1 en {v3}.",
    "dd.ejercicios.not_hace_nand_nor": "Una NOT se hace con una NAND (o una NOR) con las entradas unidas.",
    "dd.ejercicios.usas_puertas_no_estan": "Usas puertas {v}, que no están permitidas.",
    "dd.ejercicios.como_mucho_puertas": "como mucho {max_puertas} puertas",
    "dd.ejercicios.tu_circuito_tiene_puertas": "Tu circuito tiene {puertas} puertas (NOT incluidas) y el límite es "
                                               "{max_puertas}.",
    "dd.ejercicios.alguna_puerta_tiene_entradas": "Alguna puerta tiene {fan_in_max} entradas y el límite es "
                                                  "{max_fan_in}.",
    "dd.ejercicios.puerta_ancha_puede_partir": "Una puerta ancha se puede partir en un árbol.",
    "dd.ejercicios.como_mucho_niveles": "como mucho {max_niveles} niveles",
    "dd.ejercicios.camino_mas_largo_pasa": "El camino más largo pasa por {niveles} puertas y el límite es "
                                           "{max_niveles}.",
    "dd.ejercicios.correcto_funcion_coincide_cumple": "Correcto: la función coincide y cumple las restricciones.",
    "dd.ejercicios.este_ejercicio_entrega_como": "este ejercicio se entrega como expresión",
    "dd.ejercicios.cada_entrada_tiene_llamarse": "cada entrada tiene que llamarse como una variable del enunciado "
                                                 "({v}); no lo están: {v2}",
    "dd.ejercicios.salidas_circuito_tienen_llamarse": "las salidas del circuito ({v}) tienen que llamarse como las del "
                                                      "enunciado ({v2})",
    "dd.ejercicios.este_ejercicio_entrega_como_2": "este ejercicio se entrega como circuito",
    "dd.ejercicios.usa_variables_no_estan": "usa variables que no están en el enunciado: {v}",
    "dd.ejercicios.forma_2": "forma de {nombre}",
    "dd.ejercicios.expresion_no_literales": "La expresión no es una {nombre} de literales.",
    "dd.ejercicios.desarrolla_hasta_solo_queden": "Desarrolla hasta que solo queden ",
    "dd.ejercicios.quine_mccluskey_no_ha": "Quine-McCluskey no ha certificado el mínimo de esta función (supera el "
                                           "tope de Petrick), así que no se sabe si la tuya lo es.",
    "dd.ejercicios.tuya_tiene_minima_tiene": "La tuya tiene {v}; la mínima tiene {v2}.",
    "dd.ejercicios.busca_agrupaciones_mas_grandes": "Busca agrupaciones más grandes en el mapa de Karnaugh o quita los "
                                                    "términos que cubren unos ya cubiertos.",
    "dd.ejercicios.circuito_entrega_como_elements": "un circuito se entrega como (elements, wires)",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.ejercicios.a.sin_leer": "sin leer",
    "dd.ejercicios.a.funcion_correcta_pero_no": "La función es correcta, pero no cumple ",
    "dd.ejercicios.a.restriccion": "la restricción",
    "dd.ejercicios.a.restricciones": "las restricciones",
    "dd.ejercicios.a.fan_in": "fan-in ≤ {max_fan_in}",
    "dd.ejercicios.a.funcion_no_coincide": "La función no coincide: ",
    "dd.ejercicios.a.funcion_correcta_pero_no_2": "La función es correcta, pero no cumple: ",
    "dd.ejercicios.a.funcion_correcta_pero_no_3": "La función es correcta, pero no se ha podido comprobar: ",
    "dd.ejercicios.a.esperaba_texto": "se esperaba texto",
    "dd.ejercicios.a.suma_productos": "suma de productos",
    "dd.ejercicios.a.producto_sumas": "producto de sumas",
    "dd.ejercicios.a.productos_literales_sumados": "productos de literales sumados.",
    "dd.ejercicios.a.sumas_literales_multiplicadas": "sumas de literales multiplicadas.",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.ejercicios.b.solo": "solo {v}",
    "dd.ejercicios.b.minima": "{nombre} mínima",
}
registrar(TEXTOS)

ESQUEMA = "digital-exercise/1"
MAX_VARIABLES = 10
MAX_SALIDAS = 16
TIPOS_PUERTA = ("NOT", "AND", "OR", "NAND", "NOR", "XOR", "XNOR")
FORMAS = ("libre", "sop", "pos", "sop_minima", "pos_minima")
ENTREGAS = ("circuito", "expresion")
VEREDICTOS = ("correcto", "incorrecto", "incumple", "ilegible", "sin_verificar")
_CLAVES = {"esquema", "id", "enunciado", "variables", "salidas", "entrega", "restricciones",
           "fuente", "bloque", "solucion"}
_CLAVES_R = {"tipos", "max_puertas", "max_fan_in", "max_niveles", "forma"}


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_EXERCISE: {msg}"), msg)


def _sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


# -- enunciado ------------------------------------------------------------------------------

@dataclass(frozen=True)
class Restricciones:
    tipos: tuple[str, ...] | None = None
    max_puertas: int | None = None
    max_fan_in: int | None = None
    max_niveles: int | None = None
    forma: str = "libre"

    def a_dict(self) -> dict:
        d = {"forma": self.forma}
        for k in ("max_puertas", "max_fan_in", "max_niveles"):
            if getattr(self, k) is not None:
                d[k] = getattr(self, k)
        if self.tipos is not None:
            d["tipos"] = list(self.tipos)
        return d


@dataclass(frozen=True)
class Salida:
    nombre: str
    unos: tuple[int, ...]
    indiferentes: tuple[int, ...] = ()


@dataclass(frozen=True)
class Ejercicio:
    id: str
    enunciado: str
    variables: tuple[str, ...]
    salidas: tuple[Salida, ...]
    entrega: str
    restricciones: Restricciones
    crudo: dict = field(compare=False, repr=False)

    @property
    def n(self) -> int:
        return len(self.variables)

    def a_dict(self) -> dict:
        """Forma normalizada (la de ``digest``): las salidas siempre como índices."""
        return {"esquema": ESQUEMA, "id": self.id, "enunciado": self.enunciado,
                "variables": list(self.variables), "entrega": self.entrega,
                "salidas": [{"nombre": s.nombre, "unos": list(s.unos),
                             "indiferentes": list(s.indiferentes)} for s in self.salidas],
                "restricciones": self.restricciones.a_dict()}

    @property
    def digest(self) -> str:
        return _sha(self.a_dict())


def _entero(v, que: str, minimo: int = 0) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or v < minimo:
        raise _bad(_m("dd.ejercicios.tiene_ser_entero", que=_v(que), minimo=_v(minimo)))
    return v


def _indices(xs, n: int, que: str) -> tuple[int, ...]:
    if not isinstance(xs, (list, tuple)):
        raise _bad(_m("dd.ejercicios.esperaba_lista_indices", que=_v(que)))
    out = sorted({_entero(x, que) for x in xs})
    if out and out[-1] >= 1 << n:
        raise _bad(_m("dd.ejercicios.indice_no_existe_variables", que=_v(que), v=_v(out[-1]), n=_v(n)))
    return tuple(out)


def cargar(crudo: Mapping) -> Ejercicio:
    """Valida un ejercicio ``digital-exercise/1`` (falla cerrado ante lo desconocido)."""
    from academic_core.domain.digital.boolean.parse import parse_expr

    if not isinstance(crudo, Mapping):
        raise _bad(_m("dd.ejercicios.esperaba_objeto"))
    if crudo.get("esquema") != ESQUEMA:
        raise _bad(_m("dd.ejercicios.esquema_desconocido_espera", v=_campo(crudo.get('esquema'), repr),
                      esquema=_v(ESQUEMA)))
    sobran = set(crudo) - _CLAVES
    if sobran:
        raise _bad(_m("dd.ejercicios.claves_desconocidas", v=_v(', '.join(sorted(sobran)))))
    id_ = crudo.get("id")
    if not isinstance(id_, str) or not id_.strip() or len(id_) > 200:
        raise _bad(_m("dd.ejercicios.falta_id_texto_1"))
    enunciado = crudo.get("enunciado", "")
    if not isinstance(enunciado, str) or len(enunciado) > 20_000:
        raise _bad(_m("dd.ejercicios.enunciado_tiene_ser_texto"))
    vs = crudo.get("variables")
    if not isinstance(vs, (list, tuple)) or not vs or len(vs) > MAX_VARIABLES:
        raise _bad(_m("dd.ejercicios.variables_1", max_variables=_v(MAX_VARIABLES)))
    if any(not isinstance(v, str) or not VAR_RE.fullmatch(v) for v in vs) or len(set(vs)) != len(vs):
        raise _bad(_m("dd.ejercicios.variables_nombres_validos_sin"))
    vs = tuple(vs)
    n = len(vs)
    entrega = crudo.get("entrega", "circuito")
    if entrega not in ENTREGAS:
        raise _bad(_m("dd.ejercicios.entrega_circuito_expresion", entrega=_campo(entrega, repr)))
    salidas_crudas = crudo.get("salidas")
    if not isinstance(salidas_crudas, (list, tuple)) or not salidas_crudas \
            or len(salidas_crudas) > MAX_SALIDAS:
        raise _bad(_m("dd.ejercicios.salidas_1", max_salidas=_v(MAX_SALIDAS)))
    salidas = []
    for s in salidas_crudas:
        if not isinstance(s, Mapping) or set(s) - {"nombre", "unos", "indiferentes", "expresion",
                                                   "tabla"}:
            raise _bad(_m("dd.ejercicios.cada_salida_nombre_unos"))
        if sum(k in s for k in ("expresion", "tabla")) + ("unos" in s or "indiferentes" in s) > 1:
            raise _bad(_m("dd.ejercicios.sola_forma_unos_indiferentes", v=_campo(s.get('nombre'), repr)))
        nombre = s.get("nombre")
        if not isinstance(nombre, str) or not VAR_RE.fullmatch(nombre) or nombre in vs:
            raise _bad(_m("dd.ejercicios.nombre_salida_no_valido", nombre=_campo(nombre, repr)))
        if "tabla" in s:
            t = s["tabla"]
            if not isinstance(t, str) or len(t) != 1 << n or set(t) - set("01Xx-"):
                raise _bad(_m("dd.ejercicios.tabla_son_caracteres_0", nombre=_v(nombre), v=_v(1 << n)))
            unos = tuple(i for i, c in enumerate(t) if c == "1")
            indif = tuple(i for i, c in enumerate(t) if c in "Xx-")
        elif "expresion" in s:
            if not isinstance(s["expresion"], str):
                raise _bad(_m("dd.ejercicios.expresion_tiene_ser_texto", nombre=_v(nombre)))
            e = parse_expr(s["expresion"])
            fuera = set(variables(e)) - set(vs)
            if fuera:
                raise _bad(_m("dd.ejercicios.expresion_usa_variables_no", nombre=_v(nombre),
                              v=_v(', '.join(sorted(fuera)))))
            unos = tuple(r for r in range(1 << n) if evaluate(e, _env(vs, r)))
            indif: tuple[int, ...] = ()
        else:
            unos = _indices(s.get("unos", []), n, f"{nombre}.unos")
            indif = _indices(s.get("indiferentes", []), n, f"{nombre}.indiferentes")
            if set(unos) & set(indif):
                raise _bad(_m("dd.ejercicios.indice_no_puede_ser", nombre=_v(nombre)))
        salidas.append(Salida(nombre, unos, indif))
    if len({s.nombre for s in salidas}) != len(salidas):
        raise _bad(_m("dd.ejercicios.nombres_salida_repetidos"))
    r = crudo.get("restricciones", {}) or {}
    if not isinstance(r, Mapping) or set(r) - _CLAVES_R:
        raise _bad(_m("dd.ejercicios.restricciones_solo", v=_v(', '.join(sorted(_CLAVES_R)))))
    tipos = r.get("tipos")
    if tipos is not None:
        if not isinstance(tipos, (list, tuple)) or not tipos \
                or any(t not in TIPOS_PUERTA for t in tipos):
            raise _bad(_m("dd.ejercicios.tipos_lista_no_vacia", v=_v(', '.join(TIPOS_PUERTA))))
        tipos = tuple(sorted(set(tipos), key=TIPOS_PUERTA.index))
    lims = {k: (None if r.get(k) is None else _entero(r[k], k, 1))
            for k in ("max_puertas", "max_fan_in", "max_niveles")}
    if lims["max_fan_in"] == 1:
        raise _bad(_m("dd.ejercicios.max_fan_in_menos"))
    forma = r.get("forma", "libre")
    if forma not in FORMAS:
        raise _bad(_m("dd.ejercicios.forma", forma=_campo(forma, repr), v=_v(', '.join(FORMAS))))
    if entrega == "expresion":
        if tipos is not None or any(v is not None for v in lims.values()):
            raise _bad(_m("dd.ejercicios.entrega_expresion_solo_vale"))
        if len(salidas) != 1:
            raise _bad(_m("dd.ejercicios.entrega_expresion_ejercicios_salida"))
    elif forma != "libre":
        raise _bad(_m("dd.ejercicios.restriccion_forma_entrega_expresion"))
    return Ejercicio(id_.strip(), enunciado, vs, tuple(salidas), entrega,
                     Restricciones(tipos, forma=forma, **lims), dict(crudo))


def _env(vs: tuple[str, ...], fila: int) -> dict[str, int]:
    n = len(vs)
    return {v: (fila >> (n - 1 - k)) & 1 for k, v in enumerate(vs)}


# -- corrección -----------------------------------------------------------------------------

@dataclass(frozen=True)
class Contraejemplo:
    fila: int
    entradas: tuple[tuple[str, int], ...]
    salida: str
    esperado: int
    dado: int

    def texto(self) -> str:
        asign = ", ".join(f"{v} = {b}" for v, b in self.entradas)
        return (_m("dd.ejercicios.fila_deberia_valer_vale", asign=_v(asign), fila=_v(self.fila), salida=_v(self.salida),
                   esperado=_v(self.esperado), dado=_v(self.dado)))


@dataclass(frozen=True)
class Medidas:
    puertas: int | None = None
    por_tipo: tuple[tuple[str, int], ...] = ()
    fan_in_max: int | None = None
    niveles: int | None = None
    literales: int | None = None
    terminos: int | None = None


@dataclass(frozen=True)
class Correccion:
    veredicto: str
    funcion_correcta: bool | None
    contraejemplo: Contraejemplo | None
    filas_erroneas: tuple[tuple[str, tuple[int, ...]], ...]
    incumplimientos: tuple[str, ...]
    medidas: Medidas
    pistas: tuple[str, ...]
    mensaje: str
    digest: str
    ejercicio: str = ""

    @property
    def correcto(self) -> bool:
        return self.veredicto == "correcto"

    def a_dict(self) -> dict:
        m = self.medidas
        return {"veredicto": self.veredicto, "funcion_correcta": self.funcion_correcta,
                "contraejemplo": None if self.contraejemplo is None else {
                    "fila": self.contraejemplo.fila,
                    "entradas": dict(self.contraejemplo.entradas),
                    "salida": self.contraejemplo.salida,
                    "esperado": self.contraejemplo.esperado,
                    "dado": self.contraejemplo.dado},
                "filas_erroneas": {s: list(f) for s, f in self.filas_erroneas},
                "incumplimientos": list(self.incumplimientos),
                "medidas": {"puertas": m.puertas, "por_tipo": dict(m.por_tipo),
                            "fan_in_max": m.fan_in_max, "niveles": m.niveles,
                            "literales": m.literales, "terminos": m.terminos},
                "pistas": list(self.pistas), "mensaje": self.mensaje,
                "digest": self.digest, "ejercicio": self.ejercicio}


def _ilegible(ej: Ejercicio, motivo: str, entrega_canon) -> Correccion:
    return Correccion("ilegible", None, None, (), (), Medidas(),
                      (_m("dd.ejercicios.no_puede_corregir", motivo=_v(motivo)),), motivo,
                      _sha([ej.digest, entrega_canon, "ilegible", motivo]), ej.id)


def ilegible(ej: Ejercicio, motivo: str) -> Correccion:
    """Corrección «ilegible» para una entrega que ni siquiera se puede leer (p. ej. un JSON
    del editor roto): la capa de aplicación la usa antes de llegar al corrector."""
    return _ilegible(ej, motivo, [_m("dd.ejercicios.a.sin_leer"), motivo])


def _comparar(ej: Ejercicio, exprs: Mapping[str, BoolExpr]):
    """Filas erróneas por salida y el contraejemplo mínimo."""
    errores = []
    contra = None
    for s in ej.salidas:
        unos, dc = set(s.unos), set(s.indiferentes)
        e = exprs[s.nombre]
        malas = []
        for fila in range(1 << ej.n):
            if fila in dc:
                continue
            esperado = int(fila in unos)
            dado = evaluate(e, _env(ej.variables, fila))
            if dado != esperado:
                malas.append(fila)
                if contra is None or fila < contra.fila:
                    contra = Contraejemplo(fila, tuple(_env(ej.variables, fila).items()),
                                           s.nombre, esperado, dado)
        errores.append((s.nombre, tuple(malas)))
    return tuple(errores), contra


def _sigma(unos: Iterable[int], dc: Iterable[int] = ()) -> str:
    from academic_core.domain.digital.boolean.canonical import sigma_texto
    return sigma_texto(tuple(unos), tuple(dc))


def _pistas_funcion(ej: Ejercicio, errores, contra: Contraejemplo, exprs) -> tuple[str, ...]:
    malas = [(s, f) for s, f in errores if f]
    p1 = _Compuesto((_m("dd.ejercicios.salida_no_coincide_enunciado", s=_v(s), n=_v(len(f)),
                        v=_m("dd.ejercicios.w.combinacion") if len(f) == 1 else _m("dd.ejercicios.w.combinaciones")) for s, f in malas),
                    "; ")
    p1 = _junto(_Capital(p1), ".")
    p2 = _m("dd.ejercicios.w.prueba", contra=contra.texto())
    s = next(x for x in ej.salidas if x.nombre == contra.salida)
    tuyas = tuple(f for f in range(1 << ej.n)
                  if evaluate(exprs[s.nombre], _env(ej.variables, f)))
    p3 = (_m("dd.ejercicios.tiene_valer_1_tuya", nombre=_v(s.nombre), v=_v(_sigma(s.unos, s.indiferentes)),
             v2=_v(', '.join(ej.variables)), v3=_v(_sigma(tuyas))))
    return p1, p2, p3


def _pistas_restricciones(incumple: list[tuple[str, str, str]]) -> tuple[str, ...]:
    p1 = _junto(_m("dd.ejercicios.a.funcion_correcta_pero_no"),
                _m("dd.ejercicios.a.restriccion") if len(incumple) == 1 else _m("dd.ejercicios.a.restricciones"), ": ",
                ", ".join(c for c, _, _ in incumple), ".")
    p2 = " ".join(d for _, d, _ in incumple)
    p3 = " ".join(x for _, _, x in incumple if x)
    return tuple(p for p in (p1, p2, p3) if p)


def _medidas_circuito(elements: Mapping[str, Mapping], wires) -> Medidas:
    src: dict[tuple[str, int], str] = {}
    for s, d, p in wires:
        src[(d, p)] = s
    puertas = {g: e for g, e in elements.items() if e.get("type") in TIPOS_PUERTA}
    por_tipo: dict[str, int] = {}
    for e in puertas.values():
        por_tipo[e["type"]] = por_tipo.get(e["type"], 0) + 1
    fan = max((1 if e["type"] == "NOT" else int(e["n"]) for e in puertas.values()), default=0)
    nivel: dict[str, int] = {}

    def prof(x: str) -> int:              # acíclico: lo garantiza design_to_exprs
        pila = [(x, False)]
        while pila:
            y, hecho = pila.pop()
            if y in nivel:
                continue
            e = elements[y]
            t = e.get("type")
            if t not in TIPOS_PUERTA and t != "OUTPUT":
                nivel[y] = 0
                continue
            k = 1 if t in ("NOT", "OUTPUT") else int(e["n"])
            hijos = [src[(y, p)] for p in range(k)]
            if hecho:
                nivel[y] = max(nivel[h] for h in hijos) + (t != "OUTPUT")
            else:
                pila.append((y, True))
                pila += [(h, False) for h in hijos if h not in nivel]
        return nivel[x]

    # caminos que llegan a una salida (una puerta que no alimenta nada no es un camino)
    salidas = [g for g, e in elements.items() if e.get("type") == "OUTPUT"] or \
        [g for g in puertas if not any(s == g for s, _d, _p in wires)]
    niveles = max((prof(g) for g in salidas), default=0)
    return Medidas(len(puertas), tuple(sorted(por_tipo.items(),
                                              key=lambda kv: TIPOS_PUERTA.index(kv[0]))),
                   fan, niveles)


def _incumplimientos_circuito(r: Restricciones, m: Medidas) -> list[tuple[str, str, str]]:
    out = []
    if r.tipos is not None:
        otras = [t for t, _ in m.por_tipo if t not in r.tipos]
        if otras:
            consejo = (_m("dd.ejercicios.not_hace_nand_nor")
                       if "NOT" in otras and set(r.tipos) & {"NAND", "NOR"} else "")
            out.append((_m("dd.ejercicios.b.solo", v=_v(', '.join(r.tipos))),
                        _m("dd.ejercicios.usas_puertas_no_estan", v=_v(', '.join(otras))), consejo))
    if r.max_puertas is not None and m.puertas > r.max_puertas:
        out.append((_m("dd.ejercicios.como_mucho_puertas", max_puertas=_v(r.max_puertas)),
                    (_m("dd.ejercicios.tu_circuito_tiene_puertas", puertas=_v(m.puertas),
                        max_puertas=_v(r.max_puertas))), ""))
    if r.max_fan_in is not None and m.fan_in_max > r.max_fan_in:
        out.append((_m("dd.ejercicios.a.fan_in", max_fan_in=_v(r.max_fan_in)),
                    (_m("dd.ejercicios.alguna_puerta_tiene_entradas", fan_in_max=_v(m.fan_in_max),
                        max_fan_in=_v(r.max_fan_in))), _m("dd.ejercicios.puerta_ancha_puede_partir")))
    if r.max_niveles is not None and m.niveles > r.max_niveles:
        out.append((_m("dd.ejercicios.como_mucho_niveles", max_niveles=_v(r.max_niveles)),
                    (_m("dd.ejercicios.camino_mas_largo_pasa", niveles=_v(m.niveles),
                        max_niveles=_v(r.max_niveles))), ""))
    return out


def _veredicto(ej, errores, contra, exprs, incumple, medidas, canon, sin_verificar=()):
    funcion_ok = contra is None
    textos = tuple(c for c, _, _ in incumple)
    if not funcion_ok:
        ver, pistas = "incorrecto", _pistas_funcion(ej, errores, contra, exprs)
        msg = _junto(_m("dd.ejercicios.a.funcion_no_coincide"), contra.texto(), ".")
    elif incumple:
        ver, pistas = "incumple", _pistas_restricciones(incumple)
        msg = _junto(_m("dd.ejercicios.a.funcion_correcta_pero_no_2"), ", ".join(textos), ".")
    elif sin_verificar:
        ver, pistas = "sin_verificar", tuple(sin_verificar)
        msg = _junto(_m("dd.ejercicios.a.funcion_correcta_pero_no_3"), " ".join(sin_verificar))
    else:
        ver, pistas, msg = "correcto", (), _m("dd.ejercicios.correcto_funcion_coincide_cumple")
    dig = _sha([ej.digest, canon, ver, [list(x) for x in errores], list(textos)])
    return Correccion(ver, funcion_ok, contra, errores, textos, medidas, pistas, msg, dig, ej.id)


def _canon_circuito(elements, wires):
    return [sorted([k, sorted(v.items(), key=str)] for k, v in elements.items()),
            sorted(list(w) for w in wires)]


def corregir_circuito(ej: Ejercicio, elements: Mapping[str, Mapping],
                      wires: Iterable) -> Correccion:
    """Corrige un circuito plano (``DigitalDesign.datos_planos()``)."""
    from academic_core.domain.digital.circuit_expr import design_to_exprs

    if ej.entrega != "circuito":
        raise _bad(_m("dd.ejercicios.este_ejercicio_entrega_como"))
    wires = [tuple(w) for w in wires]
    canon = _canon_circuito(elements, wires)
    try:
        f = design_to_exprs(elements, wires)
    except ValidationError as e:
        return _ilegible(ej, str(e).removeprefix("INVALID_DESIGN: "), canon)
    malas = [i for i, v in f.variables if i != v or v not in ej.variables]
    if malas:
        return _ilegible(ej,
                         _m("dd.ejercicios.cada_entrada_tiene_llamarse", v=_v(', '.join(ej.variables)),
                            v2=_v(', '.join(malas))),
                         canon)
    nombres = [s.nombre for s in ej.salidas]
    if len(nombres) == 1 and len(f.salidas) == 1:
        exprs = {nombres[0]: f.exprs[f.salidas[0]]}
    else:
        faltan = [s for s in nombres if s not in f.salidas]
        sobran = [s for s in f.salidas if s not in nombres]
        if faltan or sobran:
            return _ilegible(ej, _m("dd.ejercicios.salidas_circuito_tienen_llamarse", v=_v(', '.join(f.salidas)),
                                    v2=_v(', '.join(nombres))),
                             canon)
        exprs = {s: f.exprs[s] for s in nombres}
    errores, contra = _comparar(ej, exprs)
    m = _medidas_circuito(elements, wires)
    return _veredicto(ej, errores, contra, exprs,
                      _incumplimientos_circuito(ej.restricciones, m), m, canon)


def _lt(literales: int, terminos: int) -> str:
    return (f"{literales} {'literal' if literales == 1 else 'literales'} y {terminos} "
            f"{'término' if terminos == 1 else 'términos'}")


def _coste_expr(e: BoolExpr, ej: Ejercicio, forma: str):
    """(literales, términos) si ``e`` es SOP/POS de literales; si no, None."""
    from academic_core.domain.digital.boolean.hazards import cubierta
    if isinstance(e, Const):
        return 0, 0
    try:
        _n, cubos = cubierta(e, ej.variables, forma)
    except ValidationError:
        return None
    return sum(c.literales for c in cubos), len(cubos)


def corregir_expresion(ej: Ejercicio, texto: str) -> Correccion:
    """Corrige una expresión (una salida)."""
    from academic_core.domain.digital.boolean.parse import parse_expr
    from academic_core.domain.digital.boolean.qm import quine_mccluskey

    if ej.entrega != "expresion":
        raise _bad(_m("dd.ejercicios.este_ejercicio_entrega_como_2"))
    if not isinstance(texto, str):
        return _ilegible(ej, _m("dd.ejercicios.a.esperaba_texto"), repr(type(texto)))
    canon = " ".join(texto.split())
    try:
        e = parse_expr(texto)
    except ValidationError as exc:
        return _ilegible(ej, str(exc), canon)
    fuera = set(variables(e)) - set(ej.variables)
    if fuera:
        return _ilegible(ej, _m("dd.ejercicios.usa_variables_no_estan", v=_v(', '.join(sorted(fuera)))), canon)
    s = ej.salidas[0]
    exprs = {s.nombre: e}
    canon = to_text(e, "ascii")
    errores, contra = _comparar(ej, exprs)
    forma = ej.restricciones.forma
    base = forma.removesuffix("_minima")
    coste = _coste_expr(e, ej, base if base in ("sop", "pos") else "sop")
    medidas = Medidas(literales=None if coste is None else coste[0],
                      terminos=None if coste is None else coste[1])
    incumple, sin_ver = [], []
    if base in ("sop", "pos"):
        nombre = _m("dd.ejercicios.a.suma_productos") if base == "sop" else _m("dd.ejercicios.a.producto_sumas")
        if coste is None:
            incumple.append((_m("dd.ejercicios.forma_2", nombre=_v(nombre)),
                             _m("dd.ejercicios.expresion_no_literales", nombre=_v(nombre)),
                             _junto(_m("dd.ejercicios.desarrolla_hasta_solo_queden"),
                                    _m("dd.ejercicios.a.productos_literales_sumados") if base == "sop"
                                else _m("dd.ejercicios.a.sumas_literales_multiplicadas"))))
        elif forma.endswith("_minima") and contra is None:
            q = quine_mccluskey(ej.n, s.unos, s.indiferentes, nombres=ej.variables,
                                forma=base, criterio="literales")
            if not q.certificado:
                sin_ver.append(_m("dd.ejercicios.quine_mccluskey_no_ha"))
            else:
                minimo = q.minima.coste
                if (coste[0], coste[1]) > (minimo.literales, minimo.terminos):
                    incumple.append((
                        _m("dd.ejercicios.b.minima", nombre=_v(nombre)),
                        (_m("dd.ejercicios.tuya_tiene_minima_tiene", v=_v(_lt(*coste)),
                            v2=_v(_lt(minimo.literales, minimo.terminos)))),
                        (_m("dd.ejercicios.busca_agrupaciones_mas_grandes"))))
    return _veredicto(ej, errores, contra, exprs, incumple, medidas, canon, sin_ver)


def corregir(ej: Ejercicio, entrega) -> Correccion:
    """``entrega``: texto (expresión) o ``(elements, wires)`` (circuito)."""
    if ej.entrega == "expresion":
        return corregir_expresion(ej, entrega)
    if not (isinstance(entrega, tuple) and len(entrega) == 2):
        raise _bad(_m("dd.ejercicios.circuito_entrega_como_elements"))
    return corregir_circuito(ej, *entrega)
