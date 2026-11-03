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

from academic_core.domain.circuits.circuit import (
    COMPONENT_PINS, Circuit, CircuitError, Component, _REF_RE,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, magnitud,
)
from academic_core.domain.circuits.circuits.spice_expr import (
    asignaciones, evalua, resuelve_parametros,
)
from academic_core.domain.circuits.units import (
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
    parametros: dict = field(default_factory=dict)   # .param evaluados (minúsculas)

    def linea(self) -> str:
        partes = [f"{len(self.ignoradas)} líneas ignoradas",
                  f"{len(self.modelos)} modelos",
                  f"{len(self.analisis)} análisis"]
        return "; ".join(partes)

    def detalle(self, maximo: int = 40) -> str:
        """Lo ignorado **y por qué**, y los avisos (B.6), en líneas legibles."""
        filas = [f"✘ {l.strip()[:80]} — {m}" for l, m in self.ignoradas]
        filas += [f"! {a}" for a in self.avisos]
        if not filas:
            return "Todo el netlist se ha traído sin avisos."
        sobran = len(filas) - maximo
        if sobran > 0:
            filas = filas[:maximo] + [f"… y {sobran} más"]
        return "\n".join(filas)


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


#: §7.14/§19.2: tamaño máximo del texto importado y profundidad de subcircuitos
MAX_BYTES = 20 * 1024 * 1024
MAX_PROFUNDIDAD_SUBCKT = 16


def parse_spice(texto: str, nombre: str = "spice") -> tuple[Circuit, InformeSpice]:
    """SPICE → (Circuit, informe). La primera línea es el título.

    Dos pasadas: la primera lee `.MODEL`, `.PARAM` y las definiciones
    `.SUBCKT … .ENDS` estén donde estén (SPICE no exige orden); la segunda
    construye el circuito. Nada se descarta en silencio: lo que no se trae
    va a `informe.ignoradas` con su motivo y lo que se trae sin simular, a
    `informe.avisos`.
    """
    if len(texto.encode("utf-8", errors="replace")) > MAX_BYTES:
        raise EntradaInvalida(
            f"netlist de más de {MAX_BYTES // (1024 * 1024)} MB: rechazado (§19.2)")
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
        # comentario en línea (`;` y `$ ` de ngspice): fuera
        s = s.split(";", 1)[0].rstrip()
        cuerpo.append(s)
    # ---- primera pasada: .MODEL, .PARAM, .SUBCKT y bloques .CONTROL --------
    subs: dict[str, _Subckt] = {}
    principal: list[str] = []
    pares_param: list[tuple[str, str]] = []
    en_sub: str | None = None
    en_control = False
    for s in cuerpo:
        if not s or s.startswith("*"):
            continue
        up = s.upper()
        palabra = up.split()[0]
        if en_control:
            if palabra == ".ENDC":
                en_control = False
            continue
        if palabra == ".CONTROL":
            en_control = True
            inf.ignoradas.append((s, ("bloque .control … .endc fuera de B.6 (ejecutaría "
                                      "órdenes del simulador): se descarta entero")))
            continue
        if palabra == ".END":
            break
        if palabra == ".MODEL":
            _lee_model(s, inf)
            continue
        if palabra == ".SUBCKT":
            resto = s.split()
            if en_sub is not None:
                inf.ignoradas.append((s, (f".SUBCKT anidado dentro de {en_sub}: "
                                          "definición local fuera de B.6")))
                continue
            if len(resto) >= 3:
                pines = [t for t in resto[2:] if "=" not in t
                         and t.upper() != "PARAMS:"]
                if len(pines) != len(resto) - 2:
                    inf.avisos.append(f"{resto[1]}: parámetros de subcircuito "
                                      "(PARAMS:) fuera de B.6, ignorados")
                en_sub = resto[1].upper()
                if en_sub in subs:
                    inf.avisos.append(f"{resto[1]}: subcircuito redefinido; vale el último")
                subs[en_sub] = _Subckt(resto[1], pines, [])
            else:
                inf.ignoradas.append((s, ".SUBCKT sin pines"))
            continue
        if palabra == ".ENDS":
            en_sub = None
            continue
        if palabra == ".PARAM":
            if en_sub is not None:
                inf.ignoradas.append((s, (f".param local de {en_sub}: fuera de B.6 "
                                          "(solo .param globales)")))
                continue
            pares = asignaciones(s)
            if not pares:
                inf.ignoradas.append((s, ".param sin «nombre=valor»"))
            pares_param.extend(pares)
            inf.analisis.append(s)
            continue
        if en_sub is not None:
            subs[en_sub].lineas.append(s)
        else:
            principal.append(s)
    if en_sub is not None:
        inf.avisos.append(f"{en_sub}: .SUBCKT sin .ENDS; se cierra al final")
    entorno, errores = resuelve_parametros(pares_param)
    for nombre_p, motivo in errores:
        if motivo.startswith("redefinido"):
            inf.avisos.append(f".param {nombre_p}: {motivo}")
        else:
            inf.ignoradas.append((f".param {nombre_p}", motivo))
    inf.parametros = dict(entorno)
    # ---- segunda pasada: el circuito ---------------------------------------
    c = Circuit(nombre if not titulo else titulo)
    acoples: list[str] = []
    for s in principal:
        up = s.upper()
        palabra = up.split()[0]
        if palabra.startswith((".INCLUDE", ".LIB")):
            inf.ignoradas.append((s, "lee ficheros: rechazado por seguridad"))
            continue
        if palabra.startswith("."):
            if palabra in ANALISIS or palabra.startswith((".AC", ".DC", ".TRAN")):
                inf.analisis.append(s)
                _avisa_trampas(s, inf)
            elif palabra in (".IC", ".NODESET"):
                inf.ignoradas.append((s, ("fuera de B.6: .ic fuerza las tensiones iniciales y "
                                          ".nodeset solo sugiere el arranque de Newton; el "
                                          "laboratorio fija las condiciones iniciales en C/L")))
            else:
                inf.ignoradas.append((s, "directiva fuera de B.6"))
            continue
        if palabra[:1] == "K":
            acoples.append(s)
            continue
        try:
            linea = _sustituye(s, entorno)
            if linea[:1].upper() == "X":
                _expande_x(linea.split(), "", c, inf, subs, entorno, ())
            else:
                antes = len(c.components)
                _linea(linea, c, inf, subs)
                if len(c.components) == antes + 1:
                    _guarda_expresion(s, c.components[-1])
        except (CircuitError, EntradaInvalida, ValueError) as exc:
            inf.ignoradas.append((s, str(exc)))
    # los control_ref se escriben con refs SPICE: reescribir a canónicas
    for comp in c.components:
        if comp.type.upper() in ("H", "F"):
            ctrl = (comp.parameters or {}).get("control_ref", "")
            if ctrl.upper() in inf.renombrados:
                comp.parameters["control_ref"] = inf.renombrados[ctrl.upper()]
    if acoples:
        c = _acopla(c, acoples, entorno, inf)
    # §7.2: los `.param` que se pudieron evaluar viajan con el circuito (antes
    # se perdían y el netlist reexportado ya no los tenía)
    from academic_core.domain.circuits.circuits.parametros import limpia
    validos = {}
    for n, e in pares_param:
        if n.lower() in entorno:
            validos = {k: v for k, v in validos.items() if k.lower() != n.lower()}
            validos[n] = limpia(e)
    c.parametros = validos
    return _tierra_canonica(c, inf), inf


def _acopla(c: Circuit, lineas: list, entorno: dict, inf: InformeSpice) -> Circuit:
    """`Kname L1 L2 k` → equivalente exacto con el transformador ideal `T`.

    Bobinas acopladas (puntos en el primer nudo de cada L, como SPICE):
    `v1 = L1·i1' + M·i2'`, `v2 = M·i1' + L2·i2'`, `M = k·√(L1·L2)`. Se
    sustituyen por la fuga `(1 − k²)·L1` en serie, la magnetizante `k²·L1`
    en paralelo con el primario de un `T` ideal y el secundario del `T` en
    el sitio de `L2`, con `n = √(L2/L1)/k` (convenio del motor:
    `V34 = n·V12`). Sustituyendo se recuperan exactamente las dos
    ecuaciones de arriba (ver la prueba). La raíz se calcula con 50 cifras:
    el equivalente es exacto en la forma, no en la última cifra.
    """
    import dataclasses
    from decimal import localcontext
    por_ref = {x.ref.upper(): x for x in c.components}
    usados: set[str] = set()
    sustituye: dict[str, list] = {}       # L1 ref -> nuevas piezas; L2 ref -> []
    for s in lineas:
        try:
            linea = _sustituye(s, entorno)
            toks = linea.split()
            if len(toks) != 4:
                raise EntradaInvalida("K pide «Kname L1 L2 k» (una pareja por línea)")
            kref, l1r, l2r = toks[0].upper(), toks[1].upper(), toks[2].upper()
            k = evalua(toks[3], entorno)
            if not (Decimal(-1) <= k <= Decimal(1)):
                raise EntradaInvalida(f"{kref}: |k| = {k} > 1 no es físico")
            for lr in (l1r, l2r):
                if lr not in por_ref or por_ref[lr].type.upper() != "L":
                    raise EntradaInvalida(f"{kref}: {lr} no es una bobina del circuito "
                                          "(K dentro de subcircuitos no se admite)")
                if lr in usados:
                    raise EntradaInvalida(f"{kref}: {lr} ya está acoplada con otra K "
                                          "(acoplos múltiples fuera del alcance)")
            if l1r == l2r:
                raise EntradaInvalida(f"{kref}: acopla {l1r} consigo misma")
            if k == 0:
                inf.avisos.append(f"{kref}: k = 0, las bobinas quedan sin acoplar")
                continue
            L1, L2 = por_ref[l1r], por_ref[l2r]
            v1 = L1.value.to_base()
            v2 = L2.value.to_base()
            if v1 <= 0 or v2 <= 0:
                raise EntradaInvalida(f"{kref}: L1 y L2 tienen que ser > 0")
            with localcontext() as ctx:
                ctx.prec = 50
                n = (v2 / v1).sqrt() / k
                lfuga = (1 - k * k) * v1
                lmag = k * k * v1
            libres = {x.ref.upper() for x in c.components} | \
                {p.ref.upper() for ps in sustituye.values() for p in ps}
            def libre(letra, base=9300, libres=libres):
                while f"{letra}{base}" in libres:
                    base += 1
                libres.add(f"{letra}{base}")
                return f"{letra}{base}"
            a, b = L1.pins["1"], L1.pins["2"]
            interno = f"{kref}_p"
            grupo = {"k": str(k), "kref": kref,
                     "L1": [L1.ref, a, b, _spice_val(L1.value),
                            L1.parameters.get("spice_extra", "")],
                     "L2": [L2.ref, L2.pins["1"], L2.pins["2"], _spice_val(L2.value),
                            L2.parameters.get("spice_extra", "")]}
            uh = parse_unit("H")
            piezas = []
            if lfuga != 0:
                piezas.append(Component(libre("L"), "L", Quantity(lfuga, uh),
                                        {"1": a, "2": interno},
                                        metadata={"spice_k": kref, "papel": "fuga"}))
                nodo = interno
            else:
                nodo = a                    # k = ±1: sin fuga
            piezas.append(Component(libre("L"), "L", Quantity(lmag, uh),
                                    {"1": nodo, "2": b},
                                    metadata={"spice_k": kref, "papel": "magnetizante"}))
            piezas.append(Component(libre("T"), "T", Quantity(n, parse_unit("1")),
                                    {"1": nodo, "2": b, "3": L2.pins["1"],
                                     "4": L2.pins["2"]},
                                    metadata={"spice_k": kref, "papel": "ideal",
                                              "spice_k_grupo": grupo}))
            sustituye[l1r] = piezas
            sustituye[l2r] = []
            usados.update({l1r, l2r})
            inf.avisos.append(
                f"{kref}: {L1.ref}–{L2.ref} con k = {k} → equivalente exacto "
                f"(fuga {_spice_val(Quantity(lfuga, uh))}H, magnetizante "
                f"{_spice_val(Quantity(lmag, uh))}H, T ideal n = √(L2/L1)/k); "
                "al exportar se escriben de nuevo L1, L2 y K")
        except (CircuitError, EntradaInvalida, ValueError) as exc:
            inf.ignoradas.append((s, str(exc)))
    if not sustituye:
        return c
    nuevo = Circuit(c.name)
    for comp in c.components:
        r = comp.ref.upper()
        if r in sustituye:
            for p in sustituye[r]:
                nuevo.add(p)
        else:
            nuevo.add(dataclasses.replace(comp))
    return nuevo


def _avisa_trampas(s: str, inf: InformeSpice) -> None:
    """§7.6.4: las trampas de análisis de SPICE, dichas al importar."""
    toks = s.split()
    palabra = toks[0].upper()
    if palabra == ".TRAN":
        nums = [t for t in toks[1:] if t.upper() != "UIC"]
        if len(nums) < 4:
            inf.avisos.append(f"{s}: sin paso máximo (TMAX) el simulador puede submuestrear; "
                              "pon TMAX ≈ Tstop/50")
        if any(t.upper() == "UIC" for t in toks[1:]):
            inf.avisos.append(f"{s}: UIC salta el punto de trabajo y arranca de las IC= "
                              "de C y L (las que falten valen 0)")
    elif palabra == ".AC" and len(toks) >= 2:
        escala = toks[1].upper()
        if escala in ("DEC", "OCT"):
            por = "década" if escala == "DEC" else "octava"
            inf.avisos.append(f"{s}: «{toks[2] if len(toks) > 2 else '?'}» son puntos por "
                              f"{por}, no puntos totales")


def _guarda_expresion(original: str, comp) -> None:
    """Si el valor de una R/C/L/V/I era `{expr}`, se guarda en `metadata["expr"]`.

    Solo el valor principal (R/C/L: 4.º campo; V/I: el que sigue a `DC` o el
    4.º). La I se guarda con el signo del convenio canónico: `-(expr)`.
    """
    import re
    t = comp.type.upper()
    if t not in ("R", "C", "L", "V", "I"):
        return
    toks = re.findall(r"\{[^}]*\}|'[^']*'|\S+", original)
    cand = None
    if t in ("R", "C", "L") and len(toks) >= 4:
        cand = toks[3]
    elif t in ("V", "I"):
        if len(toks) >= 5 and toks[3].upper() == "DC":
            cand = toks[4]
        elif len(toks) >= 4:
            cand = toks[3]
    if not cand or cand[:1] not in "{'" or cand[-1:] not in "}'":
        return
    from academic_core.domain.circuits.circuits.parametros import limpia
    e = limpia(cand)
    comp.metadata["expr"] = f"-({e})" if t == "I" else e


def _sustituye(linea: str, entorno: dict) -> str:
    """`{expr}` y `'expr'` → su valor numérico (B.6 `.param`)."""
    import re

    def valor(m):
        v = evalua(m.group(0), entorno)
        txt = format(v.normalize(), "f") if v == v.to_integral_value() or \
            abs(v.adjusted()) < 30 else format(v, "e")
        return txt

    return re.sub(r"\{[^}]*\}|'[^']*'", valor, linea)


def _tierra_canonica(c: Circuit, inf: InformeSpice) -> Circuit:
    """`GND` (cualquier caja) → `0`, con aviso (§7.6.4).

    ngspice y LTspice tratan `gnd` como el nudo 0; PSpice estricto no. El
    modelo canónico también lo trata como tierra, así que se unifica en `0`
    y se dice, para que el netlist exportado sea el mismo en los tres.
    """
    import dataclasses
    hay = sorted({n for n in c.nets if n.upper() == "GND"})
    if not hay:
        return c

    def m(n):
        return "0" if isinstance(n, str) and n.upper() == "GND" else n

    nuevo = Circuit(c.name)
    nuevo.notes = c.notes
    nuevo.parametros = dict(c.parametros)
    for comp in c.components:
        params = dict(comp.parameters or {})
        for k in ("cp", "cn"):
            if k in params:
                params[k] = m(params[k])
        nuevo.add(dataclasses.replace(
            comp, pins={p: m(n) for p, n in comp.pins.items()}, parameters=params))
    inf.avisos.append(f"nudo {hay[0]} tratado como tierra 0 (como ngspice y LTspice; "
                      "en PSpice estricto solo 0 es tierra)")
    return nuevo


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
    if letra in ("R", "C", "L") and len(toks) >= 4:
        unidad = {"R": "ohm", "C": "F", "L": "H"}[letra]
        _aviso_m(toks[3], ref, letra, inf)
        comp = Component(ref, letra, _valor_spice(toks[3], unidad),
                         {"1": toks[1], "2": toks[2]})
        if len(toks) > 4:
            # TC=…, IC=…, m=… : se conservan (y se exportan) pero no se simulan
            comp.parameters["spice_extra"] = " ".join(toks[4:])
            inf.avisos.append(f"{ref}: «{' '.join(toks[4:])}» guardado en el "
                              "netlist, no simulado")
        c.add(comp)
    elif letra in ("V", "I") and len(toks) >= 4:
        _fuente(toks, c, inf)
    elif letra in ("E", "G") and len(toks) >= 6:
        # Eout+ out- cp cn ganancia | Gout+ out- cp cn transconductancia.
        # G entrega al revés que SPICE (igual que las I): se niega.
        from academic_core.domain.circuits.units import Quantity as _Q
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
        from academic_core.domain.circuits.units import Quantity as _Q
        unidad = "ohm" if letra == "H" else "1"
        valor = _valor_spice(toks[4], unidad)
        if letra == "F":
            valor = _Q(-valor.value, valor.unit)
            inf.avisos.append(
                f"{ref}: ganancia negada (convenio SPICE→canónico)")
        comp = Component(ref, letra, valor, {"+": toks[1], "-": toks[2]})
        comp.parameters.update({"control_ref": toks[3].upper()})
        c.add(comp)
    elif letra in ("D", "Q", "M", "J") and len(toks) >= 4:
        _semi([ref] + toks[1:], c, inf)
    elif letra == "K":
        raise EntradaInvalida(
            f"{ref}: acoplo K dentro de un subcircuito no se admite")
    elif letra == "T":
        raise EntradaInvalida(
            f"{ref}: línea de transmisión como elemento SPICE fuera de B.6 "
            f"(va por rf/lines.py)")
    elif letra == "O":
        raise EntradaInvalida(f"{ref}: el macromodelo de op-amp no es ideal")
    else:
        raise EntradaInvalida(f"línea incompleta: {s!r}")


def _aviso_m(tok: str, ref: str, letra: str, inf: InformeSpice) -> None:
    """§7.5/§7.6.4: `M` es mili en SPICE; se avisa donde es sospechosa."""
    import re
    m = re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?([Mm])(?![EeIi])\w*"
                     r"|\d+([Mm])\d+", tok)
    if not m:
        return
    letra_m = m.group(1) or m.group(2)
    if letra_m == "M" or letra == "R":
        inf.avisos.append(f"{ref}: «{tok}» se lee como MILI (en SPICE M = 10⁻³); "
                          "si querías mega escribe MEG")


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
        from academic_core.domain.circuits.units import Quantity as _Q
        valor = _Q(-valor.value, valor.unit)
        inf.avisos.append(f"{ref}: signo I negado (convenio SPICE→canónico)")
    comp = Component(ref, letra, valor, {"+": toks[1], "-": toks[2]})
    if ac is not None:
        # claves del motor de pequeña señal (`ac/small_signal.py`): magnitud y
        # fase por separado (antes «ac» = "1 0", que ese motor no sabe leer)
        comp.parameters["ac_mag"] = ac[0]
        comp.parameters["ac_phase"] = ac[1]
        # y la del RPS (`ac/problem.py` lee «phase», en grados): sin ella
        # «AC 10 30» perdía los 30° en silencio (trifásica, fuentes desfasadas)
        comp.parameters["phase"] = ac[1]
    if tran is not None:
        comp.parameters["tran"] = f"{tran[0]}{tran[1][len(tran[0]):]}"
        inf.avisos.append(f"{ref}: forma {tran[0]} guardada, no simulada")
    c.add(comp)


