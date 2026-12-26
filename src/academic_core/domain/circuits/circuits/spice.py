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
from decimal import Context, Decimal

from academic_core.domain.circuits.circuit import (
    Circuit, CircuitError, Component, _REF_RE,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida,
)
from academic_core.domain.circuits.circuits.spice_expr import (
    asignaciones, evalua, resuelve_parametros,
)
from academic_core.domain.circuits.units import (
    Quantity, parse_unit,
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
    #: (2026-11-08) las K de dentro de los subcircuitos, ya con las bobinas
    #: renombradas: se acoplan con las del nivel superior al final
    k_internas: list = field(default_factory=list)
    #: (2026-12-10) temperatura de simulación de `.temp` (°C); None = TNOM
    temperatura: object = None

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
    t = texto.strip().replace("Ω", "ohm").replace("Ω", "ohm").replace("\u03bc", "u").replace("\u00b5", "u")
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
    #: `PARAMS:` de la definición (los que una instancia puede dar): (nombre, expresión)
    params: list = field(default_factory=list)
    #: `.param` locales de la definición (no se dan desde la instancia)
    locales: list = field(default_factory=list)


#: §7.14/§19.2: tamaño máximo del texto importado y profundidad de subcircuitos
from academic_core.domain.circuits.circuits.formato import MAX_CIRCUIT_FILE_BYTES as MAX_BYTES  # noqa: E402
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
    texto = texto.replace("\u03bc", "\u00b5")                # la «μ» griega vale por la de micro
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
                cabeza, defectos = _separa_params(" ".join(resto[2:]))
                pines = cabeza.split()
                try:
                    pares_sub = _pares_params(defectos)
                except EntradaInvalida as exc:
                    inf.ignoradas.append((s, str(exc)))
                    continue
                en_sub = resto[1].upper()
                if en_sub in subs:
                    inf.avisos.append(f"{resto[1]}: subcircuito redefinido; vale el último")
                subs[en_sub] = _Subckt(resto[1], pines, [], pares_sub)
            else:
                inf.ignoradas.append((s, ".SUBCKT sin pines"))
            continue
        if palabra == ".ENDS":
            en_sub = None
            continue
        if palabra == ".PARAM":
            if en_sub is not None:
                # `.param` local: vale dentro de esa definición (tras sus PARAMS:)
                pares = asignaciones(s)
                if not pares:
                    inf.ignoradas.append((s, ".param sin «nombre=valor»"))
                subs[en_sub].locales.extend(pares)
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
    # ---- `.temp` antes que los elementos (puede ir después de ellos) -------
    temps = [s for s in principal if s.upper().split()[0] == ".TEMP"]
    if len(temps) == 1 and len(temps[0].split()) == 2:
        try:
            from academic_core.domain.circuits.circuits.spice_expr import evalua
            inf.temperatura = evalua(temps[0].split()[1], entorno)
        except EntradaInvalida as exc:
            inf.ignoradas.append((temps[0], f".temp ilegible: {exc}"))
    elif temps:
        for t_ in temps:
            inf.ignoradas.append((t_, "varias temperaturas (barrido) o .temp con varios valores: "
                                      "fuera de B.6"))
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
            elif palabra == ".TEMP":
                if inf.temperatura is not None:
                    inf.analisis.append(s)  # aplicada a los modelos D y Q (spice_modelos)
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
                _linea(linea, c, inf, subs, original=s)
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
    # (2026-11-08) una K que nombra bobinas renombradas (`LA` → `L9200`) las
    # buscaba por el nombre SPICE y no las encontraba: se traducen
    def _traduce(linea):
        t = linea.split()
        if len(t) == 4:
            t[1] = inf.renombrados.get(t[1].upper(), t[1])
            t[2] = inf.renombrados.get(t[2].upper(), t[2])
            return " ".join(t)
        return linea
    acoples = [_traduce(x) for x in acoples] + inf.k_internas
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


def _grupos_k(lineas: list, entorno: dict) -> list:
    """Las K cuyas bobinas salen en más de una K, por grupos conexos (cada grupo,
    la lista de sus líneas). Una pareja suelta no forma grupo."""
    toks = {}
    for s in lineas:
        try:
            t = _sustituye(s, entorno).split()
        except (CircuitError, EntradaInvalida, ValueError):
            continue
        if len(t) == 4:
            toks[s] = (t[1].upper(), t[2].upper())
    cuenta: dict = {}
    for a, b in toks.values():
        for x in (a, b):
            cuenta[x] = cuenta.get(x, 0) + 1
    multi = [s for s, (a, b) in toks.items() if cuenta[a] > 1 or cuenta[b] > 1]
    padre: dict = {}

    def raiz(x):
        while padre.setdefault(x, x) != x:
            x = padre[x]
        return x
    for s in multi:
        a, b = toks[s]
        padre[raiz(a)] = raiz(b)
    por_raiz: dict = {}
    for s in multi:
        por_raiz.setdefault(raiz(toks[s][0]), []).append(s)
    return list(por_raiz.values())


def _acopla_grupo(lineas: list, por_ref: dict, entorno: dict, inf, ya: dict) -> dict:
    """N bobinas con varias K (2026-11-08): equivalente exacto por modos.

    Con la matriz de inductancias `L` (L_ii = L_i, L_ij = k_ij·√(L_i·L_j), 0 si no
    hay K) semidefinida positiva, `L = Λ·D·Λᵀ` (Λ triangular inferior con 1 en la
    diagonal). Cada modo j con `D_j > 0` es una bobina `D_j` entre un nodo propio y
    masa; cada bobina k es la serie de los secundarios de transformadores ideales
    `T` de razón `Λ_kj` (j ≤ k) cuyos primarios están en paralelo con el modo j.
    Así `i_modo = Λᵀ·i` y `v = Λ·D·i_modo' = L·i'`, exacto en la forma (las raíces
    y la factorización a 50 cifras). El modo está aislado por los `T`: atarlo a masa
    no cambia nada y evita el nodo flotante. Vale en DC, alterna y transitorio."""
    from decimal import localcontext
    ks = []
    for s in lineas:
        toks = _sustituye(s, entorno).split()
        kref, l1r, l2r = toks[0].upper(), toks[1].upper(), toks[2].upper()
        k = evalua(toks[3], entorno)
        if not (Decimal(-1) <= k <= Decimal(1)):
            raise EntradaInvalida(f"{kref}: |k| = {k} > 1 no es físico")
        for lr in (l1r, l2r):
            if lr not in por_ref or por_ref[lr].type.upper() != "L":
                raise EntradaInvalida(f"{kref}: {lr} no es una bobina del circuito "
                                      "(K dentro de subcircuitos no se admite)")
            if lr in ya:
                raise EntradaInvalida(f"{kref}: {lr} ya está en otro acoplo")
        if l1r == l2r:
            raise EntradaInvalida(f"{kref}: acopla {l1r} consigo misma")
        ks.append((kref, l1r, l2r, k))
    bobinas = sorted({x for _k, a, b, _v in ks for x in (a, b)})
    idx = {r: i for i, r in enumerate(bobinas)}
    n = len(bobinas)
    with localcontext() as ctx:
        ctx.prec = 60
        val = [por_ref[r].value.to_base() for r in bobinas]
        if any(v <= 0 for v in val):
            raise EntradaInvalida("las bobinas acopladas tienen que ser > 0")
        L = [[val[i] if i == j else Decimal(0) for j in range(n)] for i in range(n)]
        for kref, a, b, k in ks:
            i, j = idx[a], idx[b]
            if L[i][j] != 0:
                raise EntradaInvalida(f"{kref}: {a}–{b} ya tienen otra K")
            L[i][j] = L[j][i] = k * (val[i] * val[j]).sqrt()
        escala = max(val)
        tol = escala * Decimal("1e-40")
        lam = [[Decimal(0)] * n for _ in range(n)]
        D = [Decimal(0)] * n
        for j in range(n):
            D[j] = L[j][j] - sum(lam[j][m] ** 2 * D[m] for m in range(j))
            lam[j][j] = Decimal(1)
            if D[j] < -tol:
                raise EntradaInvalida(
                    f"{', '.join(k[0] for k in ks)}: la matriz de inductancias no es "
                    f"semidefinida positiva (pivote {D[j]:.3g} H): no es físico")
            for i in range(j + 1, n):
                resto = L[i][j] - sum(lam[i][m] * lam[j][m] * D[m] for m in range(j))
                if abs(D[j]) <= tol:
                    if abs(resto) > tol:
                        raise EntradaInvalida(
                            f"{', '.join(k[0] for k in ks)}: la matriz de inductancias no "
                            f"es semidefinida positiva: no es físico")
                    lam[i][j] = Decimal(0)
                else:
                    lam[i][j] = resto / D[j]
        D = [+d for d in D]
        lam = [[+v for v in fila] for fila in lam]
    usados = set(por_ref) | {p.ref.upper() for ps in ya.values() for p in ps}

    def libre(letra, base=9400):
        while f"{letra}{base}" in usados:
            base += 1
        usados.add(f"{letra}{base}")
        return f"{letra}{base}"
    nombre = ks[0][0]
    uh = parse_unit("H")
    grupo = {"bobinas": [[por_ref[r].ref, por_ref[r].pins["1"], por_ref[r].pins["2"],
                          _spice_val(por_ref[r].value),
                          por_ref[r].parameters.get("spice_extra", "")] for r in bobinas],
             "ks": [[kref, por_ref[a].ref, por_ref[b].ref, str(k)] for kref, a, b, k in ks]}
    out: dict = {r: [] for r in bobinas}
    primero = True
    for j in range(n):
        if abs(D[j]) <= tol:
            continue                         # modo nulo (|k| = 1): no lleva nada
        modo = f"{nombre}_m{j}"
        md = {"spice_k": nombre, "papel": f"modo {j}"}
        if primero:
            md["spice_k_grupo_n"] = grupo
            primero = False
        out[bobinas[0]].append(Component(libre("L"), "L", Quantity(D[j], uh),
                                         {"1": modo, "2": "0"}, metadata=md))
    for k, r in enumerate(bobinas):
        a, b = por_ref[r].pins["1"], por_ref[r].pins["2"]
        devanados = [j for j in range(k + 1) if abs(D[j]) > tol and lam[k][j] != 0]
        if not devanados:
            # la bobina no ve ningún modo (L_kk = 0 no se admite): no llega aquí
            raise EntradaInvalida(f"{r}: sin modo que la represente")  # pragma: no cover
        nudo = a
        for m, j in enumerate(devanados):
            sig = b if m == len(devanados) - 1 else f"{nombre}_{r}_{m}"
            out[r].append(Component(libre("T"), "T", Quantity(lam[k][j], parse_unit("1")),
                                    {"1": f"{nombre}_m{j}", "2": "0", "3": nudo, "4": sig},
                                    metadata={"spice_k": nombre, "papel": f"{r} modo {j}"}))
            nudo = sig
    inf.avisos.append(
        f"{', '.join(k[0] for k in ks)}: {n} bobinas acopladas ({', '.join(bobinas)}) → "
        f"equivalente exacto por modos (L = Λ·D·Λᵀ: {sum(1 for d in D if abs(d) > tol)} "
        f"bobinas de modo y transformadores ideales); al exportar se escriben de nuevo "
        f"las L y las K")
    return out


def _acopla(c: Circuit, lineas: list, entorno: dict, inf: InformeSpice) -> Circuit:
    """`Kname L1 L2 k` → equivalente exacto con el transformador ideal `T`.

    Bobinas acopladas (puntos en el primer nodo de cada L, como SPICE):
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
    # (2026-11-08) una bobina en dos o más K: el grupo entero va a `_acopla_grupo`
    # (antes se rehusaba); las parejas sueltas siguen con su equivalente de siempre
    grupos = _grupos_k(lineas, entorno)
    en_grupo = {s for g in grupos for s in g}
    for g in grupos:
        try:
            sustituye.update(_acopla_grupo(g, por_ref, entorno, inf, sustituye))
        except (CircuitError, EntradaInvalida, ValueError) as exc:
            for s in g:
                inf.ignoradas.append((s, str(exc)))
    for s in lineas:
        if s in en_grupo:
            continue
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

    ngspice y LTspice tratan `gnd` como el nodo 0; PSpice estricto no. El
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
    inf.avisos.append(f"nodo {hay[0]} tratado como tierra 0 (como ngspice y LTspice; "
                      "en PSpice estricto solo 0 es tierra)")
    return nuevo


def _lee_model(s: str, inf: InformeSpice) -> None:
    partes = s.split(None, 2)
    if len(partes) < 3:
        inf.ignoradas.append((s, ".MODEL incompleto"))
        return
    _dir, nombre, resto = partes
    import re
    m = re.match(r"\s*([A-Za-z]+)\s*(.*)$", resto, re.DOTALL)
    tipo = (m.group(1).upper() if m else "") or "?"
    dentro = m.group(2).strip() if m else ""
    fuera = re.sub(r"\{[^}]*\}|'[^']*'", "", dentro)
    if fuera.count("(") != fuera.count(")") or fuera.count("(") > 1:
        inf.ignoradas.append((s, ".MODEL con paréntesis sin cerrar"))
        return
    if dentro.startswith("(") and ")" in fuera:
        # `(…)` y lo que siga tras el paréntesis (una continuación `+` fuera de él)
        cierre = dentro.rindex(")")
        dentro = dentro[1:cierre] + " " + dentro[cierre + 1:]
    params = {}
    # `CLAVE=valor`, con `{expr}` o `'expr'` (que pueden llevar espacios) y
    # comas o blancos entre pares (PSpice y LTspice escriben ambas cosas)
    for k, v in re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(\{[^}]*\}|'[^']*'|[^\s,()]+)",
                           dentro):
        params[k.upper()] = v.strip()
    inf.modelos[nombre.upper()] = {"tipo": tipo, "params": params}


def _linea_t(toks: list, c: Circuit, inf: InformeSpice) -> None:
    """§8.13: `Txxx n1 n2 n3 n4 Z0=… TD=…` o `… Z0=… F=… [NL=…]` (línea sin
    pérdidas de SPICE; desde el 2026-12-02 también con la longitud eléctrica)
    → componente `Z` (aquí la T es el transformador)."""
    import re
    if len(toks) < 5:
        raise EntradaInvalida(f"{toks[0]}: línea T con menos de 4 nodos")
    resto = " ".join(toks[5:])
    pares = {k.upper(): v for k, v in re.findall(r"(\w+)\s*=\s*(\S+)", resto)}
    sobra = set(pares) - {"Z0", "TD", "F", "NL"}
    forma_td = {"Z0", "TD"} == set(pares)
    forma_f = "Z0" in pares and "F" in pares and "TD" not in pares
    if sobra or not (forma_td or forma_f) or \
            re.sub(r"(\w+)\s*=\s*(\S+)", "", resto).strip():
        raise EntradaInvalida(f"{toks[0]}: línea T con Z0= y TD=, o con Z0=, F= y NL= "
                              f"(hay {resto!r})")
    params = {"Z0": _valor_spice(pares["Z0"], "ohm")}
    if forma_td:
        params["TD"] = _valor_spice(pares["TD"], "s")
    else:
        params["F"] = _valor_spice(pares["F"], "Hz")
        if "NL" in pares:
            params["NL"] = _valor_spice(pares["NL"], "1")
    _anade_linea(toks, c, inf, params, "línea ideal de SPICE")


def _linea_ltra(toks: list, c: Circuit, inf: InformeSpice) -> None:
    """2026-12-02: `Oxxx n1 n2 n3 n4 modelo` con `.MODEL modelo LTRA(R= L= G= C=
    LEN=)` (línea con pérdidas de SPICE) → `Z` con Z0 = √(L/C), TD = √(LC)·LEN y
    las pérdidas totales R·LEN y G·LEN. Sin L o sin C (línea RC o LC sin
    inductancia) no es una `Z`: se rehúsa."""
    from decimal import localcontext
    if len(toks) != 6 or toks[5].upper() not in inf.modelos or \
            inf.modelos[toks[5].upper()]["tipo"] != "LTRA":
        raise EntradaInvalida(f"{toks[0]}: O es la línea con pérdidas de SPICE (Oxxx n1 n2 "
                              "n3 n4 modelo, con .MODEL LTRA); el op-amp ideal no se lee así")
    mp = inf.modelos[toks[5].upper()]["params"]
    sobra = set(mp) - {"R", "L", "G", "C", "LEN"}
    if sobra:
        raise EntradaInvalida(f"{toks[0]}: parámetros LTRA que no se leen: {sorted(sobra)}")
    val = {k: evalua(mp.get(k, "0"), {}) for k in ("R", "L", "G", "C")}
    largo = evalua(mp.get("LEN", "1"), {})
    if val["L"] <= 0 or val["C"] <= 0 or largo <= 0 or val["R"] < 0 or val["G"] < 0:
        raise EntradaInvalida(f"{toks[0]}: LTRA con L > 0, C > 0, LEN > 0 y R, G ≥ 0 "
                              "(una línea RC sin L no es una Z)")
    with localcontext() as ctx:
        ctx.prec = 50
        z0 = (val["L"] / val["C"]).sqrt()
        td = (val["L"] * val["C"]).sqrt() * largo
        params = {"Z0": _valor_spice(str(z0), "ohm"), "TD": _valor_spice(str(td), "s")}
        if val["R"] > 0:
            params["R"] = _valor_spice(str(val["R"] * largo), "ohm")
        if val["G"] > 0:
            params["G"] = _valor_spice(str(val["G"] * largo), "S")
    _anade_linea(toks, c, inf, params, "línea LTRA de SPICE")


def _anade_linea(toks: list, c: Circuit, inf: InformeSpice, params: dict, que: str) -> None:
    import re
    usados = {x.ref.upper() for x in c.components}
    nombre = toks[0].upper()
    ref = nombre[1:] if re.fullmatch(r"[TO]Z\d+", nombre) and nombre[1:] not in usados \
        else None
    if ref is None:
        k = 9200
        while f"Z{k}" in usados:
            k += 1
        ref = f"Z{k}"
    if ref != nombre[1:]:
        inf.renombrados[nombre] = ref
    inf.avisos.append(f"{toks[0]}: {que} → {ref} (tipo Z)")
    c.add(Component(ref, "Z", None, dict(zip(("1", "2", "3", "4"), toks[1:5])), params))


def _linea(s: str, c: Circuit, inf: InformeSpice, subs: dict, original: str = "") -> None:
    toks = s.split()
    if not toks:
        return
    ref = toks[0].upper()
    letra = ref[0]
    if letra == "X":
        _instancia_x(toks, c, inf, subs)
        return
    if letra == "T":
        _linea_t(toks, c, inf)
        return
    if letra == "O" and len(toks) == 6 and toks[5].upper() in inf.modelos:
        _linea_ltra(toks, c, inf)
        return
    if not _REF_RE.match(ref) or _REF_RE.match(ref).group(1) != letra:
        # SPICE admite VHELP; el modelo canónico exige LETRA+dígitos
        ref = _renombra(letra, c, inf, toks[0])
        toks = [ref] + toks[1:]
    if letra not in "RCLVIEGFHQMJDOTK":
        raise EntradaInvalida(f"elemento {toks[0]!r} fuera de B.6")
    if letra == "O" and len(toks) == 4:
        # sintaxis propia (CI-3): «O1 n+ n− salida», tres nodos y sin modelo, es el op-amp
        # ideal. No choca con SPICE: allí la O lleva cuatro nodos y un .MODEL LTRA.
        c.add(Component(ref, "O", None, {"+": toks[1], "-": toks[2], "o": toks[3]}))
        inf.avisos.append(f"{ref}: op-amp ideal (sintaxis de este laboratorio: O n+ n− salida)")
        return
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
        _semi([ref] + toks[1:], c, inf, original)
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
    # «AC 1 SIN(0 1 1k)»: lo que sigue a la magnitud solo es la fase si no es una palabra (DC o la onda)
    palabra = r"(?!(?:DC|SIN|PULSE|PWL|EXP|SFFM|AM)\b)"
    m = re.search(r"\bAC(?=\s|$)(?:\s+" + palabra + r"([^\s]+)(?:\s+" + palabra + r"([^\s]+))?)?", up)
    if m:
        try:
            ac = (_valor_spice(m.group(1) or "1", unidad),      # «AC» a secas vale 1, como en SPICE
                  m.group(2) or "0")
        except EntradaInvalida:
            pass
    for w in ("SIN", "PULSE", "PWL", "EXP", "SFFM", "AM"):
        m = re.search(r"\b" + w + r"\s*\(", up)
        if m:
            fin = up.find(")", m.start())
            tran = (w, up[m.start():fin + 1 if fin >= 0 else len(up)])
            break
    if dc is None and (ac is not None or tran is not None):
        # «V1 a 0 5 AC 1», «V1 a 0 5 SIN(…)»: el valor pelado de delante es la continua
        try:
            dc = _valor_spice(toks[3], unidad)
        except EntradaInvalida:
            pass
    inicial = Decimal(0)
    if dc is None and tran is not None:
        # sin DC, en continua SPICE toma lo que vale la onda en t = 0
        from academic_core.domain.circuits.circuits.ondas_spice import en_cero
        try:
            inicial = en_cero(f"{tran[0]}{tran[1][len(tran[0]):]}")
        except EntradaInvalida:         # una onda que no se sabe simular
            pass
    valor = dc if dc is not None else (ac[0] if ac else None)
    solo_ac = dc is None and ac is not None
    if valor is None and not any(
            k in up for k in ("DC", "AC", "SIN", "PULSE", "PWL", "EXP",
                              "SFFM", "AM")):
        # valor pelado ("VHELP 10 0 0"): es DC sin palabra
        try:
            valor = _valor_spice(toks[3], unidad)
        except EntradaInvalida:
            pass
    if valor is None and tran is not None:
        valor = Quantity(inicial, parse_unit(unidad))
        inf.avisos.append(f"{ref}: sin DC explícito, en continua vale {inicial} {unidad} (la onda en t = 0, como en SPICE)")
    if valor is None:
        raise EntradaInvalida(
            f"{ref}: sin DC ni AC legible ({resto!r})")
    if letra == "I":
        # convenio SPICE→canónico (ver módulo): se niega el valor
        from academic_core.domain.circuits.units import Quantity as _Q
        valor = _Q(-valor.value, valor.unit)
        inf.avisos.append(f"{ref}: signo I negado (convenio SPICE→canónico)")
    comp = Component(ref, letra, valor, {"+": toks[1], "-": toks[2]})
    if solo_ac:
        # en SPICE vale 0 V de continua, o lo que valga su onda en t = 0 (CI-4). `value` sigue siendo la amplitud porque los
        # análisis en alterna la leen de ahí; quien resuelva en continua mira esta marca
        comp.metadata["solo_ac"] = True
        if inicial:
            comp.metadata["continua"] = str(-inicial if letra == "I" else inicial)
    if ac is not None:
        # claves del motor de pequeña señal (`ac/small_signal.py`): magnitud y
        # fase por separado (antes «ac» = "1 0", que ese motor no sabe leer)
        # la I, con el mismo convenio que su valor de continua: sin negarla salía a 180°
        comp.parameters["ac_mag"] = Quantity(-ac[0].value, ac[0].unit) if letra == "I" else ac[0]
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


def _semi(toks: list, c: Circuit, inf: InformeSpice, original: str = "") -> None:
    """`D`, `Q`, `M`, `J` con su `.MODEL` (B.6), mapeado al motor.

    La tarjeta `.MODEL` va a `metadata` (los motores no la leen; la
    exportación sí) y los parámetros del motor a `parameters`
    (`spice_modelos.aplica`). Las resistencias parásitas (`RS`, `RB`…) se
    añaden como `R` en serie con un nodo interno y se marcan para no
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
        inf.avisos.append(f"{ref}: nodo de sustrato {resto[0]} ignorado (el motor es de 3 pines)")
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
    # los `{expr}` de la instancia (AREA, W, L) antes de sustituirlos (§7.2)
    instancia_cruda = dict(instancia)
    resto_crudo = list(resto)
    if original and resto:        # sin nombre de modelo no hay nada que recuperar (y se rehúsa abajo)
        import re
        crudos_t = re.findall(r"(?:[^\s{']|\{[^}]*\}|'[^']*')+", original)
        if len(crudos_t) == len(toks):
            resto_c = crudos_t[len(toks) - len(resto):]
            resto_crudo = [resto_c[0]]
            area_vista = False
            for t_c, t in zip(resto_c[1:], resto[1:]):
                if "=" in t_c and "=" in t:
                    k, v = t_c.split("=", 1)
                    instancia_cruda[k.strip().upper()] = v.strip()
                    resto_crudo.append(t_c)
                elif t.upper() != "OFF" and t == instancia.get("AREA") and not area_vista:
                    instancia_cruda["AREA"] = t_c
                    area_vista = True
                    # ngspice 42 no lee un AREA posicional con llaves («could not
                    # find a valid modelname», comprobado): sale como area={…}
                    resto_crudo.append(f"area={t_c}" if _es_expr(t_c) else t_c)
                else:
                    resto_crudo.append(t_c)
    # la instancia se reexporta con sus llaves: si se sustituyeran, el netlist
    # dejaría de seguir al `.param` (el AREA={ar} saldría como el número de entonces)
    md: dict = {"spice_instancia": " ".join(resto_crudo[1:])} if resto[1:] else {}
    otros = sorted(k for k in instancia
                   if k not in ("AREA", "W", "L") + (("PJ",) if letra == "D" else ())
                   + (("NRD", "NRS") if letra == "M" else ()))
    if otros or sueltos:
        inf.avisos.append(f"{ref}: {', '.join(otros + sueltos)} de la instancia guardados, "
                          "no simulados")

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
        params, series, avisos = SM.aplica(letra, ref, modelo, instancia, inf.parametros,
                                           inf.temperatura, modula_base=True)
    except EntradaInvalida as exc:
        inf.avisos.append(f"{exc}: el elemento entra sin parámetros del motor")
        c.add(Component(ref, letra, None, nodos, {}, md))
        return
    inf.avisos.extend(avisos)
    try:
        din, av = SM.dinamica(letra, ref, modelo, instancia, inf.parametros)
    except EntradaInvalida as exc:
        din, av = None, [f"{exc}: parte dinámica no importada"]
    inf.avisos.extend(av)
    if din:
        md["dinamica"] = din
    exprs = _expresiones_de_modelo(letra, ref, modelo, instancia_cruda, params, inf)
    if exprs:
        md["expr_params"] = exprs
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
                          f"{', '.join(sorted(series))} (nodos internos {ref}_<pin>i)")
    c.add(Component(ref, letra, None, pines_dispositivo, params, md))


