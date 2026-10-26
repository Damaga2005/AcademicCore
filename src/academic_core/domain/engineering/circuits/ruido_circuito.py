# SPDX-License-Identifier: MIT
"""CI-9.10 (ola 35): ruido de un circuito lineal completo (§10.12).

La calculadora de CI-8 (`calc_ruido`) integra una densidad dada; aquí se
**analiza el circuito**: cada fuente de ruido se lleva a la salida con su
función de transferencia, se integra en la banda y se suma en cuadratura,
como la tabla de ruido de PSPICE.

* ``analiza_ruido(circuito, salida, ...)``:
  - **resistencias**: fuente de corriente `4kT/R` (A²/Hz) en paralelo;
  - **op-amps** `O` (o el `E` de un macromodelo, por referencia): `en`
    (V/√Hz, blanca con esquina 1/f opcional) en serie con la entrada no
    inversora e `in` (A/√Hz) desde cada entrada a masa, independientes;
  - la transferencia de cada fuente a `V(salida)` sale del MNA en `s`
    (`filtros_mna_s.MnaS`) en `s = j2πf`;
  - la integral `∫ e²(f)·|T(f)|² df` en `[f_lo, f_hi]` es Gauss-Legendre por
    décadas en `ln f` (paneles por década declarados), que es exacta salvo
    el error de cuadratura (se reporta la diferencia con la mitad de
    paneles: si supera 1e-6 relativo, el resultado se marca no certificado).
* ``ruido_entrada_opamp``: `vn,tot² = en² + (in·Rs)² + 4kTRs`, la Rs óptima
  `en/in`, la integral con esquina 1/f `en_w²·[fc·ln(fH/fL) + (fH − fL)]` y la
  salida con la ganancia de ruido.
* ``snr_sistema``: la SNR con el ruido analógico y el de cuantización
  `Δ²/12` sumados en potencia.

Segundo camino: fórmulas cerradas en los casos de libro (resistencia sola:
`√(4kTRΔf)`; divisor; no inversor: `en·(1 + Rf/R1)` etc.) en las pruebas, y
el `.noise` de **ngspice** (`external`) para circuitos con varias fuentes.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.engineering.circuits.filtros_mna_s import MnaS
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
from academic_core.domain.engineering.math.trig import decimal_pi, decimal_sqrt
from academic_core.domain.engineering.units import Quantity, parse_unit

__all__ = ["BOLTZMANN", "AnalisisRuido", "analiza_ruido", "ruido_entrada_opamp",
           "snr_sistema"]

#: k exacta del SI (2019).
BOLTZMANN = Decimal("1.380649e-23")
_UNO = Decimal(1)
_CERO = Decimal(0)


@dataclass(frozen=True)
class AnalisisRuido:
    """Tabla de contribuciones y total, como el `.noise` de SPICE."""

    salida: str
    f_lo: Decimal
    f_hi: Decimal
    contribuciones: tuple        # (fuente, V² rms en la banda, % del total)
    total_rms: Decimal           # V rms en la salida
    densidad: tuple              # (f, V/√Hz en la salida)
    ganancia_ref: Decimal | None # |H(f_ref)| de la entrada a la salida
    entrada_rms: Decimal | None  # total_rms / |H(f_ref)|
    error_cuadratura: Decimal    # |I(n) − I(n/2)| / I(n)
    certificado: bool
    motivo: str
    convencion: str


def _nodos5():
    r = decimal_sqrt(Decimal(10) / 7)
    x1, x2 = decimal_sqrt(5 - 2 * r) / 3, decimal_sqrt(5 + 2 * r) / 3
    s70 = decimal_sqrt(Decimal(70))
    return ((_CERO, Decimal(128) / 225), (x1, (322 + 13 * s70) / 900),
            (-x1, (322 + 13 * s70) / 900), (x2, (322 - 13 * s70) / 900),
            (-x2, (322 - 13 * s70) / 900))


def _integra_ln(valores_en, f_lo: Decimal, f_hi: Decimal, paneles: int) -> tuple:
    """`(∫ g df, puntos)`: `g` evaluada en los nodos de Gauss en `u = ln f`.

    `valores_en(frecuencias)` devuelve las `g(f)` de una vez (así una sola
    resolución del MNA por frecuencia sirve para todas las fuentes).
    """
    u0, u1 = f_lo.ln(), f_hi.ln()
    h = (u1 - u0) / paneles
    nodos = _nodos5()
    frecuencias, pesos = [], []
    for k in range(paneles):
        c = u0 + (k + Decimal("0.5")) * h
        for x, w in nodos:
            u = c + x * h / 2
            f = u.exp()
            frecuencias.append(f)
            pesos.append(w * h / 2 * f)            # df = f·du
    g = valores_en(frecuencias)
    return [sum((p * gi for p, gi in zip(pesos, col)), _CERO) for col in g], frecuencias


def _con_fuentes_de_ruido(circuito: Circuit, opamps: dict) -> tuple:
    """Copia del circuito con una `V` de 0 V en serie con cada `+` de op-amp.

    Devuelve `(circuito, {ref del op-amp: (ref de su V, nudo +, nudo −)})`.
    """
    nuevo = Circuit(circuito.name + "-ruido")
    mapa = {}
    k = 0
    for comp in circuito.components:
        if comp.type == "O" and comp.ref in opamps:
            k += 1
            nudo = f"rn{k}"
            vref = f"V{9000 + k}"
            nuevo.add(Component(vref, "V", Quantity(_CERO, parse_unit("V")),
                                {"+": nudo, "-": comp.pins["+"]}))
            nuevo.add(Component(comp.ref, "O", None,
                                {"+": nudo, "-": comp.pins["-"], "o": comp.pins["o"]}))
            mapa[comp.ref] = (vref, comp.pins["+"], comp.pins["-"])
        else:
            nuevo.add(comp)
    faltan = set(opamps) - set(mapa)
    if faltan:
        raise EntradaInvalida(f"no hay op-amp ideal O con referencia {sorted(faltan)}")
    return nuevo, mapa


def analiza_ruido(circuito: Circuit, salida: str, f_lo, f_hi, *,
                  temperatura="300", opamps: dict | None = None,
                  entrada: str | None = None, f_ref=None,
                  por_decada: int = 8) -> AnalisisRuido:
    """Ruido a la salida de `circuito` en `[f_lo, f_hi]` (Hz).

    `opamps = {ref: {"en": V/√Hz, "fc": Hz (esquina 1/f, opcional),
    "in": A/√Hz}}` para los op-amps `O` del circuito. `entrada` es la fuente
    `V` de señal (se anula para el ruido y se usa para la ganancia en
    `f_ref`, que refiere el ruido a la entrada).
    """
    with con_precision():
        fl, fh = Decimal(str(f_lo)), Decimal(str(f_hi))
        T = Decimal(str(temperatura))
        if not (0 < fl < fh) or T <= 0:
            raise EntradaInvalida("hace falta 0 < f_lo < f_hi y T > 0")
        if por_decada < 2:
            raise EntradaInvalida("al menos dos paneles por década")
        opamps = dict(opamps or {})
        circ, mapa = _con_fuentes_de_ruido(circuito, opamps)
        mna = MnaS(circ)
        if salida not in mna.nudos:
            raise EntradaInvalida(f"no hay nudo {salida!r} en el circuito")
        fuentes = []                          # (nombre, tipo, datos)
        for comp in circ.components:
            if comp.type == "R":
                r = comp.value.to_base()
                fuentes.append((f"{comp.ref} (térmico)", "i",
                                (comp.pins["1"], comp.pins["2"], 4 * BOLTZMANN * T / r, None)))
        for ref, datos in opamps.items():
            vref, mas, menos = mapa[ref]
            en = Decimal(str(datos.get("en", 0)))
            fc = Decimal(str(datos.get("fc", 0)))
            i_n = Decimal(str(datos.get("in", 0)))
            if en < 0 or fc < 0 or i_n < 0:
                raise EntradaInvalida(f"{ref}: en, fc e in no pueden ser negativos")
            if en > 0:
                fuentes.append((f"{ref} en", "v", (vref, en * en, fc)))
            if i_n > 0:
                for nudo in (mas, menos):
                    if nudo != "0":
                        fuentes.append((f"{ref} in({nudo})", "i", (nudo, "0", i_n * i_n, None)))
        if not fuentes:
            raise EntradaInvalida("el circuito no tiene fuentes de ruido")
        dos_pi = 2 * decimal_pi()

        def densidades(frecuencias):
            cols = [[] for _ in fuentes]
            for f in frecuencias:
                s = DecimalComplex(_CERO, dos_pi * f)
                for j, (_n, tipo, d) in enumerate(fuentes):
                    if tipo == "i":
                        a, b, s2, _fc = d
                        t = mna.resuelve(s, {}, ((a, b, _UNO),))[salida].modulus()
                        cols[j].append(s2 * t * t)
                    else:
                        vref, s2, fc = d
                        t = mna.resuelve(s, {vref: _UNO})[salida].modulus()
                        blanco = s2 * (1 + (fc / f if fc > 0 else _CERO))
                        cols[j].append(blanco * t * t)
            return cols
        decadas = (fh / fl).log10()
        paneles = max(2, int((decadas * por_decada).to_integral_value(rounding="ROUND_CEILING")))
        integrales, _fs = _integra_ln(densidades, fl, fh, paneles)
        mitad, _ = _integra_ln(densidades, fl, fh, max(1, paneles // 2))
        total2 = sum(integrales, _CERO)
        total2_mitad = sum(mitad, _CERO)
        error = abs(total2 - total2_mitad) / total2 if total2 > 0 else _CERO
        certificado = error <= Decimal("1e-6")
        motivo = "" if certificado else (
            f"la cuadratura no converge (diferencia {error} con la mitad de paneles): "
            "suba por_decada")
        contribuciones = tuple(sorted(
            ((nombre, v2, v2 / total2 * 100) for (nombre, _t, _d), v2
             in zip(fuentes, integrales)), key=lambda x: -x[1]))
        total = decimal_sqrt(total2)
        # Densidad a la salida en una rejilla de 4 puntos por década (para gráficas).
        rejilla = [fl * (fh / fl) ** (Decimal(k) / Decimal(max(1, 4 * int(decadas) or 4)))
                   for k in range(max(1, 4 * int(decadas) or 4) + 1)]
        cols = densidades(rejilla)
        dens = tuple((f, decimal_sqrt(sum((c[k] for c in cols), _CERO)))
                     for k, f in enumerate(rejilla))
        ganancia = entrada_rms = None
        if entrada is not None:
            if entrada not in mna.fuentes_v:
                raise EntradaInvalida(f"no hay fuente {entrada!r} para la ganancia")
            fr = Decimal(str(f_ref)) if f_ref is not None else (fl * fh).sqrt()
            ganancia = mna.resuelve(DecimalComplex(_CERO, dos_pi * fr),
                                    {entrada: _UNO})[salida].modulus()
            entrada_rms = total / ganancia if ganancia > 0 else None
    return AnalisisRuido(salida, fl, fh, contribuciones, total, dens, ganancia,
                         entrada_rms, error, certificado, motivo,
                         f"T = {T} K; térmico 4kT/R; op-amps con en (y esquina 1/f) e in "
                         "independientes; fuentes no correlacionadas (suma en potencia); "
                         f"Gauss-Legendre en ln f con {paneles} paneles")


def ruido_entrada_opamp(en_w, in_w, rs, f_lo, f_hi, *, fc="0", fci="0",
                        temperatura="300", ganancia_ruido="1") -> dict:
    """Ruido total a la entrada de un op-amp con fuente `Rs`, y a la salida.

    `en_w`, `in_w`: densidades blancas; `fc`, `fci`: esquinas 1/f de cada una.
    Integral cerrada con esquina: `e_w²·[fc·ln(fH/fL) + (fH − fL)]`.
    """
    with con_precision():
        en, i_n, R = (Decimal(str(x)) for x in (en_w, in_w, rs))
        fl, fh = Decimal(str(f_lo)), Decimal(str(f_hi))
        fce, fcin = Decimal(str(fc)), Decimal(str(fci))
        T, G = Decimal(str(temperatura)), Decimal(str(ganancia_ruido))
        if min(en, i_n, R) < 0 or not (0 < fl < fh) or T <= 0 or G <= 0:
            raise EntradaInvalida("densidades y Rs ≥ 0, 0 < fL < fH, T > 0, ganancia > 0")
        log = (fh / fl).ln()
        v_en2 = en * en * (fce * log + (fh - fl))
        v_in2 = (i_n * R) ** 2 * (fcin * log + (fh - fl))
        v_r2 = 4 * BOLTZMANN * T * R * (fh - fl)
        total2 = v_en2 + v_in2 + v_r2
        rs_opt = en / i_n if i_n > 0 else None
        # Segundo camino: la densidad total integrada por Gauss-Legendre en
        # ln f (no la primitiva cerrada).
        k4t = 4 * BOLTZMANN * T

        def densidad(frecuencias):
            return [[en * en * (1 + fce / f) + (i_n * R) ** 2 * (1 + fcin / f) + k4t * R
                     for f in frecuencias]]
        decadas = max(1, int((fh / fl).log10().to_integral_value(rounding="ROUND_CEILING")))
        (numerica,), _f = _integra_ln(densidad, fl, fh, 16 * decadas)
        verificacion = [(
            "la integral numérica de la densidad coincide con la cerrada",
            abs(numerica - total2) <= total2 * Decimal("1e-20"),
            f"Gauss-Legendre {numerica} V², cerrada {total2} V²")]
        if rs_opt is not None and rs_opt > 0:
            # F = v_tot²/(4kT·Rs) en blanco es mínima en Rs = en/in.
            def factor(r):
                return (en * en + (i_n * r) ** 2 + k4t * r) / (k4t * r)
            f0 = factor(rs_opt)
            verificacion.append((
                "la figura de ruido es mínima en Rs = en/in",
                factor(rs_opt * Decimal("0.999")) > f0 < factor(rs_opt * Decimal("1.001")),
                f"F(Rs_opt) = {f0}"))
        return {
            "v_en": decimal_sqrt(v_en2), "v_in": decimal_sqrt(v_in2),
            "v_rs": decimal_sqrt(v_r2), "entrada_rms": decimal_sqrt(total2),
            "salida_rms": decimal_sqrt(total2) * G, "Rs_opt": rs_opt,
            "densidad_blanca": decimal_sqrt(en * en + (i_n * R) ** 2 + 4 * BOLTZMANN * T * R),
            "verificacion": tuple(verificacion),
            "convencion": "en, in y el térmico de Rs no correlacionados; ganancia de ruido "
                          "1 + Rf/R1 a la salida",
        }


def snr_sistema(senal_rms, ruido_analogico_rms, n_bits=None, v_fs=None) -> dict:
    """SNR con el ruido analógico y, si se da el ADC, el de cuantización `Δ²/12`."""
    with con_precision():
        S, N = Decimal(str(senal_rms)), Decimal(str(ruido_analogico_rms))
        if S <= 0 or N < 0:
            raise EntradaInvalida("señal > 0 y ruido ≥ 0")
        cuant2 = _CERO
        if n_bits is not None:
            if v_fs is None:
                raise EntradaInvalida("con N hace falta el fondo de escala Vfs")
            delta = Decimal(str(v_fs)) / Decimal(2) ** int(n_bits)
            cuant2 = delta * delta / 12
        total2 = N * N + cuant2
        if total2 == 0:
            raise EntradaInvalida("sin ruido la SNR es infinita")
        snr = 10 * (S * S / total2).log10()
        # Segundo camino: las SNR parciales en dB y su suma en potencia.
        partes = []
        if N > 0:
            partes.append(10 * (S * S / (N * N)).log10())
        if cuant2 > 0:
            partes.append(10 * (S * S / cuant2).log10())
        combinada = -10 * sum((Decimal(10) ** (-p / 10) for p in partes), Decimal(0)).log10()
        return {"SNR_dB": snr, "ruido_cuantizacion_rms": decimal_sqrt(cuant2),
                "ruido_total_rms": decimal_sqrt(total2),
                "SNR_analogica_dB": partes[0] if N > 0 else None,
                "SNR_cuantizacion_dB": partes[-1] if cuant2 > 0 else None,
                "verificacion": ((
                    "la SNR por suma de las parciales en dB coincide",
                    abs(combinada - snr) <= Decimal("1e-30") * max(abs(snr), Decimal(1)),
                    f"{combinada} dB frente a {snr} dB"),),
                "convencion": "ruidos no correlacionados: se suman en potencia; "
                              "cuantización Δ²/12 (redondeo, ruido blanco)"}
