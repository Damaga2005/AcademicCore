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
from academic_core.errors import ValidationError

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
    return ValidationError(f"INVALID_EXERCISE: {msg}")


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
        raise _bad(f"{que} tiene que ser un entero ≥ {minimo}")
    return v


def _indices(xs, n: int, que: str) -> tuple[int, ...]:
    if not isinstance(xs, (list, tuple)):
        raise _bad(f"{que}: se esperaba una lista de índices")
    out = sorted({_entero(x, que) for x in xs})
    if out and out[-1] >= 1 << n:
        raise _bad(f"{que}: el índice {out[-1]} no existe con {n} variables")
    return tuple(out)


def cargar(crudo: Mapping) -> Ejercicio:
    """Valida un ejercicio ``digital-exercise/1`` (falla cerrado ante lo desconocido)."""
    from academic_core.domain.digital.boolean.parse import parse_expr

    if not isinstance(crudo, Mapping):
        raise _bad("se esperaba un objeto")
    if crudo.get("esquema") != ESQUEMA:
        raise _bad(f"esquema {crudo.get('esquema')!r} desconocido (se espera {ESQUEMA})")
    sobran = set(crudo) - _CLAVES
    if sobran:
        raise _bad(f"claves desconocidas: {', '.join(sorted(sobran))}")
    id_ = crudo.get("id")
    if not isinstance(id_, str) or not id_.strip() or len(id_) > 200:
        raise _bad("falta el id (texto de 1 a 200 caracteres)")
    enunciado = crudo.get("enunciado", "")
    if not isinstance(enunciado, str) or len(enunciado) > 20_000:
        raise _bad("el enunciado tiene que ser texto (máximo 20 000 caracteres)")
    vs = crudo.get("variables")
    if not isinstance(vs, (list, tuple)) or not vs or len(vs) > MAX_VARIABLES:
        raise _bad(f"variables: de 1 a {MAX_VARIABLES}")
    if any(not isinstance(v, str) or not VAR_RE.fullmatch(v) for v in vs) or len(set(vs)) != len(vs):
        raise _bad("variables: nombres válidos y sin repetir")
    vs = tuple(vs)
    n = len(vs)
    entrega = crudo.get("entrega", "circuito")
    if entrega not in ENTREGAS:
        raise _bad(f"entrega {entrega!r}: «circuito» o «expresion»")
    salidas_crudas = crudo.get("salidas")
    if not isinstance(salidas_crudas, (list, tuple)) or not salidas_crudas \
            or len(salidas_crudas) > MAX_SALIDAS:
        raise _bad(f"salidas: de 1 a {MAX_SALIDAS}")
    salidas = []
    for s in salidas_crudas:
        if not isinstance(s, Mapping) or set(s) - {"nombre", "unos", "indiferentes", "expresion",
                                                   "tabla"}:
            raise _bad("cada salida: nombre y unos/indiferentes, expresion o tabla")
        if sum(k in s for k in ("expresion", "tabla")) + ("unos" in s or "indiferentes" in s) > 1:
            raise _bad(f"{s.get('nombre')!r}: una sola forma (unos/indiferentes, expresion o "
                       "tabla)")
        nombre = s.get("nombre")
        if not isinstance(nombre, str) or not VAR_RE.fullmatch(nombre) or nombre in vs:
            raise _bad(f"nombre de salida no válido: {nombre!r}")
        if "tabla" in s:
            t = s["tabla"]
            if not isinstance(t, str) or len(t) != 1 << n or set(t) - set("01Xx-"):
                raise _bad(f"{nombre}: la tabla son {1 << n} caracteres 0, 1 o X")
            unos = tuple(i for i, c in enumerate(t) if c == "1")
            indif = tuple(i for i, c in enumerate(t) if c in "Xx-")
        elif "expresion" in s:
            if not isinstance(s["expresion"], str):
                raise _bad(f"{nombre}: la expresión tiene que ser texto")
            e = parse_expr(s["expresion"])
            fuera = set(variables(e)) - set(vs)
            if fuera:
                raise _bad(f"{nombre}: la expresión usa variables que no están en el "
                           f"enunciado: {', '.join(sorted(fuera))}")
            unos = tuple(r for r in range(1 << n) if evaluate(e, _env(vs, r)))
            indif: tuple[int, ...] = ()
        else:
            unos = _indices(s.get("unos", []), n, f"{nombre}.unos")
            indif = _indices(s.get("indiferentes", []), n, f"{nombre}.indiferentes")
            if set(unos) & set(indif):
                raise _bad(f"{nombre}: un índice no puede ser uno e indiferente a la vez")
        salidas.append(Salida(nombre, unos, indif))
    if len({s.nombre for s in salidas}) != len(salidas):
        raise _bad("nombres de salida repetidos")
    r = crudo.get("restricciones", {}) or {}
    if not isinstance(r, Mapping) or set(r) - _CLAVES_R:
        raise _bad(f"restricciones: solo {', '.join(sorted(_CLAVES_R))}")
    tipos = r.get("tipos")
    if tipos is not None:
        if not isinstance(tipos, (list, tuple)) or not tipos \
                or any(t not in TIPOS_PUERTA for t in tipos):
            raise _bad(f"tipos: una lista no vacía de {', '.join(TIPOS_PUERTA)}")
        tipos = tuple(sorted(set(tipos), key=TIPOS_PUERTA.index))
    lims = {k: (None if r.get(k) is None else _entero(r[k], k, 1))
            for k in ("max_puertas", "max_fan_in", "max_niveles")}
    if lims["max_fan_in"] == 1:
        raise _bad("max_fan_in: al menos 2")
    forma = r.get("forma", "libre")
    if forma not in FORMAS:
        raise _bad(f"forma {forma!r}: {', '.join(FORMAS)}")
    if entrega == "expresion":
        if tipos is not None or any(v is not None for v in lims.values()):
            raise _bad("con entrega «expresion» solo vale la restricción «forma»")
        if len(salidas) != 1:
            raise _bad("la entrega «expresion» es para ejercicios de una salida")
    elif forma != "libre":
        raise _bad("la restricción «forma» es para la entrega «expresion»")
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
        return (f"con {asign} (fila {self.fila}), {self.salida} debería valer "
                f"{self.esperado} y vale {self.dado}")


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
                      (f"No se puede corregir: {motivo}",), motivo,
                      _sha([ej.digest, entrega_canon, "ilegible", motivo]), ej.id)


