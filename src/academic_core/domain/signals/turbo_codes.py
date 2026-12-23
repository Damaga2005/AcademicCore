from __future__ import annotations
import math
import random
from typing import List, Sequence, Tuple
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.convolutional_codes import _check_bits
from academic_core.domain.signals.errors import require_finite
from .errors import fail_closed

# ---------------------------------------------------------------------------
# Codigo turbo (RSC + BCJR max-log-MAP iterativo)
# ---------------------------------------------------------------------------

# Constituyente RSC tipo LTE: realimentacion 13 octal (1011),
# alimentacion 15 octal (1101), memoria 3. Estado: (a[n-1], a[n-2], a[n-3]).
# a[n] = u[n] ^ a[n-2] ^ a[n-3];  p[n] = a[n] ^ a[n-1] ^ a[n-3].
_TURBO_FB = (1, 0, 1, 1)


_TURBO_FF = (1, 1, 0, 1)


def _rsc_step(state: Tuple[int, int, int], u: int) -> Tuple[int, Tuple[int, int, int]]:
    """Un paso RSC: devuelve (paridad, nuevo_estado)."""
    a_cur = u ^ state[1] ^ state[2]
    parity = a_cur ^ state[0] ^ state[2]
    return parity, (a_cur, state[0], state[1])


def _rsc_transitions():
    states = [(a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)]
    trans = {}
    for s in states:
        for u in (0, 1):
            p, ns = _rsc_step(s, u)
            trans[(s, u)] = (p, ns)
    return states, trans


_TURBO_STATES, _TURBO_TRANS = _rsc_transitions()
_STATE_IDX = {s: i for i, s in enumerate(_TURBO_STATES)}
_N_STATES = len(_TURBO_STATES)
# Flat integer transition tables for fast BCJR (indexed by s*2 + u)
_T_PAR_SIGN = tuple(0.5 if _TURBO_TRANS[(s, u)][0] == 0 else -0.5 for s in _TURBO_STATES for u in (0, 1))
_T_NEXT_IDX = tuple(_STATE_IDX[_TURBO_TRANS[(s, u)][1]] for s in _TURBO_STATES for u in (0, 1))


def _lse2(a: float, b: float) -> float:
    if a == float("-inf"):
        return b
    if b == float("-inf"):
        return a
    if a >= b:
        return a + math.log1p(math.exp(b - a))
    return b + math.log1p(math.exp(a - b))


def _rsc_encode(bits: Sequence[int]) -> Tuple[List[int], List[int]]:
    """Codifica un constituyente RSC: (sistematicos=bits, paridad)."""
    state = (0, 0, 0)
    parity: List[int] = []
    for u in bits:
        p, state = _rsc_step(state, int(u))
        parity.append(p)
    return list(bits), parity


def turbo_interleaver(n: int, seed: int = 4242) -> List[int]:
    """Permutacion sembrada: interleaved[i] = bits[perm[i]]."""
    if n < 1:
        raise SignalsError(SignalsStatus.INVALID, "n debe ser >= 1")
    rng = random.Random(seed)
    perm = list(range(n))
    rng.shuffle(perm)
    return perm


def turbo_encode(info_bits: Sequence[int], interleaver: Sequence[int]) -> Tuple[List[int], List[int], List[int]]:
    """Codificador turbo tasa 1/3: (sistematico, paridad1, paridad2).

    Sin terminacion de cola (estado inicial cero, decodificador con
    estados finales libres): convencion documentada del bloque.
    """
    require_finite("turbo_encode", locals())
    info = _check_bits(info_bits)
    if len(interleaver) != len(info) or sorted(interleaver) != list(range(len(info))):
        raise SignalsError(SignalsStatus.INVALID, "El interleaver debe ser una permutacion de 0..n-1")
    interleaved = [info[interleaver[i]] for i in range(len(info))]
    sys1, par1 = _rsc_encode(info)
    _sys2, par2 = _rsc_encode(interleaved)
    return sys1, par1, par2


def _logsumexp(values: List[float]) -> float:
    """log(sum(exp(values))) estable (salvo -inf si todo es -inf)."""
    m = max(values)
    if m == float("-inf"):
        return m
    return m + math.log(sum(math.exp(v - m) for v in values))


