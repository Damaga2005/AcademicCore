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
    return t if len(t) <= 500 else t[:497] + "…"


def explicar_sintesis(texto: str, codificacion: str = "binario", biestable: str = "D",
                      no_usados: str = "indiferente", minimizar: bool = True) -> ExecutionTrace:
    rec = TraceRecorder(SINTESIS)
    if not isinstance(texto, str) or not texto.strip() or len(texto) > MAX_TEXTO:
        raise _invalid("INVALID_INPUT", f"la tabla es un texto de 1 a {MAX_TEXTO} caracteres")
    trozos = [texto[i:i + TROZO] for i in range(0, len(texto), TROZO)]
    ids = tuple(rec.input(f"tabla_{k + 1}", _txt(t), f"Tabla de estados ({k + 1}/{len(trozos)})")
                for k, t in enumerate(trozos)) + (
        rec.input("codificacion", _txt(codificacion), "Asignación de estados"),
        rec.input("biestable", _txt(biestable), "Biestable"),
        rec.input("no_usados", _txt(no_usados), "Códigos no usados"),
        rec.input("minimizar", _txt(bool(minimizar)), "Minimizar antes"))
    try:
        m = desde_texto(texto)
    except AcademicCoreError as exc:
        rec.fail(exc, "No se pudo leer la tabla de estados", refs=ids)
        return rec.finish()
    base = rec.event(EventKind.STEP, f"FSM {m.tipo} con {len(m.estados)} estados, "
                     f"{len(m.entradas)} entradas y {len(m.salidas)} salidas", refs=ids,
                     why="La tabla es completa y determinista (si no, no se habría leído).",
                     values=(("estados", _n(len(m.estados))),))
    inal = [e for e in m.estados if e not in F.alcanzables(m)]
    if inal:
        rec.event(EventKind.WARNING, "Estados inalcanzables desde el inicial: " + ", ".join(inal),
                  refs=(base,), why="Se conservan en la minimización (pueden ser equivalentes a "
                                    "otros); no afectan al comportamiento desde el inicial.")
    prev = base
    maquina = m
    if minimizar:
        try:
            mi = F.minimizar(m)
            ti = F.tabla_implicacion(m)
        except AcademicCoreError as exc:
            rec.fail(exc, "No se pudo minimizar", refs=(base,))
            return rec.finish()
        for p in mi.pasos:
            prev = rec.event(EventKind.STEP, _corta(p), refs=(prev,),
                             why="Particiones: se separan los estados cuyos siguientes caen en "
                                 "bloques distintos; para cuando una ronda no cambia nada.")
        clases = [tuple(c) for c in mi.clases]
        res_min = rec.event(EventKind.STEP, _corta(f"{len(clases)} clases: " + " ".join(
            "{" + ", ".join(c) + "}" for c in clases)), refs=(prev,),
            values=(("clases", _n(len(clases))),))
        otra = sorted(tuple(c) for c in F.clases_desde_pares(m.estados, ti.equivalentes))
        rec.check("clases por particiones = clases por tabla de implicación",
                  _txt(sorted(clases)), _txt(otra), sorted(clases) == otra, refs=(res_min,))
        pares = [(a, b) for i, a in enumerate(m.estados) for b in m.estados[i + 1:]]
        if len(pares) <= MAX_PARES:
            mal = [(a, b) for a, b in pares
                   if (mi.representante[a] == mi.representante[b])
                   != (F.distinguir(m, m, a, b) is None)]
            rec.check("misma clase ⇔ ninguna secuencia los distingue (búsqueda en anchura)",
                      _txt(len(mal)), _txt(0), not mal, refs=(res_min,),
                      detail=_corta(str(mal[:4])) if mal else "")
        else:
            rec.check("misma clase ⇔ ninguna secuencia los distingue", _txt(len(pares)),
                      _txt(f"≤ {MAX_PARES} pares"), None, refs=(res_min,),
                      detail="demasiados pares para comprobarlos uno a uno")
        maquina = mi.reducida
        cx = F.distinguir(m, maquina)
        rec.check("máquina reducida equivalente a la original", _txt(cx), _txt(None), cx is None,
                  refs=(res_min,))
        prev = res_min
    try:
        s = S.sintetizar(maquina, codificacion, biestable, no_usados)
    except AcademicCoreError as exc:
        rec.fail(exc, "No se pudo sintetizar", refs=(prev,))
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
            f"{fila.codigo} con {maquina.texto_comb(fila.comb)} → {fila.siguiente}, salida "
            f"{fila.salida or '—'}"), refs=(asig,), why=_corta(exc) or None,
            values=(("fila", _n(k)),))
    if len(s.filas) > MAX_FILAS:
        rec.event(EventKind.WARNING, "Filas no detalladas", refs=(asig,),
                  why=f"Se detallan {MAX_FILAS} de {len(s.filas)}.")
    ecs = []
    for f, e in s.ecuaciones.items():
        t = S.ecuacion_texto(e)
        ecs.append(f"{f} = {t}")
        rec.event(EventKind.STEP, _corta(f"{f} = {t}"), refs=(asig,),
                  why=_corta(f"Σm{tuple(s.unos[f])} + d{tuple(s.indiferentes[f])} sobre "
                             f"{', '.join(s.variables[f])}; mínimo de Quine-McCluskey"),
                  values=(("funcion", _txt(f)),))
    res = rec.event(EventKind.RESULT, _corta("; ".join(ecs)), refs=(asig,),
                    result=_txt(_corta("; ".join(ecs))))
    v = S.verificar(s)
    rec.check("ecuaciones evaluadas con la característica = siguiente y salidas de la FSM",
              _txt(len(v.discrepancias)), _txt(0), v.ok, refs=(res,),
              detail=_corta(str(v.discrepancias[:3])) if v.discrepancias else "")
    rec.check("circuito de las ecuaciones, analizado, equivalente a la FSM",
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
    rec.check("cada ecuación, fila a fila, cumple su tabla (sin contar indiferentes)",
              _txt(len(mal)), _txt(0), not mal, refs=(res,), detail=_corta(str(mal[:6])) if mal else "")
    rec_ = S.recuperacion(s)
    if rec_:
        atrapan = [r.codigo for r in rec_ if r.sin_salida]
        rec.event(EventKind.WARNING if atrapan else EventKind.STEP,
                  _corta("Códigos no usados: " + ", ".join(r.codigo for r in rec_)
                         + (f"; se quedan atrapados: {', '.join(atrapan)}" if atrapan else
                            "; todos acaban en un código usado")), refs=(res,))
    return rec.finish()


def reproducir(traza: ExecutionTrace) -> ExecutionTrace:
    if not isinstance(traza, ExecutionTrace) or traza.operation not in OPERACIONES:
        raise _invalid("INVALID_TRACE", "no es una traza de síntesis de FSM del laboratorio")
    e = {k: v.text for k, v in traza.inputs}
    k, partes = 1, []
    while f"tabla_{k}" in e:
        partes.append(e[f"tabla_{k}"])
        k += 1
    return explicar_sintesis("".join(partes), e.get("codificacion", "binario"),
                             e.get("biestable", "D"), e.get("no_usados", "indiferente"),
                             e.get("minimizar", "True") == "True")


__all__ = ["OPERACIONES", "SINTESIS", "explicar_sintesis", "reproducir"]
