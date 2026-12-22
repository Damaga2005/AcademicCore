from __future__ import annotations
from dataclasses import dataclass
from typing import List, Sequence
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.errors import require_finite

def _check_bits(bits: Sequence[int], name: str = "bits") -> List[int]:
    out: List[int] = []
    for b in bits:
        bi = int(b) if not isinstance(b, bool) else int(b)
        if bi != b or bi not in (0, 1):
            raise SignalsError(SignalsStatus.INVALID, f"{name} deben ser 0/1; recibido {b!r}")
        out.append(bi)
    return out


# ---------------------------------------------------------------------------
# Codigo convolucional + Viterbi
# ---------------------------------------------------------------------------

def _parity(reg: Sequence[int], taps: Sequence[int]) -> int:
    return sum(int(r) & int(t) for r, t in zip(reg, taps)) % 2


def convolutional_encode(bits: Sequence[int], generators: Sequence[Sequence[int]], terminate: bool = True) -> List[int]:
    """Codificador convolucional (sin realimentacion) de tasa 1/len(generators).

    ``generators``: lista de tuplas de taps (0/1) de longitud K en orden
    [actual, anterior, ...], p. ej. (7,5) octal -> [(1,1,1),(1,0,1)].
    Con ``terminate`` anade K-1 ceros finales para volver al estado cero.
    Salida entrelazada bit a bit por generador.
    """
    require_finite("convolutional_encode", locals())
    if not generators:
        raise SignalsError(SignalsStatus.EMPTY, "Se necesita al menos un generador")
    K = len(generators[0])
    if K < 2 or any(len(g) != K for g in generators):
        raise SignalsError(SignalsStatus.INVALID, "Todos los generadores deben tener igual longitud K >= 2")
    data = _check_bits(bits)
    if terminate:
        data = data + [0] * (K - 1)
    state = [0] * (K - 1)  # bits anteriores, el mas reciente primero
    out: List[int] = []
    for u in data:
        reg = [u] + state
        for taps in generators:
            out.append(_parity(reg, taps))
        state = reg[: K - 1]
    return out


@dataclass(frozen=True)
class ViterbiResult:
    decoded_bits: List[int]
    path_metric: float
    terminated: bool


def viterbi_decode(received: Sequence[float], generators: Sequence[Sequence[int]], soft: bool = False, terminated: bool = True) -> ViterbiResult:
    """Decodificacion de Viterbi ML del codigo convolucional.

    Duro (``soft=False``): ``received`` son bits 0/1 y la metrica es
    Hamming. Blando: muestras BPSK con bit 1 -> +1 y bit 0 -> -1; la
    metrica de rama es el error cuadratico (equivalente ML en AWGN).
    Con ``terminated`` el decodificador asume estado final cero y
    descarta los K-1 bits de cola.
    """
    require_finite("viterbi_decode", locals())
    if not generators:
        raise SignalsError(SignalsStatus.EMPTY, "Se necesita al menos un generador")
    K = len(generators[0])
    r = len(generators)
    if K < 2 or any(len(g) != K for g in generators):
        raise SignalsError(SignalsStatus.INVALID, "Generadores invalidos")
    if len(received) % r != 0:
        raise SignalsError(SignalsStatus.INVALID, "La longitud recibida debe ser multiplo de la tasa (generadores)")
    steps = len(received) // r
    if steps == 0:
        return ViterbiResult(decoded_bits=[], path_metric=0.0, terminated=terminated)
    if not soft:
        _check_bits(list(received), "received")  # validacion de bits 0/1

        def branch_cost(expected: Sequence[int], segment: Sequence[float]) -> float:
            return float(sum(1 for e, s in zip(expected, segment) if int(e) != int(s)))
    else:

        def branch_cost_soft(expected: Sequence[int], segment: Sequence[float]) -> float:
            return float(sum((float(s) - (1.0 if e else -1.0)) ** 2 for e, s in zip(expected, segment)))

    # Estados: tuplas de los ultimos K-1 bits (reciente primero).
    def all_states():
        for v in range(1 << (K - 1)):
            yield tuple((v >> (K - 2 - i)) & 1 if K > 2 else v & 1 for i in range(K - 1))

    states = list(all_states())
    INF = float("inf")
    metric = {s: (0.0 if s == tuple([0] * (K - 1)) else INF) for s in states}
    history: List[dict] = []
    for step in range(steps):
        segment = received[step * r:(step + 1) * r]
        new_metric: dict = {}
        back: dict = {}
        for state in states:
            for u in (0, 1):
                reg = [u] + list(state)
                expected = [_parity(reg, taps) for taps in generators]
                nxt = tuple(reg[: K - 1])
                if soft:
                    cost = branch_cost_soft(expected, segment)  # type: ignore[operator]
                else:
                    cost = branch_cost(expected, segment)
                val = metric[state] + cost
                if nxt not in new_metric or val < new_metric[nxt]:
                    new_metric[nxt] = val
                    back[nxt] = (state, u)
        history.append(back)
        metric = new_metric
    if terminated:
        final_state = tuple([0] * (K - 1))
        if metric.get(final_state, INF) == INF:
            final_state = min(metric, key=lambda s: metric[s])
    else:
        final_state = min(metric, key=lambda s: metric[s])
    path_metric = float(metric[final_state])
    decoded_rev: List[int] = []
    cur = final_state
    for step in range(steps - 1, -1, -1):
        prev, u = history[step][cur]
        decoded_rev.append(u)
        cur = prev
    decoded = list(reversed(decoded_rev))
    if terminated:
        decoded = decoded[: max(0, len(decoded) - (K - 1))]
    return ViterbiResult(decoded_bits=decoded, path_metric=path_metric, terminated=terminated)