def _bcjr_logmap(sys_llr: Sequence[float], par_llr: Sequence[float], prior_llr: Sequence[float]) -> Tuple[List[float], List[float]]:
    """BCJR log-MAP exacto (suma-producto) de un constituyente RSC.

    LLR convencion: L = log(P(bit=0)/P(bit=1)). A diferencia del
    max-log-MAP, el extrinseco log-MAP si depende de los priori de los
    demas bits (via las sumas log-sum-exp), por lo que la iteracion
    turbo aporta refinamiento real.
    """
    n = len(sys_llr)
    NEG = float("-inf")
    t_par = _T_PAR_SIGN
    t_next = _T_NEXT_IDX
    lse2 = _lse2
    n_st = _N_STATES

    cur = [NEG] * n_st
    cur[_STATE_IDX[(0, 0, 0)]] = 0.0
    alpha = [cur]
    for t in range(n):
        sp_half = 0.5 * (sys_llr[t] + prior_llr[t])
        pl = par_llr[t]
        nxt = [NEG] * n_st
        for s in range(n_st):
            cs = cur[s]
            if cs == NEG:
                continue
            idx0 = s << 1
            ns0 = t_next[idx0]
            v0 = cs + sp_half + t_par[idx0] * pl
            nxt[ns0] = lse2(nxt[ns0], v0)
            idx1 = idx0 | 1
            ns1 = t_next[idx1]
            v1 = cs - sp_half + t_par[idx1] * pl
            nxt[ns1] = lse2(nxt[ns1], v1)
        alpha.append(nxt)
        cur = nxt

    beta_next = [0.0] * n_st
    posterior = [0.0] * n
    extrinsic = [0.0] * n
    for t in range(n - 1, -1, -1):
        at = alpha[t]
        s_t = sys_llr[t]
        pr_t = prior_llr[t]
        sp_half = 0.5 * (s_t + pr_t)
        pl = par_llr[t]
        l0 = NEG
        l1 = NEG
        beta_cur = [NEG] * n_st
        for s in range(n_st):
            ats = at[s]
            if ats == NEG:
                continue
            idx0 = s << 1
            g0 = sp_half + t_par[idx0] * pl
            gb0 = g0 + beta_next[t_next[idx0]]
            l0 = lse2(l0, ats + gb0)

            idx1 = idx0 | 1
            g1 = -sp_half + t_par[idx1] * pl
            gb1 = g1 + beta_next[t_next[idx1]]
            l1 = lse2(l1, ats + gb1)

            beta_cur[s] = lse2(gb0, gb1)
        post = l0 - l1
        posterior[t] = post
        extrinsic[t] = post - pr_t - s_t
        beta_next = beta_cur
    return posterior, extrinsic


@fail_closed
def turbo_decode(
    sys_llr: Sequence[float],
    par1_llr: Sequence[float],
    par2_llr: Sequence[float],
    interleaver: Sequence[int],
    n_iterations: int = 6,
) -> Tuple[List[int], List[float]]:
    """Decodificacion turbo iterativa (BCJR log-MAP sobre ambos constituyentes).

    ``par2_llr`` esta en el orden entrelazado transmitido. Devuelve
    (bits decididos, LLR total final); L>0 -> bit 0.
    """
    require_finite("turbo_decode", locals())
    n = len(sys_llr)
    if not (len(par1_llr) == n and len(par2_llr) == n):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "LLRs de igual longitud requeridos")
    if sorted(interleaver) != list(range(n)):
        raise SignalsError(SignalsStatus.INVALID, "El interleaver debe ser una permutacion")
    if n_iterations < 1:
        raise SignalsError(SignalsStatus.INVALID, "n_iterations debe ser >= 1")
    sys_interleaved = [float(sys_llr[interleaver[i]]) for i in range(n)]
    extrinsic2_deint = [0.0] * n
    posterior = [float(v) for v in sys_llr]
    for _it in range(n_iterations):
        _post1, ext1 = _bcjr_logmap(sys_llr, par1_llr, extrinsic2_deint)
        prior2 = [ext1[interleaver[i]] for i in range(n)]
        post2, ext2 = _bcjr_logmap(sys_interleaved, par2_llr, prior2)
        extrinsic2_deint = [0.0] * n
        for i in range(n):
            extrinsic2_deint[interleaver[i]] = ext2[i]
        posterior = [0.0] * n
        for i in range(n):
            posterior[interleaver[i]] = post2[i]
    bits = [0 if v >= 0 else 1 for v in posterior]
    return bits, posterior


def llr_bpsk(samples: Sequence[float], noise_var: float) -> List[float]:
    """LLR=log(P0/P1) para BPSK bit0->-1, bit1->+1 en AWGN(sigma2): L=-2y/sigma2."""
    require_finite("llr_bpsk", locals())
    if noise_var <= 0:
        raise SignalsError(SignalsStatus.INVALID, "noise_var debe ser > 0")
    return [-2.0 * float(y) / noise_var for y in samples]


