# SPDX-License-Identifier: MIT
"""CI-13 ola 4: pregunta ``funcion-transferencia`` por polos, ceros y ganancia.

La referencia es ``H(s) = K · Π(s − zᵢ) / Π(s − pⱼ)`` (forma **mónica**, en
rad/s). El ejercicio pide las partes que declara (``polos``, ``ceros``,
``ganancia``); una parte declarada vacía (``"ceros": []``) pregunta «no hay» y
una no declarada no se pregunta. Cada parte puntúa por separado (40/30/30 %,
renormalizado entre las preguntadas).

- Polos y ceros se comparan **como conjuntos** (sin orden) con tolerancia
  relativa a cada raíz de la referencia: ``|dado − esperado| ≤ tol·|esperado|``
  en ``Fraction`` (se comparan cuadrados, sin raíz), buscando el emparejamiento
  entre todos los posibles (hasta 6 raíces; más, el ejercicio se rehúsa). Un
  cero o polo en el origen exige exactitud, porque la tolerancia es relativa.
- Si polos **y** ceros se preguntan y el emparejamiento falla, se reintenta
  tras **cancelar** los pares polo-cero coincidentes (los del alumno dentro de
  la tolerancia; los de la referencia, solo si son idénticos): una H con un
  polo y un cero cancelados es la misma función.
- La referencia debe tener coeficientes reales: sus raíces complejas vienen en
  pares conjugados (si no, el ejercicio se rehúsa).

Formato de la respuesta: ``polos = -1k, -2k±j3k; ceros = 0; K = 2``. Raíces
reales (``-1k``), complejas (``-1k+j2k``, ``-1k-2kj``, ``j500``), pares
(``-1k ± j2k``), lista vacía (``ceros = ninguno``). Con coma decimal dentro de
una lista se rehúsa (la coma separa raíces; usa punto).

No se comprueba: respuesta en frecuencia con una H dada como cociente de
polinomios (para eso está ``expresion``) ni forma de Bode normalizada
(ganancia en continua).
"""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.exercises.respuesta import RespuestaIlegible, lee
from academic_core.domain.circuits.exercises.tipos import Resultado, _Invalido, _sobran
from academic_core.domain.circuits.exercises.tolerancias import (
    ToleranciaInvalida, lee_tolerancia,
)

MAX_RAICES = 6
PESOS = {"polos": Fraction(4, 10), "ceros": Fraction(3, 10), "ganancia": Fraction(3, 10)}

_NUM = r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?[pnuµkMG]?"
_SECCION = re.compile(r"(?i)(?<![A-Za-z])(polos?|ceros?|ganancia|k)\s*[=:]")
_COMPLEJO = re.compile(rf"^(?P<re>[+-]?{_NUM})?(?P<im>[+-]?(?:j(?:{_NUM})?|{_NUM}j))$")
_NINGUNO = {"ninguno", "ninguna", "no hay", "vacio", "vacío", "-", "—", "∅"}
_CLAVE_DE = {"polo": "polos", "polos": "polos", "cero": "ceros", "ceros": "ceros",
             "ganancia": "ganancia", "k": "ganancia"}

Raiz = tuple   # (re: Fraction, im: Fraction)


def _parte(txt: str) -> Fraction:
    """Un número real de la respuesta (prefijo y notación científica; sin unidad)."""
    r = lee(txt)
    if r.unidad is not None or r.especial is not None:
        raise RespuestaIlegible(f"unidad en {txt!r}: las raíces van en rad/s, sin unidad")
    return Fraction(r.valor)


def _imaginaria(tok: str) -> Fraction:
    """``j3k``, ``-j2``, ``3kj``, ``j`` → su valor con signo."""
    signo = -1 if tok.startswith("-") else 1
    t = tok.lstrip("+-")
    mag = t.replace("j", "")
    return signo * (_parte(mag) if mag else Fraction(1))