#: pines de cada dispositivo en el orden de la línea SPICE
_PINES_SEMI = {"D": ("A", "K"), "Q": ("C", "B", "E"), "M": ("D", "G", "S", "B"),
               "J": ("D", "G", "S")}


def _semi(toks: list, c: Circuit, inf: InformeSpice) -> None:
    """`D`, `Q`, `M`, `J` con su `.MODEL` (B.6), mapeado al motor.

    La tarjeta `.MODEL` va a `metadata` (los motores no la leen; la
    exportación sí) y los parámetros del motor a `parameters`
    (`spice_modelos.aplica`). Las resistencias parásitas (`RS`, `RB`…) se
    añaden como `R` en serie con un nudo interno y se marcan para no
    duplicarlas al exportar (el `.MODEL` ya las lleva).
    """
    from academic_core.domain.circuits.circuits import spice_modelos as SM
    ref = toks[0].upper()
    letra = ref[0]
    pines = _PINES_SEMI[letra]
    n = len(pines)
    if len(toks) < n + 1:
        raise EntradaInvalida(f"semiconductor incompleto: {' '.join(toks)!r}")
    nodos = dict(zip(pines, toks[1:n + 1]))
    resto = toks[n + 1:]
    if letra == "Q" and resto and resto[0].upper() not in inf.modelos \
            and len(resto) >= 2 and resto[1].upper() in inf.modelos:
        inf.avisos.append(f"{ref}: nudo de sustrato {resto[0]} ignorado (el motor es de 3 pines)")
        resto = resto[1:]
    nombre = resto[0].upper() if resto else ""
    instancia: dict[str, str] = {}
    sueltos = []
    for t in resto[1:]:
        if "=" in t:
            k, v = t.split("=", 1)
            instancia[k.strip().upper()] = v.strip()
        elif t.upper() == "OFF":
            sueltos.append(t)
        elif "AREA" not in instancia:
            instancia["AREA"] = t
        else:
            sueltos.append(t)
    otros = sorted(k for k in instancia if k not in ("AREA", "W", "L"))
    if otros or sueltos:
        inf.avisos.append(f"{ref}: {', '.join(otros + sueltos)} de la instancia guardados, "
                          "no simulados")
    md: dict = {"spice_instancia": " ".join(resto[1:])} if resto[1:] else {}
    if not nombre or nombre not in inf.modelos:
        if nombre:
            inf.avisos.append(f"{ref}: modelo {nombre} no declarado: sin parámetros del "
                              "motor, no se podrá resolver")
        else:
            inf.avisos.append(f"{ref}: sin modelo: sin parámetros del motor")
        if nombre:
            md["spice_model_name"] = nombre
        c.add(Component(ref, letra, None, nodos, {}, md))
        return
    modelo = inf.modelos[nombre]
    md.update({"spice_model": dict(modelo["params"]), "spice_model_name": nombre,
               "spice_model_type": modelo["tipo"]})
    try:
        params, series, avisos = SM.aplica(letra, ref, modelo, instancia, inf.parametros)
    except EntradaInvalida as exc:
        inf.avisos.append(f"{exc}: el elemento entra sin parámetros del motor")
        c.add(Component(ref, letra, None, nodos, {}, md))
        return
    inf.avisos.extend(avisos)
    pines_dispositivo = dict(nodos)
    if series:
        md["spice_nodos"] = dict(nodos)
        usados = {x.ref.upper() for x in c.components}
        k = 9400
        for pin, r in sorted(series.items()):
            while f"R{k}" in usados:
                k += 1
            interno = f"{ref}_{pin}i"
            c.add(Component(f"R{k}", "R", Quantity(r, parse_unit("ohm")),
                            {"1": nodos[pin], "2": interno}, {},
                            {"spice_serie_de": ref}))
            usados.add(f"R{k}")
            pines_dispositivo[pin] = interno
        inf.avisos.append(f"{ref}: resistencias parásitas en serie en "
                          f"{', '.join(sorted(series))} (nudos internos {ref}_<pin>i)")
    c.add(Component(ref, letra, None, pines_dispositivo, params, md))


