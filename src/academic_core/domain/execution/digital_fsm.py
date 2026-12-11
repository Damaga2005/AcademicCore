# SPDX-License-Identifier: MIT
"""E0 de la síntesis de FSM del laboratorio (DL-8, §8.3 y §12.1): ``digital.fsm-synthesis``.

``explicar_sintesis(texto, codificacion, biestable, no_usados, minimizar)`` ejecuta **una
vez** el motor (``seq.fsm.minimizar`` y ``seq.sintesis.sintetizar``) y anota solo lo que
produjo: diagnóstico, rondas de particiones, asignación, una fila por código y combinación
con la excitación, y la ecuación mínima de cada función. Las comprobaciones van por caminos
distintos:

- clases de la minimización = clases de la **tabla de implicación** (otro algoritmo);
- cada par de estados está en la misma clase si y solo si :func:`fsm.distinguir` (búsqueda
  en anchura de la máquina producto) no encuentra secuencia que los separe (hasta
  ``MAX_PARES`` pares; si no, ``NOT_APPLICABLE``);
- la máquina reducida es equivalente a la original (``distinguir`` desde los iniciales);
- ``sintesis.verificar``: las ecuaciones minimizadas, evaluadas con la característica de
  cada biestable, dan siguiente y salidas en todos los códigos usados, y el circuito que
  describen, analizado, es equivalente a la FSM;
- cada ecuación, evaluada fila a fila, cumple la excitación pedida en todas las filas no
  indiferentes.

``reproducir(traza)`` vuelve a ejecutar desde las entradas registradas (el texto de la tabla
y las opciones); con ``replay`` de E0 se comparan.
"""

from __future__ import annotations

from academic_core.domain.digital.boolean.expr import evaluate
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import recorta as _recorta
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.domain.digital.seq import fsm as F
from academic_core.domain.digital.seq import sintesis as S
from academic_core.domain.digital.seq.texto import desde_texto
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
    "ex.fsm.tabla_texto_1_caracteres": "la tabla es un texto de 1 a {max_texto} caracteres",
    "ex.fsm.tabla_estados": "Tabla de estados ({v}/{n})",
    "ex.fsm.no_pudo_leer_tabla": "No se pudo leer la tabla de estados",
    "ex.fsm.estados_inalcanzables_desde_inicial": "Estados inalcanzables desde el inicial: ",
    "ex.fsm.conservan_minimizacion_pueden_ser": "Se conservan en la minimización (pueden ser equivalentes a otros); no "
                                                "afectan al comportamiento desde el inicial.",
    "ex.fsm.particiones_separan_estados_cuyos": "Particiones: se separan los estados cuyos siguientes caen en bloques "
                                                "distintos; para cuando una ronda no cambia nada.",
    "ex.fsm.clases_particiones_clases_tabla": "clases por particiones = clases por tabla de implicación",
    "ex.fsm.misma_clase_ninguna_secuencia": "misma clase ⇔ ninguna secuencia los distingue (búsqueda en anchura)",
    "ex.fsm.misma_clase_ninguna_secuencia_2": "misma clase ⇔ ninguna secuencia los distingue",
    "ex.fsm.demasiados_pares_comprobarlos_uno": "demasiados pares para comprobarlos uno a uno",
    "ex.fsm.maquina_reducida_equivalente_original": "máquina reducida equivalente a la original",
    "ex.fsm.m_d_sobre_minimo": "Σm{v} + d{v2} sobre {v3}; mínimo de Quine-McCluskey",
    "ex.fsm.ecuaciones_evaluadas_caracteristica_siguiente": "ecuaciones evaluadas con la característica = siguiente y "
                                                            "salidas de la FSM",
    "ex.fsm.cada_ecuacion_fila_fila": "cada ecuación, fila a fila, cumple su tabla (sin contar indiferentes)",
    "ex.fsm.quedan_atrapados": "; se quedan atrapados: {v}",
    "ex.fsm.todos_acaban_codigo_usado": "; todos acaban en un código usado",
    "ex.fsm.no_traza_sintesis_fsm": "no es una traza de síntesis de FSM del laboratorio",
    # añadidas con el convertidor (DL-13 corte 21)
    "ex.fsm.a.fsm_estados_entradas_salidas": "FSM {tipo} con {n} estados, {n2} entradas y {n3} salidas",
    "ex.fsm.a.tabla_completa_determinista_si": "La tabla es completa y determinista (si no, no se habría leído).",
    "ex.fsm.a.no_pudo_minimizar": "No se pudo minimizar",
    "ex.fsm.a.no_pudo_sintetizar": "No se pudo sintetizar",
    "ex.fsm.a.salida": "{codigo} con {v} → {siguiente}, salida {v2}",
    "ex.fsm.a.filas_no_detalladas": "Filas no detalladas",
    "ex.fsm.a.detallan": "Se detallan {max_filas} de {n}.",
    "ex.fsm.a.circuito_ecuaciones_analizado_equivalente": "circuito de las ecuaciones, analizado, equivalente a la FSM",
    "ex.fsm.a.codigos_no_usados": "Códigos no usados: ",
    # añadidas con el convertidor (DL-13 corte 21)
    "ex.fsm.b.clases": "{n} clases: ",
    "ex.fsm.b.pares": "≤ {max_pares} pares",
}
registrar(TEXTOS)

