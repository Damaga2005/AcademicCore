# SPDX-License-Identifier: MIT
"""Ejercicios de cadena de scan, generador (LFSR) y firma (MISR), con las equivocaciones de siempre (UI-11)."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass

from academic_core.application.logic_scan import cycles
from academic_core.application.logic_selftest import full, poly, taps_of
from academic_core.domain.digital.test_consumo_pipe import paso_lfsr
from academic_core.errors import ValidationError

TASKS = (("chain", "Cargar la cadena"), ("time", "Cuántos ciclos"), ("lfsr", "Siguiente del generador"), ("sign", "La firma"))


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    given: tuple[str, ...]
    answer: str
    slips: tuple[tuple[str, str], ...]                      # respuesta equivocada → qué ha pasado
    steps: tuple[str, ...]


def _step(state: int, taps: int, width: int) -> str:
    used = [f"b{i}" for i in range(width - 1, -1, -1) if taps >> i & 1]
    return " ⊕ ".join(used) + " = " + " ⊕ ".join(str(state >> i & 1) for i in range(width - 1, -1, -1) if taps >> i & 1) + f" = {(state & taps).bit_count() & 1}"


def task(kind: str, seed: int) -> Task:
    r = random.Random(f"test-{kind}-{seed}")
    if kind == "chain":
        n = r.randint(4, 6)
        want = "".join(r.choice("01") for _ in range(n))
        while want == want[::-1]:
            want = "".join(r.choice("01") for _ in range(n))
        names = [f"Q{k}" for k in range(n)]
        state, steps = "x" * n, []
        for k, b in enumerate(reversed(want), 1):
            state = b + state[:-1]
            steps.append(f"Ciclo {k}: entra {b}, queda {state}")
        return Task(kind, f"La cadena va de SI a {' → '.join(names)} y sale por SO. ¿Qué bits hay que meter por SI, por orden, para que quede {' '.join(names)} = {want}?", (), want[::-1],
                    ((want, "Al revés: el primero que entra es el que acaba más lejos, en el último biestable."),), (*steps, f"Se mete {want[::-1]}."))
    if kind == "time":
        n, t = r.choice((8, 16, 32, 64, 100, 200)), r.choice((5, 10, 20, 25, 50, 120))
        right = cycles(n, t)
        slips = {t * (2 * n + 1): "Mientras entra una prueba sale el resultado de la anterior: no hay que contar las dos cosas.", t * (n + 1): "Falta sacar el resultado de la última prueba.",
                 t * n + n: "Falta el ciclo de captura de cada prueba.", t * n: "Faltan el ciclo de captura de cada prueba y sacar la última."}
        return Task(kind, f"Un circuito tiene {n} biestables en una sola cadena y se le pasan {t} pruebas. ¿Cuántos ciclos de reloj hacen falta, aprovechando que mientras entra una prueba sale el resultado de la anterior?", (), str(right),
                    tuple((str(k), v) for k, v in slips.items() if k != right), (f"Cada prueba: {n} ciclos para cargarla y 1 para capturar.", f"{t}·({n} + 1) = {t * (n + 1)}.", f"Al final, {n} más para sacar la última: {right}."))
    width = r.choice((4, 5))
    taps = full(width)
    if kind == "lfsr":
        taps = r.choice([taps, *([taps_of("x^4 + x^3 + 1")[0]] if width == 4 else [taps_of("x^5 + x^3 + 1")[0]])])
        start = r.randrange(1, 1 << width)
        states = [start]
        steps = []
        for _ in range(3):
            s = states[-1]
            states.append(paso_lfsr(s, taps, width))
            steps.append(f"{s:0{width}b}: {_step(s, taps, width)}. Entra por la izquierda: {states[-1]:0{width}b}")
        left = start
        for _ in range(3):
            left = (left << 1 | ((left & taps).bit_count() & 1)) & (1 << width) - 1
        slips = {f"{left:0{width}b}": "Eso es desplazando a la izquierda: aquí se desplaza a la derecha.", f"{states[2]:0{width}b}": "Falta un paso.", f"{states[1]:0{width}b}": "Eso es tras un solo paso."}
        return Task(kind, f"Un generador de {width} bits se desplaza a la derecha, y por la izquierda entra el XOR de los bits que marca {poly(taps, width)}: el término xⁱ es el bit i, con el 0 a la derecha. Empieza en {start:0{width}b}. ¿Cuánto vale tras 3 pasos?", (), f"{states[3]:0{width}b}",
                    tuple((k, v) for k, v in slips.items() if k != f"{states[3]:0{width}b}"), tuple(steps))
    words = [r.randrange(1 << width) for _ in range(3)]
    while words[0] == 0 or words[1] == 0:
        words = [r.randrange(1 << width) for _ in range(3)]
    v, plain, steps = 0, 0, []
    for w in words:
        moved = paso_lfsr(v, taps, width)
        steps.append(f"{v:0{width}b} da un paso ({_step(v, taps, width)}): {moved:0{width}b}. Con ⊕ {w:0{width}b} queda {moved ^ w:0{width}b}")
        v, plain = moved ^ w, plain ^ w
    slips = {f"{plain:0{width}b}": "Eso es solo el XOR de las respuestas: antes de cada una, el registro da un paso.", f"{paso_lfsr(v, taps, width):0{width}b}": "Has dado un paso de más al final."}
    right = f"{v:0{width}b}"
    return Task(kind, f"Un registro de firma de {width} bits empieza a 0. En cada ciclo da un paso (a la derecha, y por la izquierda entra el XOR de los bits que marca {poly(taps, width)}) y luego se le hace XOR con la respuesta. ¿Qué firma queda?", (f"Respuestas: {', '.join(f'{w:0{width}b}' for w in words)}",), right,
                tuple((k, w) for k, w in slips.items() if k != right), tuple(steps))


def judge(text: str, t: Task) -> tuple[bool, str]:
    got = re.sub(r"[\s,.]", "", text)
    if t.kind == "time":
        if not got.isdigit():
            raise ValidationError("Escribe un número de ciclos.")
        got = str(int(got))
    elif not re.fullmatch(f"[01]{{{len(t.answer)}}}", got):
        raise ValidationError(f"Van {len(t.answer)} ceros y unos.")
    if got == t.answer:
        return True, "Correcto."
    return False, dict(t.slips).get(got, "No es eso.")


__all__ = ["TASKS", "Task", "judge", "task"]