def lee_raices(texto: str) -> list:
    """Raíces de ``«-1k, -2k±j3k»``; lo ilegible o ambiguo se rehúsa."""
    t = texto.strip().replace("−", "-").replace(" ", "")
    if "hz" in t.lower():
        raise RespuestaIlegible("las raíces van en rad/s, no en Hz")
    t = re.sub(r"(?i)rad/s|1/s|s\^?-1", "", t).replace("i", "j").replace("J", "j")
    if not t or t.lower() in _NINGUNO or texto.strip().lower() in _NINGUNO:
        return []
    if re.search(r"\d,\d", t):
        raise RespuestaIlegible("coma entre dígitos: la coma separa raíces; usa punto decimal")
    out = []
    for el in re.split(r"[;,]", t):
        if not el:
            raise RespuestaIlegible("raíz vacía en la lista")
        if "±" in el or "+-" in el:
            izq, _, der = el.replace("+-", "±").partition("±")
            re_ = _parte(izq) if izq else Fraction(0)
            if not re.fullmatch(rf"j(?:{_NUM})?|{_NUM}j", der):
                raise RespuestaIlegible(f"parte imaginaria ilegible en {el!r}")
            im = abs(_imaginaria(der))
            out.extend([(re_, im), (re_, -im)])
            continue
        m = _COMPLEJO.match(el)
        if m and "j" in el:
            re_ = _parte(m.group("re")) if m.group("re") else Fraction(0)
            out.append((re_, _imaginaria(m.group("im"))))
        elif "j" in el:
            raise RespuestaIlegible(f"número complejo ilegible {el!r}")
        else:
            out.append((_parte(el), Fraction(0)))
    return out


def lee_secciones(texto) -> dict:
    """``{"polos": [...]|None, "ceros": ..., "ganancia": Fraction|None}``."""
    if not isinstance(texto, str) or not texto.strip():
        raise RespuestaIlegible("respuesta vacía")
    if len(texto) > 400:
        raise RespuestaIlegible("respuesta demasiado larga")
    trozos = _SECCION.split(texto)
    if trozos[0].strip(" ;\n"):
        raise RespuestaIlegible("la respuesta debe empezar con «polos =», «ceros =» o «K =»")
    out: dict = {}
    for clave, cuerpo in zip(trozos[1::2], trozos[2::2]):
        k = _CLAVE_DE[clave.lower()]
        if k in out:
            raise RespuestaIlegible(f"«{k}» aparece dos veces")
        cuerpo = cuerpo.strip(" ;\n")
        if k == "ganancia":
            if not cuerpo:
                raise RespuestaIlegible("falta el valor de K")
            out[k] = _parte(cuerpo)
        else:
            out[k] = lee_raices(cuerpo) if cuerpo else []
    if not out:
        raise RespuestaIlegible("no hay ninguna parte reconocible")
    return out


def lee_secciones_gen(texto, claves: dict) -> dict:
    """«clave = cuerpo; clave = cuerpo» → ``{canónica: cuerpo}``. ``claves``:
    canónica → alias admitidos. Rehúsa texto previo, claves repetidas y vacío."""
    if not isinstance(texto, str) or not texto.strip():
        raise RespuestaIlegible("respuesta vacía")
    if len(texto) > 400:
        raise RespuestaIlegible("respuesta demasiado larga")
    de = {a.lower(): c for c, al in claves.items() for a in al}
    alt = "|".join(sorted(map(re.escape, de), key=len, reverse=True))
    trozos = re.split(rf"(?i)(?<![A-Za-z])({alt})\s*[=:]", texto)
    if trozos[0].strip(" ;\n"):
        raise RespuestaIlegible("la respuesta debe empezar con «clave =»")
    out: dict = {}
    for clave, cuerpo in zip(trozos[1::2], trozos[2::2]):
        k = de[clave.lower()]
        if k in out:
            raise RespuestaIlegible(f"«{k}» aparece dos veces")
        out[k] = cuerpo.strip(" ;\n")
    if not out:
        raise RespuestaIlegible("no hay ninguna parte reconocible")
    return out