def _instancia_x(toks: list, c: Circuit, inf: InformeSpice,
                 subs: dict) -> None:
    """Compatibilidad: una `X` de primer nivel sin parámetros."""
    _expande_x(toks, "", c, inf, subs, {}, ())


def _expande_x(toks: list, camino: str, c: Circuit, inf: InformeSpice,
               subs: dict, entorno: dict, pila: tuple) -> None:
    """`Xnombre n1 … SUB`: expansión plana, recursiva y con prefijo.

    Cada instancia tiene sus nudos internos (`X1_n`, `X1_X2_n` si está
    anidada) y sus refs canónicas nuevas. Un ciclo (`A` usa `B` que usa
    `A`) o más de `MAX_PROFUNDIDAD_SUBCKT` niveles se rechazan con motivo.
    """
    if len(toks) < 3:
        raise EntradaInvalida(f"instancia incompleta: {' '.join(toks)!r}")
    if any(t.upper() == "PARAMS:" or "=" in t for t in toks[1:]):
        raise EntradaInvalida(
            f"{toks[0]}: parámetros de instancia (PARAMS:) fuera de B.6")
    nombre = toks[-1].upper()
    if nombre not in subs:
        raise EntradaInvalida(
            f"{toks[0]}: subcircuito {nombre} no declarado")
    if nombre in pila:
        raise EntradaInvalida(
            f"{toks[0]}: subcircuito {nombre} recursivo "
            f"({' → '.join(pila + (nombre,))})")
    if len(pila) >= MAX_PROFUNDIDAD_SUBCKT:
        raise EntradaInvalida(
            f"{toks[0]}: más de {MAX_PROFUNDIDAD_SUBCKT} niveles de subcircuito")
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
    prefijo = f"{camino}{toks[0].upper()}_"
    internos = {t for l in sub.lineas for t in l.split()[1:]}
    for t in internos:
        if t.upper() == "GND":
            mapa.setdefault(t, t)          # tierra global, no interna
        mapa.setdefault(t, f"{prefijo}{t}")
    n_ok = 0
    for linea in sub.lineas:
        try:
            linea = _sustituye(linea, entorno)
            lt = linea.split()
            if lt and lt[0][:1].upper() == "X":
                hijos = [lt[0]] + [mapa.get(t, t) for t in lt[1:-1]] + [lt[-1]]
                _expande_x(hijos, prefijo, c, inf, subs, entorno, pila + (nombre,))
            else:
                _linea_sub(linea, nueva, mapa, c, inf)
            n_ok += 1
        except (CircuitError, EntradaInvalida, ValueError) as exc:
            inf.ignoradas.append((f"{prefijo}{linea}", str(exc)))
    inf.avisos.append(f"{camino}{toks[0]}: {nombre} expandido "
                      f"({n_ok} de {len(sub.lineas)} líneas)")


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