def _es_expr(v) -> bool:
    v = str(v or "").strip()
    return len(v) >= 2 and v[0] in "{'" and v[-1] in "}'"


def _expresiones_de_modelo(letra: str, ref: str, modelo: dict, instancia: dict,
                           params: dict, inf: InformeSpice) -> dict:
    """§7.2: los parámetros del motor que salen de un `{expr}` de la tarjeta `.MODEL`.

    Misma correspondencia que `spice_modelos.aplica` (AREA, W/L, VTO normalizado a la polaridad,
    BETA·VTO² del JFET), escrita como expresión para que el editor la
    recalcule al cambiar un `.param`. Lo que no se sigue (RS, RB… por
    expresión) se avisa: queda con el valor del momento de importar.
    """
    from academic_core.domain.circuits.circuits.parametros import limpia
    from academic_core.domain.circuits.circuits.spice_modelos import DEFECTOS
    crudos = {k.upper(): v for k, v in modelo["params"].items()}
    if not any(_es_expr(v) for v in crudos.values()) and not any(
            _es_expr(v) for v in instancia.values()):
        return {}

    def raw(k):
        v = crudos.get(k, DEFECTOS[letra].get(k, "0"))
        return f"({limpia(v)})" if _es_expr(v) else f"({v})"

    def inst(k, defecto):
        v = instancia.get(k, defecto)
        return f"({limpia(v)})" if _es_expr(v) else f"({v})"

    def hay(*ks):
        return any(_es_expr(crudos.get(k)) for k in ks)

    area = inst("AREA", "1")
    con_area = area != "(1)" or _es_expr(instancia.get("AREA"))
    out: dict = {}
    if letra in ("D", "Q"):
        if hay("IS") or _es_expr(instancia.get("AREA")):
            out["Is"] = f"{raw('IS')}*{area}" if con_area else limpia(raw("IS"))
        directos = {"N": "n"} if letra == "D" else {"BF": "Bf", "BR": "Br", "NF": "Nf",
                                                   "NR": "Nr"}
        for sp, motor in directos.items():
            if hay(sp):
                out[motor] = limpia(crudos[sp])
    elif letra == "M":
        if hay("KP") or _es_expr(instancia.get("W")) or _es_expr(instancia.get("L")):
            out["Kp"] = f"{raw('KP')}*{inst('W', '100u')}/{inst('L', '100u')}"
        if hay("VTO"):
            # umbral normalizado a la polaridad (|VTO| en acumulación; ≤ 0 en vaciamiento)
            pmos = str(params.get("polarity", "NMOS")).upper() == "PMOS"
            out["Vto"] = f"-{raw('VTO')}" if pmos else raw("VTO")
        for sp, motor in (("LAMBDA", "Lambda"), ("PHI", "Phi"), ("GAMMA", "Gamma")):
            if hay(sp):
                out[motor] = limpia(crudos[sp])
    elif letra == "J":
        if hay("BETA", "VTO") or _es_expr(instancia.get("AREA")):
            out["Idss"] = f"{raw('BETA')}*{raw('VTO')}*{raw('VTO')}*{area}"
        if hay("VTO"):
            out["Vp"] = f"-{raw('VTO')}"
        if hay("LAMBDA"):
            out["Lambda"] = limpia(crudos["LAMBDA"])
    fijos = sorted(k for k in ("RS", "RB", "RC", "RE", "RD") if hay(k))
    if fijos:
        inf.avisos.append(f"{ref}: {', '.join(fijos)} por expresión: la resistencia en serie "
                          "queda con su valor al importar (no se recalcula al cambiar .param)")
    # comprobación cerrada: la expresión da lo mismo que `aplica` (si no, se descarta)
    from academic_core.domain.circuits.circuits.parametros import valor_modelo
    for k, e in list(out.items()):
        try:
            v = valor_modelo(letra, k, e, inf.parametros)
        except EntradaInvalida as exc:
            inf.avisos.append(f"{ref}: {k} = {{{e}}} no se puede seguir ({exc}); queda fijo")
            del out[k]
            continue
        objetivo = params.get(k)
        if objetivo is None or abs(v.value - objetivo.to_base()) > abs(objetivo.to_base()) * Decimal("1e-40"):
            inf.avisos.append(f"{ref}: {k} = {{{e}}} no reproduce el valor importado; queda fijo")
            del out[k]
    return out