def _cerca(a: Raiz, e: Raiz, tol: Fraction) -> bool:
    dr, di = a[0] - e[0], a[1] - e[1]
    return dr * dr + di * di <= tol * tol * (e[0] * e[0] + e[1] * e[1])


def empareja(dadas: list, esperadas: list, tol: Fraction) -> bool:
    """¿Hay una biyección dadas → esperadas con todos los pares dentro de ``tol``?
    Exhaustivo (≤ ``MAX_RAICES``)."""
    if len(dadas) != len(esperadas):
        return False
    return any(all(_cerca(a, e, tol) for a, e in zip(p, esperadas))
               for p in itertools.permutations(dadas))


def cancela(polos: list, ceros: list, tol: Fraction) -> tuple:
    """Quita los pares polo-cero que coinciden (``tol`` relativa al polo)."""
    polos, ceros = list(polos), list(ceros)
    for z in list(ceros):
        for p in polos:
            if _cerca(z, p, tol):
                ceros.remove(z)
                polos.remove(p)
                break
    return polos, ceros


def _fmt(x: Fraction) -> str:
    return f"{Decimal(x.numerator) / Decimal(x.denominator):.6g}"


def _fmt_raiz(r: Raiz) -> str:
    if r[1] == 0:
        return _fmt(r[0])
    return f"{_fmt(r[0])}{'+' if r[1] > 0 else '-'}j{_fmt(abs(r[1]))}"


def _conjugadas(raices: list) -> bool:
    resto = list(raices)
    for r in raices:
        if r in resto:
            resto.remove(r)
            c = (r[0], -r[1])
            if r[1] != 0:
                if c not in resto:
                    return False
                resto.remove(c)
    return not resto


@dataclass(frozen=True)
class ObjetivoTransferencia:
    id: str
    puntos: Decimal
    pista: str
    polos: tuple | None
    ceros: tuple | None
    ganancia: Fraction | None
    tol: Fraction
    tol_k: Fraction
    tipo: str = "funcion-transferencia"

    def _esperado(self) -> str:
        partes = []
        if self.polos is not None:
            partes.append("polos = " + (", ".join(_fmt_raiz(r) for r in self.polos) or "ninguno"))
        if self.ceros is not None:
            partes.append("ceros = " + (", ".join(_fmt_raiz(r) for r in self.ceros) or "ninguno"))
        if self.ganancia is not None:
            partes.append(f"K = {_fmt(self.ganancia)}")
        return "; ".join(partes)

    def corrige(self, texto, _env) -> Resultado:
        esp = self._esperado()
        try:
            dado = lee_secciones(texto)
        except (RespuestaIlegible, ValueError) as e:
            return Resultado("ilegible", Fraction(0), (str(e),), esp)
        if len(dado.get("polos") or []) > MAX_RAICES or len(dado.get("ceros") or []) > MAX_RAICES:
            return Resultado("ilegible", Fraction(0),
                             (f"más de {MAX_RAICES} raíces: no se comprueba",), esp)
        notas = []
        for k in ("polos", "ceros", "ganancia"):
            if k in dado and getattr(self, k) is None:
                notas.append(f"«{k}» no se pedía: se ignora")
        ok = {}
        if self.polos is not None:
            ok["polos"] = "polos" in dado and empareja(dado["polos"], list(self.polos), self.tol)
            if "polos" not in dado:
                notas.append("sin respuesta en polos")
            elif not ok["polos"]:
                notas.append(f"polos: no coinciden ({len(dado['polos'])} dados, "
                             f"{len(self.polos)} esperados)")
        if self.ceros is not None:
            ok["ceros"] = "ceros" in dado and empareja(dado["ceros"], list(self.ceros), self.tol)
            if "ceros" not in dado:
                notas.append("sin respuesta en ceros")
            elif not ok["ceros"]:
                notas.append(f"ceros: no coinciden ({len(dado['ceros'])} dados, "
                             f"{len(self.ceros)} esperados)")
        if (self.polos is not None and self.ceros is not None and "polos" in dado
                and "ceros" in dado and not (ok["polos"] and ok["ceros"])):
            rp, rz = cancela(self.polos, self.ceros, Fraction(0))
            dp, dz = cancela(dado["polos"], dado["ceros"], self.tol)
            if (len(dp), len(dz)) != (len(dado["polos"]), len(dado["ceros"])) or \
                    (len(rp), len(rz)) != (len(self.polos), len(self.ceros)):
                if empareja(dp, rp, self.tol) and empareja(dz, rz, self.tol):
                    ok["polos"] = ok["ceros"] = True
                    notas.append("polos y ceros coinciden tras cancelar los pares polo-cero")
        if self.ganancia is not None:
            if "ganancia" not in dado:
                ok["ganancia"] = False
                notas.append("sin respuesta en K")
            else:
                d = dado["ganancia"] - self.ganancia
                ok["ganancia"] = (d * d <= self.tol_k * self.tol_k * self.ganancia * self.ganancia)
                if not ok["ganancia"]:
                    notas.append(f"K = {_fmt(dado['ganancia'])} fuera de tolerancia")
        total = sum(PESOS[k] for k in ok)
        frac = sum((PESOS[k] for k, v in ok.items() if v), Fraction(0)) / total
        estado = "correcto" if frac == 1 else "incorrecto" if frac == 0 else "parcial"
        return Resultado(estado, frac, tuple(notas), esp)


