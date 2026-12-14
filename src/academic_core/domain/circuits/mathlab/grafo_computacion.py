# SPDX-License-Identifier: MIT
"""Grafo de computacion (dag), en el bloque escindido de ``aprende.py`` (§17).

Spec: MATH_LAB ML-19, bloque 13 (§8.2 O) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``aprende.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: ResultadoDAG, grafo_computacion.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.aprende_base import _error
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass(frozen=True)
class ResultadoDAG:
    valores: dict[str, float]
    gradientes: dict[str, float]
    salida_id: str
    salida_valor: float
    verificacion_numerica: dict[str, float]
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        lineas = [f"Salida [{self.salida_id}] = {self.salida_valor:.6f}"]
        lineas.append("Gradientes respecto a entradas:")
        for k, v in self.gradientes.items():
            if k in self.verificacion_numerica:
                diff = abs(v - self.verificacion_numerica[k])
                lineas.append(f"  ∂L/∂{k} = {v:.6f} (num={self.verificacion_numerica[k]:.6f}, diff={diff:.2e})")
            else:
                lineas.append(f"  ∂L/∂{k} = {v:.6f}")
        return "\n".join(lineas)


def _eval_dag_forward(nodos: list[dict[str, Any]], valores: dict[str, float]) -> dict[str, float]:
    val = dict(valores)
    for nodo in nodos:
        nid = str(nodo["id"])
        op = str(nodo.get("op", "input"))
        if op == "input":
            continue
        args = [str(a) for a in nodo.get("args", [nodo.get("arg", "")])]
        if op == "add":
            val[nid] = val[args[0]] + val[args[1]]
        elif op == "sub":
            val[nid] = val[args[0]] - val[args[1]]
        elif op == "mul":
            val[nid] = val[args[0]] * val[args[1]]
        elif op == "div":
            den = val[args[1]]
            if abs(den) < 1e-14:
                raise _error("BAD_INPUT", f"división por cero en nodo {nid}")
            val[nid] = val[args[0]] / den
        elif op == "pow":
            val[nid] = val[args[0]] ** val[args[1]]
        elif op == "exp":
            val[nid] = math.exp(val[args[0]])
        elif op == "log":
            arg = val[args[0]]
            if arg <= 0:
                raise _error("BAD_INPUT", f"logaritmo de argumento <= 0 en nodo {nid}")
            val[nid] = math.log(arg)
        elif op == "sin":
            val[nid] = math.sin(val[args[0]])
        elif op == "cos":
            val[nid] = math.cos(val[args[0]])
        elif op == "tanh":
            val[nid] = math.tanh(val[args[0]])
        elif op == "relu":
            val[nid] = max(0.0, val[args[0]])
        elif op == "neg":
            val[nid] = -val[args[0]]
        elif op == "sqr":
            val[nid] = val[args[0]] ** 2
        else:
            raise _error("BAD_INPUT", f"operación desconocida en DAG: '{op}'")
    return val


def grafo_computacion(nodos: list[dict[str, Any]], valores_iniciales: dict[str, float],
                      salida_id: str, trace: Trace | None = None) -> ResultadoDAG:
    """Ejecuta el pase forward y backward (modo reverso) en un grafo DAG de computación."""
    trace = trace if trace is not None else Trace()
    val = _eval_dag_forward(nodos, valores_iniciales)

    if salida_id not in val:
        raise _error("BAD_INPUT", f"nodo de salida '{salida_id}' no encontrado en el grafo")

    trace.metodo("autograd.reverse_mode", "diferenciación automática en modo reverso",
                 why="acumulación hacia atrás de gradientes de coste computacional O(N)")
    trace.regla("autograd.forward", f"Evaluación forward completa: salida {salida_id} = {val[salida_id]:.6f}")

    # Backward pass en reversa
    grad: dict[str, float] = {str(n["id"]): 0.0 for n in nodos}
    for k in valores_iniciales:
        grad[k] = 0.0
    grad[salida_id] = 1.0

    for nodo in reversed(nodos):
        nid = str(nodo["id"])
        op = str(nodo.get("op", "input"))
        if op == "input":
            continue
        g_out = grad[nid]
        args = [str(a) for a in nodo.get("args", [nodo.get("arg", "")])]

        if op == "add":
            grad[args[0]] += g_out
            grad[args[1]] += g_out
        elif op == "sub":
            grad[args[0]] += g_out
            grad[args[1]] -= g_out
        elif op == "mul":
            grad[args[0]] += g_out * val[args[1]]
            grad[args[1]] += g_out * val[args[0]]
        elif op == "div":
            u, v = val[args[0]], val[args[1]]
            grad[args[0]] += g_out / v
            grad[args[1]] -= g_out * u / (v * v)
        elif op == "pow":
            u, v = val[args[0]], val[args[1]]
            grad[args[0]] += g_out * v * (u ** (v - 1.0))
            if u > 0:
                grad[args[1]] += g_out * (u ** v) * math.log(u)
        elif op == "exp":
            grad[args[0]] += g_out * math.exp(val[args[0]])
        elif op == "log":
            grad[args[0]] += g_out / val[args[0]]
        elif op == "sin":
            grad[args[0]] += g_out * math.cos(val[args[0]])
        elif op == "cos":
            grad[args[0]] -= g_out * math.sin(val[args[0]])
        elif op == "tanh":
            th = math.tanh(val[args[0]])
            grad[args[0]] += g_out * (1.0 - th * th)
        elif op == "relu":
            grad[args[0]] += g_out * (1.0 if val[args[0]] > 0 else 0.0)
        elif op == "neg":
            grad[args[0]] -= g_out
        elif op == "sqr":
            grad[args[0]] += g_out * 2.0 * val[args[0]]

    # Verificación por segundo camino: Diferencias centrales en cada variable de entrada
    h = 1e-6
    num_grads: dict[str, float] = {}
    verificado = True

    for var_id in valores_iniciales:
        vals_pos = dict(valores_iniciales)
        vals_neg = dict(valores_iniciales)
        vals_pos[var_id] += h
        vals_neg[var_id] -= h
        out_pos = _eval_dag_forward(nodos, vals_pos)[salida_id]
        out_neg = _eval_dag_forward(nodos, vals_neg)[salida_id]
        g_num = (out_pos - out_neg) / (2.0 * h)
        num_grads[var_id] = g_num
        diff = abs(grad[var_id] - g_num)
        if diff > 1e-4:
            verificado = False

    trace.regla("autograd.backward", f"Modo reverso validado contra diferencias centrales finitas (h={h})")
    sello = V.Seal(
        V.VERIFIED if verificado else V.DISCREPANT,
        "coincidencia con diferencias centrales finitas O(h²)",
        f"Salida={val[salida_id]:.4f}, variables={list(valores_iniciales.keys())}"
    )

    return ResultadoDAG(val, grad, salida_id, val[salida_id], num_grads, trace, sello)