def _instancia_x(toks: list, c: Circuit, inf: InformeSpice,
                 subs: dict) -> None:
    """Compatibilidad: una `X` de primer nivel sin parámetros."""
    _expande_x(toks, "", c, inf, subs, {}, ())


def _expande_x(toks: list, camino: str, c: Circuit, inf: InformeSpice,
               subs: dict, entorno: dict, pila: tuple) -> None:
    """`Xnombre n1 … SUB`: expansión plana, recursiva y con prefijo.

    Cada instancia tiene sus nodos internos (`X1_n`, `X1_X2_n` si está
    anidada) y sus refs canónicas nuevas. Un ciclo (`A` usa `B` que usa
    `A`) o más de `MAX_PROFUNDIDAD_SUBCKT` niveles se rechazan con motivo.
    """
    cabeza, resto_params = _separa_params(" ".join(toks))
    toks = cabeza.split()
    inst_pares = _pares_params(resto_params)
    if len(toks) < 3:
        raise EntradaInvalida(f"instancia incompleta: {' '.join(toks)!r}")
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
            f"{toks[0]}: {len(toks) - 2} nodos para {len(sub.pines)} pines")
    entorno = _entorno_sub(toks[0], sub, inst_pares, entorno)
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

    # cada instancia tiene sus nodos internos: X1_n, X2_n (antes las dos
    # instancias compartían `n` y el circuito importado era otro)
    prefijo = f"{camino}{toks[0].upper()}_"
    internos = {t for l in sub.lineas
                for t in (_separa_params(l)[0] if l[:1].upper() == "X" else l).split()[1:]}
    for t in internos:
        if t.upper() == "GND":
            mapa.setdefault(t, t)          # tierra global, no interna
        mapa.setdefault(t, f"{prefijo}{t}")
    n_ok = 0
    pendientes = []
    for linea in sub.lineas:
        try:
            linea = _sustituye(linea, entorno)
            lt = linea.split()
            if lt and lt[0][:1].upper() == "K":
                # (2026-11-08: antes se rehusaba) se acopla al final, con las
                # bobinas de esta instancia ya renombradas
                if len(lt) != 4:
                    raise EntradaInvalida("K pide «Kname L1 L2 k» (una pareja por línea)")
                pendientes.append((linea, lt))
                n_ok += 1
                continue
            if lt and lt[0][:1].upper() == "X":
                cab, par = _separa_params(linea)
                lt = cab.split()
                hijos = [lt[0]] + [mapa.get(t, t) for t in lt[1:-1]] + [lt[-1]]
                if par:
                    hijos += ["params:", par]
                _expande_x(hijos, prefijo, c, inf, subs, entorno, pila + (nombre,))
            else:
                _linea_sub(linea, nueva, mapa, c, inf)
            n_ok += 1
        except (CircuitError, EntradaInvalida, ValueError) as exc:
            inf.ignoradas.append((f"{prefijo}{linea}", str(exc)))
    locales = {k.upper(): v for k, v in refmap.items()}
    for linea, lt in pendientes:
        l1, l2 = locales.get(lt[1].upper()), locales.get(lt[2].upper())
        if l1 is None or l2 is None or not l1.startswith("L") or not l2.startswith("L"):
            inf.ignoradas.append((f"{prefijo}{linea}", f"{lt[0]}: {lt[1]} o {lt[2]} no es una "
                                                        f"bobina de {nombre}"))
            n_ok -= 1
            continue
        inf.k_internas.append(f"{nueva(lt[0])} {l1} {l2} {lt[3]}")
    inf.avisos.append(f"{camino}{toks[0]}: {nombre} expandido "
                      f"({n_ok} de {len(sub.lineas)} líneas)")


