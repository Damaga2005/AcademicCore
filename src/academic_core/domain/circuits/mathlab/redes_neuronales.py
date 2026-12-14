# SPDX-License-Identifier: MIT
"""Atencion multi-cabeza y utilidades de redes, en el bloque escindido de ``aprende.py`` (§17).

Spec: MATH_LAB ML-19, bloque 13 (§8.2 O) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``aprende.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: red_mlp, retroprop, atencion, rnn_pasos, lstm_pasos, ResultadoAtencion, multi_head_attention, salida_convolucion, parametros_red, batch_norm, dropout.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.aprende_base import _Q, _error, _f
from academic_core.domain.circuits.mathlab.trace import Trace


def _act(nombre: str, z: float) -> float:
    if nombre == "relu":
        return max(0.0, z)
    if nombre == "sigmoide":
        return 1 / (1 + math.exp(-max(-700.0, min(700.0, z))))
    if nombre == "tanh":
        return math.tanh(z)
    if nombre == "lineal":
        return z
    raise _error("BAD_INPUT", "activación relu, sigmoide, tanh o lineal")


def _dact(nombre: str, z: float, a: float) -> float:
    if nombre == "relu":
        return 1.0 if z > 0 else 0.0
    if nombre == "sigmoide":
        return a * (1 - a)
    if nombre == "lineal":
        return 1.0
    return 1 - a * a  # tanh


def red_mlp(x: list, capas: list, acts: list, trace: Trace | None = None) -> dict:
    """Propagación hacia delante con tabla de z y a por capa."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.red_fwd", "z = W·a + b y a = φ(z), capa a capa",
                 why="hacia delante es aplicar la definición por capas")
    a = [float(_Q(v)) for v in x]
    zs, acs = [], [a]
    if len(capas) != len(acts):
        raise _error("BAD_INPUT", "una activación por capa")
    if not capas:
        raise _error("BAD_INPUT", "al menos una capa")
    for k, (Wb, act) in enumerate(zip(capas, acts)):
        W, b = Wb["W"], Wb["b"]
        if len(W) != len(b) or any(len(f) != len(a) for f in W):
            raise _error("BAD_INPUT", f"capa {k + 1}: W tiene que ser {len(b)}×{len(a)}")
        z = [sum(W[i][j] * a[j] for j in range(len(a))) + b[i] for i in range(len(W))]
        a = [_act(act, v) for v in z]
        zs.append(z)
        acs.append(a)
    trace.verificacion("sen.red_dims",
                       f"dimensiones {' → '.join(str(len(v)) for v in acs)} encajan capa a capa")
    return {"z": zs, "a": acs}


