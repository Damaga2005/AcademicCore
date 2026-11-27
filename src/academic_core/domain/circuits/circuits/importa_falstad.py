# SPDX-License-Identifier: MIT
"""Ola 49 (§18.2, «Falstad/CircuitJS — importar (opcional, después)», D12): un
circuito de CircuitJS en su **formato de texto** («Export As Text»: líneas
``tipo x1 y1 x2 y2 flags parámetros…``) como ``Circuit``.

Importar **nunca ejecuta nada**: se lee el texto (§19). Las reglas salen de leer el
código de CircuitJS (``pfalstad/circuitjs1``, carpeta ``ts/``, commit
``8ac55f22``: ``CircuitLoader.readCircuitText``, ``SimulationManager``, y cada
``…Elm.ts``); no se ha podido ejecutar CircuitJS aquí para contrastar (véase el
gate):

* **Separadores**: blancos y ``+`` (el ``StringTokenizer`` de CircuitJS los trata
  igual).
* **Elementos**: ``w`` cable; ``r`` resistencia (``R``); ``c`` condensador
  (``C``, tensión inicial e ``initialVoltage`` ignoradas con aviso; con
  resistencia serie, bandera 4, se rehúsa); ``l`` bobina (``L``; corriente
  inicial ignorada con aviso; con saturación, ``isat ≠ 0``, se rehúsa); ``v`` fuente de
  tensión **continua** (forma 0: ``V = maxVoltage + bias``; las demás formas se
  rehúsan); ``R`` raíl continuo (fuente de tensión del nodo a tierra); ``i``
  fuente de corriente; ``d`` diodo; ``g`` tierra; ``207`` etiqueta de nodo.
  ``O`` (salida) y ``p`` (sonda) son medidores sin efecto en el circuito: se
  ignoran con aviso. ``$`` (opciones), ``o`` (osciloscopios), ``h`` (pista),
  ``x`` (texto), ``b`` (recuadro), ``%``, ``?`` y ``B`` no son circuito.
* **Terminales** (``nodes[0]`` es ``(x1, y1)``, ``nodes[1]`` es ``(x2, y2)``):
  fuente de tensión con el **+ en (x2, y2)** (``stampVoltageSource(n0, n1, v)``
  impone ``V(n1) − V(n0) = v``); fuente de corriente que **entrega** la corriente
  por (x2, y2) (``stampCurrentSource`` suma ``+i`` en ``n1``); diodo con el
  ánodo en (x1, y1); raíl, tierra y etiqueta con su único terminal en (x1, y1).
* **Conexiones** (``calculateWireClosure``): se unen los puntos que
  **coinciden** (clave por coordenadas); un terminal en mitad de un cable **no**
  se une (CircuitJS parte el cable solo al dibujar en el editor). Todas las
  tierras son una red; las etiquetas con el mismo texto, también.
* **Sin tierra**: como CircuitJS, si no hay ``g`` ni raíl, el primer terminal
  de la primera fuente de tensión es tierra (con aviso).
* Los valores son números de ``parseFloat`` (``1000.0``, ``1.0E-5``): se leen como
  ``Decimal`` exacto del texto.

Se **rehúsa** (falla cerrado, ``EntradaInvalida``; con ``parcial=True`` se deja
fuera y se dice) todo lo demás: transistores, interruptores, amplificadores
operacionales, lógica, subcircuitos (``.``), modelos (``!``, ``32``, ``34``),
fuentes no continuas, ``172`` (raíl variable), etiquetas de bus, y el formato XML
de las versiones nuevas. Los ajustes deslizantes (``38``) cambian valores en la
simulación: con uno, se rehúsa.

Los diodos de CircuitJS tienen su modelo (caída a 1 A, ``fwdrop``, o un nombre). Sin
nombre (``fwdrop`` dado o el de por defecto) y con el nombre ``default``, se importa el
modelo de CircuitJS: Is de ``fwdrop``, N = 2 y su Vt = 0,025865 V (contrastado con
CircuitJS ejecutado, CI-15). Con otro nombre (``1N4148``…) el modelo no viene en el
texto: se ponen los **parámetros por defecto del editor** y se dice; ese punto de
trabajo no es el de CircuitJS.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

#: tipo de CircuitJS → (tipo del motor, unidad, pines en orden (x1,y1), (x2,y2))
DOS_TERMINALES = {
    "r": ("R", "ohm", ("1", "2")),
    "c": ("C", "F", ("1", "2")),
    "l": ("L", "H", ("1", "2")),
    "v": ("V", "V", ("-", "+")),
    "i": ("I", "A", ("-", "+")),
    "d": ("D", None, ("A", "K")),
    "z": ("D", None, ("A", "K")),          # zéner
    "162": ("D", None, ("A", "K")),        # LED
}
NO_CIRCUITO = {"$", "o", "h", "x", "b", "%", "?", "B"}
MEDIDORES = {"O": "salida", "p": "sonda"}
FLAG_RESISTENCIA_C = 4
FLAG_ESCAPE_ETIQUETA = 4
WF_DC = 0

#: el diodo de CircuitJS (``DiodeModel.ts``, commit 8ac55f22 del corpus): Vt fija, la caída a 1 A
#: por defecto y el Is del modelo «default» (N = 2, Rs = 0); su gmin se compensa en la fuente de
#: Norton (``Diode.doStep``): no cambia el punto de trabajo
VT_CJS = 0.025865
FWDROP_CJS = 0.805904783
IS_DEFAULT_CJS = 1.7143528192808883e-7


#: LED sin modelo: la caída a 1 A con la que CircuitJS crea su modelo (``LEDElm.ts``)
FWDROP_LED_CJS = 2.1024259
#: modelos con nombre que CircuitJS trae de serie (``DiodeModel.createModelMap``): (Is, Rs, N, BV)
#: (todos, también los internos, copiados del commit 8ac55f22 del corpus); un texto puede redefinirlos
#: o añadir otros con líneas ``34 nombre flags Is Rs N BV [If]`` (``DiodeModel.undump``)
MODELOS_CJS = {
    "spice-default": (1e-14, 0.0, 1.0, 0.0), "default": (IS_DEFAULT_CJS, 0.0, 2.0, 0.0),
    "default-zener": (IS_DEFAULT_CJS, 0.0, 2.0, 5.6), "old-default-led": (2.2349907006671927e-18, 0.0, 2.0, 0.0),
    "default-led": (93.2e-12, 0.042, 3.73, 0.0), "default-optocoupler-led": (1.714e-7, 0.0, 4.077, 0.0),
    "1N5711": (315e-9, 2.8, 2.03, 70.0), "1N5712": (680e-12, 12.0, 1.003, 20.0),
    "BAT85": (2.076e-7, 2.326, 1.023, 33.0), "1N34": (200e-12, 84e-3, 2.19, 60.0),
    "1N4004": (18.8e-9, 28.6e-3, 2.0, 400.0), "1N4148": (4.352e-9, 0.6458, 1.906, 75.0),
    "x2n2646-emitter": (2.13e-11, 0.0, 1.8, 0.0), "~tl431ed-d_ed": (1e-14, 5.0, 1.0, 0.0),
    "~lm317-dz": (1e-14, 0.0, 1.0, 6.3),
}


def _diodo_circuitjs(i_s: float, n_e: float = 2.0, bv: float = 0.0, rs: float = 0.0) -> dict:
    """Los parámetros del diodo del motor que hacen lo que ``Diode.ts`` de CircuitJS. Con ``bv`` > 0,
    el zéner: CircuitJS resta ``Is·exp((−Vd − zoffset)/Vt)`` en inversa, con ``zoffset`` tal que a
    −BV pasan 5 mA; el ZENER del motor, con Iz = Is, Vz = zoffset y nz = 1, es lo mismo salvo un
    término de ``Is·exp(−zoffset/Vt)`` (< 1e-90 A). ``rs`` > 0 va como resistencia propia (``_rs``)."""
    from academic_core.domain.circuits.units import Quantity, parse_unit

    def q(x, u):
        return Quantity(Decimal(repr(x)), parse_unit(u))
    out = {"Is": q(i_s, "A"), "n": q(n_e, "1"), "Vt": q(VT_CJS, "V")}
    if bv > 0:
        zoffset = bv - VT_CJS * math.log(0.005 / i_s - 1)
        out.update({"kind": "ZENER", "Vz": q(zoffset, "V"), "nz": q(1.0, "1"), "Iz": q(i_s, "A")})
    if rs > 0:
        out["_rs"] = q(rs, "ohm")
    return out


def _tokens(linea: str) -> list:
    return [t for t in re.split(r"[ +\t\n\r\f]+", linea) if t]


def _unescape(s: str) -> str:
    """``CustomLogicModel.unescape`` de CircuitJS."""
    if s == "\\0":
        return ""
    out, i = [], 0
    tabla = {"n": "\n", "r": "\r", "s": " ", "p": "+", "q": "=", "h": "#", "a": "&"}
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s):
            out.append(tabla.get(s[i + 1], s[i + 1]))
            i += 2
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def _numero(t: str, que: str) -> Decimal:
    try:
        d = Decimal(t)
    except InvalidOperation as exc:
        raise EntradaInvalida(f"{que}: «{t}» no es un número") from exc
    if not d.is_finite():
        raise EntradaInvalida(f"{que}: «{t}» no es finito")
    return d


@dataclass(frozen=True)
class ImportacionFalstad:
    circuito: Circuit
    avisos: tuple
    redes_por_elemento: dict     # (número de línea, terminal 0/1) → red


class _Uniones:
    def __init__(self):
        self.padre: dict = {}

    def busca(self, x):
        self.padre.setdefault(x, x)
        while self.padre[x] != x:
            self.padre[x] = self.padre[self.padre[x]]
            x = self.padre[x]
        return x

    def une(self, a, b):
        ra, rb = self.busca(a), self.busca(b)
        if ra != rb:
            self.padre[ra] = rb


def _sobre_interior(p, a, b) -> bool:
    (px, py), (ax, ay), (bx, by) = p, a, b
    if p in (a, b) or (bx - ax) * (py - ay) - (by - ay) * (px - ax) != 0:
        return False
    return min(ax, bx) <= px <= max(ax, bx) and min(ay, by) <= py <= max(ay, by)


def importa_falstad(texto, nombre: str = "falstad", *,
                    parcial: bool = False) -> ImportacionFalstad:
    if isinstance(texto, bytes):
        try:
            texto = texto.decode("utf-8")
        except UnicodeDecodeError:
            texto = texto.decode("latin-1")
    if texto.lstrip().startswith("<"):
        raise EntradaInvalida("formato XML de CircuitJS: solo se importa el formato de texto "
                              "(«Export As Text»)")
    problemas, avisos, formato = [], [], []
    cables, tierras, etiquetas, piezas, raices = [], [], [], [], []
    medidores, ignorados = [], []
    modelos_texto = {}           # «34 nombre flags Is Rs N BV [If]»: modelos de diodo del propio texto
    for n, linea in enumerate(texto.replace("\r\n", "\n").replace("\r", "\n").split("\n"), 1):
        t = _tokens(linea)
        if t and t[0] == "34":
            try:
                modelos_texto[_unescape(t[1])] = tuple(float(_numero(x, f"línea {n}")) for x in t[3:7])
                if len(t) < 7:
                    raise IndexError
            except (IndexError, ValueError, EntradaInvalida):
                formato.append(f"línea {n}: modelo de diodo (34) mal formado")
    for n, linea in enumerate(texto.replace("\r\n", "\n").replace("\r", "\n").split("\n"), 1):
        t = _tokens(linea)
        if not t:
            continue
        tipo = t[0]
        if tipo in NO_CIRCUITO:
            continue
        if tipo == "38":
            problemas.append(f"línea {n}: ajuste deslizante (38): cambia valores al simular")
            continue
        if tipo == "34":                          # modelo de diodo: ya leído en la primera pasada
            continue
        if tipo[:1] in (".", "!") or tipo == "32":
            problemas.append(f"línea {n}: modelo o subcircuito («{tipo}») no se importa")
            continue
        try:
            x1, y1, x2, y2, flags = (int(v) for v in t[1:6])
        except (ValueError, IndexError):
            formato.append(f"línea {n}: «{tipo}» sin x1 y1 x2 y2 flags enteros")
            continue
        p1, p2, resto = (x1, y1), (x2, y2), t[6:]
        if tipo == "w":
            cables.append((p1, p2))
        elif tipo == "g":
            tierras.append((n, p1))
        elif tipo == "207":
            if not resto:
                formato.append(f"línea {n}: etiqueta sin texto")
                continue
            txt = _unescape(resto[0]) if flags & FLAG_ESCAPE_ETIQUETA else " ".join(resto)
            etiquetas.append((n, p1, txt))
        elif tipo in MEDIDORES:
            medidores.append(f"{MEDIDORES[tipo]} (línea {n})")
        elif tipo == "R":
            try:
                wf = int(resto[0])
                v = _numero(resto[2], f"línea {n}") + _numero(resto[3], f"línea {n}")
            except (ValueError, IndexError):
                formato.append(f"línea {n}: raíl sin forma, frecuencia, amplitud y nivel")
                continue
            except EntradaInvalida as exc:
                problemas.append(str(exc))
                continue
            if wf != WF_DC:
                problemas.append(f"línea {n}: raíl con forma de onda {wf} (solo continua, 0)")
                continue
            raices.append((n, p1, v))
        elif tipo in DOS_TERMINALES:
            motor, unidad, pines = DOS_TERMINALES[tipo]
            try:
                if tipo == "v":
                    wf = int(resto[0])
                    if wf != WF_DC:
                        problemas.append(f"línea {n}: fuente con forma de onda {wf} "
                                         "(solo continua, 0)")
                        continue
                    valor = _numero(resto[2], f"línea {n}") + _numero(resto[3], f"línea {n}")
                elif tipo in ("d", "z", "162"):
                    valor, k = None, 0
                    if flags & 2:                 # modelo con nombre
                        nombre_m = _unescape(resto[0]) if resto else ""
                        k = 1
                        modelo = modelos_texto.get(nombre_m, MODELOS_CJS.get(nombre_m))
                        if modelo is None:
                            ignorados.append(f"diodo de la línea {n} (modelo de CircuitJS «{nombre_m}»)")
                    else:                 # modelo de «fwdrop» (caída a 1 A), N = 2, como CircuitJS
                        fwdrop = FWDROP_LED_CJS if tipo == "162" else FWDROP_CJS
                        if flags & 1 and resto:
                            fwdrop, k = float(_numero(resto[0], f"línea {n}")), 1
                        modelo = (1 / (math.exp(fwdrop / (2 * VT_CJS)) - 1), 0.0, 2.0, 0.0)
                    if modelo is not None:
                        i_s, rs, n_e, bv = modelo
                        if tipo == "z" and not flags & 2:         # la tensión de zéner, tras el modelo
                            bv = float(_numero(resto[k], f"línea {n}"))
                        valor = _diodo_circuitjs(i_s, n_e, bv, rs)
                else:
                    valor = _numero(resto[0], f"línea {n}")
                    if tipo == "c":
                        if flags & FLAG_RESISTENCIA_C:
                            problemas.append(f"línea {n}: condensador con resistencia serie "
                                             "(bandera 4) no se importa")
                            continue
                        if len(resto) > 1 and _numero(resto[1], f"línea {n}") != 0:
                            avisos.append(f"línea {n}: tensión inicial del condensador ignorada")
                    if tipo == "l":
                        if len(resto) > 3 and _numero(resto[3], f"línea {n}") != 0:
                            problemas.append(f"línea {n}: bobina con saturación (isat = "
                                             f"{resto[3]}) no se importa: el motor es lineal")
                            continue
                        if any(_numero(x, f"línea {n}") != 0 for x in resto[1:3]):
                            avisos.append(f"línea {n}: corriente inicial de la bobina ignorada")
            except IndexError:
                formato.append(f"línea {n}: «{tipo}» con parámetros de menos")
                continue
            except (ValueError, EntradaInvalida) as exc:
                problemas.append(f"línea {n}: {exc}")
                continue
            if motor in ("R", "C", "L") and valor <= 0:
                problemas.append(f"línea {n}: un {motor} tiene que ser > 0 ({valor})")
                continue
            piezas.append((n, motor, unidad, pines, (p1, p2), valor))
        else:
            problemas.append(f"línea {n}: el elemento «{tipo}» no se importa (solo w, r, c, l, "
                             "v y R continuas, i, d, g y 207)")
    if formato:
        raise EntradaInvalida("no se importa (falla cerrado): " + "; ".join(formato))

    puntos = [p for a, b in cables for p in (a, b)] + [p for _n, p in tierras] + \
        [p for _n, p, _t in etiquetas] + [p for _n, p, _v in raices] + \
        [p for *_x, ps, _v in piezas for p in ps]
    interiores = sorted({p for p in puntos for a, b in cables if _sobre_interior(p, a, b)})
    if interiores:
        avisos.append("terminales en mitad de un cable que **no** se unen a él (como en CircuitJS, "
                      "que solo une puntos que coinciden): "
                      + ", ".join(f"({x}, {y})" for x, y in interiores[:6])
                      + ("…" if len(interiores) > 6 else ""))

    u = _Uniones()
    for a, b in cables:
        u.une(a, b)
    TIERRA = ("tierra",)
    for _n, p in tierras:
        u.une(p, TIERRA)
    for _n, p, _v in raices:
        u.busca(p)
    if raices:
        u.busca(TIERRA)
    por_texto: dict = {}
    for _n, p, txt in etiquetas:
        por_texto.setdefault(txt, []).append(p)
    for ps in por_texto.values():
        for p in ps[1:]:
            u.une(ps[0], p)
    if not tierras and not raices:
        primera = next((x for x in piezas if x[1] == "V"), None)
        if primera is not None:
            u.une(primera[4][0], TIERRA)
            avisos.append(f"sin tierra: el terminal − de la fuente de la línea {primera[0]} se toma "
                          "como tierra (como hace CircuitJS)")
        else:
            avisos.append("sin tierra ni fuente de tensión: el circuito no tiene nodo 0")
    nombre_de = {u.busca(TIERRA): "0"} if TIERRA in u.padre else {}
    choques = []
    for txt, ps in sorted(por_texto.items()):
        r = u.busca(ps[0])
        if r in nombre_de:               # la etiqueta cae en tierra o en otra ya nombrada
            continue
        limpio = re.sub(r"\W+", "_", txt).strip("_") or "etiqueta"
        base, k = limpio, 2
        while limpio in nombre_de.values():
            limpio, k = f"{base}_{k}", k + 1
        if limpio != base:
            choques.append(f"«{txt}» → {limpio}")
        nombre_de[r] = limpio
    if choques:
        avisos.append("etiquetas que, limpias, chocaban con otra red: " + ", ".join(choques))
    usados = set(nombre_de.values())
    contador = [0]

    def red_de(p) -> str:
        r = u.busca(p)
        if r not in nombre_de:
            contador[0] += 1
            while f"n{contador[0]}" in usados:
                contador[0] += 1
            nombre_de[r] = f"n{contador[0]}"
            usados.add(nombre_de[r])
        return nombre_de[r]

    from academic_core.domain.circuits.circuits.importa_kicad import _parametros
    from academic_core.domain.circuits.units import Quantity, parse_unit
    circuito = Circuit(nombre)
    redes: dict = {}
    cuenta: dict = {}

    def ref_nueva(tipo: str) -> str:
        cuenta[tipo] = cuenta.get(tipo, 0) + 1
        return f"{tipo}{cuenta[tipo]}"

    for n, motor, unidad, pines, ps, valor in piezas:
        nets = {pin: red_de(p) for pin, p in zip(pines, ps)}
        for k, p in enumerate(ps):
            redes[(n, k)] = nets[pines[k]]
        q = Quantity(valor, parse_unit(unidad)) if unidad else None
        params = dict(valor or _parametros("D", "")) if motor == "D" else {}
        rs = params.pop("_rs", None)
        if rs is not None:              # Rs del modelo: el diodo a una red interna y Rs al cátodo
            interna = f"{nets['K']}:rs{n}"
            circuito.add(Component(ref_nueva("R"), "R", rs, {"1": interna, "2": nets["K"]}, {},
                                   {"falstad_linea": n, "falstad_rs": True}))
            nets = {"A": nets["A"], "K": interna}
        circuito.add(Component(ref_nueva(motor), motor, q, nets, params,
                               {"x": ps[0][0] // 16, "y": ps[0][1] // 16, "falstad_linea": n}))
    for n, p, v in raices:
        red = red_de(p)
        redes[(n, 0)] = red
        circuito.add(Component(ref_nueva("V"), "V", Quantity(v, parse_unit("V")),
                               {"+": red, "-": "0"}, {},
                               {"x": p[0] // 16, "y": p[1] // 16, "falstad_linea": n,
                                "falstad_rail": True}))
    for n, p in tierras:
        redes[(n, 0)] = red_de(p)
    for n, p, _t in etiquetas:
        redes[(n, 0)] = red_de(p)
    if medidores:
        avisos.append("medidores ignorados (no cambian el circuito): " + ", ".join(medidores))
    if ignorados:
        avisos.append("parámetros por defecto del editor (el punto de trabajo no será el de "
                      "CircuitJS) en: " + ", ".join(ignorados))
    if problemas and not parcial:
        raise EntradaInvalida("no se importa (falla cerrado): " + "; ".join(problemas))
    avisos = [f"fuera: {p}" for p in problemas] + avisos
    if not circuito.components:
        raise EntradaInvalida("no hay ningún componente que importar")
    return ImportacionFalstad(circuito, tuple(avisos), redes)


__all__ = ["ImportacionFalstad", "importa_falstad"]