def _separa_params(texto: str) -> tuple[str, str]:
    """`n1 n2 SUB params: a=1 b={x}` → (`n1 n2 SUB`, `a=1 b={x}`).

    `PARAMS:` es opcional (ngspice admite los pares sin la palabra): los
    parámetros empiezan en el primer `nombre=`.
    """
    import re
    m = re.search(r"\bparams:", texto, re.IGNORECASE)
    if m:
        return texto[:m.start()].strip(), texto[m.end():].strip()
    m = re.search(r"[A-Za-z_][A-Za-z0-9_]*\s*=", texto)
    if m:
        return texto[:m.start()].strip(), texto[m.start():].strip()
    return texto.strip(), ""


def _pares_params(texto: str) -> list:
    """Los pares `nombre=valor` de un `PARAMS:`; lo que sobre es un error (falla cerrado)."""
    import re
    if not texto.strip():
        return []
    patron = r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(\{[^}]*\}|'[^']*'|[^\s{}']+)"
    sobra = re.sub(patron, "", texto).strip()
    if sobra:
        raise EntradaInvalida(f"PARAMS: no se entiende {sobra!r} (escribe nombre=valor)")
    return re.findall(patron, texto)


def _entorno_sub(ref: str, sub, inst_pares: list, padre: dict) -> dict:
    """El entorno de una instancia: sus `PARAMS:` (evaluados fuera) sobre los defectos.

    Como ngspice: cada valor de instancia se evalúa en el entorno de quien
    instancia; los defectos de la definición y los `.param` locales, dentro
    (pueden usar los globales y los anteriores). Un parámetro de instancia
    que la definición no declara es un error, no se ignora.
    """
    from academic_core.domain.circuits.circuits.parametros import limpia
    declarados = {n.lower() for n, _e in sub.params}
    sobre: dict = {}
    for n, e in inst_pares:
        if n.lower() not in declarados:
            raise EntradaInvalida(
                f"{ref}: {sub.nombre} no declara el parámetro {n!r} "
                f"(declara: {', '.join(n2 for n2, _ in sub.params) or 'ninguno'})")
        try:
            sobre[n.lower()] = evalua(limpia(e), padre)
        except EntradaInvalida as exc:
            raise EntradaInvalida(f"{ref}: parámetro {n}: {exc}") from None
    pares = [(n, e) for n, e in sub.params if n.lower() not in sobre] + list(sub.locales)
    env, errores = resuelve_parametros(pares, {**padre, **sobre})
    errores = [(n, m) for n, m in errores if not m.startswith("redefinido")]
    if errores:
        raise EntradaInvalida(f"{ref} ({sub.nombre}): " + "; ".join(
            f"{n}: {m}" for n, m in errores))
    return env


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