def _avisos_de_destino(circuito: Circuit, variante: str) -> list[str]:
    """Lo que el simulador de destino rechaza aunque ngspice lo trague (§7.6.3)."""
    from academic_core.domain.circuits.circuits.drc_electrico import flotantes
    avisos = [f"{h.ref or 'circuito'}: {h.motivo}; {variante} no podrá resolverlo"
              for h in flotantes(circuito) if h.codigo == "E-FLOTANTE"]
    if variante == "pspice":
        conexiones: dict[str, int] = {}
        for comp in circuito.components:
            if (comp.metadata or {}).get("spice_serie_de"):
                continue
            for red in comp.pins.values():
                conexiones[red] = conexiones.get(red, 0) + 1
        for red, n in sorted(conexiones.items()):
            if n < 2 and str(red).upper() not in ("0", "GND"):
                avisos.append(f"nudo {red}: una sola conexión; PSpice lo rechaza "
                              "(«Less than 2 connections at node»)")
    return avisos


def _modelo_desde_motor(comp: Component, omite_nulos: bool = False, prefijo: str = ""):
    """Tarjeta `.MODEL` equivalente a los parámetros del motor (o `None`).

    Inversa de `spice_modelos.aplica` con `W = L` y sin parásitas. `Vt` no
    es un parámetro de SPICE (sale de la temperatura): si no es el de 27 °C
    se avisa de que ngspice usará otro.
    """
    from academic_core.domain.circuits.circuits.spice_modelos import VT_TNOM
    t = comp.type.upper()
    pr = comp.parameters or {}

    def b(k):
        v = pr.get(k)
        return v.to_base() if isinstance(v, Quantity) else None

    nombre = f"M_{prefijo}{comp.ref.upper()}"
    aviso = ""
    try:
        if t == "D" and None not in (b("Is"), b("n"), b("Vt")):
            vt = b("Vt")
            texto = f"IS={b('Is')} N={b('n')}"
            tipo = "D"
        elif t == "Q" and None not in (b("Is"), b("Bf"), b("Br"), b("Nf"), b("Nr"), b("Vt")):
            vt = b("Vt")
            texto = (f"IS={b('Is')} BF={b('Bf')} BR={b('Br')} NF={b('Nf')} "
                     f"NR={b('Nr')}")
            tipo = str(pr.get("polarity", "NPN")).upper()
        elif t == "M" and None not in (b("Kp"), b("Vto")):
            vt = None
            signo = "" if str(pr.get("polarity", "NMOS")).upper() == "NMOS" else "-"
            texto = f"LEVEL=1 KP={b('Kp')} VTO={signo}{b('Vto')}"
            for clave, nombre_sp in (("Lambda", "LAMBDA"), ("Phi", "PHI"), ("Gamma", "GAMMA")):
                if b(clave) or not omite_nulos:
                    texto += f" {nombre_sp}={b(clave) or 0}"
            tipo = str(pr.get("polarity", "NMOS")).upper()
        elif t == "J" and None not in (b("Idss"), b("Vp")):
            vt = None
            vp = b("Vp")
            texto = f"BETA={b('Idss') / (vp * vp)} VTO=-{vp}"
            if b("Lambda") or not omite_nulos:
                texto += f" LAMBDA={b('Lambda') or 0}"
            tipo = "NJF" if str(pr.get("polarity", "NCHAN")).upper() == "NCHAN" else "PJF"
        else:
            return None
    except (ArithmeticError, TypeError):
        return None
    if vt is not None and abs(vt - VT_TNOM) > VT_TNOM * Decimal("1e-6"):
        aviso = (f"{comp.ref}: Vt = {vt} V no es kT/q a 27 °C; ngspice usará "
                 f"{VT_TNOM:.6g} V y el punto de trabajo diferirá")
    return nombre, tipo, texto, aviso


