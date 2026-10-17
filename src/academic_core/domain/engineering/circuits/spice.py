# SPDX-License-Identifier: MIT
"""CI-5 núcleo (Anexo B.6): SPICE de subconjunto declarado, en las dos
direcciones.

Lee netlists SPICE (título, `*` comentarios, R/C/L/V/I/E/F/G/H/D/Q/M/J con
sufijos SI de SPICE, fuentes DC/AC/SIN/PULSE/PWL/EXP/SFFM, `.MODEL`,
`.SUBCKT`/`.ENDS`/`X`, análisis `.OP/.DC/.AC/.TRAN/.NOISE/.TF`) y devuelve
el `Circuit` canónico más el informe de lo ignorado y por qué. Genera
SPICE canónico desde `Circuit` (determinista, ordenado). Viaje redondo
probado en los dos sentidos.

CONVENIO DE SIGNO (trampa cazada con Circuito 2.cir/.out): SPICE mete Is
por el + (fluye +→− por la fuente); el modelo canónico la entrega en el +
(fluye −→+; `solver.py: I = -Is`). Al importar se niega el valor (y al
exportar se deshace): sin esto, V(1) sale +14.25 en vez de −4.25.

Seguridad: `.INCLUDE`/`.LIB` se rechazan siempre (leen ficheros); ni
`.CONTROL` ni funciones fuera de la lista se aceptan. Sin `eval`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.domain.engineering.circuit import (
    COMPONENT_PINS, Circuit, CircuitError, Component, _REF_RE,
)
from academic_core.domain.engineering.circuits.contrato import (
    EntradaInvalida, magnitud,
)
from academic_core.domain.engineering.units import (
    Quantity, parse_quantity, parse_unit,
)

#: sufijo SPICE → exponente (insensible a caja; M es mili, MEG es mega)
_SUF_SPICE = (("MEG", 6), ("MIL", None), ("T", 12), ("G", 9), ("K", 3),
              ("M", -3), ("U", -6), ("N", -9), ("P", -12), ("F", -15))

#: análisis que se leen como dato (no se ejecutan aquí)
ANALISIS = (".OP", ".DC", ".AC", ".TRAN", ".NOISE", ".TF", ".STEP",
            ".PARAM", ".MEAS", ".OPTIONS")

#: directivas siempre rechazadas, con motivo de seguridad
PROHIBIDAS = (".INCLUDE", ".LIB", ".CONTROL", ".SUBCKT", ".ENDS")


@dataclass
class InformeSpice:
    """Lo que la importación no pudo traer, explicado."""

    ignoradas: list = field(default_factory=list)  # (línea, motivo)
    modelos: dict = field(default_factory=dict)    # nombre -> {tipo, params}
    analisis: list = field(default_factory=list)   # directivas vistas
    avisos: list = field(default_factory=list)
    renombrados: dict = field(default_factory=dict)  # SPICE -> canónico

    def linea(self) -> str:
        partes = [f"{len(self.ignoradas)} líneas ignoradas",
                  f"{len(self.modelos)} modelos",
                  f"{len(self.analisis)} análisis"]
        return "; ".join(partes)


def _renombra(letra: str, c: Circuit, inf: InformeSpice, original: str
              ) -> str:
    usados = {x.ref.upper() for x in c.components}
    k = 9200
    while f"{letra}{k}" in usados:
        k += 1
    nuevo = f"{letra}{k}"
    inf.renombrados[original.upper()] = nuevo
    inf.avisos.append(f"{original}: ref libre SPICE → {nuevo} canónico")
    return nuevo


def _valor_spice(texto: str, unidad: str) -> Quantity:
    """Número SPICE a Quantity exacta, sensible a caja donde importa.

    `4K7` es infijo (la letra vale por punto), `2M2` es mili (en SPICE la
    M sola es mili y MEG es mega: al revés que el lector general), `4.7e3`
    es notación científica y `2kohm`/`12V` es lo que genera `genera_spice`.
    Lo que sobra tras el sufijo tiene que ser la unidad esperada (o nada):
    si mide otra cosa, se rechaza. La K de kelvin no pinta nada aquí.
    """
    import re
    t = texto.strip().replace("Ω", "ohm").replace("Ω", "ohm")
    m = re.fullmatch(r"([+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?)"
                     r"([A-Za-zµ0-9]*)", t)
    if not m:
        raise EntradaInvalida(f"valor SPICE malo: {texto!r}")
    numero, cola = m.group(1), m.group(2)
    try:
        base = Decimal(numero)
    except Exception:
        raise EntradaInvalida(f"valor SPICE malo: {texto!r}") from None
    if base and not -60 <= base.adjusted() <= 60:
        # 1e9999999999 se leía y luego `genera_spice` reventaba con Overflow
        raise EntradaInvalida(f"valor SPICE fuera de rango: {texto!r}")
    if not cola:
        return Quantity(base, parse_unit(unidad))
    # infijo 4K7 / 2M2 / 2MEG2 / 47R5: dígitos-letras-dígitos (MEG vale
    # mega, la M sola es mili en SPICE y la R vale ×1)
    mi = re.fullmatch(r"([A-Za-zµ]+)(\d+)", cola)
    if mi and re.fullmatch(r"\d+", numero):
        letras = mi.group(1)
        if letras.upper() == "R":
            exp = 0
        else:
            exp = next((e for s, e in _SUF_SPICE
                        if s.upper() == letras.upper() and s != "MIL"), None)
        if exp is None:
            raise EntradaInvalida(f"sufijo SPICE malo: {texto!r}")
        try:
            base = Decimal(f"{numero}.{mi.group(2)}")
        except Exception:
            raise EntradaInvalida(f"valor SPICE malo: {texto!r}") from None
        return Quantity(base * (Decimal(10) ** exp), parse_unit(unidad))
    # R final sola en ohmios (47R de la serie E)
    if cola.upper() == "R" and unidad == "ohm":
        return Quantity(base, parse_unit(unidad))
    # sufijo final: el más largo primero (MEG antes que M)
    resto = cola
    for suf, exp in _SUF_SPICE:
        if resto.upper().startswith(suf):
            if suf == "MIL":
                base = base * Decimal("25.4e-6")
            else:
                base = base * (Decimal(10) ** exp)
            resto = resto[len(suf):]
            break
    if resto and resto.lower() != unidad.lower():
        raise EntradaInvalida(
            f"{texto!r} no mide en {unidad} (sobra {resto!r})")
    return Quantity(base, parse_unit(unidad))


def _es_ref(tok: str) -> bool:
    import re
    return re.match(r"^[RCLVIDQEGHFOTMJX]\w*$", tok, re.IGNORECASE) is not None


@dataclass
class _Subckt:
    nombre: str
    pines: list
    lineas: list


def parse_spice(texto: str, nombre: str = "spice") -> tuple[Circuit, InformeSpice]:
    """SPICE → (Circuit, informe). La primera línea es el título."""
    inf = InformeSpice()
    lineas = [l for l in texto.replace("\r\n", "\n").splitlines()]
    # continuaciones con +
    juntas = []
    for l in lineas:
        s = l.strip()
        if s.startswith("+") and juntas:
            juntas[-1] += " " + s[1:]
        else:
            juntas.append(l)
    titulo = ""
    cuerpo = []
    for i, l in enumerate(juntas):
        s = l.strip()
        if i == 0 and s and not s.startswith((".", "*")):
            titulo = s
            if _es_ref(s.split()[0]) and len(s.split()) >= 3:
                inf.avisos.append(f"la primera línea es el título en SPICE: «{s}» no se "
                                  "ha leído como elemento (pon un título delante)")
            continue
        cuerpo.append(l)
    # .MODEL puede ir en cualquier parte: se leen todos antes que los elementos
    for l in cuerpo:
        if l.strip().upper().startswith(".MODEL"):
            _lee_model(l.strip(), inf)
    subs: dict[str, _Subckt] = {}
    c = Circuit(nombre if not titulo else titulo)
    en_sub: str | None = None
    i = 0
    while i < len(cuerpo):
        s = cuerpo[i].strip()
        i += 1
        if not s or s.startswith("*"):
            continue
        up = s.upper()
        if up == ".END":
            break
        if up.startswith(".MODEL"):
            continue                       # ya leído arriba
        if up.startswith(".SUBCKT"):
            resto = s.split()
            if len(resto) >= 3:
                en_sub = resto[1].upper()
                subs[en_sub] = _Subckt(resto[1], resto[2:], [])
            else:
                inf.ignoradas.append((s, ".SUBCKT sin pines"))
            continue
        if up.startswith(".ENDS"):
            en_sub = None
            continue
        if en_sub is not None:
            subs[en_sub].lineas.append(s)
            continue
        if up.startswith(".INCLUDE") or up.startswith(".LIB"):
            inf.ignoradas.append((s, "lee ficheros: rechazado por seguridad"))
            continue
        if up.startswith(".CONTROL"):
            inf.ignoradas.append((s, "fuera del subconjunto B.6"))
            continue
        if up.split()[0].upper().rstrip("0123456789") in ("",) or \
                up.split()[0].startswith("."):
            palabra = up.split()[0]
            if palabra in ANALISIS or palabra.startswith(".AC") or \
                    palabra.startswith(".DC") or palabra.startswith(".TRAN"):
                inf.analisis.append(s)
            elif palabra.startswith("."):
                inf.ignoradas.append((s, "directiva fuera de B.6"))
            continue
        try:
            _linea(cuerpo[i - 1], c, inf, subs)
        except (CircuitError, EntradaInvalida, ValueError) as exc:
            inf.ignoradas.append((s, str(exc)))
    # los control_ref se escriben con refs SPICE: reescribir a canónicas
    for comp in c.components:
        if comp.type.upper() in ("H", "F"):
            ctrl = (comp.parameters or {}).get("control_ref", "")
            if ctrl.upper() in inf.renombrados:
                comp.parameters["control_ref"] = inf.renombrados[ctrl.upper()]
    return c, inf


def _lee_model(s: str, inf: InformeSpice) -> None:
    partes = s.split(None, 2)
    if len(partes) < 3:
        inf.ignoradas.append((s, ".MODEL incompleto"))
        return
    _dir, nombre, resto = partes
    tipo = resto.strip().split("(")[0].strip().upper() or "?"
    params = {}
    if "(" in resto and resto.rstrip().endswith(")"):
        dentro = resto[resto.index("(") + 1: resto.rindex(")")]
        for par in dentro.split():
            if "=" in par:
                k, v = par.split("=", 1)
                params[k.strip().upper()] = v.strip()
    inf.modelos[nombre.upper()] = {"tipo": tipo, "params": params}


def _linea(s: str, c: Circuit, inf: InformeSpice, subs: dict) -> None:
    toks = s.split()
    if not toks:
        return
    ref = toks[0].upper()
    letra = ref[0]
    if letra == "X":
        _instancia_x(toks, c, inf, subs)
        return
    if not _REF_RE.match(ref) or _REF_RE.match(ref).group(1) != letra:
        # SPICE admite VHELP; el modelo canónico exige LETRA+dígitos
        ref = _renombra(letra, c, inf, toks[0])
        toks = [ref] + toks[1:]
    if letra not in "RCLVIEGFHQMJDOTK":
        raise EntradaInvalida(f"elemento {toks[0]!r} fuera de B.6")
    if letra == "R" and len(toks) >= 4:
        c.add(Component(ref, "R", _valor_spice(toks[3], "ohm"),
                        {"1": toks[1], "2": toks[2]}))
    elif letra == "C" and len(toks) >= 4:
        c.add(Component(ref, "C", _valor_spice(toks[3], "F"),
                        {"1": toks[1], "2": toks[2]}))
    elif letra == "L" and len(toks) >= 4:
        c.add(Component(ref, "L", _valor_spice(toks[3], "H"),
                        {"1": toks[1], "2": toks[2]}))
    elif letra in ("V", "I") and len(toks) >= 4:
        _fuente(toks, c, inf)
    elif letra in ("E", "G") and len(toks) >= 6:
        # Eout+ out- cp cn ganancia | Gout+ out- cp cn transconductancia.
        # G entrega al revés que SPICE (igual que las I): se niega.
        from academic_core.domain.engineering.units import Quantity as _Q
        unidad = "1" if letra == "E" else "S"
        valor = _valor_spice(toks[5], unidad)
        if letra == "G":
            valor = _Q(-valor.value, valor.unit)
            inf.avisos.append(
                f"{ref}: ganancia negada (convenio SPICE→canónico)")
        comp = Component(ref, letra, valor, {"+": toks[1], "-": toks[2]})
        comp.parameters.update({"cp": toks[3], "cn": toks[4]})
        c.add(comp)
    elif letra in ("H", "F") and len(toks) >= 5:
        # H/Fout+ out- Vcontrol ganancia (F entrega al revés: se niega).
        from academic_core.domain.engineering.units import Quantity as _Q
        unidad = "ohm" if letra == "H" else "1"
        valor = _valor_spice(toks[4], unidad)
        if letra == "F":
            valor = _Q(-valor.value, valor.unit)
            inf.avisos.append(
                f"{ref}: ganancia negada (convenio SPICE→canónico)")
        comp = Component(ref, letra, valor, {"+": toks[1], "-": toks[2]})
        comp.parameters.update({"control_ref": toks[3].upper()})
        c.add(comp)
    elif letra == "D" and len(toks) >= 4:
        comp = Component(ref, "D", None, {"A": toks[1], "K": toks[2]})
        if len(toks) >= 4 and toks[3].upper() in inf.modelos:
            _aplica_modelo_d(comp, inf.modelos[toks[3].upper()], inf)
            comp.parameters["spice_model_name"] = toks[3].upper()
            comp.parameters["spice_model_type"] = inf.modelos[toks[3].upper()]["tipo"]
        c.add(comp)
    elif letra in ("Q", "M", "J") and len(toks) >= 4:
        _semi(toks, c, inf)
    elif letra == "K":
        raise EntradaInvalida(
            f"{ref}: acoplo mutuo K sin soporte (L sin acoplo sí)")
    elif letra == "T":
        raise EntradaInvalida(
            f"{ref}: línea de transmisión como elemento SPICE fuera de B.6 "
            f"(va por rf/lines.py)")
    elif letra == "O":
        raise EntradaInvalida(f"{ref}: el macromodelo de op-amp no es ideal")
    else:
        raise EntradaInvalida(f"línea incompleta: {s!r}")


def _fuente(toks: list, c: Circuit, inf: InformeSpice) -> None:
    ref = toks[0].upper()
    letra = ref[0]
    unidad = "V" if letra == "V" else "A"
    resto = " ".join(toks[3:])
    up = resto.upper()
    dc = ac = tran = None
    import re
    m = re.search(r"\bDC\s+([^\s]+)", up)
    if m:
        try:
            dc = _valor_spice(m.group(1), unidad)
        except EntradaInvalida:
            pass
    m = re.search(r"\bAC\s+([^\s]+)(?:\s+([^\s]+))?", up)
    if m:
        try:
            ac = (_valor_spice(m.group(1), unidad),
                  m.group(2) or "0")
        except EntradaInvalida:
            pass
    for w in ("SIN", "PULSE", "PWL", "EXP", "SFFM", "AM"):
        m = re.search(r"\b" + w + r"\s*\(", up)
        if m:
            fin = up.find(")", m.start())
            tran = (w, up[m.start():fin + 1 if fin >= 0 else len(up)])
            break
    valor = dc if dc is not None else (ac[0] if ac else None)
    if valor is None and not any(
            k in up for k in ("DC", "AC", "SIN", "PULSE", "PWL", "EXP",
                              "SFFM", "AM")):
        # valor pelado ("VHELP 10 0 0"): es DC sin palabra
        try:
            valor = _valor_spice(toks[3], unidad)
        except EntradaInvalida:
            pass
    if valor is None and tran is not None:
        # SIN/PULSE/... sin DC: el valor DC por defecto de SPICE es 0
        valor = Quantity(Decimal(0), parse_unit(unidad))
        inf.avisos.append(f"{ref}: sin DC explícito, DC = 0 (por defecto en SPICE)")
    if valor is None:
        raise EntradaInvalida(
            f"{ref}: sin DC ni AC legible ({resto!r})")
    if letra == "I":
        # convenio SPICE→canónico (ver módulo): se niega el valor
        from academic_core.domain.engineering.units import Quantity as _Q
        valor = _Q(-valor.value, valor.unit)
        inf.avisos.append(f"{ref}: signo I negado (convenio SPICE→canónico)")
    comp = Component(ref, letra, valor, {"+": toks[1], "-": toks[2]})
    if ac is not None:
        comp.parameters["ac"] = f"{ac[0].value} {ac[1]}"
    if tran is not None:
        comp.parameters["tran"] = f"{tran[0]}{tran[1][len(tran[0]):]}"
        inf.avisos.append(f"{ref}: forma {tran[0]} guardada, no simulada")
    c.add(comp)


def _aplica_modelo_d(comp: Component, modelo: dict, inf: InformeSpice) -> None:
    if modelo["tipo"] not in ("D",):
        inf.avisos.append(f"{comp.ref}: modelo {modelo['tipo']} no es diodo")
        return
    p = {k.upper(): v for k, v in modelo["params"].items()}
    comp.parameters["spice_model"] = dict(modelo["params"])
    if {"IS", "N", "VT"} <= set(p):
        from academic_core.domain.engineering.units import Quantity
        comp.parameters["Is"] = Quantity(Decimal(p["IS"]), _u("A"))
        comp.parameters["n"] = Quantity(Decimal(p["N"]), _u("1"))
        comp.parameters["Vt"] = Quantity(Decimal(p["VT"]), _u("V"))
    elif p:
        inf.avisos.append(
            f"{comp.ref}: modelo parcial (faltan IS/N/VT): solo netlist")
    if "BV" in p:
        inf.avisos.append(f"{comp.ref}: BV zener sin mapear (llega con CI-9)")


def _u(s: str):
    from academic_core.domain.engineering.units import parse_unit
    return parse_unit(s)


def _semi(toks: list, c: Circuit, inf: InformeSpice) -> None:
    ref = toks[0].upper()
    letra = ref[0]
    if letra == "Q" and len(toks) >= 5:
        comp = Component(ref, "Q", None,
                         {"C": toks[1], "B": toks[2], "E": toks[3]})
    elif letra == "M" and len(toks) >= 6:
        comp = Component(ref, "M", None,
                         {"D": toks[1], "G": toks[2], "S": toks[3],
                          "B": toks[4]})
    elif letra == "J" and len(toks) >= 5:
        comp = Component(ref, "J", None,
                         {"D": toks[1], "G": toks[2], "S": toks[3]})
    else:
        raise EntradaInvalida(f"semiconductor incompleto: {' '.join(toks)!r}")
    if len(toks) >= (6 if letra == "M" else 5):
        nombre = toks[5 if letra == "M" else 4].upper()
        if nombre in inf.modelos:
            comp.parameters["spice_model"] = dict(
                inf.modelos[nombre]["params"])
            comp.parameters["spice_model_name"] = nombre
            comp.parameters["spice_model_type"] = inf.modelos[nombre]["tipo"]
        else:
            inf.avisos.append(f"{ref}: modelo {nombre} no declarado")
    c.add(comp)


def _instancia_x(toks: list, c: Circuit, inf: InformeSpice,
                 subs: dict) -> None:
    # Xnombre n1 n2 ... SUB: expansión plana con prefijo (sin parámetros)
    if len(toks) < 3:
        raise EntradaInvalida(f"instancia incompleta: {' '.join(toks)!r}")
    nombre = toks[-1].upper()
    if nombre not in subs:
        raise EntradaInvalida(
            f"{toks[0]}: subcircuito {nombre} no declarado")
    sub = subs[nombre]
    if len(toks) - 2 != len(sub.pines):
        raise EntradaInvalida(
            f"{toks[0]}: {len(toks) - 2} nudos para {len(sub.pines)} pines")
    mapa = dict(zip(sub.pines, toks[1:-1]))
    mapa["0"] = "0"
    usados = {x.ref.upper() for x in c.components}
    contador = [9100]
    refmap: dict[str, str] = {}

    def nueva(ref_local: str) -> str:
        if ref_local not in refmap:
            letra = ref_local[0].upper()
            while f"{letra}{contador[0]}" in usados:
                contador[0] += 1
            refmap[ref_local] = f"{letra}{contador[0]}"
            usados.add(refmap[ref_local])
            contador[0] += 1
        return refmap[ref_local]

    # cada instancia tiene sus nudos internos: X1_n, X2_n (antes las dos
    # instancias compartían `n` y el circuito importado era otro)
    prefijo = f"{toks[0].upper()}_"
    internos = {t for l in sub.lineas for t in l.split()[1:]}
    for t in internos:
        mapa.setdefault(t, f"{prefijo}{t}")
    for linea in sub.lineas:
        _linea_sub(linea, nueva, mapa, c, inf)
    inf.avisos.append(f"{toks[0]}: {nombre} expandido "
                      f"({len(sub.lineas)} líneas, sin parámetros)")


def _linea_sub(s: str, nueva, mapa: dict, c: Circuit,
               inf: InformeSpice) -> None:
    toks = s.split()
    if not toks:
        return
    letra = toks[0][0].upper()
    ref = nueva(toks[0].upper())
    # redes a renombrar según la letra (E/G: 4, H/F: 2 + ref de control)
    if letra in ("E", "G"):
        redes = [mapa.get(t, t) for t in toks[1:5]]
        resto = toks[5:]
    elif letra in ("H", "F"):
        redes = [mapa.get(t, t) for t in toks[1:3]]
        resto = [nueva(toks[3].upper())] + toks[4:]
    elif letra == "Q":
        redes = [mapa.get(t, t) for t in toks[1:4]]
        resto = toks[4:]
    elif letra == "M":
        redes = [mapa.get(t, t) for t in toks[1:5]]
        resto = toks[5:]
    elif letra == "J":
        redes = [mapa.get(t, t) for t in toks[1:4]]
        resto = toks[4:]
    else:
        redes = [mapa.get(t, t) for t in toks[1:3]]
        resto = toks[3:]
    _linea(" ".join([ref] + redes + resto), c, inf, {})


def _spice_val(q) -> str:
    """Valor para SPICE: con prefijo (`2kohm`) o pelado (`1`, que en SPICE
    es faradios/henrios/voltios: `1F` sería femto)."""
    v = q.value.normalize()
    s = format(v, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    if q.unit.prefix:
        # en SPICE la M sola es MILI: `1Mohm` volvía como 0,001 Ω. Se escribe el
        # sufijo SPICE de cada prefijo SI (y µ como U)
        suf = _SUF_DE_PREFIJO.get(q.unit.prefix)
        if suf is None:
            return format((q.value * q.unit.factor).normalize(), "f")
        return f"{s}{suf}{q.unit.base}"
    return s


#: prefijo SI → sufijo SPICE inequívoco
_SUF_DE_PREFIJO = {"T": "t", "G": "g", "M": "meg", "k": "k", "m": "m", "u": "u",
                   "µ": "u", "n": "n", "p": "p", "f": "f"}


def genera_spice(circuito: Circuit) -> str:
    """Circuit → SPICE canónico (determinista, ordenado por ref)."""
    lineas = [f"* {circuito.name} [engcircuit/6.0]"]
    for comp in sorted(circuito.components, key=lambda c: c.ref.upper()):
        t = comp.type.upper()
        p = comp.pins
        if t == "R":
            lineas.append(f"{comp.ref.upper()} {p['1']} {p['2']} "
                          f"{_spice_val(comp.value)}")
        elif t == "C":
            lineas.append(f"{comp.ref.upper()} {p['1']} {p['2']} "
                          f"{_spice_val(comp.value)}")
        elif t == "L":
            lineas.append(f"{comp.ref.upper()} {p['1']} {p['2']} "
                          f"{_spice_val(comp.value)}")
        elif t in ("V", "I"):
            extra = ""
            if comp.parameters.get("ac"):
                extra += f" AC {comp.parameters['ac']}"
            if comp.parameters.get("tran"):
                extra += f" {comp.parameters['tran']}"
                lineas.append(f"* {comp.ref.upper()}: transitorio no simulado")
            valor = _spice_val(comp.value)
            if t == "I":
                # deshace la negación de importación (convenio canónico→SPICE)
                from academic_core.domain.engineering.units import (
                    Quantity as _Q,
                )
                valor = _spice_val(_Q(-comp.value.value, comp.value.unit))
            lineas.append(f"{comp.ref.upper()} {p['+']} {p['-']} "
                          f"DC {valor}{extra}")
        elif t in ("E", "G"):
            valor = _spice_val(comp.value)
            if t == "G":
                from academic_core.domain.engineering.units import (
                    Quantity as _Q,
                )
                valor = _spice_val(_Q(-comp.value.value, comp.value.unit))
            lineas.append(f"{comp.ref.upper()} {p['+']} {p['-']} "
                          f"{comp.parameters.get('cp', '?')} "
                          f"{comp.parameters.get('cn', '?')} "
                          f"{valor}")
        elif t in ("H", "F"):
            valor = _spice_val(comp.value)
            if t == "F":
                from academic_core.domain.engineering.units import (
                    Quantity as _Q,
                )
                valor = _spice_val(_Q(-comp.value.value, comp.value.unit))
            lineas.append(f"{comp.ref.upper()} {p['+']} {p['-']} "
                          f"{comp.parameters.get('control_ref', '?')} "
                          f"{valor}")
        elif t == "D":
            mod = comp.parameters.get("spice_model_name", "")
            lineas.append(f"{comp.ref.upper()} {p['A']} {p['K']} {mod}".rstrip())
        elif t == "Q":
            mod = comp.parameters.get("spice_model_name", "")
            lineas.append(f"{comp.ref.upper()} {p['C']} {p['B']} {p['E']} "
                          f"{mod}".rstrip())
        elif t == "M":
            mod = comp.parameters.get("spice_model_name", "")
            lineas.append(f"{comp.ref.upper()} {p['D']} {p['G']} {p['S']} "
                          f"{p['B']} {mod}".rstrip())
        elif t == "J":
            mod = comp.parameters.get("spice_model_name", "")
            lineas.append(f"{comp.ref.upper()} {p['D']} {p['G']} {p['S']} "
                          f"{mod}".rstrip())
        elif t == "O":
            lineas.append(f"* {comp.ref.upper()} ideal (sin SPICE nativo)")
        elif t == "T":
            lineas.append(f"* {comp.ref.upper()} ideal (ver rf/lines.py)")
        else:  # pragma: no cover - tipos del modelo canónico, todos arriba
            lineas.append(f"* {comp.ref.upper()} ({t}) sin SPICE nativo")
    # las tarjetas .MODEL de los semiconductores (antes se perdían al exportar)
    modelos = {}
    for comp in circuito.components:
        nombre = comp.parameters.get("spice_model_name")
        if nombre and nombre not in modelos:
            params = comp.parameters.get("spice_model") or {}
            modelos[nombre] = (comp.parameters.get("spice_model_type", comp.type.upper()),
                               " ".join(f"{k}={v}" for k, v in params.items()))
    for nombre in sorted(modelos):
        tipo, params = modelos[nombre]
        lineas.append(f".MODEL {nombre} {tipo}({params})")
    lineas.append(".OP")
    lineas.append(".end")
    return "\n".join(lineas) + "\n"


__all__ = ["InformeSpice", "parse_spice", "genera_spice"]