def _num(v) -> str:
    """Un número en unidades base para SPICE (sin sufijo: `1e-9`, no `1n`)."""
    from decimal import Decimal as _D
    return format(_D(v).normalize(), "E") if v != 0 else "0"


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


#: tipos que `genera_spice_informe` escribe como elemento (los demás, como comentario;
#: `X` solo es elemento en la exportación jerárquica, que llama aquí con el aplanado)
_EMITIDOS = {"R", "C", "L", "V", "I", "E", "G", "H", "F", "D", "Q", "M", "J"}


def _avisos_de_destino(circuito: Circuit, variante: str) -> list[str]:
    """Lo que el simulador de destino rechaza aunque ngspice lo trague (§7.6.3)."""
    from academic_core.domain.circuits.circuits.drc_electrico import flotantes
    # medido: ngspice 47 «singular matrix», PSpice 16.6 «Node … is floating»
    # (error); LTspice 26 avisa «Node … is floating» y simula igual, con una
    # tensión que no sale del circuito
    if variante == "ltspice":
        cola = ("LTspice lo simula con aviso («Node … is floating») y una tensión "
                "arbitraria para ese nodo")
    else:
        cola = f"{variante} no podrá resolverlo"
    avisos = [f"{h.ref or 'circuito'}: {h.motivo}; {cola}"
              for h in flotantes(circuito) if h.codigo == "E-FLOTANTE"]
    if variante == "pspice":
        conexiones: dict[str, int] = {}
        for comp in circuito.components:
            if (comp.metadata or {}).get("spice_serie_de"):
                continue
            if comp.type.upper() not in _EMITIDOS:     # sale como comentario: no conecta
                continue
            for red in comp.pins.values():
                conexiones[red] = conexiones.get(red, 0) + 1
        for red, n in sorted(conexiones.items()):
            if n < 2 and str(red).upper() not in ("0", "GND"):
                avisos.append(f"nodo {red}: una sola conexión; PSpice lo rechaza "
                              "(«Less than 2 connections at node»)")
    return avisos