def genera_spice(circuito: Circuit) -> str:
    """Circuit → SPICE canónico (determinista, ordenado por ref)."""
    return genera_spice_informe(circuito)[0]


#: destinos de la exportación (§7.6.3); `ngspice` es el canónico
VARIANTES = ("ngspice", "ltspice", "pspice")

#: tabla de traducción de §7.6.3: (tema, ngspice, LTspice, PSpice, qué hace el exportador).
#: Solo recoge lo que el exportador emite. Las columnas de LTspice y PSpice
#: **no** se han contrastado con esos programas (no hay ninguno en el entorno):
#: se comprueban con ngspice en sus modos `ngbehavior=lt` y `ngbehavior=ps`.
TRADUCCION = (
    ("W y L del MOSFET sin escribir", "100 µm (DEFW/DEFL)", "depende del programa",
     "depende del programa",
     "ltspice/pspice: se escriben W=100u L=100u (lo que supuso la importación)"),
    ("LAMBDA, GAMMA, PHI del MOSFET nivel 1 generado", "LAMBDA=0 GAMMA=0 PHI=0",
     "defecto", "defecto",
     "ltspice/pspice: solo se escriben los no nulos (LAMBDA y GAMMA valen 0 por "
     "defecto; PHI no influye con GAMMA = 0)"),
    ("Parámetros de .MODEL importados", "tal cual", "mismo nombre si existe",
     "mismo nombre si existe", "se copian tal cual y se avisa"),
    ("Extras de R/C/L (TC=, IC=…)", "tal cual", "sin comprobar", "sin comprobar",
     "se copian tal cual y se avisa"),
    ("Nudo con una sola conexión", "lo resuelve si hay camino DC",
     "lo resuelve si hay camino DC", "error «Less than 2 connections»",
     "pspice: se avisa"),
    ("Nudo sin camino DC a tierra", "matriz singular", "matriz singular",
     "error «floating node»", "todas: se avisa"),
    ("Op-amp ideal O, transformador ideal T", "no existen", "no existen", "no existen",
     "comentario y aviso (igual en las tres)"),
    ("Tierra GND", "0", "0", "0", "siempre 0"),
    ("Sufijo M", "mili", "mili", "mili", "mega se escribe MEG; nunca F suelta (femto)"),
)