def retroprop(x: list, y: float, capas: list, acts: list, perdida="mse",
              trace: Trace | None = None) -> dict:
    """Retropropagación: δ de salida hacia atrás, ∂J/∂W = δ·aᵀ.

    Segundo camino: gradiente numérico por diferencias centrales.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.red_bwd", "δ_salida → δ hacia atrás con φ′ → δ·aᵀ",
                 why="la regla de la cadena capa a capa es la "
                     "retropropagación (§4.13)")
    fw = red_mlp(x, capas, acts, Trace())
    zs, acs = fw["z"], fw["a"]
    L = len(capas)
    nsal = len(acs[-1])
    if perdida == "mse":
        # J = ½Σ(a − y)²; y escalar (una salida) o una lista con una por salida
        ys = [float(_Q(v)) for v in y] if isinstance(y, (list, tuple)) else [float(_Q(y))]
        if len(ys) != nsal:
            raise _error("BAD_INPUT", f"y necesita {nsal} valor(es), uno por salida")
        dJda = [acs[-1][i] - ys[i] for i in range(nsal)]
    elif perdida == "entropia_cruzada":
        # J = −ln softmax(a)_y con y la clase correcta
        e = [math.exp(v - max(acs[-1])) for v in acs[-1]]
        s = sum(e)
        p = [v / s for v in e]
        yo = int(_Q(y))
        if not 0 <= yo < nsal:
            raise _error("BAD_INPUT", f"clase y entre 0 y {nsal - 1}")
        dJda = [p[i] - (1 if i == yo else 0) for i in range(nsal)]
    else:
        raise _error("BAD_INPUT", "pérdida mse o entropia_cruzada")
    # δ = ∂J/∂z de la salida: la regla de la cadena pasa por la activación de salida
    delta = [dJda[i] * _dact(acts[-1], zs[-1][i], acs[-1][i]) for i in range(nsal)]
    grads = []
    d = list(delta)
    for l in range(L - 1, -1, -1):
        gW = [[d[i] * acs[l][j] for j in range(len(acs[l]))] for i in range(len(d))]
        gb = list(d)
        grads.append((gW, gb))
        if l:
            d = [sum(capas[l]["W"][i][j] * d[i] for i in range(len(d)))
                 * _dact(acts[l - 1], zs[l - 1][j], acs[l][j])
                 for j in range(len(acs[l]))]
    grads.reverse()
    # segundo camino: diferencias centrales en TODOS los pesos y sesgos
    def J(cc):
        r = red_mlp(x, cc, acts, Trace())["a"][-1]
        if perdida == "mse":
            return sum((r[i] - ys[i]) ** 2 for i in range(nsal)) / 2
        e = [math.exp(v - max(r)) for v in r]
        return -math.log(max(e[int(_Q(y))] / sum(e), 1e-300))

    def copia():
        return [dict(W=[[float(v) for v in row] for row in c["W"]],
                     b=[float(v) for v in c["b"]]) for c in capas]

    h = 1e-6
    for l, (gW, gb) in enumerate(grads):
        sitios = [("W", i, j, gW[i][j]) for i in range(len(gW)) for j in range(len(gW[i]))]
        sitios += [("b", i, None, gb[i]) for i in range(len(gb))]
        for tipo, i, j, analitico in sitios:
            mas, menos = copia(), copia()
            if tipo == "W":
                mas[l]["W"][i][j] += h
                menos[l]["W"][i][j] -= h
            else:
                mas[l]["b"][i] += h
                menos[l]["b"][i] -= h
            num = (J(mas) - J(menos)) / (2 * h)
            if abs(num - analitico) > 1e-5 * max(1.0, abs(num)):
                raise _error("DISCREPANT", f"∂J/∂{tipo} de la capa {l + 1}: "
                                           f"analítico {analitico:.6g} ≠ numérico {num:.6g}")
    trace.verificacion("sen.red_num",
                       "∂J/∂W y ∂J/∂b por diferencias centrales coinciden en todos los pesos")
    return {"grads": grads}


def atencion(Q: list, K_: list, Vv: list, trace: Trace | None = None) -> dict:
    """softmax(Q·Kᵀ/√d)·V; las filas suman 1."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.atencion", "pesos por similitud escalada y mezcla",
                 why="la atención es una media ponderada con pesos softmax")
    d = len(Q[0])
    S = [[sum(Q[i][k] * K_[j][k] for k in range(d)) / math.sqrt(d)
          for j in range(len(K_))] for i in range(len(Q))]
    P = []
    for fila in S:
        m = max(fila)
        e = [math.exp(v - m) for v in fila]
        P.append([v / sum(e) for v in e])
    for fila in P:
        if abs(sum(fila) - 1) > 1e-12:
            raise _error("DISCREPANT", "fila de atención no suma 1")
    Y = [[sum(P[i][j] * Vv[j][k] for j in range(len(Vv))) for k in range(len(Vv[0]))]
         for i in range(len(Q))]
    trace.verificacion("sen.atencion_filas", "cada fila suma 1")
    return {"P": P, "Y": Y}