def _ruptura_spice(is_, n, vt, vz, nz, iz) -> str:
    """` BV=… IBV=… NBV=…` de ngspice equivalentes al zéner del motor (ver `_modelo_desde_motor`)."""
    from decimal import localcontext
    with localcontext() as ctx:
        ctx.prec = 50
        xbv = vz - nz * vt * (iz / is_).ln()
        ibv = Decimal("1e-3")
        arg = ibv / is_ + 1 - xbv / vt
        if xbv <= 0 or arg <= 0:
            raise EntradaInvalida("zéner sin BV equivalente en SPICE (xbv ≤ 0)")
        bv = xbv + nz * vt * arg.ln()
        if ibv < is_ * bv / vt:
            raise EntradaInvalida("zéner sin BV equivalente en SPICE (IBV < IS·BV/Vt)")
        return f" BV={_num(bv)} IBV={_num(ibv)} NBV={_num(nz)}"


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
            if b("Ikf") is not None:  # rodilla de alta inyección (mna/diode.py)
                texto += f" IKF={b('Ikf')}"
            if b("Isr") is not None:  # recombinación (mna/diode.py)
                texto += f" ISR={b('Isr')} NR={b('Nr')} VJ={b('Vj')} M={b('M')}"
            if b("Cjsw") is not None:  # lateral: CJSW = total / PJ de la instancia
                import re as _re
                _m = _re.search(r"PJ\s*=\s*([^\s]+)", (comp.metadata or {}).get("spice_instancia", ""))
                try:
                    _pj = evalua(_m.group(1), {}) if _m else None
                except Exception:
                    _pj = None
                if _pj is not None and _pj > 0:
                    texto += f" CJSW={b('Cjsw') / _pj} VJSW={b('Vjsw')} MJSW={b('Mjsw')}"
                else:
                    aviso = (f"{comp.ref}: capacidad lateral Cjsw sin PJ en la instancia: "
                             "la tarjeta no lleva CJSW (ngspice la multiplicaria por 0)")
            tipo = "D"
            kind = str(pr.get("kind", "")).upper()
            if kind == "ZENER" and None not in (b("Vz"), b("nz"), b("Iz")):
                # 2026-12-10: antes la ruptura se perdía en silencio. El término del motor
                # −Iz·e^{−(V+Vz)/(nz·Vt)} es el de ngspice −IS·e^{−(V+xbv)/(NBV·Vt)} con
                # xbv = Vz − nz·Vt·ln(Iz/IS) y NBV = nz; se escribe el BV que, con IBV = 1 mA,
                # hace que ngspice ajuste justo ese xbv (spice_modelos._ruptura, a la inversa)
                try:
                    texto += _ruptura_spice(b("Is"), b("n"), vt, b("Vz"), b("nz"), b("Iz"))
                except EntradaInvalida as exc:
                    aviso = f"{comp.ref}: {exc}: el diodo exportado no rompe"
            elif kind == "PHOTO":
                aviso = (f"{comp.ref}: fotodiodo: la fotocorriente Iph no va en la tarjeta .MODEL "
                         "(ngspice no la tiene); el diodo exportado es el de oscuridad")
        elif t == "Q" and None not in (b("Is"), b("Bf"), b("Br"), b("Nf"), b("Nr"), b("Vt")):
            vt = b("Vt")
            texto = (f"IS={b('Is')} BF={b('Bf')} BR={b('Br')} NF={b('Nf')} "
                     f"NR={b('Nr')}")
            for motor, clave in (("Vaf", "VAF"), ("Var", "VAR"), ("Ikf", "IKF"), ("Ikr", "IKR"),
                                 ("Ise", "ISE"), ("Ne", "NE"), ("Isc", "ISC"), ("Nc", "NC")):
                if b(motor) is not None:  # parte de continua de Gummel-Poon (mna/bjt.py)
                    texto += f" {clave}={b(motor)}"
            for motor, clave in (("Tf", "TF"), ("Tr", "TR"), ("Fc", "FC"),
                                 ("Cje", "CJE"), ("Vje", "VJE"), ("Mje", "MJE"),
                                 ("Cjc", "CJC"), ("Vjc", "VJC"), ("Mjc", "MJC"),
                                 ("Xtf", "XTF"), ("Vtf", "VTF"), ("Itf", "ITF"),
                                 ("Ptf", "PTF")):
                if b(motor) is not None:  # cargas de union + XTF/PTF (mna/bjt.py)
                    texto += f" {clave}={b(motor)}"
            tipo = str(pr.get("polarity", "NPN")).upper()
            if b("Rbm") is not None:  # 2026-12-11: resistencia de base modulada (mna/bjt.py)
                aviso = (f"{comp.ref}: Rbm/Irb: la R de base en serie sale como resistencia aparte "
                         "y la tarjeta no lleva RB/RBM/IRB; ngspice no la modulará y el punto "
                         "de trabajo diferirá")
        elif t == "M" and str(pr.get("Model", "")).upper() == "EKV":
            # CI-7 ola 44: el EKV del motor no tiene tarjeta equivalente (el EKV de
            # ngspice es otro modelo con otros parámetros): no se inventa un LEVEL=1
            return None
        elif t == "M" and str(pr.get("Model", "")).upper() == "L2" \
                and None not in (b("Kp"), b("Vto"), b("Phi"), b("Gamma"),
                                 b("W"), b("Le"), b("Tox")):
            # nivel 2 (ngspice MOS2): KP por cuadro; W/Le van en la instancia
            # (la linea del elemento) y Xd se escribe como NSUB (inversa de
            # mos2temp: NSUB[cm^-3] = 2*epsSi/(q*Xd^2)/1e6)
            vt = b("Vt")
            signo = 1 if str(pr.get("polarity", "NMOS")).upper() == "NMOS" else -1
            texto = (f"LEVEL=2 KP={b('Kp')} VTO={signo * b('Vto')} "
                     f"LAMBDA={b('Lambda') or 0} PHI={b('Phi')} GAMMA={b('Gamma')} "
                     f"TOX={b('Tox')}")
            for motor, clave, escala in (("Uexp", "UEXP", 1), ("Ucrit", "UCRIT", Decimal("0.01")),
                                         ("Vmax", "VMAX", 1), ("Delta", "DELTA", 1),
                                         ("Xj", "XJ", 1), ("Neff", "NEFF", 1), ("U0", "U0", 1),
                                         ("Cgso", "CGSO", 1), ("Cgdo", "CGDO", 1),
                                         ("Cgbo", "CGBO", 1), ("Pb", "PB", 1),
                                         ("Mj", "MJ", 1), ("Fc", "FC", 1),
                                         ("Nfs", "NFS", Decimal("0.0001"))):
                if b(motor):
                    texto += f" {clave}={b(motor) * escala}"
            texto += _uniones_mos(b)
            _isbd, _isbs = b("Isbd"), b("Isbs")
            if _isbd is None and _isbs is None:
                texto += " IS=0"
            elif _isbd is not None and _isbd == _isbs:
                texto += f" IS={_isbd}"
            elif (_isbd and _isbs and b("Ad") and b("As")
                    and _isbd / b("Ad") == _isbs / b("As")):
                texto += f" JS={_isbs / b('As')}"
            elif _isbd or _isbs:
                aviso = (f"{comp.ref}: diodos de sustrato con corrientes "
                          "distintas por union no representables en una "
                          "tarjeta MOS2 (IS o JSxarea); la tarjeta no los lleva")
            if b("Xd") is not None:
                _eps = Decimal("11.7") * Decimal("8.854214871e-12")
                _nsub = (2 * _eps) / (Decimal("1.602176634e-19") * b("Xd") * b("Xd")) / Decimal("1e6")
                texto += f" NSUB={_nsub}"
            tipo = str(pr.get("polarity", "NMOS")).upper()
        elif t == "M" and None not in (b("Kp"), b("Vto")):
            vt = None
            signo = 1 if str(pr.get("polarity", "NMOS")).upper() == "NMOS" else -1
            texto = f"LEVEL=1 KP={b('Kp')} VTO={signo * b('Vto')}"
            for clave, nombre_sp in (("Lambda", "LAMBDA"), ("Phi", "PHI"), ("Gamma", "GAMMA")):
                if b(clave) or not omite_nulos:
                    texto += f" {nombre_sp}={b(clave) or 0}"
            # la línea va sin W ni L (KP ya es el total) y SPICE pone 100 µm: las capacidades por metro y por
            # metro cuadrado se escriben para que, con esas medidas, den el mismo total
            w = (b("W") or _MEDIDA_SPICE) / _MEDIDA_SPICE
            le = (b("Le") or _MEDIDA_SPICE) / _MEDIDA_SPICE
            if b("Tox") is not None:
                texto += f" TOX={_corto(b('Tox') / (w * le))}"
            for motor, clave, escala in (("Cgso", "CGSO", w), ("Cgdo", "CGDO", w), ("Cgbo", "CGBO", le),
                                         ("Pb", "PB", 1), ("Mj", "MJ", 1), ("Fc", "FC", 1)):
                if b(motor):
                    texto += f" {clave}={_corto(b(motor) * escala)}"
            texto += _uniones_mos(b)
            if b("Isbd") is not None and b("Isbd") == b("Isbs"):
                texto += f" IS={b('Isbd')}"
            tipo = str(pr.get("polarity", "NMOS")).upper()
        elif t == "J" and None not in (b("Idss"), b("Vp")):
            vt = None
            vp = b("Vp")
            texto = f"BETA={b('Idss') / (vp * vp)} VTO=-{vp}"
            if b("Lambda") or not omite_nulos:
                texto += f" LAMBDA={b('Lambda') or 0}"
            if b("B") is not None and b("Pb") is not None:  # Sydney (mna/jfet.py)
                texto += f" B={b('B')} PB={b('Pb')}"
            if b("Cgs") is not None or b("Cgd") is not None:  # cargas de union
                if b("Cgs") is not None:
                    texto += f" CGS={b('Cgs')}"
                if b("Cgd") is not None:
                    texto += f" CGD={b('Cgd')}"
                if b("Pb") is not None:
                    texto += f" PB={b('Pb')}"
                if b("Fc") is not None:
                    texto += f" FC={b('Fc')}"
            if None not in (b("Is"), b("N"), b("Vt")):  # uniones de puerta (mna/jfet.py)
                from academic_core.domain.circuits.circuits.spice_modelos import VT_JFET_TNOM
                texto += f" IS={b('Is')}"
                if b("N") != 1:
                    aviso = (f"{comp.ref}: N = {b('N')} en las uniones de puerta: ngspice no tiene "
                             "N en el JFET (usa 1) y el punto de trabajo diferirá")
                elif abs(b("Vt") - VT_JFET_TNOM) > VT_JFET_TNOM * Decimal("1e-9"):
                    aviso = (f"{comp.ref}: Vt = {b('Vt')} V en las uniones de puerta no es el de "
                             f"ngspice a 27 °C ({VT_JFET_TNOM:.10g} V); el punto de trabajo diferirá")
            tipo = "NJF" if str(pr.get("polarity", "NCHAN")).upper() == "NCHAN" else "PJF"
        else:
            return None
    except (ArithmeticError, TypeError):
        return None
    exprs = (comp.metadata or {}).get("expr_params") or {}
    if exprs:
        texto, aviso_e = _modelo_con_expresiones(t, pr, texto, exprs, b)
        aviso = f"{comp.ref}: {aviso_e}" if aviso_e else ""
    if vt is not None and "Vt" not in exprs and abs(vt - VT_TNOM) > VT_TNOM * Decimal("1e-6"):
        aviso = (f"{comp.ref}: Vt = {vt} V no es kT/q a 27 °C; ngspice usará "
                 f"{VT_TNOM:.6g} V y el punto de trabajo diferirá")
    return nombre, tipo, texto, aviso


#: W y L de un MOS que no las lleva escritas, en ngspice, LTspice y PSpice (m)
_MEDIDA_SPICE = Decimal("0.0001")


def _corto(v: Decimal) -> Decimal:
    """`v` con 15 cifras como mucho: las que lee un simulador en coma flotante."""
    return Context(prec=15).plus(v).normalize()