SINTESIS = "digital.fsm-synthesis"
OPERACIONES = (SINTESIS,)
MAX_TEXTO = 20_000
MAX_PARES = 2_000
MAX_FILAS = 256
TROZO = 500               # caracteres de la tabla por entrada de la traza (límite 512)


def _txt(x: object) -> TraceValue:
    return TraceValue.of_text(str(x)[:512])


def _n(x: int) -> TraceValue:
    return TraceValue.of_number(x)


def _corta(t: str) -> str:
    return _recorta(t)


def explicar_sintesis(texto: str, codificacion: str = "binario", biestable: str = "D",
                      no_usados: str = "indiferente", minimizar: bool = True) -> ExecutionTrace:
    rec = TraceRecorder(SINTESIS)
    if not isinstance(texto, str) or not texto.strip() or len(texto) > MAX_TEXTO:
        raise _invalid("INVALID_INPUT", _m("ex.fsm.tabla_texto_1_caracteres", max_texto=_v(MAX_TEXTO)))
    trozos = [texto[i:i + TROZO] for i in range(0, len(texto), TROZO)]
    ids = tuple(rec.input(f"tabla_{k + 1}", _txt(t), _m("ex.fsm.tabla_estados", v=_v(k + 1), n=_v(len(trozos))))
                for k, t in enumerate(trozos)) + (
        rec.input("codificacion", _txt(codificacion), "Asignación de estados"),
        rec.input("biestable", _txt(biestable), "Biestable"),
        rec.input("no_usados", _txt(no_usados), "Códigos no usados"),
        rec.input("minimizar", _txt(bool(minimizar)), "Minimizar antes"))
    try:
        m = desde_texto(texto)
    except AcademicCoreError as exc:
        rec.fail(exc, _m("ex.fsm.no_pudo_leer_tabla"), refs=ids)
        return rec.finish()
    base = rec.event(EventKind.STEP, _m("ex.fsm.a.fsm_estados_entradas_salidas", tipo=_v(m.tipo), n=_v(len(m.estados)),
                                        n2=_v(len(m.entradas)), n3=_v(len(m.salidas))), refs=ids,
                     why=_m("ex.fsm.a.tabla_completa_determinista_si"),
                     values=(("estados", _n(len(m.estados))),))
    inal = [e for e in m.estados if e not in F.alcanzables(m)]
    if inal:
        rec.event(EventKind.WARNING, _junto(_m("ex.fsm.estados_inalcanzables_desde_inicial"), ", ".join(inal)),
                  refs=(base,), why=_m("ex.fsm.conservan_minimizacion_pueden_ser"))
    prev = base
    maquina = m
    if minimizar:
        try:
            mi = F.minimizar(m)
            ti = F.tabla_implicacion(m)
        except AcademicCoreError as exc:
            rec.fail(exc, _m("ex.fsm.a.no_pudo_minimizar"), refs=(base,))
            return rec.finish()
        for p in mi.pasos:
            prev = rec.event(EventKind.STEP, _corta(p), refs=(prev,),
                             why=_m("ex.fsm.particiones_separan_estados_cuyos"))
        clases = [tuple(c) for c in mi.clases]
        res_min = rec.event(EventKind.STEP, _corta(_junto(_m("ex.fsm.b.clases", n=_v(len(clases))), " ".join(
            "{" + ", ".join(c) + "}" for c in clases))), refs=(prev,),
            values=(("clases", _n(len(clases))),))
        otra = sorted(tuple(c) for c in F.clases_desde_pares(m.estados, ti.equivalentes))
        rec.check(_m("ex.fsm.clases_particiones_clases_tabla"),
                  _txt(sorted(clases)), _txt(otra), sorted(clases) == otra, refs=(res_min,))
        pares = [(a, b) for i, a in enumerate(m.estados) for b in m.estados[i + 1:]]
        if len(pares) <= MAX_PARES:
            mal = [(a, b) for a, b in pares
                   if (mi.representante[a] == mi.representante[b])
                   != (F.distinguir(m, m, a, b) is None)]
            rec.check(_m("ex.fsm.misma_clase_ninguna_secuencia"),
                      _txt(len(mal)), _txt(0), not mal, refs=(res_min,),
                      detail=_corta(str(mal[:4])) if mal else "")
        else:
            rec.check(_m("ex.fsm.misma_clase_ninguna_secuencia_2"), _txt(len(pares)),
                      _txt(_m("ex.fsm.b.pares", max_pares=_v(MAX_PARES))), None, refs=(res_min,),
                      detail=_m("ex.fsm.demasiados_pares_comprobarlos_uno"))
        maquina = mi.reducida
        cx = F.distinguir(m, maquina)
        rec.check(_m("ex.fsm.maquina_reducida_equivalente_original"), _txt(cx), _txt(None), cx is None,
                  refs=(res_min,))
        prev = res_min
    try:
        s = S.sintetizar(maquina, codificacion, biestable, no_usados)
    except AcademicCoreError as exc:
        rec.fail(exc, _m("ex.fsm.a.no_pudo_sintetizar"), refs=(prev,))
        return rec.finish()
    asig = rec.event(EventKind.STEP, _corta(s.pasos[0]), refs=(prev,),
                     why=_corta(s.pasos[1]) if len(s.pasos) > 1 else None,
                     values=(("bits", _n(len(s.bits))),))
    prev = asig
    funcs = [f for f in s.ecuaciones if f not in maquina.salidas]
    for k, fila in enumerate(s.filas[:MAX_FILAS]):
        exc = ", ".join(f"{f} = {'X' if fila.excitacion[f] is None else fila.excitacion[f]}"
                        for f in funcs)
        prev = rec.event(EventKind.STEP, _corta(
            _m("ex.fsm.a.salida", codigo=_v(fila.codigo), v=_v(maquina.texto_comb(fila.comb)),
               siguiente=_v(fila.siguiente), v2=_v(fila.salida or '—'))), refs=(asig,), why=_corta(exc) or None,
            values=(("fila", _n(k)),))
    if len(s.filas) > MAX_FILAS:
        rec.event(EventKind.WARNING, _m("ex.fsm.a.filas_no_detalladas"), refs=(asig,),
                  why=_m("ex.fsm.a.detallan", max_filas=_v(MAX_FILAS), n=_v(len(s.filas))))
    ecs = []
    for f, e in s.ecuaciones.items():
        t = S.ecuacion_texto(e)
        ecs.append(f"{f} = {t}")
        rec.event(EventKind.STEP, _corta(f"{f} = {t}"), refs=(asig,),
                  why=_corta(_m("ex.fsm.m_d_sobre_minimo", v=_v(tuple(s.unos[f])), v2=_v(tuple(s.indiferentes[f])),
                                v3=_v(', '.join(s.variables[f])))),
                  values=(("funcion", _txt(f)),))
    res = rec.event(EventKind.RESULT, _corta("; ".join(ecs)), refs=(asig,),
                    result=_txt(_corta("; ".join(ecs))))
    v = S.verificar(s)
    rec.check(_m("ex.fsm.ecuaciones_evaluadas_caracteristica_siguiente"),
              _txt(len(v.discrepancias)), _txt(0), v.ok, refs=(res,),
              detail=_corta(str(v.discrepancias[:3])) if v.discrepancias else "")
    rec.check(_m("ex.fsm.a.circuito_ecuaciones_analizado_equivalente"),
              _txt(v.contraejemplo), _txt(None), v.equivalente, refs=(res,))
    mal = []
    for f in s.ecuaciones:
        nombres = s.variables[f]
        n = len(nombres)
        dc, unos = set(s.indiferentes[f]), set(s.unos[f])
        for i in range(1 << n):
            if i in dc:
                continue
            env = {x: (i >> (n - 1 - j)) & 1 for j, x in enumerate(nombres)}
            if evaluate(s.ecuaciones[f], env) != (i in unos):
                mal.append((f, i))
    rec.check(_m("ex.fsm.cada_ecuacion_fila_fila"),
              _txt(len(mal)), _txt(0), not mal, refs=(res,), detail=_corta(str(mal[:6])) if mal else "")
    rec_ = S.recuperacion(s)
    if rec_:
        atrapan = [r.codigo for r in rec_ if r.sin_salida]
        rec.event(EventKind.WARNING if atrapan else EventKind.STEP,
                  _corta(_junto(_m("ex.fsm.a.codigos_no_usados"), ", ".join(r.codigo for r in rec_),
                                _m("ex.fsm.quedan_atrapados",
                                                                                                        v=_v(', '.join(atrapan))) if atrapan else
                            _m("ex.fsm.todos_acaban_codigo_usado"))), refs=(res,))
    return rec.finish()


def reproducir(traza: ExecutionTrace) -> ExecutionTrace:
    if not isinstance(traza, ExecutionTrace) or traza.operation not in OPERACIONES:
        raise _invalid("INVALID_TRACE", _m("ex.fsm.no_traza_sintesis_fsm"))
    e = {k: v.text for k, v in traza.inputs}
    k, partes = 1, []
    while f"tabla_{k}" in e:
        partes.append(e[f"tabla_{k}"])
        k += 1
    return explicar_sintesis("".join(partes), e.get("codificacion", "binario"),
                             e.get("biestable", "D"), e.get("no_usados", "indiferente"),
                             e.get("minimizar", "True") == "True")


__all__ = ["OPERACIONES", "SINTESIS", "explicar_sintesis", "reproducir"]