def rnn_pasos(xs: list, Wx, Wh, b, trace: Trace | None = None) -> dict:
    """RNN h = tanh(Wx·x + Wh·h + b) en 2–3 pasos con tabla."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.rnn", "desenrollar 2–3 pasos con el mismo peso",
                 why="la recurrencia con pesos atados es la RNN")
    h = [0.0] * len(b)
    hs = []
    if not xs or not b or len(Wx) != len(b) or len(Wh) != len(b) or \
            any(len(f) != len(b) for f in Wh):
        raise _error("BAD_INPUT", "Wx y Wh con una fila por neurona (len(b)); Wh cuadrada")
    for x in xs:
        xv = x if isinstance(x, list) else [x]
        if any(len(f) != len(xv) for f in Wx):
            raise _error("BAD_INPUT", "Wx con una columna por componente de x")
        h = [math.tanh(sum(Wx[i][j] * xv[j] for j in range(len(xv)))
                       + sum(Wh[i][j] * h[j] for j in range(len(h))) + b[i])
             for i in range(len(b))]
        hs.append(list(h))
    if any(abs(v) > 1 for h_ in hs for v in h_):
        raise _error("DISCREPANT", "tanh fuera de [−1, 1]")
    trace.verificacion("sen.rnn_pesos", f"{len(hs)} pasos con pesos atados; |h| ≤ 1")
    return {"hs": hs}


def lstm_pasos(x: float, W: dict, h0=None, c0=None,
               trace: Trace | None = None) -> dict:
    """Celda LSTM en 1 paso: f, i, g, o, c, h con sigmoide/tanh."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.lstm", "puertas con σ y candidata con tanh",
                 why="cada puerta es una sigmoide sobre [x, h]: el manual "
                     "de la celda")
    sig = lambda z: 1 / (1 + math.exp(-z))
    claves = ("Wf", "bf", "Wi", "bi", "Wg", "bg", "Wo", "bo")
    if any(k not in W for k in claves):
        raise _error("BAD_INPUT", "faltan pesos: " + ", ".join(k for k in claves if k not in W))
    nh = len(W["bf"])
    h = list(h0 or [0.0] * nh)
    c = list(c0 or [0.0] * nh)
    for k in ("Wf", "Wi", "Wg", "Wo"):
        if len(W[k]) != nh or any(len(f) != 1 + nh for f in W[k]):
            raise _error("BAD_INPUT", f"{k} tiene que ser {nh}×{1 + nh} (x y h concatenados)")
    z = [x] + h
    lin = lambda M, bb: [sum(M[i][j] * z[j] for j in range(len(z))) + bb[i]
                         for i in range(len(bb))]
    f = [sig(v) for v in lin(W["Wf"], W["bf"])]
    i = [sig(v) for v in lin(W["Wi"], W["bi"])]
    g = [math.tanh(v) for v in lin(W["Wg"], W["bg"])]
    o = [sig(v) for v in lin(W["Wo"], W["bo"])]
    c = [ff * cc + ii * gg for ff, cc, ii, gg in zip(f, c, i, g)]
    h = [oo * math.tanh(cc) for oo, cc in zip(o, c)]
    c_prev = list(c0 or [0.0] * nh)
    if any(not 0 <= v <= 1 for v in f + i + o) or \
            any(abs(cc) > abs(cp) + 1 + 1e-12 for cc, cp in zip(c, c_prev)) or \
            any(abs(v) > 1 for v in h):
        raise _error("DISCREPANT", "puertas fuera de [0,1], |c| > |c₀| + 1 o |h| > 1")
    trace.verificacion("sen.lstm_puertas",
                       f"f,i,o ∈ [0,1]; c = {c}; h = {h}")
    return {"f": f, "i": i, "g": g, "o": o, "c": c, "h": h}


@dataclass(frozen=True)
class ResultadoAtencion:
    pesos_atencion: list[list[float]]
    salida: list[list[float]]
    dimension_k: int
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        lineas = ["Pesos de Atención (Softmax):"]
        for fila in self.pesos_atencion:
            lineas.append("  [" + ", ".join(f"{w:.4f}" for w in fila) + "]")
        lineas.append("Salida Ponderada (Attention * V):")
        for fila in self.salida:
            lineas.append("  [" + ", ".join(f"{x:.4f}" for x in fila) + "]")
        return "\n".join(lineas)