def _uniones_mos(b) -> str:
    """`CBD`/`CBS` de la tarjeta: el total de cada unión a 0 V, dado así (Cjbd) o por área (Cbd·Ad)."""
    texto = ""
    for total, por_area, area, clave in (("Cjbd", "Cbd", "Ad", "CBD"), ("Cjbs", "Cbs", "As", "CBS")):
        v = b(total) if b(total) is not None else b(por_area) * b(area) if None not in (b(por_area), b(area)) else None
        if v:
            texto += f" {clave}={_corto(v)}"
    return texto


#: parámetro del motor → clave de la tarjeta `.MODEL` cuando es directa (W = L)
_CLAVE_SPICE = {"D": {"Is": "IS", "n": "N", "Ikf": "IKF", "Isr": "ISR", "Nr": "NR",
                      "Vj": "VJ", "M": "M", "Tt": "TT", "Cjo": "CJO", "Fc": "FC"},
                "Q": {"Is": "IS", "Bf": "BF", "Br": "BR", "Nf": "NF", "Nr": "NR",
                      "Vaf": "VAF", "Var": "VAR", "Ikf": "IKF", "Ikr": "IKR", "Ise": "ISE",
                      "Ne": "NE", "Isc": "ISC", "Nc": "NC",
                      "Cje": "CJE", "Vje": "VJE", "Mje": "MJE", "Cjc": "CJC",
                      "Vjc": "VJC", "Mjc": "MJC", "Tf": "TF", "Tr": "TR", "Fc": "FC",
                      "Xtf": "XTF", "Vtf": "VTF", "Itf": "ITF"},
                "M": {"Kp": "KP", "Vto": "VTO", "Lambda": "LAMBDA", "Phi": "PHI",
                      "Gamma": "GAMMA", "Tox": "TOX", "Uexp": "UEXP",
                      "Vmax": "VMAX", "Delta": "DELTA", "Xj": "XJ",
                      "Neff": "NEFF", "U0": "U0"}}


def _modelo_con_expresiones(t: str, pr: dict, texto: str, exprs: dict, b) -> tuple[str, str]:
    """La tarjeta generada con `CLAVE={expresión}` donde el parámetro la tiene (§7.2).

    ngspice evalúa `{…}` dentro de `.MODEL` con los `.param` del netlist
    (contrastado con ngspice 42). `Vt` no es de SPICE (sale de la temperatura):
    si tiene expresión se avisa y la tarjeta no la lleva.
    """
    import re
    pares = dict(re.findall(r"(\w+)=(\S+)", texto))
    aviso = ""
    if t == "J":
        if "Idss" in exprs or "Vp" in exprs:
            idss = exprs.get("Idss") or str(b("Idss"))
            vp = exprs.get("Vp") or str(b("Vp"))
            pares["BETA"] = f"{{{expr_ngspice(f'({idss})/(({vp})*({vp}))')}}}"
            pares["VTO"] = f"{{{expr_ngspice(f'-({vp})')}}}"
        if "Lambda" in exprs:
            pares["LAMBDA"] = f"{{{expr_ngspice(exprs['Lambda'])}}}"
    else:
        for clave, e in exprs.items():
            sp = _CLAVE_SPICE.get(t, {}).get(clave)
            if sp is None:
                continue
            if t == "M" and clave == "Vto" and str(pr.get("polarity", "NMOS")).upper() != "NMOS":
                e = f"-({e})"
            pares[sp] = f"{{{expr_ngspice(e)}}}"
    if "Vt" in exprs:
        aviso = ("Vt por expresión no tiene equivalente en SPICE (sale de la temperatura): "
                 "la tarjeta no la lleva y ngspice usará kT/q a 27 °C")
    return " ".join(f"{k}={v}" for k, v in pares.items()), aviso


def genera_spice(circuito: Circuit) -> str:
    """Circuit → SPICE canónico (determinista, ordenado por ref)."""
    return genera_spice_informe(circuito)[0]


#: destinos de la exportación (§7.6.3); `ngspice` es el canónico
VARIANTES = ("ngspice", "ltspice", "pspice")

#: tabla de traducción de §7.6.3: (tema, ngspice, LTspice, PSpice, qué hace el exportador).
#: Solo recoge lo que el exportador emite. Cada fila está medida con los programas
#: reales (ngspice 47, LTspice 26.0.2 y PSpice 16.6 Lite, Windows 11) en
#: `tests/test_circuits_ci5_traduccion_real.py`, para `.OP`; antes, solo con
#: ngspice en sus modos `lt`/`ps` (`test_circuits_ci5_variantes_ngspice.py`).
TRADUCCION = (
    ("W y L del MOSFET sin escribir", "100 µm (DEFW/DEFL)", "100 µm", "100 µm",
     "ltspice/pspice: se escriben W=100u L=100u igualmente"),
    ("LAMBDA, GAMMA, PHI del MOSFET nivel 1 generado", "LAMBDA=0 GAMMA=0 PHI=0",
     "LAMBDA=0 GAMMA=0 por defecto", "LAMBDA=0 GAMMA=0 por defecto",
     "ltspice/pspice: solo se escriben los no nulos (PHI no influye con GAMMA = 0)"),
    ("Parámetros de .MODEL importados", "tal cual",
     "ignora con aviso los de `NO_LEE['ltspice']`",
     "error con los de `NO_LEE['pspice']` («is not a model parameter name»)",
     "se copian; pspice: se quitan los de catálogo (`CATALOGO`); lo que el destino no "
     "lee se avisa con su nombre"),
    ("AREA de D, Q, J", "`area=…` o posicional", "`area=…` o posicional",
     "solo posicional («Invalid parameter» con `AREA=`)",
     "pspice: se escribe posicional tras el modelo"),
    ("Extras de R/C/L (TC=, IC=…)", "TC= no cambia el .OP a 27 °C; IC= no entra en el "
     ".OP sin UIC", "TC= igual; IC= **sí** fija el .OP", "TC= igual; IC= **sí** fija el .OP",
     "se copian tal cual; IC= en C/L se avisa como .OP distinto"),
    ("Línea larga", "sin límite", "sin límite", "error con más de 132 caracteres",
     "pspice: se corta con continuación `+`"),
    ("Nodo con una sola conexión", "lo resuelve si hay camino DC",
     "lo resuelve si hay camino DC", "error «Less than 2 connections at node»",
     "pspice: se avisa (sin contar las piezas que salen como comentario)"),
    ("Nodo sin camino DC a tierra", "aviso «singular matrix» (el valor no vale)",
     "aviso «Node … is floating» y simula (el valor no vale)",
     "error «Node … is floating»", "todas: se avisa"),
    ("Op-amp ideal O, transformador ideal T", "no existen", "no existen", "no existen",
     "comentario y aviso (igual en las tres)"),
    ("Tierra GND", "0", "0", "0", "siempre 0"),
    ("Sufijo M", "mili", "mili", "mili", "mega se escribe MEG; nunca F suelta (femto)"),
)


#: nombres de `.MODEL` (de `spice_modelos`) que el destino no lee, medidos uno
#: a uno con PSpice 16.6 Lite («'X' is not a model parameter name»: error, no
#: simula) y LTspice 26.0.2 («Ignoring unknown model parameter»: aviso y sigue)
#: en `tests/test_circuits_ci5_traduccion_real.py`
NO_LEE = {
    "pspice": {"D": {"CJ", "CJ0", "CJSW", "DIOLEV", "IAVE", "IPK", "MFG", "MJ", "MJSW", "PB",
                     "TBV", "TM1", "TM2", "TRS", "TT1", "TT2", "TYPE", "VPK"},
               "Q": {"ICRATING", "MFG", "SUBS", "TYPE", "VCEO"},
               "M": {"MFG", "TYPE"},
               "J": {"B", "MFG", "TYPE"}},
    "ltspice": {"D": {"DIOLEV", "PB", "TBV", "TM1", "TM2", "TRS", "TT1", "TT2"},
                "Q": {"TYPE"}, "M": {"TYPE"}, "J": {"TYPE"}},
}

#: datos de catálogo de las bibliotecas de LTspice (fabricante, tipo, límites):
#: no son eléctricos, así que para PSpice se quitan en vez de dejar que falle
CATALOGO = {"MFG", "TYPE", "VPK", "IAVE", "IPK", "VCEO", "ICRATING"}

_LETRA_MODELO = {"D": "D", "NPN": "Q", "PNP": "Q", "NMOS": "M", "PMOS": "M",
                 "NJF": "J", "PJF": "J"}


