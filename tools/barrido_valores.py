# SPDX-License-Identifier: MIT
"""Barrido de valores: busca fallos fuera del ejemplo canónico. No modifica ningún laboratorio.

* Física: cada operación con muestra, cambiando cada dato numérico por los factores de
  :data:`FACTORES` (de uno en uno).
* Circuitos: el resolutor sobre RC, RL y RLC serie con R, L y C en varias décadas.

Clases: ``ok``; ``rechazo`` (excepción propia de la app: el motor dice que no puede);
``no_verificado`` (resultado con veredicto negativo); ``autocomprobacion``
(``InvarianteRota``: el motor descarta su propio resultado); ``inesperado`` (excepción de
Python sin traducir); ``no_finito`` (nan o inf en un resultado); ``lento`` (cortado a los
:data:`LIMITE_S` s). Un ``ok`` **no** dice que el valor sea correcto.

Uso (Linux o macOS, por ``SIGALRM``): ``python tools/barrido_valores.py salida.json``
"""

from __future__ import annotations

import collections
import dataclasses
import json
import math
import signal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

FACTORES = (0, -1, 1e-6, 1e-3, 1e3, 1e6)
LIMITE_S = 5


class _Lento(BaseException):
    pass


def _alarma(*_):
    raise _Lento


def _escala(v, f):
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v * f
    if isinstance(v, list):
        return [_escala(x, f) for x in v]
    return v


def _numerico(v) -> bool:
    if isinstance(v, list):
        return any(_numerico(x) for x in v)
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _no_finito(o, prof=0) -> bool:
    if prof > 6:
        return False
    if isinstance(o, float):
        return not math.isfinite(o)
    if isinstance(o, dict):
        return any(_no_finito(x, prof + 1) for x in o.values())
    if isinstance(o, (list, tuple)):
        return any(_no_finito(x, prof + 1) for x in o)
    if dataclasses.is_dataclass(o) and not isinstance(o, type):
        return any(_no_finito(getattr(o, c.name), prof + 1) for c in dataclasses.fields(o))
    return False


def prueba(llamada) -> tuple[str, str]:
    """(clase, detalle) de una llamada al motor."""
    from academic_core.domain.circuits.circuits.invariantes import InvarianteRota

    signal.alarm(LIMITE_S)
    try:
        r = llamada()
        signal.alarm(0)
    except _Lento:
        return "lento", ""
    except InvarianteRota as e:
        return "autocomprobacion", str(e)[:160]
    except Exception as e:
        propia = type(e).__module__.startswith("academic_core")
        return ("rechazo" if propia else "inesperado"), f"{type(e).__name__}: {e}"[:160]
    finally:
        signal.alarm(0)
    if getattr(r, "ok", True) is False:
        return "no_verificado", ""
    if _no_finito(r):
        return "no_finito", ""
    return "ok", ""


def casos_fisica():
    from academic_core.domain.circuits.physics.calculadoras import calcular
    from academic_core.domain.circuits.physics.muestras import MUESTRAS

    for op, muestra in MUESTRAS.items():
        for clave, valor in muestra.items():
            if not _numerico(valor):
                continue
            for f in FACTORES:
                entrada = {**muestra, clave: _escala(valor, f)}
                yield ("fisica", op, f"{clave} x {f:g}",
                       lambda op=op, e=entrada: calcular({"operacion": op, "entrada": e}))


def casos_circuitos():
    from academic_core.domain.circuits.circuits import resolutor as R

    res, bob, con = ("1", "10", "100", "1000", "10000"), ("1u", "1m", "10m", "1"), \
        ("1n", "1u", "1000u")
    redes = [("RC", f"R={r} C={c}", f"V1 in 0 1\nR1 in out {r}\nC1 out 0 {c}\n.end", "C1")
             for r in res for c in con]
    redes += [("RL", f"R={r} L={b}", f"V1 in 0 1\nR1 in out {r}\nL1 out 0 {b}\n.end", "L1")
              for r in res for b in bob]
    redes += [("RLC", f"R={r} L={b} C={c}",
               f"V1 in 0 1\nR1 in a {r}\nL1 a out {b}\nC1 out 0 {c}\n.end", "C1")
              for r in res for b in bob for c in con]
    for tipo, datos, red, x in redes:
        for pide in ("H(in,out)", "EDO(in,out)", f"x({x}, 1m)", "Bode(in,out)"):
            yield ("circuitos", f"{tipo} {pide.split('(')[0]}", datos,
                   lambda red=red, p=pide: R.resolver(red, p))


def main(salida: str) -> int:
    signal.signal(signal.SIGALRM, _alarma)
    cuenta = collections.Counter()
    hallazgos = []
    for generador in (casos_fisica, casos_circuitos):
        for lab, operacion, datos, llamada in generador():
            clase, detalle = prueba(llamada)
            cuenta[lab, clase] += 1
            if clase in ("inesperado", "autocomprobacion", "no_finito", "lento"):
                hallazgos.append({"lab": lab, "operacion": operacion, "datos": datos,
                                  "clase": clase, "detalle": detalle})
    resumen = {f"{lab}.{c}": n for (lab, c), n in sorted(cuenta.items())}
    Path(salida).write_text(json.dumps({"resumen": resumen, "hallazgos": hallazgos},
                                       ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(resumen, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "barrido_valores.json"))