def ilegible(ej: Ejercicio, motivo: str) -> Correccion:
    """Corrección «ilegible» para una entrega que ni siquiera se puede leer (p. ej. un JSON
    del editor roto): la capa de aplicación la usa antes de llegar al corrector."""
    return _ilegible(ej, motivo, ["sin leer", motivo])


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
    p1 = "; ".join(f"la salida {s} no coincide con el enunciado en {len(f)} "
                   f"{'combinación' if len(f) == 1 else 'combinaciones'}" for s, f in malas)
    p1 = p1[0].upper() + p1[1:] + "."
    p2 = "Prueba " + contra.texto() + "."
    s = next(x for x in ej.salidas if x.nombre == contra.salida)
    tuyas = tuple(f for f in range(1 << ej.n)
                  if evaluate(exprs[s.nombre], _env(ej.variables, f)))
    p3 = (f"{s.nombre} tiene que valer 1 en {_sigma(s.unos, s.indiferentes)} "
          f"(con {', '.join(ej.variables)}); la tuya vale 1 en {_sigma(tuyas)}.")
    return p1, p2, p3


def _pistas_restricciones(incumple: list[tuple[str, str, str]]) -> tuple[str, ...]:
    p1 = "La función es correcta, pero no cumple " + \
        ("la restricción" if len(incumple) == 1 else "las restricciones") + ": " + \
        ", ".join(c for c, _, _ in incumple) + "."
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
            consejo = ("Una NOT se hace con una NAND (o una NOR) con las entradas unidas."
                       if "NOT" in otras and set(r.tipos) & {"NAND", "NOR"} else "")
            out.append((f"solo {', '.join(r.tipos)}",
                        f"Usas puertas {', '.join(otras)}, que no están permitidas.", consejo))
    if r.max_puertas is not None and m.puertas > r.max_puertas:
        out.append((f"como mucho {r.max_puertas} puertas",
                    (f"Tu circuito tiene {m.puertas} puertas (NOT incluidas) y el límite es "
                     f"{r.max_puertas}."), ""))
    if r.max_fan_in is not None and m.fan_in_max > r.max_fan_in:
        out.append((f"fan-in ≤ {r.max_fan_in}",
                    (f"Alguna puerta tiene {m.fan_in_max} entradas y el límite es "
                     f"{r.max_fan_in}."), "Una puerta ancha se puede partir en un árbol."))
    if r.max_niveles is not None and m.niveles > r.max_niveles:
        out.append((f"como mucho {r.max_niveles} niveles",
                    (f"El camino más largo pasa por {m.niveles} puertas y el límite es "
                     f"{r.max_niveles}."), ""))
    return out


