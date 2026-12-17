# SPDX-License-Identifier: MIT
"""E0 de la comprobación de diseños del laboratorio (DL-7 sobre DL-4, «Muéstrame por qué»).

Cuatro operaciones. Cada una recibe el resultado que el motor de DL-4 ya produjo (se ejecuta
**una vez**, a través de ``ejecutar()``) y los oráculos con los que comprobarlo; la traza anota
lo que el motor dijo y lo contrasta por un camino distinto:

- ``digital.equivalence`` (``explicar_equivalencia``): método (tabla, BDD o SAT), veredicto y
  contraejemplo. CHECK: (1) el contraejemplo distingue las dos partes al evaluarlas con el
  oráculo; (2) con n ≤ ``MAX_EXHAUSTIVO`` variables, la enumeración de todas las filas
  (sin las indiferentes) da el mismo veredicto y la **primera** fila que difiere es el
  contraejemplo (el motor promete el de menor índice); con más, ``NOT_APPLICABLE``.
- ``digital.testbench`` (``explicar_banco``): un STEP por vector con lo esperado y lo obtenido
  por F8-Q. CHECK: (1) el evaluador de puertas propio (``evaluar_plano``) da las mismas
  salidas que F8-Q en todos los vectores; (2) recuento: un vector pasa si y solo si cada
  salida esperada (no indiferente) coincide con la obtenida.
- ``digital.assertion`` (``explicar_asercion``): «siempre que P, Q» como P·Q' sin solución.
  CHECK: enumeración de las filas (n ≤ ``MAX_EXHAUSTIVO``): ninguna viola si se cumple; si no,
  el contraejemplo viola y es la primera fila que lo hace.
- ``digital.atpg`` (``explicar_atpg``): vectores, fallos detectados por cada uno, redundantes y
  no concluyentes. CHECK: (1) cada fallo detectado, inyectado en el evaluador de puertas
  propio, cambia alguna salida con su vector; (2) ningún vector distingue un fallo redundante
  (enumeración, n ≤ ``MAX_EXHAUSTIVO``); (3) cada fallo está en exactamente una clase.

Los oráculos no reutilizan el motor que comprueban: ``evaluar_plano`` recorre las puertas del
diseño plano sin pasar por ``design_to_exprs`` ni por F8-Q, y ``oraculo_expr`` usa la
evaluación recursiva (``evaluate``), distinta de las máscaras de la tabla, del BDD y del SAT.
Sus límites: comparten el diseño plano (``datos_planos``) y el analizador de expresiones con el
motor; un error ahí afectaría a los dos.

``reproducir(traza, ejecutar_por_entradas)`` vuelve a ejecutar desde las entradas registradas
(los diseños, por su digest); con ``replay`` de E0 se comparan.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from functools import reduce as _reduce

from academic_core.domain.digital.boolean import evaluate
from academic_core.domain.digital.mensajes import Compuesto as _Compuesto
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import recorta as _recorta
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.domain.execution.model import (
    EventKind,
    ExecutionTrace,
    TraceRecorder,
    TraceValue,
    _invalid,
)
from academic_core.errors import AcademicCoreError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "ex.verif.w.nada": "(nada)",
    "ex.verif.w.pasa": "pasa",
    "ex.verif.w.falla": "falla",
    "ex.verif.w.difieren": "difieren",
    "ex.verif.w.equivalentes": "equivalentes",
    "ex.verif.w.detecta": "Detecta {lista}",
    "ex.verif.w.redundantes": "Redundantes: {lista}",
    "ex.verif.tipo_bloque_sin_evaluador": "tipo de bloque {t} sin evaluador independiente",
    "ex.verif.motor_rechazo_datos": "El motor rechazó los datos",
    "ex.verif.comparan_dos_tablas_fila": "Se comparan las dos tablas fila a fila",
    "ex.verif.circuito_mas_hondo_expresion": "El circuito es más hondo que una expresión: en cada fila se evalúa "
                                             "puerta a puerta y se compara con la función escrita.",
    "ex.verif.cada_parte_tabula_sobre": "Cada parte se tabula sobre todas las filas a la vez (máscaras de bits); una "
                                        "fila difiere si alguna salida vale distinto.",
    "ex.verif.bdd_miter_xor_dos": "BDD del miter (XOR de las dos partes)",
    "ex.verif.si_bdd_miter_constante": "Si el BDD del miter es la constante 0, ninguna fila distingue las partes; si "
                                       "no, su camino de menor índice a 1 es el contraejemplo.",
    "ex.verif.si_miter_no_tiene": "Si el miter no tiene solución, las partes son equivalentes; si la tiene, se busca "
                                  "la de menor índice.",
    "ex.verif.primera_red_comun_difiere": "Primera red común que difiere: {primera_red_distinta}",
    "ex.verif.contraejemplo_distingue_dos_partes": "el contraejemplo distingue las dos partes (oráculo independiente)",
    "ex.verif.enumeracion_todas_filas": "enumeración de todas las filas",
    "ex.verif.enumeracion_filas_oraculo": "enumeración de las {v} filas con el oráculo",
    "ex.verif.primera_fila_difiere": " (primera fila que difiere)",
    "ex.verif.filas_difieren": "{n} filas difieren",
    "ex.verif.vectores_simulados": "{n} vectores simulados con {motor}",
    "ex.verif.cada_vector_fija_entradas": "Cada vector fija las entradas; se simula el circuito y se compara cada "
                                          "salida esperada con la obtenida (X: no se comprueba).",
    "ex.verif.frente_evaluador_puertas_propio": "{motor} frente al evaluador de puertas propio",
    "ex.verif.siempre_p_q_falla": "«Siempre que P, Q» falla solo si hay una combinación con P = 1 y Q = 0: se busca "
                                  "una solución de P·Q'.",
    "ex.verif.enumeracion_filas_primera_p": "enumeración de las {v} filas (primera con P = 1 y Q = 0)",
    "ex.verif.filas_violan": "{n} filas violan",
    "ex.verif.fallos_stuck_at_2": "{n} fallos stuck-at (2 por red)",
    "ex.verif.cada_fallo_pendiente_busca": "Para cada fallo pendiente se busca, con un miter entre el circuito bueno y "
                                           "el que tiene la red forzada, una entrada que los distinga; ese vector se "
                                           "simula con los demás fallos pendientes.",
    "ex.verif.ninguna_entrada_distingue_circuito": "Ninguna entrada distingue el circuito bueno del que tiene el "
                                                   "fallo: esa lógica no influye en las salidas.",
    "ex.verif.cada_fallo_detectado_cambia": "cada fallo detectado cambia una salida con su vector (inyección propia)",
    "ex.verif.redundantes_no_detectan_ninguna": "los redundantes no se detectan con ninguna entrada",
    "ex.verif.redundantes_no_detectan_ninguna_2": "los redundantes no se detectan con ninguna de las {v} entradas",
    "ex.verif.inyeccion_fallos_evaluador_propio": "inyección de fallos con el evaluador propio",
    "ex.verif.cada_fallo_esta_exactamente": "cada fallo está en exactamente una clase",
    "ex.verif.no_traza_comprobacion_laboratorio": "no es una traza de comprobación del laboratorio",
    # añadidas con el convertidor (DL-13 corte 21)
    "ex.verif.a.bucle_combinacional": "bucle combinacional",
    "ex.verif.a.sin_evaluar": "sin evaluar",
    "ex.verif.a.sat_miter_tseitin_cdcl": "SAT del miter (Tseitin + CDCL)",
    "ex.verif.a.salida_primera_segunda": "salida {s}: la primera {a}, la segunda {b}",
    "ex.verif.a.contraejemplo_fila": "Contraejemplo: fila {fila} = {bits} ({v})",
    "ex.verif.a.no_concluyente": "no concluyente",
    "ex.verif.a.no_distingue": "no distingue",
    "ex.verif.a.sin_enumerar": "sin enumerar",
    "ex.verif.a.motor_no_concluyo_enumeracion": "el motor no concluyó; la enumeración no sustituye al motor",
    "ex.verif.a.ninguna_fila": "ninguna fila",
    "ex.verif.a.esperado_obtenido": "esperado {v}; obtenido {obt}",
    "ex.verif.a.vectores_no_detallados": "Vectores no detallados",
    "ex.verif.a.detallan": "Se detallan {max_vectores} de {n}.",
    "ex.verif.a.pasan_fallan": "{pasan} pasan, {fallan} fallan",
    "ex.verif.a.veredicto_cada_vector_esperado": "veredicto de cada vector (esperado frente a obtenido)",
    "ex.verif.a.contraejemplo_fila_p_1": "Contraejemplo: fila {fila} ({v}): P = 1 y Q = 0",
    "ex.verif.a.cumple": "se cumple",
    "ex.verif.a.no_cumple": "no se cumple",
    "ex.verif.a.enumeracion_filas": "enumeración de las filas",
    "ex.verif.a.motor_no_concluyo": "el motor no concluyó",
    "ex.verif.a.no_concluyentes": "No concluyentes: ",
    "ex.verif.a.detectados_vectores": "{n}/{n2} detectados, {n3} vectores",
    # añadidas con el convertidor (DL-13 corte 21)
    "ex.verif.b.entrada": "Entrada {k}",
    "ex.verif.b.metodo": "Método: {v}",
    "ex.verif.b.variables": "{n} variables > {max_exhaustivo}",
    "ex.verif.b.fila": "fila {fila}",
    "ex.verif.b.fila_2": "fila {v}",
    "ex.verif.b.vector": "Vector {indice}: {ent} → {v}",
    "ex.verif.b.difieren": "; difieren {v}",
    "ex.verif.b.vectores": "vectores {v}",
    "ex.verif.b.pq_frente_0": "P·Q' = {v} frente a 0",
    "ex.verif.b.metodo_2": "Método {metodo}: {detalle}",
    "ex.verif.b.vector_2": "Vector {k}: {bits}",
    "ex.verif.b.cobertura": "Cobertura {cobertura_texto}",
    "ex.verif.b.entradas": "{n} entradas > {max_exhaustivo}",
}
registrar(TEXTOS)

EQUIVALENCIA, BANCO, ASERCION, ATPG = ("digital.equivalence", "digital.testbench",
                                       "digital.assertion", "digital.atpg")
OPERACIONES = (EQUIVALENCIA, BANCO, ASERCION, ATPG)
MAX_EXHAUSTIVO = 12       # variables para enumerar todas las filas en los CHECK
MAX_VECTORES = 256        # vectores detallados en la traza del banco (más, con aviso)

_PUERTAS = {
    "AND": lambda v: int(all(v)), "OR": lambda v: int(any(v)),
    "NAND": lambda v: 1 - int(all(v)), "NOR": lambda v: 1 - int(any(v)),
    "XOR": lambda v: sum(v) & 1, "XNOR": lambda v: 1 - (sum(v) & 1),
    "NOT": lambda v: 1 - v[0],
}


class OraculoNoAplicable(Exception):
    """El oráculo no sabe evaluar este diseño (p. ej. un tipo de bloque que no conoce)."""


def _txt(x: object) -> TraceValue:
    return TraceValue.of_text(str(x)[:512])


def _n(x: int) -> TraceValue:
    return TraceValue.of_number(x)


def _corta(t: str) -> str:
    t = t if isinstance(t, str) else str(t)          # un Mensaje sigue siendo Mensaje
    return _recorta(t)


def _env(nombres: Sequence[str], i: int) -> dict[str, int]:
    n = len(nombres)
    return {v: (i >> (n - 1 - k)) & 1 for k, v in enumerate(nombres)}


def _fila(nombres: Sequence[str], env: Mapping[str, int]) -> int:
    n = len(nombres)
    return sum(int(env[v]) << (n - 1 - k) for k, v in enumerate(nombres))


def _asig(nombres: Sequence[str], env: Mapping[str, int]) -> str:
    return ", ".join(f"{v}={env[v]}" for v in nombres)


# -- oráculos -----------------------------------------------------------------------------------
def evaluar_plano(elements: Mapping[str, Mapping], wires, entradas: Mapping[str, int],
                  fallo: tuple[str, int] | None = None) -> dict[str, int]:
    """Valor 0/1 de cada bloque del diseño plano ``(elements, wires)`` con las entradas por id.

    Recorre las puertas por su tipo, sin expresiones ni simulador. Una salida (``OUTPUT``) da el
    valor de su fuente. Con ``fallo = (red, v)`` la red queda forzada a ``v`` (stuck-at): todo
    lo que la lee ve ``v``. Lanza ``OraculoNoAplicable`` ante un tipo que no conoce o un bucle."""
    src = {(d, int(p)): s for s, d, p in wires}
    val: dict[str, int] = {}
    en_curso: set[str] = set()

    def v(e: str) -> int:
        if fallo is not None and e == fallo[0]:
            return fallo[1]
        if e in val:
            return val[e]
        if e in en_curso:
            raise OraculoNoAplicable(_m("ex.verif.a.bucle_combinacional"))
        t = elements[e]["type"]
        en_curso.add(e)
        if t == "INPUT":
            r = int(entradas[e])
        elif t in ("CONST0", "CONST1"):
            r = int(t == "CONST1")
        elif t == "OUTPUT":
            r = v(src[(e, 0)])
        elif t in _PUERTAS:
            n = 1 if t == "NOT" else int(elements[e]["n"])
            r = _PUERTAS[t]([v(src[(e, p)]) for p in range(n)])
        else:
            raise OraculoNoAplicable(_m("ex.verif.tipo_bloque_sin_evaluador", t=_v(t)))
        en_curso.discard(e)
        val[e] = r
        return r

    return {e: v(e) for e in elements}


_PUERTAS_COL = {
    "AND": lambda v, m: _reduce(lambda a, b: a & b, v), "OR": lambda v, m: _reduce(_or, v),
    "NAND": lambda v, m: m ^ _reduce(lambda a, b: a & b, v), "NOR": lambda v, m: m ^ _reduce(_or, v),
    "XOR": lambda v, m: _reduce(lambda a, b: a ^ b, v),
    "XNOR": lambda v, m: m ^ _reduce(lambda a, b: a ^ b, v),
    "NOT": lambda v, m: m ^ v[0],
}


def _or(a: int, b: int) -> int:
    return a | b


def evaluar_plano_columnas(elements: Mapping[str, Mapping], wires, entradas: Mapping[str, int],
                           mascara: int, fallo: tuple[str, int] | None = None) -> dict[str, int]:
    """``evaluar_plano`` para muchas filas a la vez: cada valor es un entero cuyo bit *i* es el
    valor en la fila *i* (``mascara`` tiene a 1 los bits de las filas). Las mismas reglas por
    tipo de puerta, el mismo forzado ``fallo`` (``v`` en todas las filas) y los mismos errores;
    recorrido iterativo, sin límite de recursión."""
    src = {(d, int(p)): s for s, d, p in wires}
    val: dict[str, int] = {}

    def fuentes(e: str) -> list[str]:
        t = elements[e]["type"]
        if t == "OUTPUT":
            return [src[(e, 0)]]
        if t in _PUERTAS_COL:
            n = 1 if t == "NOT" else int(elements[e]["n"])
            return [src[(e, p)] for p in range(n)]
        return []

    def calcula(e: str) -> int:
        if fallo is not None and e == fallo[0]:
            return mascara if fallo[1] else 0
        t = elements[e]["type"]
        if t == "INPUT":
            return int(entradas[e]) & mascara
        if t in ("CONST0", "CONST1"):
            return mascara if t == "CONST1" else 0
        if t == "OUTPUT":
            return val[src[(e, 0)]]
        if t in _PUERTAS_COL:
            return _PUERTAS_COL[t]([val[f] for f in fuentes(e)], mascara)
        raise OraculoNoAplicable(_m("ex.verif.tipo_bloque_sin_evaluador", t=_v(t)))

    for raiz in elements:
        if raiz in val:
            continue
        pila, en_curso = [(raiz, False)], set()
        while pila:
            e, listo = pila.pop()
            if e in val:
                continue
            if listo or (fallo is not None and e == fallo[0]):
                en_curso.discard(e)
                val[e] = calcula(e)
                continue
            if e in en_curso:
                raise OraculoNoAplicable(_m("ex.verif.a.bucle_combinacional"))
            en_curso.add(e)
            pila.append((e, True))
            for f in fuentes(e):
                if f in en_curso:
                    raise OraculoNoAplicable(_m("ex.verif.a.bucle_combinacional"))
                if f not in val:
                    pila.append((f, False))
    return val


def _columnas_de_variables(nombres: Sequence[str]) -> tuple[dict[str, int], int]:
    n, filas = len(nombres), 1 << len(nombres)
    cols = {v: sum(1 << i for i in range(filas) if (i >> (n - 1 - k)) & 1)
            for k, v in enumerate(nombres)}
    return cols, (1 << filas) - 1


def oraculo_expr(exprs: Sequence) -> Callable[[Mapping[str, int]], tuple[int, ...]]:
    """Oráculo de una lista de expresiones: sus valores por evaluación recursiva."""
    exprs = tuple(exprs)
    return lambda env: tuple(evaluate(e, {k: env[k] for k in env}) for e in exprs)


def oraculo_plano(elements, wires, var_a_id: Mapping[str, str], salidas: Sequence[str],
                  fallo: tuple[str, int] | None = None):
    """Oráculo de un diseño plano: las ``salidas`` (ids) con las variables renombradas a ids."""
    salidas = tuple(salidas)

    def f(env: Mapping[str, int]) -> tuple[int, ...]:
        vals = evaluar_plano(elements, wires, {i: env[v] for v, i in var_a_id.items()}, fallo)
        return tuple(vals[s] for s in salidas)

    def columnas(nombres: Sequence[str]) -> tuple[int, ...]:
        cols, mascara = _columnas_de_variables(nombres)
        vals = evaluar_plano_columnas(elements, wires, {i: cols[v] for v, i in var_a_id.items()},
                                      mascara, fallo)
        return tuple(vals[s] for s in salidas)
    f.columnas = columnas  # type: ignore[attr-defined]
    return f


def _columnas(f, nombres: Sequence[str]) -> tuple[int, ...]:
    """Las salidas de ``f`` en todas las filas, como enteros bit a bit (fila *i* → bit *i*)."""
    if hasattr(f, "columnas"):
        return tuple(f.columnas(nombres))
    filas = [f(_env(nombres, i)) for i in range(1 << len(nombres))]
    return tuple(sum(int(fila[k]) << i for i, fila in enumerate(filas))
                 for k in range(len(filas[0]) if filas else 0))


def _filas_que_difieren(fa, fb, nombres, dc=()) -> list[int] | None:
    """Filas (sin las indiferentes) donde los oráculos difieren; ``None`` si son demasiadas."""
    if len(nombres) > MAX_EXHAUSTIVO:
        return None
    dc = set(dc)
    ca, cb = _columnas(fa, nombres), _columnas(fb, nombres)
    if len(ca) != len(cb):
        distintas = (1 << (1 << len(nombres))) - 1
    else:
        distintas = 0
        for a, b in zip(ca, cb, strict=True):
            distintas |= a ^ b
    return [i for i in range(1 << len(nombres)) if i not in dc and (distintas >> i) & 1]


def _entradas(rec: TraceRecorder, entradas: Sequence[tuple[str, str]]) -> list[str]:
    """Las entradas van enteras (la reproducción parte de ellas); los diseños, por su digest."""
    return [rec.input(k, TraceValue.of_text(str(v)), _m("ex.verif.b.entrada", k=_v(k))) for k, v in entradas]


def _ejecutar(rec, ejecutar, ids):
    try:
        return ejecutar()
    except AcademicCoreError as exc:
        rec.fail(exc, _m("ex.verif.motor_rechazo_datos"), refs=tuple(ids))
        return None


def _sin_oraculo(rec, que, exc, refs) -> None:
    rec.check(que, _txt(_m("ex.verif.a.sin_evaluar")), _txt("evaluado"), None, refs=refs, detail=_corta(str(exc)))


# -- equivalencia -------------------------------------------------------------------------------
def explicar_equivalencia(entradas: Sequence[tuple[str, str]], ejecutar) -> ExecutionTrace:
    """``ejecutar()`` → ``(r, fa, fb, dc)``: el ``Equivalencia`` de DL-4, los oráculos de las
    dos partes (asignación por nombre de variable → tupla de salidas) y las filas indiferentes
    (índices sobre ``r.variables``)."""
    rec = TraceRecorder(EQUIVALENCIA)
    ids = _entradas(rec, entradas)
    caso = _ejecutar(rec, ejecutar, ids)
    if caso is None:
        return rec.finish()
    r, fa, fb, dc = caso
    nombres = tuple(r.variables)
    from academic_core.domain.digital.boolean.equiv import NOMBRE_METODO
    base = rec.event(EventKind.STEP, _m("ex.verif.b.metodo", v=_v(NOMBRE_METODO.get(r.metodo, r.metodo))),
                     refs=tuple(ids), why=_corta(r.detalle),
                     values=(("metodo", _txt(r.metodo)), ("variables", _txt(" ".join(nombres)))))
    prev = base
    if r.metodo == "tabla" and "puerta a puerta" in r.detalle:
        prev = rec.event(EventKind.STEP, _m("ex.verif.comparan_dos_tablas_fila"), refs=(prev,),
                         why=_m("ex.verif.circuito_mas_hondo_expresion"))
    elif r.metodo == "tabla":
        prev = rec.event(EventKind.STEP, _m("ex.verif.comparan_dos_tablas_fila"), refs=(prev,),
                         why=_m("ex.verif.cada_parte_tabula_sobre"))
    elif r.metodo == "bdd":
        prev = rec.event(EventKind.STEP, _m("ex.verif.bdd_miter_xor_dos"), refs=(prev,),
                         why=_m("ex.verif.si_bdd_miter_constante"))
    elif r.metodo == "sat":
        prev = rec.event(EventKind.STEP, _m("ex.verif.a.sat_miter_tseitin_cdcl"), refs=(prev,),
                         why=_m("ex.verif.si_miter_no_tiene"))
    for a in r.avisos:
        prev = rec.event(EventKind.WARNING, _corta(a), refs=(prev,))
    if r.equivalentes is False:
        cx = r.contraejemplo
        partes = [_m("ex.verif.a.salida_primera_segunda", s=_v(s), a=_v(a), b=_v(b)) for s, (a, b) in r.valores.items()]
        prev = rec.event(EventKind.STEP, _corta(_m("ex.verif.a.contraejemplo_fila", fila=_v(r.fila), bits=_v(r.bits),
                                                   v=_v(_asig(nombres, cx)))),
                         refs=(prev,), why=_corta(_Compuesto(partes, "; ")),
                         values=(("fila", _n(r.fila)),))
        if r.primera_red_distinta:
            prev = rec.event(EventKind.STEP,
                             _m("ex.verif.primera_red_comun_difiere", primera_red_distinta=_v(r.primera_red_distinta)),
                             refs=(prev,))
    veredicto = {True: "equivalentes", False: "difieren", None: _m("ex.verif.a.no_concluyente")}[r.equivalentes]
    res = rec.event(EventKind.RESULT, _corta(r.sello), refs=(prev,),
                    values=(("veredicto", _txt(veredicto)),),
                    result=_txt(veredicto + (f" en {r.bits}" if r.equivalentes is False else "")))
    try:
        if r.equivalentes is False:
            distingue = fa(r.contraejemplo) != fb(r.contraejemplo)
            rec.check(_m("ex.verif.contraejemplo_distingue_dos_partes"),
                      _txt("distingue" if distingue else _m("ex.verif.a.no_distingue")), _txt("distingue"),
                      distingue, refs=(res,))
        malas = _filas_que_difieren(fa, fb, nombres, dc)
    except OraculoNoAplicable as exc:
        _sin_oraculo(rec, _m("ex.verif.enumeracion_todas_filas"), exc, (res,))
        return rec.finish()
    que = _m("ex.verif.enumeracion_filas_oraculo", v=_v(2 ** len(nombres)))
    if malas is None:
        rec.check(que, _txt(_m("ex.verif.a.sin_enumerar")), _txt(veredicto), None, refs=(res,),
                  detail=_m("ex.verif.b.variables", n=_v(len(nombres)), max_exhaustivo=_v(MAX_EXHAUSTIVO)))
    elif r.equivalentes is None:
        rec.check(que, _txt(_m("ex.verif.w.difieren") if malas else _m("ex.verif.w.equivalentes")), _txt(veredicto),
                  None,
                  refs=(res,), detail=_m("ex.verif.a.motor_no_concluyo_enumeracion"))
    else:
        esperado = _m("ex.verif.b.fila", fila=_v(r.fila)) if r.equivalentes is False else _m("ex.verif.a.ninguna_fila")
        obtenido = _m("ex.verif.b.fila_2", v=_v(malas[0])) if malas else _m("ex.verif.a.ninguna_fila")
        rec.check(_junto(que, _m("ex.verif.primera_fila_difiere")), _txt(obtenido), _txt(esperado),
                  obtenido == esperado, refs=(res,),
                  detail=_m("ex.verif.filas_difieren", n=_v(len(malas))) if malas else "")
    return rec.finish()


# -- banco de pruebas ---------------------------------------------------------------------------
def explicar_banco(entradas: Sequence[tuple[str, str]], ejecutar) -> ExecutionTrace:
    """``ejecutar()`` → ``(informe, oraculo)``: el ``InformeBanco`` de DL-4 y un oráculo
    ``env por id de entrada → {id: valor}`` (``evaluar_plano`` del diseño)."""
    rec = TraceRecorder(BANCO)
    ids = _entradas(rec, entradas)
    caso = _ejecutar(rec, ejecutar, ids)
    if caso is None:
        return rec.finish()
    inf, oraculo = caso
    base = rec.event(EventKind.STEP, _m("ex.verif.vectores_simulados", n=_v(len(inf.resultados)), motor=inf.nombre_motor),
                     refs=tuple(ids), why=_m("ex.verif.cada_vector_fija_entradas"))
    for rv in inf.resultados[:MAX_VECTORES]:
        ent = " ".join(f"{k}={v}" for k, v in rv.vector.entradas)
        esp = " ".join(f"{k}={'X' if v is None else v}" for k, v in rv.vector.esperadas)
        obt = " ".join(f"{k}={v}" for k, v in rv.obtenidas if k in dict(rv.vector.esperadas)) \
            or " ".join(f"{k}={v}" for k, v in rv.obtenidas)
        titulo = _m("ex.verif.b.vector", indice=_v(rv.indice), ent=_v(ent),
                    v=_m("ex.verif.w.pasa") if rv.ok else _m("ex.verif.w.falla"))
        why = _m("ex.verif.a.esperado_obtenido", v=esp or _m("ex.verif.w.nada"), obt=_v(obt))
        if rv.fallos:
            why = _junto(why, _m("ex.verif.b.difieren", v=_v(', '.join(rv.fallos))))
        rec.event(EventKind.STEP, _corta(titulo), refs=(base,), why=_corta(why),
                  values=(("vector", _n(rv.indice)), ("ok", _txt(int(rv.ok)))))
    if len(inf.resultados) > MAX_VECTORES:
        rec.event(EventKind.WARNING, _m("ex.verif.a.vectores_no_detallados"), refs=(base,),
                  why=_m("ex.verif.a.detallan", max_vectores=_v(MAX_VECTORES), n=_v(len(inf.resultados))))
    res = rec.event(EventKind.RESULT, _corta(inf.sello), refs=(rec.last,),
                    values=(("pasan", _n(inf.pasan)), ("fallan", _n(inf.fallan))),
                    result=_txt(_m("ex.verif.a.pasan_fallan", pasan=_v(inf.pasan), fallan=_v(inf.fallan))))
    try:
        distintos = []
        for rv in inf.resultados:
            ob = oraculo(rv.vector.env)
            if any(ob[k] != v for k, v in rv.obtenidas):
                distintos.append(rv.indice)
        rec.check(_m("ex.verif.frente_evaluador_puertas_propio", motor=inf.nombre_motor),
                  _txt(len(distintos)), _txt(0), not distintos, refs=(res,),
                  detail=_m("ex.verif.b.vectores", v=_v(distintos[:8])) if distintos else "")
    except OraculoNoAplicable as exc:
        _sin_oraculo(rec, _m("ex.verif.frente_evaluador_puertas_propio", motor=inf.nombre_motor), exc, (res,))
    mal = [rv.indice for rv in inf.resultados
           if rv.ok != all(v is None or dict(rv.obtenidas).get(k) == v
                           for k, v in rv.vector.esperadas)]
    rec.check(_m("ex.verif.a.veredicto_cada_vector_esperado"), _txt(len(mal)), _txt(0),
              not mal, refs=(res,), detail=_m("ex.verif.b.vectores", v=_v(mal[:8])) if mal else "")
    return rec.finish()


# -- aserciones ---------------------------------------------------------------------------------
def explicar_asercion(entradas: Sequence[tuple[str, str]], ejecutar) -> ExecutionTrace:
    """``ejecutar()`` → el ``Asercion`` de DL-4 (``testbench.comprobar_asercion``)."""
    from academic_core.domain.digital.boolean.equiv import NOMBRE_METODO
    from academic_core.domain.digital.boolean.expr import Not, and_, to_text
    rec = TraceRecorder(ASERCION)
    ids = _entradas(rec, entradas)
    a = _ejecutar(rec, ejecutar, ids)
    if a is None:
        return rec.finish()
    r, p, q = a.resultado, a.antecedente, a.consecuente
    nombres = tuple(r.variables)
    base = rec.event(EventKind.STEP, _corta(f"P = {to_text(p)}; Q = {to_text(q)}"),
                     refs=tuple(ids), why=_m("ex.verif.siempre_p_q_falla"))
    prev = rec.event(EventKind.STEP, _corta(_m("ex.verif.b.pq_frente_0", v=_v(to_text(and_(p, Not(q)))))),
                     refs=(base,), why=_corta(_m("ex.verif.b.metodo_2", metodo=_v(NOMBRE_METODO.get(r.metodo, r.metodo)), detalle=_v(r.detalle))))
    if r.equivalentes is False:
        prev = rec.event(EventKind.STEP, _corta(_m("ex.verif.a.contraejemplo_fila_p_1", fila=_v(r.fila),
                                                   v=_v(_asig(nombres, r.contraejemplo)))),
                         refs=(prev,), values=(("fila", _n(r.fila)),))
    veredicto = {True: _m("ex.verif.a.cumple"), False: _m("ex.verif.a.no_cumple"),
                 None: _m("ex.verif.a.no_concluyente")}[r.equivalentes]
    res = rec.event(EventKind.RESULT, _corta(a.sello), refs=(prev,),
                    values=(("veredicto", _txt(veredicto)),),
                    result=_txt(veredicto + (f" en {r.bits}" if r.equivalentes is False else "")))
    if len(nombres) > MAX_EXHAUSTIVO:
        rec.check(_m("ex.verif.a.enumeracion_filas"), _txt(_m("ex.verif.a.sin_enumerar")), _txt(veredicto), None,
                  refs=(res,), detail=_m("ex.verif.b.variables", n=_v(len(nombres)), max_exhaustivo=_v(MAX_EXHAUSTIVO)))
        return rec.finish()
    viola = [i for i in range(1 << len(nombres))
             if evaluate(p, _env(nombres, i)) and not evaluate(q, _env(nombres, i))]
    if r.equivalentes is None:
        rec.check(_m("ex.verif.a.enumeracion_filas"), _txt(len(viola)), _txt("—"), None, refs=(res,),
                  detail=_m("ex.verif.a.motor_no_concluyo"))
    else:
        esperado = _m("ex.verif.b.fila", fila=_v(r.fila)) if r.equivalentes is False else _m("ex.verif.a.ninguna_fila")
        obtenido = _m("ex.verif.b.fila_2", v=_v(viola[0])) if viola else _m("ex.verif.a.ninguna_fila")
        rec.check(_m("ex.verif.enumeracion_filas_primera_p", v=_v(2 ** len(nombres))),
                  _txt(obtenido), _txt(esperado), obtenido == esperado, refs=(res,),
                  detail=_m("ex.verif.filas_violan", n=_v(len(viola))) if viola else "")
    return rec.finish()


# -- ATPG ---------------------------------------------------------------------------------------
def explicar_atpg(entradas: Sequence[tuple[str, str]], ejecutar) -> ExecutionTrace:
    """``ejecutar()`` → ``(informe, elements, wires, salidas)``: el ``InformeATPG`` de DL-4,
    el diseño plano y los ids de sus salidas."""
    rec = TraceRecorder(ATPG)
    ids = _entradas(rec, entradas)
    caso = _ejecutar(rec, ejecutar, ids)
    if caso is None:
        return rec.finish()
    inf, elements, wires, salidas = caso
    base = rec.event(EventKind.STEP, _m("ex.verif.fallos_stuck_at_2", n=_v(len(inf.fallos))),
                     refs=tuple(ids), why=_m("ex.verif.cada_fallo_pendiente_busca"))
    for k, v in enumerate(inf.vectores):
        dets = [f.nombre for f, i in inf.detectados if i == k]
        bits = " ".join(f"{e}={v[e]}" for e in inf.entradas)
        rec.event(EventKind.STEP, _corta(_m("ex.verif.b.vector_2", k=_v(k), bits=_v(bits))), refs=(base,),
                  why=_corta(_m("ex.verif.w.detecta", lista=", ".join(dets))), values=(("vector", _n(k)),))
    if inf.redundantes:
        rec.event(EventKind.STEP, _corta(_m("ex.verif.w.redundantes",
                                            lista=", ".join(f.nombre for f in inf.redundantes))),
                  refs=(base,), why=_m("ex.verif.ninguna_entrada_distingue_circuito"))
    if inf.no_concluyentes:
        rec.event(EventKind.WARNING, _corta(_junto(_m("ex.verif.a.no_concluyentes"),
                                                   ", ".join(f.nombre for f in inf.no_concluyentes))),
                  refs=(base,))
    res = rec.event(EventKind.RESULT, _m("ex.verif.b.cobertura", cobertura_texto=_v(inf.cobertura_texto)),
                    refs=(rec.last,),
                    values=(("detectados", _n(len(inf.detectados))),
                            ("redundantes", _n(len(inf.redundantes)))),
                    result=_txt(_m("ex.verif.a.detectados_vectores", n=_v(len(inf.detectados)), n2=_v(len(inf.fallos)),
                                   n3=_v(len(inf.vectores)))))
    salidas = tuple(salidas)

    def sal(env, fallo=None):
        vals = evaluar_plano(elements, wires, env, fallo)
        return tuple(vals[s] for s in salidas)

    try:
        no = [f.nombre for f, k in inf.detectados
              if sal(inf.vectores[k]) == sal(inf.vectores[k], (f.red, f.valor))]
        rec.check(_m("ex.verif.cada_fallo_detectado_cambia"),
                  _txt(len(no)), _txt(0), not no, refs=(res,),
                  detail=", ".join(no[:8]) if no else "")
        n = len(inf.entradas)
        if n > MAX_EXHAUSTIVO:
            rec.check(_m("ex.verif.redundantes_no_detectan_ninguna"), _txt(_m("ex.verif.a.sin_enumerar")),
                      _txt(0), None, refs=(res,), detail=_m("ex.verif.b.entradas", n=_v(n),
                                                            max_exhaustivo=_v(MAX_EXHAUSTIVO)))
        else:
            todos = [_env(inf.entradas, i) for i in range(1 << n)]
            det = [f.nombre for f in inf.redundantes
                   if any(sal(e) != sal(e, (f.red, f.valor)) for e in todos)]
            rec.check(_m("ex.verif.redundantes_no_detectan_ninguna_2", v=_v(1 << n)),
                      _txt(len(det)), _txt(0), not det, refs=(res,),
                      detail=", ".join(det[:8]) if det else "")
    except OraculoNoAplicable as exc:
        _sin_oraculo(rec, _m("ex.verif.inyeccion_fallos_evaluador_propio"), exc, (res,))
    clases = [f for f, _ in inf.detectados] + list(inf.redundantes) + list(inf.no_concluyentes)
    ok = sorted(clases, key=lambda f: (f.red, f.valor)) == \
        sorted(inf.fallos, key=lambda f: (f.red, f.valor))
    rec.check(_m("ex.verif.cada_fallo_esta_exactamente"), _txt(len(clases)), _txt(len(inf.fallos)),
              ok, refs=(res,))
    return rec.finish()


_EXPLICAR = {EQUIVALENCIA: explicar_equivalencia, BANCO: explicar_banco,
             ASERCION: explicar_asercion, ATPG: explicar_atpg}


def reproducir(traza: ExecutionTrace, ejecutar_por_entradas) -> ExecutionTrace:
    """Vuelve a ejecutar desde las entradas: ``ejecutar_por_entradas(operacion, entradas)``
    devuelve lo mismo que el ``ejecutar`` de la operación."""
    if not isinstance(traza, ExecutionTrace) or traza.operation not in _EXPLICAR:
        raise _invalid("INVALID_TRACE", _m("ex.verif.no_traza_comprobacion_laboratorio"))
    entradas = tuple((k, v.text) for k, v in traza.inputs)
    return _EXPLICAR[traza.operation](
        entradas, lambda: ejecutar_por_entradas(traza.operation, entradas))


__all__ = ["ASERCION", "ATPG", "BANCO", "EQUIVALENCIA", "MAX_EXHAUSTIVO", "OPERACIONES",
           "OraculoNoAplicable", "evaluar_plano", "explicar_asercion", "explicar_atpg",
           "explicar_banco", "explicar_equivalencia", "oraculo_expr", "oraculo_plano",
           "reproducir"]