def expr_ngspice(expr: str) -> str:
    """La expresión con cada número escrito en decimal llano (`4k7` → `4700`).

    ngspice no lee la notación infija (`4k7`) dentro de `{…}` («Formula()
    error», comprobado con ngspice 42); el valor es el mismo, exacto, que da
    `spice_expr`.
    """
    from academic_core.domain.circuits.circuits.spice_expr import _numero, _tokens
    out = []
    for tipo, tok in _tokens(expr):
        if tipo == "num":
            v = _numero(tok).normalize()
            out.append(format(v, "f") if abs(v.adjusted()) < 20 else format(v, "E"))
        else:
            out.append(tok)
    return "".join(out)


def _expr_spice(comp, negado: bool = False) -> str | None:
    """El valor de la pieza como `{expresión}` si viene de `.param` (§7.2), o None.

    `negado` para I, G y F: el modelo canónico guarda su valor con el signo
    contrario al de SPICE, así que la expresión sale como `-(…)`.
    """
    expr = (comp.metadata or {}).get("expr")
    if not expr:
        return None
    if negado:
        import re
        m = re.fullmatch(r"-\((.*)\)", expr.strip())
        expr = m.group(1) if m and _parentesis_ok(m.group(1)) else f"-({expr})"
    return f"{{{expr_ngspice(expr)}}}"


def _parentesis_ok(t: str) -> bool:
    """¿Los paréntesis de `t` están equilibrados por sí solos? (`(a)-(b)` no lo está tras quitar los de fuera)."""
    n = 0
    for ch in t:
        n += ch == "("
        n -= ch == ")"
        if n < 0:
            return False
    return n == 0


def _lineas_param(parametros: dict) -> list[str]:
    """Los `.param` globales del circuito, en su orden de definición."""
    return [f".param {n}={{{expr_ngspice(e)}}}" for n, e in (parametros or {}).items()]


def _params_instancia(comp) -> str:
    """` params: a={…} b={…}` de un bloque con parámetros de instancia, o ''."""
    inst = (comp.parameters or {}).get("params") or {}
    if not inst:
        return ""
    return " params: " + " ".join(f"{n}={{{expr_ngspice(e)}}}" for n, e in inst.items())


