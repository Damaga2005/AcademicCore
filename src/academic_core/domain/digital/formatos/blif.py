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

from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle as _con_detalle
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.fmt.blif.contenido_tiene_ser_texto": "el contenido tiene que ser texto",
    "dd.fmt.blif.demasiado_grande_mas_caracteres": "demasiado grande (más de {max_texto} caracteres)",
    "dd.fmt.blif.cubierta_mezcla_filas_on": "la cubierta de «{out}» mezcla filas del ON-set (1) y del OFF-set (0)",
    "dd.fmt.blif.linea_fuera_cubierta": "línea fuera de una cubierta: {v}",
    "dd.fmt.blif.cubierta_constante_1_0": "la cubierta de una constante es «1» (o «0»)",
    "dd.fmt.blif.cada_fila_cubierta_plano": "cada fila de la cubierta es «plano-de-entrada salida», separados por un "
                                            "espacio",
    "dd.fmt.blif.plano_entrada_simbolos_0": "plano de entrada {ent}: {n_in} símbolos de 0, 1, -",
    "dd.fmt.blif.plano_salida_0_1": "plano de salida {sal}: 0 o 1",
    "dd.fmt.blif.mas_filas": "más de {max_filas} filas",
    "dd.fmt.blif.no_admite_puertas_biblioteca": "«{palabra}» no se admite (puertas de biblioteca, FSM o restricciones)",
    "dd.fmt.blif.model_lleva_nombre": ".model lleva un nombre",
    "dd.fmt.blif.modelo_esta_repetido": "el modelo «{v}» está repetido",
    "dd.fmt.blif.names_lleva_menos_senal": ".names lleva al menos la señal de salida",
    "dd.fmt.blif.puerta_mas_entradas": "una puerta de más de {max_entradas_nodo} entradas",
    "dd.fmt.blif.latch_dentro_exdc": ".latch dentro de .exdc",
    "dd.fmt.blif.latch_entrada_salida_tipo": ".latch entrada salida [tipo control] [inicial]",
    "dd.fmt.blif.valor_inicial_0_1": "valor inicial {v}: 0, 1, 2 o 3",
    "dd.fmt.blif.latch_asincronos_as_no": "los latch asíncronos («as») no se admiten",
    "dd.fmt.blif.tipo_latch_re_fe": "tipo de latch {tipo}: re, fe, ah o al",
    "dd.fmt.blif.subckt_lleva_modelo_conexiones": ".subckt lleva el modelo y las conexiones formal=actual",
    "dd.fmt.blif.conexion_formal_actual": "conexión {x}: formal=actual",
    "dd.fmt.blif.formal_esta_conectado_dos": "el formal «{f}» está conectado dos veces",
    "dd.fmt.blif.palabra_clave_desconocida": "palabra clave desconocida «{palabra}»",
    "dd.fmt.blif.no_hay_ningun_modelo": "no hay ningún modelo",
    "dd.fmt.blif.jerarquia_mas_niveles": "jerarquía de más de {max_profundidad} niveles",
    "dd.fmt.blif.modelo_no_definido": "modelo «{sub}» no definido",
    "dd.fmt.blif.modelo_contiene_si_mismo": "el modelo «{sub}» se contiene a sí mismo",
    "dd.fmt.blif.no_tiene_terminales": "«{sub}» no tiene los terminales {v}",
    "dd.fmt.blif.entradas_sin_conectar": "«{sub}»: entradas sin conectar {faltan}",
    "dd.fmt.blif.mas_nodos_aplanar": "más de {max_nodos} nodos al aplanar",
    "dd.fmt.blif.repetidas": "{que} repetidas",
    "dd.fmt.blif.senal_no_puede_ser": "una señal no puede ser entrada y reloj",
    "dd.fmt.blif.red_tiene_dos_conductores": "la red «{salida}» tiene dos conductores",
    "dd.fmt.blif.red_tiene_dos_conductores_2": "la red «{salida}» tiene dos conductores",
    "dd.fmt.blif.redes_sin_definir": "redes sin definir: {v}",
    "dd.fmt.blif.exdc_no_salida_primaria": ".exdc de «{salida}», que no es una salida primaria",
    "dd.fmt.blif.exdc_usa_algo_no": ".exdc de «{salida}» usa algo que no es entrada primaria",
    "dd.fmt.blif.exdc_repetido_salida": ".exdc repetido para una salida",
    "dd.fmt.blif.ciclo_combinacional_todo_lazo": "ciclo combinacional por «{x}» (todo lazo tiene que pasar por un "
                                                 "latch)",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.fmt.blif.b.linea": " (línea {linea})",
}
registrar(TEXTOS)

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
    donde = _m("dd.fmt.blif.b.linea", linea=_v(linea)) if linea is not None else ""
    return _con_detalle(ValidationError(f"INVALID_BLIF: {msg}{donde}"), _junto(msg, donde))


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
        raise _bad(_m("dd.fmt.blif.contenido_tiene_ser_texto"))
    if len(texto) > MAX_TEXTO:
        raise _bad(_m("dd.fmt.blif.demasiado_grande_mas_caracteres", max_texto=_v(MAX_TEXTO)))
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
            raise _bad(_m("dd.fmt.blif.cubierta_mezcla_filas_on", out=_v(out)),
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
                raise _bad(_m("dd.fmt.blif.linea_fuera_cubierta", v=_campo(' '.join(pal), repr)), num)
            n_in = len(nodo[0]) - 1
            if n_in == 0:
                if pal != ["1"] and pal != ["0"]:
                    raise _bad(_m("dd.fmt.blif.cubierta_constante_1_0"), num)
                nodo[1].append(("", pal[0]))
            else:
                if len(pal) != 2:
                    raise _bad(_m("dd.fmt.blif.cada_fila_cubierta_plano"), num)
                ent, sal = pal
                if len(ent) != n_in or set(ent) - {"0", "1", "-"}:
                    raise _bad(_m("dd.fmt.blif.plano_entrada_simbolos_0", ent=_campo(ent, repr), n_in=_v(n_in)), num)
                if sal not in ("0", "1"):
                    raise _bad(_m("dd.fmt.blif.plano_salida_0_1", sal=_campo(sal, repr)), num)
                nodo[1].append((ent, sal))
            filas += 1
            if filas > MAX_FILAS:
                raise _bad(_m("dd.fmt.blif.mas_filas", max_filas=_v(MAX_FILAS)))
            continue
        cerrar_nodo()
        if clave in NO_ADMITIDAS:
            raise _bad(_m("dd.fmt.blif.no_admite_puertas_biblioteca", palabra=_v(clave)),
                       num)
        if clave == ".model":
            if len(pal) != 2:
                raise _bad(_m("dd.fmt.blif.model_lleva_nombre"), num)
            if any(m.nombre == pal[1] for m in modelos):
                raise _bad(_m("dd.fmt.blif.modelo_esta_repetido", v=_v(pal[1])), num)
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
                raise _bad(_m("dd.fmt.blif.names_lleva_menos_senal"), num)
            if len(pal) - 2 > MAX_ENTRADAS_NODO:
                raise _bad(_m("dd.fmt.blif.puerta_mas_entradas", max_entradas_nodo=_v(MAX_ENTRADAS_NODO)), num)
            modelo_actual(num)
            nodo = (pal[1:], [], num)
        elif clave == ".latch":
            m = modelo_actual(num)
            if en_exdc:
                raise _bad(_m("dd.fmt.blif.latch_dentro_exdc"), num)
            args = pal[1:]
            if len(args) not in (2, 3, 4, 5):
                raise _bad(_m("dd.fmt.blif.latch_entrada_salida_tipo"), num)
            ent, sal = args[0], args[1]
            resto = args[2:]
            inicial: int | str = "X"
            if len(resto) in (1, 3):
                v = resto[-1]
                if v not in ("0", "1", "2", "3"):
                    raise _bad(_m("dd.fmt.blif.valor_inicial_0_1", v=_campo(v, repr)), num)
                inicial = int(v) if v in ("0", "1") else "X"
                resto = resto[:-1]
            tipo = control = None
            if resto:
                tipo, control = resto
                if tipo == "as":
                    raise _bad(_m("dd.fmt.blif.latch_asincronos_as_no"), num)
                if tipo not in TIPOS_LATCH:
                    raise _bad(_m("dd.fmt.blif.tipo_latch_re_fe", tipo=_campo(tipo, repr)), num)
                if control == "NIL":
                    control = None
            m.latches.append(Latch(ent, sal, tipo, control, inicial))
        elif clave == ".subckt":
            m = modelo_actual(num)
            if len(pal) < 2:
                raise _bad(_m("dd.fmt.blif.subckt_lleva_modelo_conexiones"), num)
            con: dict[str, str] = {}
            for x in pal[2:]:
                if x.count("=") != 1 or x.startswith("=") or x.endswith("="):
                    raise _bad(_m("dd.fmt.blif.conexion_formal_actual", x=_campo(x, repr)), num)
                f, a = x.split("=")
                if f in con:
                    raise _bad(_m("dd.fmt.blif.formal_esta_conectado_dos", f=_v(f)), num)
                con[f] = a
            m.subcircuitos.append((pal[1], con, num))
        elif clave == ".exdc":
            modelo_actual(num)
            en_exdc = True
        else:
            raise _bad(_m("dd.fmt.blif.palabra_clave_desconocida", palabra=_v(clave)), num)
    cerrar_nodo()
    if not modelos:
        raise _bad(_m("dd.fmt.blif.no_hay_ningun_modelo"))
    return modelos


def _aplanar(modelos: list[Modelo]) -> RedBLIF:
    por_nombre = {m.nombre: m for m in modelos}
    raiz = modelos[0]
    nodos: list[Nodo] = []
    latches: list[Latch] = []

    def expandir(m: Modelo, ren: dict[str, str], prefijo: str, pila: tuple[str, ...]):
        if len(pila) > MAX_PROFUNDIDAD:
            raise _bad(_m("dd.fmt.blif.jerarquia_mas_niveles", max_profundidad=_v(MAX_PROFUNDIDAD)))
        r = lambda s: ren.get(s, prefijo + s)
        for n in m.nodos:
            nodos.append(Nodo(r(n.salida), tuple(r(x) for x in n.entradas), n.cubos, n.on))
        for la in m.latches:
            latches.append(Latch(r(la.entrada), r(la.salida), la.tipo,
                                 None if la.control is None else r(la.control), la.inicial))
        for k, (sub, con, num) in enumerate(m.subcircuitos):
            if sub not in por_nombre:
                raise _bad(_m("dd.fmt.blif.modelo_no_definido", sub=_v(sub)), num)
            if sub in pila:
                raise _bad(_m("dd.fmt.blif.modelo_contiene_si_mismo", sub=_v(sub)), num)
            hijo = por_nombre[sub]
            formales = set(hijo.entradas) | set(hijo.salidas)
            sobran = set(con) - formales
            if sobran:
                raise _bad(_m("dd.fmt.blif.no_tiene_terminales", sub=_v(sub), v=_v(sorted(sobran))), num)
            faltan = [f for f in hijo.entradas if f not in con]
            if faltan:
                raise _bad(_m("dd.fmt.blif.entradas_sin_conectar", sub=_v(sub), faltan=_v(faltan)), num)
            ren_hijo = {f: r(a) for f, a in con.items()}
            expandir(hijo, ren_hijo, f"{prefijo}{sub}{k}/", (*pila, sub))
            if len(nodos) + len(latches) > MAX_NODOS:
                raise _bad(_m("dd.fmt.blif.mas_nodos_aplanar", max_nodos=_v(MAX_NODOS)))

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
            raise _bad(_m("dd.fmt.blif.repetidas", que=_v(que)))
    if set(red.entradas) & set(red.relojes):
        raise _bad(_m("dd.fmt.blif.senal_no_puede_ser"))
    conductores: dict[str, str] = {}
    for s in (*red.entradas, *red.relojes):
        conductores[s] = "entrada"
    for n in red.nodos:
        if n.salida in conductores:
            raise _bad(_m("dd.fmt.blif.red_tiene_dos_conductores", salida=_v(n.salida)))
        conductores[n.salida] = "puerta"
    for la in red.latches:
        if la.salida in conductores:
            raise _bad(_m("dd.fmt.blif.red_tiene_dos_conductores_2", salida=_v(la.salida)))
        conductores[la.salida] = "latch"
    usadas = [x for n in red.nodos for x in n.entradas]
    usadas += [la.entrada for la in red.latches]
    usadas += [la.control for la in red.latches if la.control]
    usadas += list(red.salidas)
    sin = sorted({x for x in usadas if x not in conductores})
    if sin:
        raise _bad(_m("dd.fmt.blif.redes_sin_definir", v=_v(', '.join(sin[:8]))))
    for d in red.exdc:
        if d.salida not in red.salidas:
            raise _bad(_m("dd.fmt.blif.exdc_no_salida_primaria", salida=_v(d.salida)))
        if set(d.entradas) - set(red.entradas):
            raise _bad(_m("dd.fmt.blif.exdc_usa_algo_no", salida=_v(d.salida)))
    if len({d.salida for d in red.exdc}) != len(red.exdc):
        raise _bad(_m("dd.fmt.blif.exdc_repetido_salida"))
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
                        raise _bad(_m("dd.fmt.blif.ciclo_combinacional_todo_lazo", x=_v(x)))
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
