# SPDX-License-Identifier: MIT
"""BLIF (Berkeley Logic Interchange Format, especificación de Berkeley de 2005).

Lectura (:func:`leer_blif`) de lo que describe un circuito lógico de un nivel jerárquico
o varios:

- ``.model``, ``.inputs``, ``.outputs``, ``.clock`` (varias líneas se concatenan),
  ``.end``; comentarios ``#``; ``\\`` al final de línea une la siguiente.
- ``.names in… out`` con su *single-output cover*: filas con ``0 1 -`` en el plano de
  entrada y ``1`` (ON-set) o ``0`` (OFF-set: la función es el complemento) en el de
  salida; sin filas es la constante 0; una fila ``1`` sin entradas, la constante 1.
  Mezclar filas ``1`` y ``0`` en una cubierta es un error (falla cerrado).
- ``.latch in out [tipo control] [inicial]`` con tipo ``re``/``fe`` (biestable D de flanco
  de subida/bajada), ``ah``/``al`` (latch D transparente con 1/0); sin tipo, controlado
  por un reloj global; inicial ``0``, ``1``, ``2`` (indiferente) o ``3`` (desconocido; por
  defecto). ``as`` (asíncrono) no se admite.
- ``.subckt modelo formal=actual …``: se aplana (prefijo ``instancia/``), con un tope de
  profundidad; cada formal sin conectar es un error.
- ``.exdc``: la red de indiferentes externas de las salidas primarias (como función de las
  entradas primarias), se devuelve aparte.

Tolerancias declaradas: ``.input``/``.output`` en singular se leen como ``.inputs``/
``.outputs`` (el ejemplo del biestable de la propia especificación escribe ``.output q``); si
el modelo no declara ni entradas ni salidas, se deducen como dice la especificación (§1: las
señales que no salen de ningún bloque y las que no entran en ninguno).

No se admiten (error): ``.gate``/``.mlatch`` (puertas de biblioteca), ``.search``,
``.start_kiss`` (FSM), restricciones de tiempo y de reloj, ni palabras desconocidas.

Comprobaciones: un solo conductor por red, nada sin definir, sin ciclos combinacionales
(«all feedback loops in a model must go through a generic-latch»).

:func:`evaluar` es un evaluador propio de la red leída (independiente del simulador del
editor): sirve de oráculo en las pruebas de ida y vuelta.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from academic_core.errors import ValidationError

MAX_TEXTO = 2_000_000
MAX_NODOS = 5000
MAX_FILAS = 50_000
MAX_ENTRADAS_NODO = 16
MAX_PROFUNDIDAD = 8
NO_ADMITIDAS = (".gate", ".mlatch", ".search", ".start_kiss", ".end_kiss", ".latch_order",
                ".code", ".cycle", ".clock_event", ".area", ".delay", ".wire_load_slope",
                ".wire", ".input_arrival", ".default_input_arrival", ".output_required",
                ".default_output_required", ".input_drive", ".default_input_drive",
                ".output_load", ".default_output_load")
TIPOS_LATCH = ("re", "fe", "ah", "al")


def _bad(msg: str, linea: int | None = None) -> ValidationError:
    donde = f" (línea {linea})" if linea is not None else ""
    return ValidationError(f"INVALID_BLIF: {msg}{donde}")


@dataclass(frozen=True)
class Nodo:
    """``salida = OR de cubos`` (``on``) o su complemento (``not on``). Cubos sobre
    ``entradas`` con ``0 1 -``."""

    salida: str
    entradas: tuple[str, ...]
    cubos: tuple[str, ...]
    on: bool = True

    def valor(self, vals: Mapping[str, int]) -> int:
        x = [vals[e] for e in self.entradas]
        r = any(all(c == "-" or int(c) == v for c, v in zip(cubo, x, strict=True))
                for cubo in self.cubos)
        return int(r) if self.on else int(not r)


@dataclass(frozen=True)
class Latch:
    entrada: str
    salida: str
    tipo: str | None          # re, fe, ah, al; None = reloj global
    control: str | None       # señal; None = NIL o sin especificar
    inicial: int | str        # 0, 1, "X"


@dataclass
class Modelo:
    nombre: str
    entradas: list[str] = field(default_factory=list)
    salidas: list[str] = field(default_factory=list)
    relojes: list[str] = field(default_factory=list)
    nodos: list[Nodo] = field(default_factory=list)
    latches: list[Latch] = field(default_factory=list)
    subcircuitos: list[tuple[str, dict[str, str], int]] = field(default_factory=list)
    exdc: list[Nodo] = field(default_factory=list)


@dataclass(frozen=True)
class RedBLIF:
    """El primer modelo, aplanado."""

    nombre: str
    entradas: tuple[str, ...]
    salidas: tuple[str, ...]
    relojes: tuple[str, ...]
    nodos: tuple[Nodo, ...]
    latches: tuple[Latch, ...]
    exdc: tuple[Nodo, ...] = ()

    @property
    def es_secuencial(self) -> bool:
        return bool(self.latches)


def _lineas(texto: str):
    """(número, palabras) de cada línea lógica, sin comentarios y con las continuaciones
    ``\\`` unidas."""
    acumulada, inicio = "", None
    for num, bruta in enumerate(texto.splitlines(), 1):
        linea = bruta.split("#", 1)[0]
        if inicio is None:
            inicio = num
        if linea.rstrip().endswith("\\") and not bruta.lstrip().startswith("#"):
            acumulada += linea.rstrip()[:-1] + " "
            continue
        acumulada += linea
        if acumulada.strip():
            yield inicio, acumulada.split()
        acumulada, inicio = "", None
    if acumulada.strip():
        yield inicio, acumulada.split()


def _leer_modelos(texto: str) -> list[Modelo]:
    if not isinstance(texto, str):
        raise _bad("el contenido tiene que ser texto")
    if len(texto) > MAX_TEXTO:
        raise _bad(f"demasiado grande (más de {MAX_TEXTO} caracteres)")
    modelos: list[Modelo] = []
    actual: Modelo | None = None
    nodo: tuple[list[str], list[tuple[str, str]], int] | None = None
    en_exdc = False
    filas = 0

    def cerrar_nodo():
        nonlocal nodo
        if nodo is None:
            return
        nombres, cubierta, num = nodo
        nodo = None
        ins, out = tuple(nombres[:-1]), nombres[-1]
        planos = {s for _c, s in cubierta}
        if len(planos) > 1:
            raise _bad(f"la cubierta de «{out}» mezcla filas del ON-set (1) y del OFF-set (0)",
                       num)
        if not cubierta:
            n = Nodo(out, ins, (), True)                     # constante 0
        else:
            n = Nodo(out, ins, tuple(c for c, _s in cubierta), planos == {"1"})
        destino = actual.exdc if en_exdc else actual.nodos
        destino.append(n)

    def modelo_actual(num) -> Modelo:
        nonlocal actual
        if actual is None:
            actual = Modelo(f"modelo{len(modelos) + 1}")
            modelos.append(actual)
        return actual

    for num, pal in _lineas(texto):
        clave = pal[0]
        if not clave.startswith("."):
            if nodo is None:
                raise _bad(f"línea fuera de una cubierta: {' '.join(pal)!r}", num)
            n_in = len(nodo[0]) - 1
            if n_in == 0:
                if pal != ["1"] and pal != ["0"]:
                    raise _bad("la cubierta de una constante es «1» (o «0»)", num)
                nodo[1].append(("", pal[0]))
            else:
                if len(pal) != 2:
                    raise _bad("cada fila de la cubierta es «plano-de-entrada salida», "
                               "separados por un espacio", num)
                ent, sal = pal
                if len(ent) != n_in or set(ent) - {"0", "1", "-"}:
                    raise _bad(f"plano de entrada {ent!r}: {n_in} símbolos de 0, 1, -", num)
                if sal not in ("0", "1"):
                    raise _bad(f"plano de salida {sal!r}: 0 o 1", num)
                nodo[1].append((ent, sal))
            filas += 1
            if filas > MAX_FILAS:
                raise _bad(f"más de {MAX_FILAS} filas")
            continue
        cerrar_nodo()
        if clave in NO_ADMITIDAS:
            raise _bad(f"«{clave}» no se admite (puertas de biblioteca, FSM o restricciones)",
                       num)
        if clave == ".model":
            if len(pal) != 2:
                raise _bad(".model lleva un nombre", num)
            if any(m.nombre == pal[1] for m in modelos):
                raise _bad(f"el modelo «{pal[1]}» está repetido", num)
            actual = Modelo(pal[1])
            modelos.append(actual)
            en_exdc = False
        elif clave == ".end":
            actual = None
            en_exdc = False
        elif clave in (".inputs", ".outputs", ".clock", ".input", ".output"):
            m = modelo_actual(num)
            {".inputs": m.entradas, ".input": m.entradas, ".outputs": m.salidas,
             ".output": m.salidas, ".clock": m.relojes}[clave].extend(pal[1:])
        elif clave == ".names":
            if len(pal) < 2:
                raise _bad(".names lleva al menos la señal de salida", num)
            if len(pal) - 2 > MAX_ENTRADAS_NODO:
                raise _bad(f"una puerta de más de {MAX_ENTRADAS_NODO} entradas", num)
            modelo_actual(num)
            nodo = (pal[1:], [], num)
        elif clave == ".latch":
            m = modelo_actual(num)
            if en_exdc:
                raise _bad(".latch dentro de .exdc", num)
            args = pal[1:]
            if len(args) not in (2, 3, 4, 5):
                raise _bad(".latch entrada salida [tipo control] [inicial]", num)
            ent, sal = args[0], args[1]
            resto = args[2:]
            inicial: int | str = "X"
            if len(resto) in (1, 3):
                v = resto[-1]
                if v not in ("0", "1", "2", "3"):
                    raise _bad(f"valor inicial {v!r}: 0, 1, 2 o 3", num)
                inicial = int(v) if v in ("0", "1") else "X"
                resto = resto[:-1]
            tipo = control = None
            if resto:
                tipo, control = resto
                if tipo == "as":
                    raise _bad("los latch asíncronos («as») no se admiten", num)
                if tipo not in TIPOS_LATCH:
                    raise _bad(f"tipo de latch {tipo!r}: re, fe, ah o al", num)
                if control == "NIL":
                    control = None
            m.latches.append(Latch(ent, sal, tipo, control, inicial))
        elif clave == ".subckt":
            m = modelo_actual(num)
            if len(pal) < 2:
                raise _bad(".subckt lleva el modelo y las conexiones formal=actual", num)
            con: dict[str, str] = {}
            for x in pal[2:]:
                if x.count("=") != 1 or x.startswith("=") or x.endswith("="):
                    raise _bad(f"conexión {x!r}: formal=actual", num)
                f, a = x.split("=")
                if f in con:
                    raise _bad(f"el formal «{f}» está conectado dos veces", num)
                con[f] = a
            m.subcircuitos.append((pal[1], con, num))
        elif clave == ".exdc":
            modelo_actual(num)
            en_exdc = True
        else:
            raise _bad(f"palabra clave desconocida «{clave}»", num)
    cerrar_nodo()
    if not modelos:
        raise _bad("no hay ningún modelo")
    return modelos


def _aplanar(modelos: list[Modelo]) -> RedBLIF:
    por_nombre = {m.nombre: m for m in modelos}
    raiz = modelos[0]
    nodos: list[Nodo] = []
    latches: list[Latch] = []

    def expandir(m: Modelo, ren: dict[str, str], prefijo: str, pila: tuple[str, ...]):
        if len(pila) > MAX_PROFUNDIDAD:
            raise _bad(f"jerarquía de más de {MAX_PROFUNDIDAD} niveles")
        r = lambda s: ren.get(s, prefijo + s)
        for n in m.nodos:
            nodos.append(Nodo(r(n.salida), tuple(r(x) for x in n.entradas), n.cubos, n.on))
        for la in m.latches:
            latches.append(Latch(r(la.entrada), r(la.salida), la.tipo,
                                 None if la.control is None else r(la.control), la.inicial))
        for k, (sub, con, num) in enumerate(m.subcircuitos):
            if sub not in por_nombre:
                raise _bad(f"modelo «{sub}» no definido", num)
            if sub in pila:
                raise _bad(f"el modelo «{sub}» se contiene a sí mismo", num)
            hijo = por_nombre[sub]
            formales = set(hijo.entradas) | set(hijo.salidas)
            sobran = set(con) - formales
            if sobran:
                raise _bad(f"«{sub}» no tiene los terminales {sorted(sobran)}", num)
            faltan = [f for f in hijo.entradas if f not in con]
            if faltan:
                raise _bad(f"«{sub}»: entradas sin conectar {faltan}", num)
            ren_hijo = {f: r(a) for f, a in con.items()}
            expandir(hijo, ren_hijo, f"{prefijo}{sub}{k}/", (*pila, sub))
            if len(nodos) + len(latches) > MAX_NODOS:
                raise _bad(f"más de {MAX_NODOS} nodos al aplanar")

    expandir(raiz, {s: s for s in (*raiz.entradas, *raiz.salidas, *raiz.relojes)}, "",
             (raiz.nombre,))
    entradas, salidas = list(raiz.entradas), list(raiz.salidas)
    if not entradas and not salidas:
        # «.inputs can be inferred from the signals which are not the outputs of any other
        # logic block. Similarly, .outputs … from the signals which are not the inputs to any
        # other blocks» (si no se da ninguna de las dos).
        definidas = [n.salida for n in nodos] + [la.salida for la in latches]
        usadas = [x for n in nodos for x in n.entradas] + [la.entrada for la in latches]
        usadas += [la.control for la in latches if la.control]
        entradas = [x for x in dict.fromkeys(usadas)
                    if x not in definidas and x not in raiz.relojes]
        salidas = [x for x in dict.fromkeys(definidas) if x not in usadas]
    red = RedBLIF(raiz.nombre, tuple(entradas), tuple(salidas),
                  tuple(raiz.relojes), tuple(nodos), tuple(latches), tuple(raiz.exdc))
    _comprobar(red)
    return red


def _comprobar(red: RedBLIF) -> None:
    for que, lista in (("entradas", red.entradas), ("salidas", red.salidas),
                       ("relojes", red.relojes)):
        if len(set(lista)) != len(lista):
            raise _bad(f"{que} repetidas")
    if set(red.entradas) & set(red.relojes):
        raise _bad("una señal no puede ser entrada y reloj")
    conductores: dict[str, str] = {}
    for s in (*red.entradas, *red.relojes):
        conductores[s] = "entrada"
    for n in red.nodos:
        if n.salida in conductores:
            raise _bad(f"la red «{n.salida}» tiene dos conductores")
        conductores[n.salida] = "puerta"
    for la in red.latches:
        if la.salida in conductores:
            raise _bad(f"la red «{la.salida}» tiene dos conductores")
        conductores[la.salida] = "latch"
    usadas = [x for n in red.nodos for x in n.entradas]
    usadas += [la.entrada for la in red.latches]
    usadas += [la.control for la in red.latches if la.control]
    usadas += list(red.salidas)
    sin = sorted({x for x in usadas if x not in conductores})
    if sin:
        raise _bad(f"redes sin definir: {', '.join(sin[:8])}")
    for d in red.exdc:
        if d.salida not in red.salidas:
            raise _bad(f".exdc de «{d.salida}», que no es una salida primaria")
        if set(d.entradas) - set(red.entradas):
            raise _bad(f".exdc de «{d.salida}» usa algo que no es entrada primaria")
    if len({d.salida for d in red.exdc}) != len(red.exdc):
        raise _bad(".exdc repetido para una salida")
    _orden(red)                                   # sin ciclos combinacionales


def _orden(red: RedBLIF) -> list[Nodo]:
    """Nodos en orden topológico (las salidas de latch y las entradas son fuentes)."""
    por_salida = {n.salida: n for n in red.nodos}
    estado: dict[str, int] = {}
    orden: list[Nodo] = []
    for inicio in por_salida:
        if inicio in estado:
            continue
        pila = [(inicio, 0)]
        while pila:
            s, i = pila.pop()
            n = por_salida[s]
            if i == 0:
                if estado.get(s) == 2:
                    continue
                estado[s] = 1
            if i < len(n.entradas):
                pila.append((s, i + 1))
                x = n.entradas[i]
                if x in por_salida:
                    if estado.get(x) == 1:
                        raise _bad(f"ciclo combinacional por «{x}» (todo lazo tiene que "
                                   "pasar por un latch)")
                    if estado.get(x) != 2:
                        pila.append((x, 0))
            else:
                estado[s] = 2
                orden.append(n)
    return orden


def leer_blif(texto: str) -> RedBLIF:
    """El primer modelo del texto, con su jerarquía aplanada y comprobado."""
    return _aplanar(_leer_modelos(texto))


def evaluar(red: RedBLIF, entradas: Mapping[str, int], estado: Mapping[str, int] | None = None
            ) -> dict[str, int]:
    """Valor de todas las redes con esas entradas primarias y ese estado de los latches
    (salidas de latch; 0 si no se da)."""
    vals: dict[str, int] = {}
    for s in red.entradas:
        vals[s] = int(entradas[s])
    for s in red.relojes:
        vals[s] = int(entradas.get(s, 0))
    for la in red.latches:
        vals[la.salida] = int((estado or {}).get(la.salida, 0))
    for n in _orden(red):
        vals[n.salida] = n.valor(vals)
    return vals


def escribir_blif(nombre: str, entradas, salidas, nodos, latches=(), relojes=()) -> str:
    """Texto BLIF de una red: ``nodos`` como :class:`Nodo` y ``latches`` como
    :class:`Latch` (el inicial «X» se escribe 3)."""
    lineas = [f".model {nombre}"]
    if entradas:
        lineas.append(".inputs " + " ".join(entradas))
    if salidas:
        lineas.append(".outputs " + " ".join(salidas))
    if relojes:
        lineas.append(".clock " + " ".join(relojes))
    for la in latches:
        ini = {0: "0", 1: "1"}.get(la.inicial, "3")
        if la.tipo:
            lineas.append(f".latch {la.entrada} {la.salida} {la.tipo} "
                          f"{la.control or 'NIL'} {ini}")
        else:
            lineas.append(f".latch {la.entrada} {la.salida} {ini}")
    for n in nodos:
        lineas.append(".names " + " ".join((*n.entradas, n.salida)))
        sal = "1" if n.on else "0"
        if not n.entradas:
            if bool(n.cubos) == n.on:                     # constante 1
                lineas.append("1")
            continue
        lineas += [f"{c} {sal}" for c in n.cubos]
    lineas.append(".end")
    return "\n".join(lineas) + "\n"


__all__ = ["Latch", "Nodo", "RedBLIF", "escribir_blif", "evaluar", "leer_blif"]