def _params_para(nombre: str, tipo: str, params: dict, variante: str) -> tuple[str, list]:
    """Los parámetros de un `.MODEL` copiado, filtrados para `variante`, y sus avisos."""
    no_lee = NO_LEE.get(variante, {}).get(_LETRA_MODELO.get(str(tipo).upper(), ""), set())
    quitados = [k for k in params if variante == "pspice" and k.upper() in CATALOGO]
    malos = [k for k in params if k.upper() in no_lee and k not in quitados]
    avisos = []
    if quitados:
        avisos.append(f".MODEL {nombre}: {', '.join(quitados)} quitados (datos de catálogo "
                      "que PSpice rechaza y no cambian la simulación)")
    if malos and variante == "pspice":
        avisos.append(f".MODEL {nombre}: PSpice rechaza {', '.join(malos)} («is not a "
                      "model parameter name») y no simulará este netlist")
    elif malos:
        avisos.append(f".MODEL {nombre}: LTspice ignora {', '.join(malos)} («Ignoring "
                      "unknown model parameter»): su simulación no los tendrá")
    texto = " ".join(f"{k}={v}" for k, v in params.items() if k not in quitados)
    return texto, avisos


#: PSpice rechaza la línea más larga («ERROR(ORPSIM-16366): Line too long.
#: Limit is 132 characters», PSpice 16.6); un `.MODEL` con todas sus
#: capacidades lo pasa enseguida
ANCHO_PSPICE = 132


def _parte_lineas(texto: str, ancho: int = ANCHO_PSPICE) -> str:
    """Corta en líneas de continuación `+` las que pasan de `ancho`.

    Solo se corta en espacios fuera de `{…}`; una palabra sola más larga que
    `ancho` se queda entera (y el simulador la rechazará en voz alta).
    """
    salida = []
    for linea in texto.splitlines():
        while len(linea) > ancho:
            corte, nivel = -1, 0
            for i, ch in enumerate(linea[:ancho + 1]):
                nivel += (ch == "{") - (ch == "}")
                if ch == " " and nivel == 0 and i > 2:
                    corte = i
            if corte < 0:
                break
            salida.append(linea[:corte])
            linea = "+ " + linea[corte + 1:]
        salida.append(linea)
    return "\n".join(salida) + "\n"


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
    `TRADUCCION`, cada fila medida con LTspice 26.0.2 y PSpice 16.6 Lite reales
    (`tests/test_circuits_ci5_traduccion_real.py`, solo `.OP`). Cada netlist
    concreto sigue sin contrastar, y su cabecera lo dice.

    `interfaces` (hoja → pines en orden) lo pasa `genera_spice_jerarquico`:
    con él, un bloque `X` sale como instancia `X… nodos HOJA`; sin él, como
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

    from academic_core.domain.circuits.circuit import version_de
    lineas = [f"* {circuito.name} [{version_de(circuito.components)}]"]
    if otra:
        lineas.append(f"* destino: {variante} (traducción de §7.6.3 medida con {variante}; "
                      "este netlist no se ha simulado en él)")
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
            multi = md.get("spice_k_grupo_n")
            if multi:
                for ref, na, nb, val, extra in multi["bobinas"]:
                    lineas.append(f"{ref.upper()} {g(na)} {g(nb)} {val}"
                                  + (f" {extra}" if extra else ""))
                for kref, l1, l2, k in multi["ks"]:
                    lineas.append(f"{kref} {l1.upper()} {l2.upper()} {k}")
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
            if extra and otra and t in ("C", "L") and "IC=" in extra.upper().replace(" ", ""):
                # medido: LTspice 26 y PSpice 16.6 imponen IC= en el .OP; ngspice no
                avisos.append(f"{comp.ref}: «{extra}» se copia tal cual, pero {variante} "
                              "impone IC= también en el punto de trabajo (ngspice solo con "
                              "UIC): el .OP saldrá distinto")
            elif extra and otra:
                avisos.append(f"{comp.ref}: «{extra}» se copia tal cual (TC= no cambia "
                              f"nada a 27 °C en {variante}; otras claves, sin comprobar)")
            lineas.append(f"{comp.ref.upper()} {p['1']} {p['2']} "
                          f"{_expr_spice(comp) or _spice_val(comp.value)}"
                          + (f" {extra}" if extra else ""))
        elif t in ("V", "I"):
            extra = ""
            if comp.parameters.get("ac_mag") is not None:
                mag = comp.parameters["ac_mag"]
                if t == "I" and isinstance(mag, Quantity):
                    mag = Quantity(-mag.value, mag.unit)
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
                elif t == "M" and str((comp.parameters or {}).get("Model", "")).upper() == "EKV":
                    avisos.append(f"{comp.ref}: MOSFET con el modelo EKV del motor: no hay "
                                  "tarjeta .MODEL equivalente; SPICE pedirá una")
                else:
                    avisos.append(f"{comp.ref}: sin modelo ni parámetros del motor; "
                                  "SPICE pedirá una tarjeta .MODEL")
            extra = md.get("spice_instancia", "")
            if t == "M" and str((comp.parameters or {}).get("Model", "")).upper() == "L2":
                _pal = {w.split("=")[0].upper() for w in extra.split() if "=" in w}
                for _k, _clave in (("W", "W"), ("Le", "L"), ("Ad", "AD"), ("As", "AS")):
                    _qv = (comp.parameters or {}).get(_k)
                    if _clave not in _pal and _qv is not None:
                        extra = " ".join([extra, f"{_clave}={_num(_qv.to_base())}"]).strip()
            if variante == "pspice" and t != "M":
                # PSpice 16.6 no lee `AREA=…` («Invalid parameter»): solo posicional,
                # justo tras el modelo (comprobado también con llaves)
                import re
                m = re.search(r"(?i)(?:^|\s)area\s*=\s*(\{[^}]*\}|\S+)", extra)
                if m:
                    extra = (m.group(1) + " " + (extra[:m.start()] + extra[m.end():])).strip()
            if otra and t == "M":
                # la importación supuso el W = L = 100 µm de ngspice; LTspice 26 y
                # PSpice 16.6 usan lo mismo (medido), pero se escribe para no depender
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
        elif t == "Z":
            # §8.13: la línea sin pérdidas es el elemento T de SPICE (aquí la T es el
            # transformador): el nombre lleva la T delante para que lo lea ngspice.
            # Con pérdidas (2026-12-02), el elemento O con su .MODEL LTRA (totales
            # por unidad de longitud con LEN = 1)
            from academic_core.domain.circuits.mna.linea import parametros as _pl
            pl = _pl(comp)
            nodos = f"{p['1']} {p['2']} {p['3']} {p['4']}"
            if pl.con_perdidas:
                mod = f"LTRA_{comp.ref.upper()}"
                lineas.append(f"O{comp.ref.upper()} {nodos} {mod}")
                propios[mod] = ("LTRA", f"R={_num(pl.r)} L={_num(pl.l_total)} "
                                        f"G={_num(pl.g)} C={_num(pl.c_total)} LEN=1")
                avisos.append(f"{comp.ref}: sale como O{comp.ref.upper()} (línea LTRA de "
                              "SPICE); la importación la vuelve a leer como Z")
            else:
                pz = comp.parameters
                largo = (f"TD={_spice_val(pz['TD'])}" if "TD" in pz else
                         f"F={_spice_val(pz['F'])}" + (f" NL={_spice_val(pz['NL'])}"
                                                      if "NL" in pz else ""))
                lineas.append(f"T{comp.ref.upper()} {nodos} Z0={_spice_val(pz['Z0'])} "
                              f"{largo}")
                avisos.append(f"{comp.ref}: sale como T{comp.ref.upper()} (elemento T de "
                              "SPICE); la importación la vuelve a leer como Z")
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
            tipo = fuente.get("spice_model_type", comp.type.upper())
            texto_p, av = _params_para(nombre, tipo, fuente.get("spice_model") or {}, variante)
            modelos[nombre] = (tipo, texto_p)
            avisos.extend(av)
    for nombre in sorted(modelos):
        tipo, params = modelos[nombre]
        lineas.append(f".MODEL {nombre} {tipo}({params})")
        if otra and nombre not in propios and params:
            avisos.append(f".MODEL {nombre}: parámetros copiados con los nombres de "
                          f"ngspice ({params}); no se ha comprobado cada uno en {variante}")
    avisos.extend(_avisos_de_destino(circuito, variante))
    lineas.append(".OP")
    lineas.append(".end")
    texto = "\n".join(lineas) + "\n"
    if variante == "pspice" and interfaces is None:     # el jerárquico corta al final
        texto = _parte_lineas(texto)
    return texto, avisos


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
        # flotantes y nodos de una conexión solo tienen sentido en el circuito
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
    texto = "\n".join(lineas) + "\n"
    return (_parte_lineas(texto) if variante == "pspice" else texto), avisos


__all__ = ["MAX_BYTES", "MAX_PROFUNDIDAD_SUBCKT", "TRADUCCION", "VARIANTES", "InformeSpice",
           "genera_spice", "genera_spice_informe", "genera_spice_jerarquico", "parse_spice"]