def multi_head_attention(q: list[list[float]], k: list[list[float]], v: list[list[float]],
                         mascara: list[list[float]] | None = None,
                         trace: Trace | None = None) -> ResultadoAtencion:
    """Calcula Scaled Dot-Product Attention: Attention(Q, K, V) = softmax(Q K^T / √d_k + M) V."""
    trace = trace if trace is not None else Trace()
    if not q or not k or not v:
        raise _error("BAD_INPUT", "Q, K, V no pueden ser matrices vacías")

    t_q, d_k = len(q), len(q[0])
    t_k = len(k)
    if len(k[0]) != d_k:
        raise _error("BAD_INPUT", f"dimensión incompatible: Q tiene d_k={d_k}, K tiene d_k={len(k[0])}")
    if len(v) != t_k:
        raise _error("BAD_INPUT", f"dimensión incompatible: K tiene {t_k} filas, V tiene {len(v)} filas")
    d_v = len(v[0])

    trace.metodo("attention.scaled_dot_product", "atención ponderada con softmax",
                 why="normalización de afinidad entre claves y consultas escalada por 1/√d_k")

    # 1. Producto Q K^T escalado por 1/√d_k
    escala = 1.0 / math.sqrt(d_k)
    scores: list[list[float]] = []
    for i in range(t_q):
        fila_s: list[float] = []
        for j in range(t_k):
            dot = sum(q[i][p] * k[j][p] for p in range(d_k)) * escala
            if mascara is not None and i < len(mascara) and j < len(mascara[i]):
                dot += float(mascara[i][j])
            fila_s.append(dot)
        scores.append(fila_s)

    trace.regla("attention.scores", f"Matriz de afinidad escalada por 1/√{d_k} = {escala:.4f}")

    # 2. Softmax por fila
    pesos: list[list[float]] = []
    sumas_unitarias = True
    for fila in scores:
        max_val = max(fila)
        exp_fila = [math.exp(x - max_val) for x in fila]
        den = sum(exp_fila)
        if den == 0:
            p_fila = [1.0 / len(fila)] * len(fila)
        else:
            p_fila = [e / den for e in exp_fila]
        suma_f = sum(p_fila)
        if abs(suma_f - 1.0) > 1e-7:
            sumas_unitarias = False
        pesos.append(p_fila)

    # 3. Multiplicación por V
    out: list[list[float]] = []
    for i in range(t_q):
        fila_out: list[float] = []
        for c in range(d_v):
            val_out = sum(pesos[i][j] * v[j][c] for j in range(t_k))
            fila_out.append(val_out)
        out.append(fila_out)

    trace.regla("attention.salida", f"Salida proyectada {t_q}×{d_v} con suma de softmax unitaria por fila")
    sello = V.Seal(
        V.VERIFIED if sumas_unitarias else V.DISCREPANT,
        "condición de normalización estocástica ∑_j softmax(A_ij) = 1.0",
        f"d_k={d_k}, T_q={t_q}, T_k={t_k}"
    )

    return ResultadoAtencion(pesos, out, d_k, trace, sello)



# ---------------------------------------------------------------------------
# capas a mano: convolución, parámetros, Batch Norm y dropout (auditoría 2026-10-17)
# ---------------------------------------------------------------------------


def salida_convolucion(W: int, K: int, P: int = 0, S: int = 1,
                       trace: Trace | None = None) -> int:
    """O = ⌊(W − K + 2P)/S⌋ + 1. Segundo camino: contar las posiciones del filtro
    deslizándolo de S en S sobre la entrada rellenada."""
    trace = trace if trace is not None else Trace()
    W, K, P, S = int(W), int(K), int(P), int(S)
    if W <= 0 or K <= 0 or P < 0 or S <= 0 or K > W + 2 * P:
        raise _error("BAD_INPUT", "W, K, S > 0, P ≥ 0 y el filtro cabe en la entrada rellenada")
    O = (W - K + 2 * P) // S + 1
    cuenta = len(range(0, W + 2 * P - K + 1, S))
    if cuenta != O:
        raise _error("INTERNAL", "la fórmula y el conteo de posiciones no coinciden")
    trace.regla("conv.salida", f"O = ⌊({W} − {K} + 2·{P})/{S}⌋ + 1 = {O}")
    trace.verificacion("conv.conteo", f"{cuenta} posiciones del filtro")
    return O