def genera_spice_informe(circuito: Circuit, variante: str = "ngspice", *,
                         interfaces: dict | None = None,
                         prefijo_modelo: str = "",
                         con_param: bool = True) -> tuple[str, list]:
    """Circuit → (SPICE canónico, avisos de lo que el netlist no reproduce).

    `variante` elige el destino (`VARIANTES`); lo que cambia está en
    `TRADUCCION`. Las variantes `ltspice` y `pspice` no se han comprobado con
    esos programas, y el netlist lo dice en su cabecera.

    `interfaces` (hoja → pines en orden) lo pasa `genera_spice_jerarquico`:
    con él, un bloque `X` sale como instancia `X… nudos HOJA`; sin él, como
    comentario y aviso (no hay `.subckt` que lo defina). `prefijo_modelo`
    separa los `.MODEL` generados dentro de hojas distintas.

    La tierra (`0` o `GND`) sale siempre como `0`. Lo que SPICE no tiene
    como elemento (op-amp ideal `O`, transformador ideal `T` suelto) se
    escribe como comentario **y** se avisa: ese netlist ya no es el mismo
    circuito. Las bobinas acopladas que vinieron de una `K` se reescriben
    como `L1`, `L2` y `K` (no como su equivalente).
    """
    if variante not in VARIANTES:
        raise ValueError(f"variante SPICE desconocida: {variante!r}; "
                         f"se admiten {', '.join(VARIANTES)}")
    otra = variante != "ngspice"
    avisos: list[str] = []

    def g(n):
        return "0" if isinstance(n, str) and n.upper() == "GND" else n

    lineas = [f"* {circuito.name} [engcircuit/6.0]"]
    if otra:
        lineas.append(f"* destino: {variante} (traducción de §7.6.3; no contrastada "
                      f"con {variante}, solo con ngspice en modo compatible)")
    if con_param:
        lineas.extend(_lineas_param(circuito.parametros))
    propios: dict[str, tuple] = {}
    for comp in sorted(circuito.components, key=lambda c: c.ref.upper()):
        t = comp.type.upper()
        p = {k: g(v) for k, v in comp.pins.items()}
        md = comp.metadata or {}
        if md.get("spice_serie_de"):
            continue                      # la lleva el .MODEL del dispositivo (RS, RB…)
        if md.get("spice_k"):
            grupo = md.get("spice_k_grupo")
            if grupo:
                for clave in ("L1", "L2"):
                    ref, na, nb, val, extra = grupo[clave]
                    lineas.append(f"{ref.upper()} {g(na)} {g(nb)} {val}"
                                  + (f" {extra}" if extra else ""))
                lineas.append(f"{grupo['kref']} {grupo['L1'][0].upper()} "
                              f"{grupo['L2'][0].upper()} {grupo['k']}")
            continue
        if t in ("R", "C", "L"):
            extra = comp.parameters.get("spice_extra", "")
            if extra and otra:
                avisos.append(f"{comp.ref}: «{extra}» se copia tal cual; está escrito "
                              f"para ngspice y no se ha comprobado en {variante}")
            lineas.append(f"{comp.ref.upper()} {p['1']} {p['2']} "
                          f"{_expr_spice(comp) or _spice_val(comp.value)}"
                          + (f" {extra}" if extra else ""))
        elif t in ("V", "I"):
            extra = ""
            if comp.parameters.get("ac_mag") is not None:
                mag = comp.parameters["ac_mag"]
                mag = _spice_val(mag) if isinstance(mag, Quantity) else str(mag)
                extra += f" AC {mag} {comp.parameters.get('ac_phase', 0)}"
            elif comp.parameters.get("ac"):
                extra += f" AC {comp.parameters['ac']}"
            if comp.parameters.get("tran"):
                extra += f" {comp.parameters['tran']}"
                lineas.append(f"* {comp.ref.upper()}: transitorio no simulado")
            valor = _spice_val(comp.value)
            if t == "I":
                # deshace la negación de importación (convenio canónico→SPICE)
                from academic_core.domain.circuits.units import (
                    Quantity as _Q,
                )
                valor = _spice_val(_Q(-comp.value.value, comp.value.unit))
            valor = _expr_spice(comp, negado=(t == "I")) or valor
            lineas.append(f"{comp.ref.upper()} {p['+']} {p['-']} "
                          f"DC {valor}{extra}")
        elif t in ("E", "G"):
            valor = _spice_val(comp.value)
            if t == "G":
                from academic_core.domain.circuits.units import (
                    Quantity as _Q,
                )
                valor = _spice_val(_Q(-comp.value.value, comp.value.unit))
            valor = _expr_spice(comp, negado=(t == "G")) or valor
            lineas.append(f"{comp.ref.upper()} {p['+']} {p['-']} "
                          f"{g(comp.parameters.get('cp', '?'))} "
                          f"{g(comp.parameters.get('cn', '?'))} "
                          f"{valor}")
        elif t in ("H", "F"):
            valor = _spice_val(comp.value)
            if t == "F":
                from academic_core.domain.circuits.units import (
                    Quantity as _Q,
                )
                valor = _spice_val(_Q(-comp.value.value, comp.value.unit))
            valor = _expr_spice(comp, negado=(t == "F")) or valor
            lineas.append(f"{comp.ref.upper()} {p['+']} {p['-']} "
                          f"{comp.parameters.get('control_ref', '?')} "
                          f"{valor}")
        elif t in _PINES_SEMI:
            if md.get("spice_nodos"):
                p = {k: g(v) for k, v in md["spice_nodos"].items()}
            mod = md.get("spice_model_name") or comp.parameters.get("spice_model_name", "")
            if not mod:
                generado = _modelo_desde_motor(comp, omite_nulos=otra, prefijo=prefijo_modelo)
                if generado:
                    mod, tipo, texto_p, aviso = generado
                    propios[mod] = (tipo, texto_p)
                    if aviso:
                        avisos.append(aviso)
                else:
                    avisos.append(f"{comp.ref}: sin modelo ni parámetros del motor; "
                                  "SPICE pedirá una tarjeta .MODEL")
            extra = md.get("spice_instancia", "")
            if otra and t == "M":
                # la importación supuso el W = L = 100 µm de ngspice; fuera de
                # ngspice el defecto puede ser otro, así que se escribe
                palabras = {w.split("=")[0].upper() for w in extra.split() if "=" in w}
                extra = " ".join([extra] + [f"{k}=100u" for k in ("W", "L")
                                            if k not in palabras]).strip()
            nodos = " ".join(p[x] for x in _PINES_SEMI[t])
            lineas.append(f"{comp.ref.upper()} {nodos} {mod} {extra}".rstrip())
        elif t == "X" and interfaces is not None:
            hoja = str((comp.parameters or {}).get("sheet", ""))
            orden = interfaces.get(hoja)
            if orden is None or set(orden) != set(p):
                raise ValueError(f"{comp.ref}: la hoja {hoja!r} no está en la biblioteca "
                                 "o su interfaz no casa")
            lineas.append(f"{comp.ref.upper()} {' '.join(p[x] for x in orden)} {hoja}"
                          f"{_params_instancia(comp)}")
        elif t == "O":
            lineas.append(f"* {comp.ref.upper()} op-amp ideal (sin SPICE nativo)")
            avisos.append(f"{comp.ref}: el op-amp ideal no tiene elemento SPICE; sale "
                          "como comentario y el netlist ya no es el mismo circuito")
        elif t == "T":
            lineas.append(f"* {comp.ref.upper()} transformador ideal (sin SPICE nativo)")
            avisos.append(f"{comp.ref}: el transformador ideal no tiene elemento SPICE; "
                          "sale como comentario y el netlist ya no es el mismo circuito")
        else:
            lineas.append(f"* {comp.ref.upper()} ({t}) sin SPICE nativo")
            avisos.append(f"{comp.ref}: tipo {t} sin elemento SPICE; sale como comentario")
        if comp.parameters.get("tran") and t in ("V", "I"):
            avisos.append(f"{comp.ref}: forma {comp.parameters['tran'].split('(')[0]} "
                          "exportada tal cual (no la ha simulado este laboratorio)")
    # las tarjetas .MODEL de los semiconductores (antes se perdían al exportar)
    modelos = dict(propios)
    for comp in circuito.components:
        md = comp.metadata or {}
        fuente = md if md.get("spice_model_name") else comp.parameters
        nombre = fuente.get("spice_model_name")
        if nombre and nombre not in modelos:
            params = fuente.get("spice_model") or {}
            modelos[nombre] = (fuente.get("spice_model_type", comp.type.upper()),
                               " ".join(f"{k}={v}" for k, v in params.items()))
    for nombre in sorted(modelos):
        tipo, params = modelos[nombre]
        lineas.append(f".MODEL {nombre} {tipo}({params})")
        if otra and nombre not in propios and params:
            avisos.append(f".MODEL {nombre}: parámetros copiados con los nombres de "
                          f"ngspice ({params}); no se ha comprobado cada uno en {variante}")
    avisos.extend(_avisos_de_destino(circuito, variante))
    lineas.append(".OP")
    lineas.append(".end")
    return "\n".join(lineas) + "\n", avisos