def _lee_lista(v, nombre: str, donde: str) -> tuple:
    if not isinstance(v, list):
        raise _Invalido(f"{donde}: {nombre} debe ser una lista")
    try:
        raices = [r for el in v for r in lee_raices(str(el))] if v else []
    except (RespuestaIlegible, ValueError) as e:
        raise _Invalido(f"{donde}: {nombre}: {e}") from None
    if len(raices) > MAX_RAICES:
        raise _Invalido(f"{donde}: {nombre}: más de {MAX_RAICES} raíces")
    if not _conjugadas(raices):
        raise _Invalido(f"{donde}: {nombre}: las raíces complejas deben venir en pares conjugados")
    return tuple(raices)


def _tol(o: dict, clave: str, tipo: str, donde: str) -> Fraction:
    try:
        t = lee_tolerancia(o.get(clave, ""), tipo)
    except ToleranciaInvalida as e:
        raise _Invalido(f"{donde}: {e}") from None
    if t.relativa is None:
        raise _Invalido(f"{donde}: {clave} debe ser relativa (en %)")
    return Fraction(t.relativa)


def carga(o: dict, base: dict, donde: str) -> ObjetivoTransferencia:
    _sobran(o, {"id", "tipo", "puntos", "pista", "polos", "ceros", "ganancia", "tol", "tol_k"},
            donde)
    polos = _lee_lista(o["polos"], "polos", donde) if "polos" in o else None
    ceros = _lee_lista(o["ceros"], "ceros", donde) if "ceros" in o else None
    ganancia = None
    if "ganancia" in o:
        try:
            ganancia = _parte(str(o["ganancia"]))
        except RespuestaIlegible as e:
            raise _Invalido(f"{donde}: ganancia: {e}") from None
        if ganancia == 0:
            raise _Invalido(f"{donde}: ganancia nula (la tolerancia es relativa)")
    if polos is None and ceros is None and ganancia is None:
        raise _Invalido(f"{donde}: hay que pedir polos, ceros o ganancia")
    return ObjetivoTransferencia(base["id"], base["puntos"], base["pista"], polos, ceros,
                                 ganancia, _tol(o, "tol", "quiebro", donde),
                                 _tol(o, "tol_k", "dc", donde))
