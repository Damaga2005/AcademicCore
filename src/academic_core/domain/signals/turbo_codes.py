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


_TURBO_STATES, _TURBO_TRANS = _rsc_transitions()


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
    alpha = [{s: (0.0 if s == (0, 0, 0) else NEG) for s in _TURBO_STATES}]
    for t in range(n):
        cur = alpha[-1]
        acc = {s: [] for s in _TURBO_STATES}
        for s in _TURBO_STATES:
            if cur[s] == NEG:
                continue
            for u in (0, 1):
                p_par, ns = _TURBO_TRANS[(s, u)]
                gamma = 0.5 * (sys_llr[t] if u == 0 else -sys_llr[t])
                gamma += 0.5 * (par_llr[t] if p_par == 0 else -par_llr[t])
                gamma += 0.5 * (prior_llr[t] if u == 0 else -prior_llr[t])
                acc[ns].append(cur[s] + gamma)
        alpha.append({s: (_logsumexp(vals) if vals else NEG) for s, vals in acc.items()})
    beta_next = {s: 0.0 for s in _TURBO_STATES}
    posterior_rev: List[float] = []
    for t in range(n - 1, -1, -1):
        terms0: List[float] = []
        terms1: List[float] = []
        acc_beta = {s: [] for s in _TURBO_STATES}
        for s in _TURBO_STATES:
            if alpha[t][s] == NEG:
                continue
            for u in (0, 1):
                p_par, ns = _TURBO_TRANS[(s, u)]
                gamma = 0.5 * (sys_llr[t] if u == 0 else -sys_llr[t])
                gamma += 0.5 * (par_llr[t] if p_par == 0 else -par_llr[t])
                gamma += 0.5 * (prior_llr[t] if u == 0 else -prior_llr[t])
                val = alpha[t][s] + gamma + beta_next[ns]
                (terms0 if u == 0 else terms1).append(val)
                acc_beta[s].append(gamma + beta_next[ns])
        posterior_rev.append(_logsumexp(terms0) - _logsumexp(terms1))
        beta_next = {s: (_logsumexp(vals) if vals else NEG) for s, vals in acc_beta.items()}
    posterior = list(reversed(posterior_rev))
    extrinsic = [posterior[t] - prior_llr[t] - sys_llr[t] for t in range(n)]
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