def _veredicto(ej, errores, contra, exprs, incumple, medidas, canon, sin_verificar=()):
    funcion_ok = contra is None
    textos = tuple(c for c, _, _ in incumple)
    if not funcion_ok:
        ver, pistas = "incorrecto", _pistas_funcion(ej, errores, contra, exprs)
        msg = "La función no coincide: " + contra.texto() + "."
    elif incumple:
        ver, pistas = "incumple", _pistas_restricciones(incumple)
        msg = "La función es correcta, pero no cumple: " + ", ".join(textos) + "."
    elif sin_verificar:
        ver, pistas = "sin_verificar", tuple(sin_verificar)
        msg = "La función es correcta, pero no se ha podido comprobar: " + \
            " ".join(sin_verificar)
    else:
        ver, pistas, msg = "correcto", (), "Correcto: la función coincide y cumple las restricciones."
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
        raise _bad("este ejercicio se entrega como expresión")
    wires = [tuple(w) for w in wires]
    canon = _canon_circuito(elements, wires)
    try:
        f = design_to_exprs(elements, wires)
    except ValidationError as e:
        return _ilegible(ej, str(e).removeprefix("INVALID_DESIGN: "), canon)
    malas = [i for i, v in f.variables if i != v or v not in ej.variables]
    if malas:
        return _ilegible(ej, "cada entrada tiene que llamarse como una variable del enunciado "
                         f"({', '.join(ej.variables)}); no lo están: {', '.join(malas)}", canon)
    nombres = [s.nombre for s in ej.salidas]
    if len(nombres) == 1 and len(f.salidas) == 1:
        exprs = {nombres[0]: f.exprs[f.salidas[0]]}
    else:
        faltan = [s for s in nombres if s not in f.salidas]
        sobran = [s for s in f.salidas if s not in nombres]
        if faltan or sobran:
            return _ilegible(ej, f"las salidas del circuito ({', '.join(f.salidas)}) tienen "
                             f"que llamarse como las del enunciado ({', '.join(nombres)})",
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
        raise _bad("este ejercicio se entrega como circuito")
    if not isinstance(texto, str):
        return _ilegible(ej, "se esperaba texto", repr(type(texto)))
    canon = " ".join(texto.split())
    try:
        e = parse_expr(texto)
    except ValidationError as exc:
        return _ilegible(ej, str(exc), canon)
    fuera = set(variables(e)) - set(ej.variables)
    if fuera:
        return _ilegible(ej, f"usa variables que no están en el enunciado: "
                         f"{', '.join(sorted(fuera))}", canon)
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
        nombre = "suma de productos" if base == "sop" else "producto de sumas"
        if coste is None:
            incumple.append((f"forma de {nombre}",
                             f"La expresión no es una {nombre} de literales.",
                             "Desarrolla hasta que solo queden "
                             + ("productos de literales sumados." if base == "sop"
                                else "sumas de literales multiplicadas.")))
        elif forma.endswith("_minima") and contra is None:
            q = quine_mccluskey(ej.n, s.unos, s.indiferentes, nombres=ej.variables,
                                forma=base, criterio="literales")
            if not q.certificado:
                sin_ver.append("Quine-McCluskey no ha certificado el mínimo de esta función "
                               "(supera el tope de Petrick), así que no se sabe si la tuya lo es.")
            else:
                minimo = q.minima.coste
                if (coste[0], coste[1]) > (minimo.literales, minimo.terminos):
                    incumple.append((
                        f"{nombre} mínima",
                        (f"La tuya tiene {_lt(*coste)}; la mínima tiene "
                         f"{_lt(minimo.literales, minimo.terminos)}."),
                        ("Busca agrupaciones más grandes en el mapa de Karnaugh o quita los "
                         "términos que cubren unos ya cubiertos.")))
    return _veredicto(ej, errores, contra, exprs, incumple, medidas, canon, sin_ver)


def corregir(ej: Ejercicio, entrega) -> Correccion:
    """``entrega``: texto (expresión) o ``(elements, wires)`` (circuito)."""
    if ej.entrega == "expresion":
        return corregir_expresion(ej, entrega)
    if not (isinstance(entrega, tuple) and len(entrega) == 2):
        raise _bad("un circuito se entrega como (elements, wires)")
    return corregir_circuito(ej, *entrega)
