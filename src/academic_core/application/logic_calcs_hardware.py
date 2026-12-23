# SPDX-License-Identifier: MIT
"""Calculadoras de lógica digital que el motor tenía fuera de ``digital_calc``: códigos lineales, conversión A/D,
niveles, tiempos con sesgo de reloj, memorias, caché, módulos y UART.

Aquí solo se leen los datos y se llama al motor. Cada resultado lleva su segundo camino; el que no lo tiene lo dice."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from math import comb

from academic_core.application.digital_calc import Calc
from academic_core.domain.circuits.circuits import conversion_ad, entradas_logicas
from academic_core.domain.circuits.mathlab import campos_gf2m, codigos_correccion
from academic_core.domain.digital import dsp_hw, jerarquia_memoria, memorias_pld, msi_diseno, temporizacion_avanzada, test_consumo_pipe
from academic_core.domain.digital.calc import varias
from academic_core.domain.digital.calc.comun import Resultado, error, verificar

_MOST = 12              # bits de datos: hasta 4096 palabras que recorrer


def _said(v) -> str:
    """Un número exacto con coma, sin ceros de sobra."""
    v = Decimal(v.numerator) / Decimal(v.denominator) if isinstance(v, Fraction) else Decimal(v)
    text = format(v.normalize() if v else Decimal(0), "f")
    if len(text.partition(".")[2]) > 6:
        text = f"{v:.6g}" if abs(v) < 1 else f"{v:.4f}"
    return text.replace(".", ",")


def _within(what: str, v: int, most: int) -> None:
    """Por encima, el motor recorrería tanto que la pantalla se quedaría esperando."""
    if v > most:
        raise error(f"{what}: como mucho {most}")


def _number(text, what: str) -> Fraction:
    try:
        return Fraction(str(text).strip().replace(",", ".").replace("−", "-"))
    except (ValueError, ZeroDivisionError):
        raise error(f"{what}: «{text}» no es un número") from None


def _matrix(text, what: str) -> list[list[int]]:
    rows = [r.replace(" ", "") for r in str(text).replace(";", "/").replace("\n", "/").split("/") if r.strip()]
    if not rows or any(set(r) - {"0", "1"} for r in rows):
        raise error(f"{what}: escribe las filas con 0 y 1, separadas por «/»")
    if len({len(r) for r in rows}) > 1:
        raise error(f"{what}: todas las filas tienen que tener los mismos bits")
    return [[int(c) for c in r] for r in rows]


def _row(bits) -> str:
    return "".join(map(str, bits))


# --------------------------------------------------------------------------- códigos

def linear_code(g) -> Resultado:
    G = _matrix(g, "G")
    if len(G) > _MOST:
        raise error(f"G: como mucho {_MOST} filas, porque se recorren todas las palabras")
    r = codigos_correccion.codigo_lineal(G)
    n, k, d = r["n"], r["k"], r["d"]
    words = {0}
    for row in G:                                       # segundo camino: todas las combinaciones, como enteros
        words |= {w ^ int(_row(row), 2) for w in words}
    weights = sorted(w.bit_count() for w in words if w)
    out = Resultado("código lineal", f"[{n}, {k}, {d}]", [
        f"n = {n} bits por palabra, k = {k} de datos: {2 ** k} palabras y tasa k/n = {k}/{n}",
        f"d es el menor número de unos de una palabra que no sea cero: {d}",
        f"detecta hasta d − 1 = {r['detecta']} errores; corrige hasta ⌊(d − 1)/2⌋ = {r['corrige']}",
        f"Singleton: d ≤ n − k + 1 = {r['singleton']}" + ("; se alcanza, así que es MDS" if r["mds"] else ""),
        "Hamming: " + ("las esferas llenan el espacio, así que es perfecto" if r["perfecto"] else "sobran palabras fuera de las esferas: no es perfecto")])
    out.datos.update(n=n, k=k, d=d, detecta=r["detecta"], corrige=r["corrige"], H=[_row(x) for x in r["H"]], palabras=[_row(w) for w in r["palabras"]],
                     pesos=sorted({w: weights.count(w) for w in weights}.items()), mds=r["mds"], perfecto=r["perfecto"])
    ok = bool(weights) and weights[0] == d and len(words) == 2 ** k and all(sum(a * b for a, b in zip(x, y, strict=True)) % 2 == 0 for x in G for y in r["H"])
    return verificar(out, ok, "todas las combinaciones de filas de G, y G·Hᵀ = 0")


def syndrome(h, word) -> Resultado:
    H, r = _matrix(h, "H"), _matrix(word, "r")
    if len(r) > 1:
        raise error("r: escribe una sola palabra")
    r = r[0]
    if len(H[0]) != len(r):
        raise error(f"r tiene {len(r)} bits y H, {len(H[0])} columnas: tienen que ser los mismos")
    try:
        found = codigos_correccion.sindrome(H, r)
        s, place, fixed = found["sindrome"], found["corrige"], found.get("palabra", r)
    except Exception as exc:  # noqa: BLE001 - el motor avisa así de más errores de los que corrige
        s, place, fixed = [sum(a * b for a, b in zip(row, r, strict=True)) % 2 for row in H], None, None
        if [list(c) for c in zip(*H, strict=True)].count(s) or not any(s):
            raise error(str(exc)) from exc
    columns = 0
    for j, bit in enumerate(r):                         # segundo camino: suma de las columnas con un 1
        columns ^= int(_row(row[j] for row in H), 2) if bit else 0
    twin = place is not None and [list(c) for c in zip(*H, strict=True)].count(s) > 1
    out = Resultado("síndrome", "sin errores detectados" if not any(s) else "más errores de los que corrige" if fixed is None else f"error en el bit {place + 1}: era {_row(fixed)}")
    out.pasos = [f"fila {i + 1}: " + (" ⊕ ".join(str(r[j]) for j, a in enumerate(row) if a) or "0") + f" = {b}" for i, (row, b) in enumerate(zip(H, s, strict=True))]
    out.pasos.append("s = 0: la palabra es del código" if not any(s) else "s no es ninguna columna de H: hay más de un error y no se corrige" if fixed is None
                     else f"s es la columna {place + 1} de H: se invierte ese bit, contando desde la izquierda")
    if twin:
        out.avisos.append("Hay columnas de H iguales: el error puede estar en cualquiera de ellas.")
    out.datos.update(sindrome=_row(s), H=[_row(x) for x in H], r=_row(r), posicion=-1 if place is None else place, corregida="" if fixed is None else _row(fixed))
    return verificar(out, columns == int(_row(s), 2), "suma de las columnas de H donde r tiene un 1")


def bounds(n, k, d) -> Resultado:
    _within("n", n, 256)
    r = codigos_correccion.cotas_codigo(n, k, d)
    t = (d - 1) // 2
    ball = sum(comb(n, i) for i in range(t + 1))
    out = Resultado("cotas del código", "puede existir" if d <= r["singleton"] else "no existe", [
        f"Singleton: d ≤ n − k + 1 = {n} − {k} + 1 = {r['singleton']}" + (" · se alcanza: MDS" if r["mds"] else ""),
        f"corrige t = ⌊({d} − 1)/2⌋ = {t} errores",
        f"cada palabra ocupa {ball} de las 2^{n} = {2 ** n}: " + " + ".join(str(comb(n, i)) for i in range(t + 1)) + f" = {ball}",
        f"Hamming: 2^{k} · {ball} = {2 ** k * ball} ≤ {2 ** n}" + (" · se alcanza: perfecto" if r["perfecto"] else "")])
    out.avisos.append("Cumplir las cotas no asegura que el código exista; incumplirlas asegura que no.")
    out.datos.update(singleton=r["singleton"], t=t, esfera=ball, mds=r["mds"], perfecto=r["perfecto"])
    return verificar(out, ball == r["esfera"] and 2 ** k * ball <= 2 ** n and d <= n - k + 1 == r["singleton"], "números combinatorios de Python")


def _times(a: int, b: int, mod: int) -> int:
    """Producto en GF(2ᵐ) por suma y desplazamiento, sin mirar la tabla."""
    out, top = 0, 1 << (mod.bit_length() - 1)
    while b:
        out ^= a if b & 1 else 0
        a <<= 1
        a ^= mod if a & top else 0
        b >>= 1
    return out


def _poly(v: int) -> str:
    up = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
    return " + ".join("1" if i == 0 else "x" if i == 1 else "x" + str(i).translate(up) for i in range(v.bit_length() - 1, -1, -1) if v >> i & 1) or "0"


def field(m, poly) -> Resultado:
    text = str(poly).strip()
    if text and set(text) - {"0", "1"}:
        raise error("El polinomio se escribe con sus coeficientes, 0 y 1, del mayor grado al menor")
    if text and int(text, 2).bit_length() != m + 1:
        raise error(f"El polinomio tiene que ser de grado {m}: {m + 1} bits que empiezan por 1")
    mod = int(text, 2) if text else {1: 3, 2: 7, 3: 11, 4: 19, 5: 37, 6: 67, 7: 131, 8: 283}.get(m, 0)
    r = campos_gf2m.gf2m_tabla(m, mod or None)
    powers = r["potencias"][:r["orden"]]
    out = Resultado(f"GF(2^{m})", f"α es {'primitivo' if r['primitivo'] else 'de orden ' + str(r['orden'])}", [
        f"polinomio p(x) = {_poly(mod)}: se reduce con α^{m} = {_poly(mod ^ (1 << m)).replace('x', 'α')}",
        f"las potencias de α se repiten cada {r['orden']} de los {2 ** m - 1} elementos distintos de cero" + ("" if r["primitivo"] else ": no llegan a todos")])
    out.datos.update(orden=r["orden"], primitivo=r["primitivo"], potencias=[(k, format(v, f"0{m}b"), _poly(v).replace("x", "α")) for k, v in enumerate(powers)])
    ok = all(_times(v, 2, mod) == powers[(i + 1) % len(powers)] for i, v in enumerate(powers)) and len(set(powers)) == len(powers)
    return verificar(out, ok, "cada potencia por α, multiplicando por suma y desplazamiento")


# --------------------------------------------------------------------------- analógico y digital

_ADC = {"sar": conversion_ad.adc_sar, "flash": conversion_ad.adc_flash, "pipeline": conversion_ad.adc_pipeline}


def converter(kind, vin, vref, bits) -> Resultado:
    v, ref = _number(vin, "V_in"), _number(vref, "V_ref")
    r = _ADC[kind](v, ref, bits)
    out = Resultado("conversión A/D", r.binario)
    volts = lambda x: f"{_said(x)} V"  # noqa: E731
    if kind == "sar":
        out.pasos = [f"{bit}: se prueba {volts(try_)}; V_in {'≥' if up else '<'} {volts(try_)}, así que {bit} = {int(up)}" for _n, bit, try_, up, _t in r.pasos]
    elif kind == "flash":
        out.pasos = [f"{r.pasos[0][1]} comparadores, uno por escalón; {r.codigo} dan 1", f"el codificador convierte el termómetro en {r.binario}"]
    else:
        out.pasos = [f"etapa {k}: {volts(a)} {'≥' if b else '<'} {volts(ref / 2)}, así que sale {b}; a la siguiente pasa 2·{_said(a)}{' − ' + _said(ref) if b else ''} = {volts(z)}" for k, b, a, z, _t in r.pasos]
    out.pasos.append(f"valor devuelto: {r.codigo} · {volts(r.lsb)} = {volts(r.codigo * r.lsb)}; error {volts(r.error)}, menos de un escalón")
    out.datos.update(bits=r.binario, codigo=r.codigo, lsb=r.lsb, error=r.error, ciclos=r.ciclos, clase=kind, vin=v, vref=ref, n=bits, lista=r.pasos)
    return verificar(out, all(ok for _w, ok, _d in r.verificacion) and r.codigo == int(v / r.lsb), "V_in / LSB sin decimales, y el error menor que un escalón")


def levels(volts) -> Resultado:
    v = _number(volts, "V")
    rows = []
    for name, (low, high, _note) in entradas_logicas.FAMILIAS.items():
        said = "0" if v <= Fraction(low) else "1" if v >= Fraction(high) else "indefinido"
        rows.append((name, _said(low), _said(high), said))
    out = Resultado("nivel lógico", ", ".join(f"{n}: {s}" for n, *_x, s in rows), ["por debajo de V_IL la entrada lee 0; por encima de V_IH, 1", "entre los dos el fabricante no asegura qué se lee"])
    out.metodo = "es comparar con los umbrales de la hoja de datos"
    out.datos["filas"] = rows
    out.avisos.append("Umbrales de entrada nominales; una pieza concreta puede ser más estricta.")
    return out


# --------------------------------------------------------------------------- tiempos

def path(period, cq_min, cq_max, log_min, log_max, setup, hold, skew) -> Resultado:
    names = ("T", "t_cq mín.", "t_cq máx.", "lógica mín.", "lógica máx.", "t_setup", "t_hold", "sesgo")
    t = [_number(x, n) for x, n in zip((period, cq_min, cq_max, log_min, log_max, setup, hold, skew), names, strict=True)]
    as_dec = [str(Decimal(x.numerator) / Decimal(x.denominator)) for x in t]
    r = temporizacion_avanzada.analizar_camino_sincrono(*as_dec)
    room = temporizacion_avanzada.logica_maxima_para_periodo(as_dec[0], as_dec[2], as_dec[5], as_dec[7])
    T, a, b, c, d, su, h, sk = t
    sk = abs(sk)
    out = Resultado("camino entre registros", "cumple setup y hold" if r.setup_ok and r.hold_ok else "incumple " + " y ".join(n for n, ok in (("setup", r.setup_ok), ("hold", r.hold_ok)) if not ok), [
        f"T mínimo = t_cq máx. + lógica máx. + t_setup + |sesgo| = {_said(b)} + {_said(d)} + {_said(su)} + {_said(sk)} = {_said(r.t_min)} ns",
        f"holgura de setup = T − T mínimo = {_said(T)} − {_said(r.t_min)} = {_said(r.holgura_setup)} ns",
        f"holgura de hold = t_cq mín. + lógica mín. − t_hold − |sesgo| = {_said(a)} + {_said(c)} − {_said(h)} − {_said(sk)} = {_said(r.holgura_hold)} ns",
        f"lógica más lenta que cabe en este periodo: {_said(room)} ns"])
    if not r.hold_ok:
        out.avisos.append("El hold no se arregla bajando la frecuencia: hay que alargar el camino más corto o reducir el sesgo.")
    out.datos.update(t_min=r.t_min, f_max=r.f_max * 1000, holgura_setup=r.holgura_setup, holgura_hold=r.holgura_hold, cabe=room)
    twin = varias.frecuencia_maxima(*(f"{x}ns" for x in (as_dec[2], as_dec[4], str(Decimal(as_dec[5]) + abs(Decimal(as_dec[7]))))))
    return verificar(out, varias.magnitud(f"{r.t_min}ns", "s") == twin.datos["periodo_min"] and Fraction(r.holgura_setup) == T - b - d - su - sk and Fraction(r.holgura_hold) == a + c - h - sk, "la otra calculadora de frecuencia máxima, y las holguras con fracciones")


def pipeline(stages, reg, count, bubbles) -> Resultado:
    parts = [str(x).strip().replace(",", ".") for x in str(stages).split(";") if x.strip()]
    for p in parts:
        _number(p, "Etapas")
    _number(reg, "Registro")
    _within("Etapas", len(parts), 20)
    _within("Operaciones", count, 10_000)
    r = test_consumo_pipe.analizar_pipeline(parts, str(reg).replace(",", "."), count, burbujas=bubbles)
    slow = max(map(Decimal, parts))
    before, after = r.t_sin_pipe * count, r.t_con_pipe * r.ciclos_totales
    out = Resultado("segmentación", f"{_said(before / after)} veces más rápido", [
        f"sin segmentar, cada operación tarda la suma: {_said(r.t_sin_pipe)} ns",
        f"segmentado, el reloj lo marca la etapa más lenta más el registro: {_said(slow)} + {_said(Decimal(str(reg).replace(',', '.')))} = {_said(r.t_con_pipe)} ns",
        f"{count} operaciones: {len(parts)} ciclos la primera, uno más cada una de las otras {count - 1}" + (f" y {bubbles} de espera" if bubbles else "") + f" = {r.ciclos_totales} ciclos",
        f"{_said(before)} ns frente a {_said(after)} ns; con muchas operaciones se acerca a {_said(r.aceleracion_asintotica)} veces"])
    out.datos.update(t_sin=r.t_sin_pipe, t_con=r.t_con_pipe, ciclos=r.ciclos_totales, f=1000 / r.t_con_pipe, tope=r.aceleracion_asintotica, etapas=len(parts), diagrama=r.diagrama_espacio_tiempo if not bubbles and count <= 12 else ())
    return verificar(out, r.ciclos_totales == len(parts) + count - 1 + bubbles and r.t_con_pipe == slow + Decimal(str(reg).replace(",", ".")), "k + n − 1 ciclos y la etapa más lenta")


# --------------------------------------------------------------------------- memorias y módulos

def memory(words, width, chip_words, chip_width) -> Resultado:
    r = memorias_pld.expandir_memoria(words, width, chip_words, chip_width)
    out = Resultado("ampliar memoria", f"{r.total_chips} chips", [
        f"en ancho: {width} / {chip_width} = {r.chips_ancho} chips, que comparten dirección y selección",
        f"en profundidad: {words} / {chip_words} = {r.bancos_profundidad} bancos",
        f"dirección: {r.bits_direccion_total} bits; los {r.bits_direccion_chip} de abajo van a todos los chips",
        f"los {r.bits_seleccion_banco} de arriba van al decodificador que elige el banco" if r.bits_seleccion_banco else "no hace falta decodificador: hay un solo banco"])
    out.datos.update(ancho=r.chips_ancho, bancos=r.bancos_profundidad, chips=r.total_chips, total=r.bits_direccion_total, chip=r.bits_direccion_chip, banco=r.bits_seleccion_banco,
                     mapa=[(i, f"{i * chip_words:X}", f"{(i + 1) * chip_words - 1:X}") for i in range(min(r.bancos_profundidad, 64))])
    return verificar(out, r.total_chips * chip_words * chip_width == words * width and 2 ** r.bits_direccion_total == words, "los bits de los chips suman los de la memoria")


def cache(addresses, size, line, ways, hit, miss) -> Resultado:
    try:
        asked = [int(x, 0) for x in str(addresses).replace(";", " ").replace(",", " ").split()]
    except ValueError:
        raise error("Direcciones: escribe números, o hexadecimales con 0x, separados por espacios") from None
    if not asked or min(asked) < 0 or len(asked) > 256:
        raise error("Direcciones: entre 1 y 256, sin negativas")
    _within("Tamaño", size, 1 << 24)
    r = jerarquia_memoria.simular_cache(asked, size, line, ways, t_hit=str(hit).replace(",", "."), t_miss=str(miss).replace(",", "."))
    sets = size // line // ways
    # Segundo camino: hay acierto si desde la última vez se han pedido menos de `ways` bloques distintos de su conjunto.
    twin, seen = [], []
    for a in asked:
        block = a // line
        mates = [b for b in seen if b % sets == block % sets]
        last = next((i for i in range(len(mates) - 1, -1, -1) if mates[i] == block), None)
        twin.append(last is not None and len(set(mates[last + 1:])) < ways)
        seen.append(block)
    out = Resultado("caché", f"{r.aciertos} aciertos de {r.accesos}", [
        f"{size} / {line} = {size // line} líneas; / {ways} vías = {sets} conjuntos",
        f"dirección = etiqueta · conjunto ({sets.bit_length() - 1} bits) · byte de la línea ({line.bit_length() - 1} bits)",
        "conjunto = ⌊dirección / línea⌋ mod conjuntos; lo que queda es la etiqueta. Se echa la línea que lleva más tiempo sin usarse",
        f"tiempo medio = {_said(_number(hit, 'acierto'))} + {r.fallos}/{r.accesos} · {_said(_number(miss, 'fallo'))} = {_said(r.amat)} ciclos"])
    out.datos.update(aciertos=r.aciertos, fallos=r.fallos, tasa=r.tasa_aciertos, amat=r.amat, conjuntos=sets, linea=line, accesos=[(a, s, t, ok) for a, s, t, ok in r.traza])
    return verificar(out, twin == [ok for *_x, ok in r.traza], "bloques distintos pedidos desde la última vez")


def modules(kind, target, block) -> Resultado:
    _within("Hace falta", target, 256 if kind == "mux" else 10)
    r = (msi_diseno.expandir_mux if kind == "mux" else msi_diseno.expandir_decodificador)(target, block)
    name = "multiplexores" if kind == "mux" else "decodificadores"
    size = (lambda n: f"{n}:1") if kind == "mux" else (lambda n: f"{n} a {2 ** n}")
    out = Resultado("ampliar módulos", f"{r.total_bloques} {name} de {size(block)}", [
        f"{r.niveles} niveles: " + " + ".join(map(str, r.bloques_por_nivel)) + f" = {r.total_bloques}",
        "los bits bajos de selección van al nivel de las entradas y los altos, a los siguientes" if kind == "mux" else "los bits altos eligen, con las habilitaciones, qué decodificador trabaja; los bajos van a todos"])
    out.datos.update(niveles=list(r.bloques_por_nivel), total=r.total_bloques)
    return verificar(out, r.verificada, f"las {target} selecciones, recorriendo el árbol" if kind == "mux" else f"el reparto de los {2 ** target} códigos entre los decodificadores")


# --------------------------------------------------------------------------- enlace serie

def uart(byte, parity, stops, bauds) -> Resultado:
    text = str(byte).strip()
    try:
        value = ord(text) if len(text) == 1 and not text.isdigit() else int(text, 0)
        frame = dsp_hw.codificar_trama_uart(value, paridad=parity, bits_stop=stops)
    except ValueError:
        raise error("El dato es un carácter o un número entre 0 y 255 (también 0x41)") from None
    speed = _number(bauds, "Velocidad")
    if speed <= 0:
        raise error("La velocidad tiene que ser mayor que cero")
    back = dsp_hw.decodificar_trama_uart(frame.bits, paridad=parity, bits_stop=stops)
    n, one = len(frame.bits), 1_000_000 / speed
    out = Resultado("trama UART", _row(frame.bits), [
        "en reposo la línea está a 1; el bit de inicio la baja a 0 y sincroniza al receptor",
        f"dato {value} = 0x{value:02X} = {value:08b}, y se manda primero el bit de menos peso: {f'{value:08b}'[::-1]}",
        "sin bit de paridad" if parity == "ninguna" else f"paridad {parity}: el dato tiene {value.bit_count()} unos, así que p = {frame.bits[9]}",
        f"{n} bits por dato: {_said(one)} µs cada uno, {_said(one * n)} µs la trama y {_said(speed / n)} bytes por segundo"])
    out.datos.update(trama=frame.bits, paridad=parity, stops=stops, bit=one, total=one * n, bytes=speed / n, valor=value)
    return verificar(out, back.dato == value and not back.error_paridad and not back.error_trama, "decodificar la trama devuelve el dato")


_CODES, _AD, _TIME, _MEM, _TX = "Detección y corrección", "Del analógico al digital", "Tamaños y tiempos", "Memorias y módulos", "Transmisión y texto"

CALCS: tuple[Calc, ...] = (
    Calc("lineal", "Código lineal desde su matriz G", _CODES, (("g", "Matriz G (filas separadas por /)", "texto", "1000110 / 0100101 / 0010011 / 0001111"),), linear_code),
    Calc("sindrome", "Síndrome con la matriz H", _CODES, (("h", "Matriz H (filas separadas por /)", "texto", "1101100 / 1011010 / 0111001"), ("word", "Palabra recibida r", "texto", "1011011")), syndrome),
    Calc("cotas", "Cotas de Singleton y Hamming", _CODES, (("n", "n (bits por palabra)", "entero", 7), ("k", "k (bits de datos)", "entero", 4), ("d", "d (distancia mínima)", "entero", 3)), bounds),
    Calc("gf2m", "Tabla de GF(2ᵐ)", _CODES, (("m", "m (de 1 a 8)", "entero", 3), ("poly", "Polinomio (en bits; vacío: el usual)", "texto", "")), field),
    Calc("adc", "Conversión A/D paso a paso", _AD, (("kind", "Arquitectura", "opcion", "sar", (("sar", "SAR"), ("flash", "Flash"), ("pipeline", "Pipeline"))), ("vin", "V_in (V)", "texto", "3,1"), ("vref", "V_ref (V)", "texto", "5"), ("bits", "Bits", "entero", 4)), converter),
    Calc("niveles", "Qué nivel lee cada familia", _AD, (("volts", "Tensión de entrada (V)", "texto", "2,2"),), levels),
    Calc("camino", "Setup, hold y sesgo de reloj", _TIME, (("period", "Periodo T (ns)", "texto", "10"), ("cq_min", "t_cq mínimo (ns)", "texto", "0,5"), ("cq_max", "t_cq máximo (ns)", "texto", "1,2"), ("log_min", "Lógica más rápida (ns)", "texto", "0,8"),
         ("log_max", "Lógica más lenta (ns)", "texto", "6"), ("setup", "t_setup (ns)", "texto", "0,8"), ("hold", "t_hold (ns)", "texto", "0,4"), ("skew", "Sesgo del reloj (ns)", "texto", "0,3")), path),
    Calc("segmentar", "Segmentar un camino (pipeline)", _TIME, (("stages", "Etapas (en ns, separadas por ;)", "texto", "10; 8; 12"), ("reg", "Registro (ns)", "texto", "1"), ("count", "Operaciones", "entero", 5), ("bubbles", "Ciclos de espera", "entero", 0)), pipeline),
    Calc("ampliar", "Ampliar memoria con chips", _MEM, (("words", "Palabras que hacen falta", "entero", 65536), ("width", "Bits por palabra", "entero", 8), ("chip_words", "Palabras del chip", "entero", 16384), ("chip_width", "Bits del chip", "entero", 4)), memory),
    Calc("cache", "Caché: aciertos y tiempo medio", _MEM, (("addresses", "Direcciones pedidas", "texto", "0 4 16 132 232 160 1024 30 140 3100 180 2180"), ("size", "Tamaño (bytes)", "entero", 1024), ("line", "Línea (bytes)", "entero", 32), ("ways", "Vías", "entero", 1),
         ("hit", "Acierto (ciclos)", "texto", "1"), ("miss", "Penalización del fallo", "texto", "20")), cache),
    Calc("modulos", "Ampliar multiplexores y decodificadores", _MEM, (("kind", "Módulo", "opcion", "mux", (("mux", "Multiplexor"), ("dec", "Decodificador"))), ("target", "Hace falta (canales del mux o bits del decodificador)", "entero", 16), ("block", "Se tiene (canales o bits)", "entero", 4)), modules),
    Calc("uart", "Trama UART", _TX, (("byte", "Dato (carácter, decimal o 0x…)", "texto", "A"), ("parity", "Paridad", "opcion", "par", (("ninguna", "ninguna"), ("par", "par"), ("impar", "impar"))), ("stops", "Bits de parada", "entero", 1), ("bauds", "Velocidad (baudios)", "texto", "9600")), uart),
)

__all__ = ["CALCS"]