def parametros_red(capas: list[dict], trace: Trace | None = None) -> dict:
    """Parámetros entrenables: densa n_in·n_out + n_out; conv K·K·C_in·C_out + C_out;
    Batch Norm 2·C (γ, β). Segundo camino: suma de pesos y sesgos por separado."""
    trace = trace if trace is not None else Trace()
    total, pesos, sesgos, detalle = 0, 0, 0, []
    for i, c in enumerate(capas):
        tipo = str(c.get("tipo", "densa"))
        if tipo == "densa":
            w, b = int(c["entrada"]) * int(c["salida"]), int(c["salida"])
        elif tipo == "conv":
            k = int(c["k"])
            w, b = k * k * int(c["c_in"]) * int(c["c_out"]), int(c["c_out"])
        elif tipo in ("batchnorm", "bn"):
            w, b = int(c["canales"]), int(c["canales"])       # γ y β
        else:
            raise _error("BAD_INPUT", "tipo de capa: densa, conv o batchnorm")
        pesos, sesgos, total = pesos + w, sesgos + b, total + w + b
        detalle.append((tipo, w + b))
        trace.regla("red.parametros", f"capa {i + 1} ({tipo}): {w} + {b} = {w + b}")
    if pesos + sesgos != total:
        raise _error("INTERNAL", "pesos + sesgos ≠ total")
    trace.verificacion("red.parametros_total", f"{pesos} pesos + {sesgos} sesgos = {total}")
    return {"total": total, "pesos": pesos, "sesgos": sesgos, "detalle": detalle}


def batch_norm(lote: list, gamma=1, beta=0, eps=1e-5, trace: Trace | None = None) -> dict:
    """x̂ = (x − μ_B)/√(σ²_B + ε); y = γ·x̂ + β (σ² con 1/m, la del lote).
    Segundo camino: x̂ tiene media 0 y varianza σ²/(σ² + ε) ≈ 1."""
    trace = trace if trace is not None else Trace()
    xs = [_f(x) for x in lote]
    if len(xs) < 2:
        raise _error("BAD_INPUT", "un lote de al menos dos valores")
    m = len(xs)
    mu = sum(xs) / m
    var = sum((x - mu) ** 2 for x in xs) / m
    g, b, e = _f(gamma), _f(beta), _f(eps)
    xh = [(x - mu) / math.sqrt(var + e) for x in xs]
    ys = [g * v + b for v in xh]
    if abs(sum(xh) / m) > 1e-9 or abs(sum(v * v for v in xh) / m - var / (var + e)) > 1e-9:
        raise _error("INTERNAL", "x̂ no queda con media 0 y varianza σ²/(σ²+ε)")
    trace.regla("bn.lote", f"μ_B = {mu:.6g}, σ²_B = {var:.6g} (1/m)")
    trace.verificacion("bn.normalizado", "x̂: media 0, varianza σ²/(σ² + ε)")
    return {"media": mu, "varianza": var, "normalizado": xh, "salida": ys}


def dropout(p, activaciones: list | None = None, semilla: int = 1,
            trace: Trace | None = None) -> dict:
    """Dropout invertido: en entrenamiento cada unidad se anula con prob. p y las
    que quedan se escalan por 1/(1 − p), así E[salida] = entrada y en inferencia
    no se toca nada. Segundo camino: la media de muchas máscaras sembradas."""
    from academic_core.domain.circuits.mathlab import eventos as EV

    trace = trace if trace is not None else Trace()
    p = _Q(p)
    if not 0 <= p < 1:
        raise _error("BAD_INPUT", "0 ≤ p < 1")
    escala = 1 / (1 - p)
    trace.regla("dropout.escala", f"escala = 1/(1 − {p}) = {escala}",
                why="compensa las unidades apagadas para que la esperanza no cambie")
    a = [_f(x) for x in (activaciones or [1.0])]
    gen = EV.Generador(int(semilla))
    N = 20000
    medias = [0.0] * len(a)
    for _ in range(N):
        for i, x in enumerate(a):
            if gen.uniforme() >= float(p):
                medias[i] += x * float(escala)
    medias = [v / N for v in medias]
    for x, mval in zip(a, medias):
        if abs(mval - x) > 0.05 * max(1.0, abs(x)):
            raise _error("INTERNAL", "la media de las máscaras no recupera la activación")
    trace.verificacion("dropout.esperanza",
                       f"media de {N} máscaras sembradas ≈ activación (" +
                       ", ".join(f"{v:.3g}" for v in medias) + ")")
    return {"escala": escala, "medias": medias}