def genera_spice_jerarquico(circuito: Circuit, biblioteca: dict,
                            variante: str = "ngspice") -> tuple[str, list]:
    """§7.6.3: el circuito con sus bloques como `.subckt` (sin aplanar).

    Cada hoja alcanzable sale una vez como `.subckt HOJA pines…`, con los
    pines en el orden de su interfaz; la tierra `0` es global en SPICE, igual
    que en `bloques.aplanar`. Los `.MODEL` van todos arriba (SPICE los ve desde
    dentro de los subcircuitos); los generados dentro de una hoja llevan su
    nombre (`M_HOJA_D1`). Antes de escribir se aplana una vez para que una hoja
    que falta, un ciclo o una interfaz que no casa den el mismo error explicado.
    """
    from academic_core.domain.circuits.circuits.bloques import aplanar
    plano = aplanar(circuito, biblioteca)               # valida (errores de §7.14)
    interfaces = {nombre: tuple(h.interfaz) for nombre, h in biblioteca.items()}
    usadas: list[str] = []

    def recorre(c: Circuit) -> None:
        for comp in c.components:
            if comp.type.upper() == "X":
                hoja = str((comp.parameters or {}).get("sheet", ""))
                if hoja not in usadas:
                    usadas.append(hoja)
                    recorre(biblioteca[hoja].circuito)

    recorre(circuito)
    modelos: dict[str, str] = {}
    avisos: list[str] = []

    def separa(texto: str, donde: str) -> list[str]:
        cuerpo = []
        for ln in texto.splitlines():
            if ln.startswith(".MODEL "):
                nombre = ln.split()[1]
                previo = modelos.setdefault(nombre, ln)
                if previo != ln:
                    avisos.append(f"{donde}: .MODEL {nombre} ya definido con otros "
                                  "parámetros; se queda el primero")
            elif ln in (".OP", ".end") or ln.startswith("* AVISO"):
                continue
            else:
                cuerpo.append(ln)
        return cuerpo

    def propios_de_la_hoja(a: str) -> bool:
        # flotantes y nudos de una conexión solo tienen sentido en el circuito
        # entero: una hoja suelta tiene sus pines «colgando» por construcción
        return "no podrá resolverlo" not in a and "una sola conexión" not in a

    texto, av = genera_spice_informe(circuito, variante, interfaces=interfaces)
    avisos.extend(a for a in av if propios_de_la_hoja(a))
    avisos.extend(_avisos_de_destino(plano, variante))
    arriba = separa(texto, "arriba")
    definiciones: list[str] = []
    for hoja in sorted(usadas):
        h = biblioteca[hoja]
        t_hoja, av = genera_spice_informe(h.circuito, variante, interfaces=interfaces,
                                          prefijo_modelo=f"{hoja.upper()}_",
                                          con_param=False)
        avisos.extend(f"hoja {hoja}: {a}" for a in av if propios_de_la_hoja(a))
        cuerpo = [ln for ln in separa(t_hoja, f"hoja {hoja}")
                  if not ln.startswith("* ") or "(sin SPICE nativo)" in ln
                  or "transitorio" in ln]
        # los `.param` de la hoja son sus valores por defecto (`params:`)
        defecto = (" params: " + " ".join(f"{n}={{{expr_ngspice(e)}}}"
                                          for n, e in h.circuito.parametros.items())
                   if h.circuito.parametros else "")
        definiciones += [f".subckt {hoja} {' '.join(h.interfaz)}{defecto}", *cuerpo,
                         f".ends {hoja}"]
    lineas = arriba + definiciones + [modelos[n] for n in sorted(modelos)] + [".OP", ".end"]
    return "\n".join(lineas) + "\n", avisos


__all__ = ["MAX_BYTES", "MAX_PROFUNDIDAD_SUBCKT", "TRADUCCION", "VARIANTES", "InformeSpice",
           "genera_spice", "genera_spice_informe", "genera_spice_jerarquico", "parse_spice"]
