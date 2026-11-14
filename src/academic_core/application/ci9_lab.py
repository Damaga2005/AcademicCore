# SPDX-License-Identifier: MIT
"""CI-9 (olas 32–36): los cálculos de dispositivos y analógico para la UI.

Un único punto de entrada para la vista: ``CALCULOS`` describe cada cálculo
(campos con su valor por defecto) y ``calcula(clave, campos)`` lo resuelve
con el dominio y devuelve una ``CalculoView`` de **texto**: la vista no ve
objetos del dominio (como en el resto de `application.engineering`).

Las claves cubren lo nuevo de CI-9.1 (portadores, unión, cristal, corriente
inversa, bandas), CI-9.6 (op-amp ideal y real), CI-9.10 (ruido de entrada,
SNR, conversores, Σ-Δ, reconstrucción, LDO), CI-9.11 (efecto de carga,
cascada y el generador sembrado) y los ocho ítems que la matriz trazable
tenía como «no verificado» (CI-AN-13, CI-RF-16/18/19, CI-PW-16/19/20,
CI-ME-08); para RF y FV, que no dan un `Resultado` con sello, la capa
comprueba por otro camino lo que puede y falla cerrada cuando no puede.
Los osciladores de RF y cristal ya se
verifican en el diálogo de osciladores (ola 32) y el op-amp real en los
filtros (ola 31); el ruido de un circuito guardado va por
`CircuitsService.ruido_de_circuito`.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
import re

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

__all__ = ["CALCULOS", "CalculoView", "calcula", "vista_de_ruido"]


@dataclass(frozen=True)
class CalculoView:
    estado: str                     # SOLVED | INVALID_INPUT
    titulo: str = ""
    filas: tuple = ()               # (magnitud, valor en texto)
    verificacion: tuple = ()        # (comprobación, ok, detalle)
    pasos: tuple = ()               # texto de cada paso
    convencion: str = ""
    avisos: tuple = ()
    svg: str = ""                   # solo el diagrama de bandas
    motivo: str = ""
    exactas: tuple = ()             # §5.2.4 (ola 53): (magnitud, «p/q») si el valor es racional

    @property
    def ok(self) -> bool:
        return self.estado == "SOLVED" and all(v[1] for v in self.verificacion)


#: clave → (título, sub-ola, [(campo, etiqueta, valor por defecto)])
CALCULOS = {
    "portadores": ("Portadores y nivel de Fermi (CI-DEV-01)", "CI-9.1", [
        ("material", "Material (Si, Ge, GaAs)", "Si"), ("t", "Temperatura", "300 K"),
        ("nd", "Nd", "1e16 cm-3"), ("na", "Na", "0 cm-3"),
        ("ni", "ni a 300 K (vacío = tabla)", ""), ("modelo", "Modelo de ni (practica | nc_nv)", "practica"),
        ("varshni", "Eg de Varshni (sí/no)", "no")]),
    "union": ("Unión PN abrupta o gradual (CI-DEV-07/08)", "CI-9.1", [
        ("perfil", "Perfil (abrupta | gradual)", "abrupta"), ("na", "Na", "1e17 cm-3"),
        ("nd", "Nd", "1e16 cm-3"), ("a", "Gradiente a (gradual)", "1e20 cm-4"),
        ("v", "Tensión V (directa > 0)", "0 V"), ("area", "Área", "1e-4 cm2"),
        ("ni", "ni", "1e10 cm-3"), ("fc", "FC", "0.5")]),
    "cristal": ("Cristal: Miller y densidades (§9.1)", "CI-9.1", [
        ("red", "Red (sc | bcc | fcc | diamante)", "diamante"), ("h", "h", "1"), ("k", "k", "0"),
        ("l", "l", "0"), ("a", "Constante de red a", "5.431 Å")]),
    "corriente_inversa": ("Corriente inversa con generación SRH (§9.2.2)", "CI-9.1", [
        ("i_s", "IS", "1e-15 A"), ("na", "Na", "1e17 cm-3"), ("nd", "Nd", "1e16 cm-3"),
        ("vr", "Tensión inversa VR", "5 V"), ("area", "Área", "1e-4 cm2"),
        ("tau0", "Vida de generación τ0", "1 us"), ("ni", "ni", "1e10 cm-3")]),
    "bandas": ("Diagrama de bandas de la unión (§9.2.3)", "CI-9.1", [
        ("na", "Na", "1e17 cm-3"), ("nd", "Nd", "1e16 cm-3"), ("v", "Tensión V", "0 V"),
        ("material", "Material", "Si"), ("ni", "ni", "1e10 cm-3")]),
    "opamp_ideal": ("Op-amp ideal: solver CI-AN-OA (§10.4)", "CI-9.6", [
        ("montaje", "Montaje (inversor, no_inversor, seguidor, sumador, diferencial, "
                    "instrumentacion, conversor_iv, howland, amplificador_corriente)", "inversor"),
        ("resistencias", "Resistencias (R1=10k, Rf=100k)", "R1=10k, Rf=100k"),
        ("entradas", "Entradas (Vin=1 V)", "Vin=0.5 V"), ("vsat", "Vsat (vacío = no comprobar)", "13 V"),
        ("a0", "A0 para el segundo camino (vacío = solo 10⁶)", "1e5")]),
    "opamp_real": ("Op-amp real: solver CI-AN-OPREAL (§10.5)", "CI-9.6", [
        ("montaje", "Montaje (inversor | no_inversor)", "no_inversor"), ("r1", "R1", "1k"),
        ("rf", "Rf", "99k"), ("opamp", "Op-amp (741, TL081, LM358, OPA277)", "741"),
        ("r_mas", "R+ (vacío = 0; «comp» = R1∥Rf)", "comp"), ("vc", "Modo común Vc", "0 V"),
        ("dvs", "Variación de alimentación ΔVs", "0 V"), ("vp", "Vp de salida", "10 V"),
        ("f_senal", "Frecuencia de la señal", "5 kHz"), ("cl", "Carga capacitiva CL", "1 nF"),
        ("f_impedancia", "Frecuencia para Ri(f) y Ro(f)", "1 kHz")]),
    "ruido_entrada": ("Ruido a la entrada del op-amp y Rs óptima (§10.12)", "CI-9.10", [
        ("en_w", "en blanca (V/√Hz)", "10e-9"), ("in_w", "in blanca (A/√Hz)", "1e-12"),
        ("rs", "Rs (Ω)", "10000"), ("f_lo", "fL (Hz)", "10"), ("f_hi", "fH (Hz)", "10000"),
        ("fc", "Esquina 1/f de en (Hz)", "100"), ("fci", "Esquina 1/f de in (Hz)", "0"),
        ("ganancia_ruido", "Ganancia de ruido", "100")]),
    "snr": ("SNR del sistema con cuantización (§10.12)", "CI-9.10", [
        ("senal_rms", "Señal (V rms)", "1"), ("ruido_rms", "Ruido analógico (V rms)", "100e-6"),
        ("n_bits", "Bits del ADC (vacío = sin ADC)", "12"), ("v_fs", "Fondo de escala (V)", "5")]),
    "adc": ("Conversor A/D: SAR, flash o pipeline (§10.15)", "CI-9.10", [
        ("arquitectura", "Arquitectura (sar | flash | pipeline)", "sar"),
        ("vin", "Vin (V)", "3.2"), ("vref", "Vref (V)", "5"), ("n", "Bits", "8")]),
    "doble_rampa": ("ADC de doble rampa (§10.15)", "CI-9.10", [
        ("vin", "Vin (V)", "1.234"), ("vref", "Vref (V)", "2"), ("n1", "Cuentas N1", "1000")]),
    "sigma_delta": ("Modulador Σ-Δ de primer orden (§10.15)", "CI-9.10", [
        ("amplitud", "Amplitud (fondo ±1)", "0.5"), ("osr", "OSR", "32")]),
    "reconstruccion": ("DAC∘ADC: error y SNR por FFT (§10.15)", "CI-9.10", [
        ("n", "Bits", "10")]),
    "ldo": ("Compensación del LDO: margen y ventana de ESR (§10.13)", "CI-9.10", [
        ("aea", "Ganancia del amplificador de error", "1000"), ("fea", "Polo del AE (Hz)", "10e3"),
        ("gmp", "gm del paso (S)", "0.1"), ("ro_paso", "ro del paso (Ω)", "10000"),
        ("rl", "Carga RL (Ω)", "100"), ("cout", "Cout (F)", "1e-6"), ("esr", "ESR (Ω)", "1"),
        ("r1", "R1 (Ω)", "10000"), ("r2", "R2 (Ω)", "10000"), ("fp2", "Polo parásito (Hz)", "1e6"),
        ("mf_objetivo", "Margen objetivo (°)", "45")]),
    "efecto_carga": ("Ganancias con efecto de carga (CI-AN-01)", "CI-9.11", [
        ("av0", "Av0", "100"), ("ri", "Ri", "10k"), ("ro", "Ro", "1k"), ("rs", "Rs", "1k"),
        ("rl", "RL", "4k")]),
    "cascada": ("Cascada de etapas (CI-AN-02)", "CI-9.11", [
        ("etapas", "Etapas «Av0, Ri, Ro; …»", "10, 10k, 5k; 20, 2k, 100"), ("rs", "Rs", "1k"),
        ("rl", "RL", "1k")]),
    "generador": ("Generador: instancia sembrada (§10.23)", "CI-9.11", [
        ("familia", "Familia (union_pn, diodo, bjt, mos, etapa, opamp, filtro, oscilador, "
                    "convertidor)", "bjt"), ("semilla", "Semilla", "1"), ("serie", "Serie E", "E12"),
        ("opciones", "Opciones (saturacion=si, region=triodo, espuria=si)", "")]),
    "mos_subumbral": ("MOS en inversión débil: I_D, S y g_m/I_D (§9.5.2)", "CI-9.1", [
        ("i0", "I0: corriente de la exponencial en V_GS = V_t", "1e-7 A"),
        ("vgs", "V_GS", "0.4 V"), ("vt", "V_t", "0.7 V"), ("n", "Factor de pendiente n", "1.5"),
        ("vt_termica", "V_T = kT/q", "0.025852 V")]),
    "movilidad": ("Movilidad µ(N, T) con fuente (CI-DEV-04)", "CI-9.1", [
        ("material", "Material (Si, Ge, GaAs)", "Ge"), ("portador", "Portador (n | p)", "p"),
        ("n", "Impurezas ionizadas N", "1e16 cm-3"), ("t", "Temperatura (vacío = 300 K)", "77 K"),
        ("ionizada", "N es la ionizada (sí/no; obligatorio < 150 K)", "sí")]),
    # Los ocho «no verificado» de la matriz trazable (gate MATRIZ-NO-VERIFICADOS)
    "gbw_etapa": ("GBW de una etapa en emisor común (CI-AN-13)", "CI-AN", [
        ("gm", "gm", "40 mS"), ("rpi", "rπ", "2.5k"), ("cpi", "Cπ", "10 pF"),
        ("cmu", "Cμ", "2 pF"), ("rs", "Rs (> 0)", "1k"), ("rl", "RL' = RC∥RL∥ro", "2k")]),
    "multipuerto": ("Matriz S de N puertos: recíproca, sin pérdidas, pasiva (CI-RF-16)", "CI-RF", [
        ("canonico", "Canónico (wilkinson | branch_line | rat_race | circulador; vacío = matriz)",
         "branch_line"),
        ("matriz", "Matriz «S11, S12; S21, S22» (a+bj o módulo∠grados)", ""),
        ("tolerancia", "Tolerancia de los residuos", "1e-30")]),
    "rf_ganancias": ("Estabilidad y ganancias de un bipuerto (CI-RF-18/19)", "CI-RF", [
        ("s11", "S11 (a+bj o módulo∠grados)", "0.72∠-116"), ("s12", "S12", "0.03∠57"),
        ("s21", "S21", "2.60∠76"), ("s22", "S22", "0.73∠-54"),
        ("gs", "Γs de la fuente", "0.5∠120"), ("gl", "ΓL de la carga", "0.4∠60")]),
    "transformador_nucleo": ("Transformador: Faraday, Lm y Llk (CI-PW-16)", "CI-PW", [
        ("f", "Frecuencia", "50 kHz"), ("ae", "Ae (m²)", "1.25e-4"), ("bm", "Bm de pico (T)", "0.2"),
        ("forma", "Forma (seno | cuadrada)", "cuadrada"), ("n", "N (vacío = no)", "18"),
        ("v", "V eficaz para dimensionar N (vacío = no)", "48 V"),
        ("al", "AL (vacío = no)", "2.5 uH"), ("mur", "μr (si no hay AL)", ""),
        ("le", "le (con μr)", ""), ("lg", "Entrehierro lg (con μr)", "0 m"),
        ("loc", "Loc, ensayo en vacío (vacío = no)", "810 uH"),
        ("lsc", "Lsc, ensayo en cortocircuito", "16 uH")]),
    "red_termica": ("Red térmica de varias etapas y pulsos (CI-PW-19)", "CI-PW", [
        ("p", "Potencia P", "20 W"), ("ta", "Ta (°C)", "40"),
        ("etapas", "Etapas «nombre=Rθ; …» en K/W (vacío = no)", "jc=0.8; cs=0.2; sa=2"),
        ("foster", "Foster «Ri, τi; …» en K/W y s (vacío = no)", "0.3, 0.001; 0.5, 0.02; 2.2, 30"),
        ("tp", "Duración del pulso tp", "10 ms"), ("periodo", "Periodo T (vacío = pulso único)", "50 ms"),
        ("tjmax", "Tjmax (°C, vacío = no)", "150")]),
    "fotovoltaico": ("Módulo fotovoltaico: I-V con Rs y Rsh, MPP (CI-PW-20)", "CI-PW", [
        ("iph", "Fotocorriente Iph", "8.5 A"), ("i0", "Corriente de saturación I0", "5e-9 A"),
        ("n", "Factor de idealidad n", "1.2"), ("t", "Temperatura de la célula", "300 K"),
        ("rs", "Rs del módulo", "0.3 ohm"), ("rsh", "Rsh (vacío = ∞)", "300 ohm"),
        ("ns", "Células en serie Ns", "60")]),
    "fv_dimensionado": ("Instalación FV aislada: módulos y baterías (CI-PW-20)", "CI-PW", [
        ("energia", "Consumo diario (Wh)", "2400"), ("p_modulo", "Potencia del módulo (W)", "300"),
        ("hsp", "Horas de sol pico (h)", "4.5"), ("rendimiento", "Rendimiento global", "0.75"),
        ("autonomia", "Autonomía (días)", "3"), ("dod", "Profundidad de descarga", "0.6"),
        ("v_bateria", "Tensión de batería (V)", "24"), ("c_bateria", "Capacidad por batería (Ah)", "200")]),
    "galgas": ("Puente de galgas: no linealidad e hilos (CI-ME-08)", "CI-ME", [
        ("vs", "Alimentación Vs", "10 V"), ("r", "R nominal", "350 ohm"), ("gf", "Factor de galga GF", "2.1"),
        ("deformacion", "Deformación ε", "1e-3"),
        ("configuracion", "Configuración (1/4 | 1/2 | completo)", "1/4"),
        ("hilos", "Hilos (0 ideal | 2 | 3; solo 1/4)", "3"), ("r_hilo", "R de cada hilo", "0.5 ohm")]),
}


def _txt(v) -> str:
    if isinstance(v, Fraction):
        return str(Decimal(v.numerator) / Decimal(v.denominator))
    if isinstance(v, (tuple, list)):
        return "; ".join(_txt(x) for x in v)
    return "" if v is None else str(v)


def _pares(texto: str) -> dict:
    """«R1=10k, Rf=100k» → {"R1": "10k", "Rf": "100k"}."""
    salida = {}
    for trozo in (texto or "").split(","):
        if not trozo.strip():
            continue
        if "=" not in trozo:
            raise EntradaInvalida(f"«{trozo.strip()}» tiene que ser nombre=valor")
        k, v = trozo.split("=", 1)
        salida[k.strip()] = v.strip()
    return salida


def _vacio(x):
    return None if x is None or str(x).strip() == "" else str(x).strip()


def _si(x) -> bool:
    return str(x).strip().lower() in ("si", "sí", "s", "true", "1", "yes")


def _exactas(pares) -> tuple:
    """§5.2.4: la forma exacta (fracción) de los valores racionales no enteros."""
    return tuple((k, f"{v.numerator}/{v.denominator}") for k, v in pares
                 if isinstance(v, Fraction) and v.denominator != 1)


def _de_resultado(titulo: str, r) -> CalculoView:
    """De un `Resultado` del contrato CI-0 a la vista."""
    valor = r.valor if isinstance(r.valor, dict) else {"valor": r.valor}
    filas = tuple((k, _txt(v)) for k, v in valor.items() if k != "avisos")
    avisos = tuple(valor.get("avisos", ())) if isinstance(valor, dict) else ()
    pasos = tuple(p.linea() for p in getattr(r.traza, "pasos", ()))
    return CalculoView("SOLVED", titulo, filas,
                       ((r.sello.metodo, r.sello.ok, r.sello.detalle),),
                       pasos, r.validez, avisos,
                       exactas=_exactas((k, v) for k, v in valor.items() if k != "avisos"))


def _de_dict(titulo: str, d: dict, quitar=("verificacion", "convencion")) -> CalculoView:
    filas = tuple((k, _txt(v)) for k, v in d.items() if k not in quitar)
    return CalculoView("SOLVED", titulo, filas, tuple(d.get("verificacion", ())),
                       (), str(d.get("convencion", "")),
                       exactas=_exactas((k, v) for k, v in d.items() if k not in quitar))


_NUMERO = re.compile(r"^\s*(-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)(\s+.*)?$")


def presenta(texto: str, cifras: int | None = 3) -> str:
    """§5.2.4 (ola 53): el texto de un valor con ``cifras`` significativas.

    Solo toca un número suelto, con o sin unidad detrás (``12.345678 V``); el
    resto (texto, listas, complejos) queda igual. Si redondea, lo marca con
    ``≈``. ``cifras=None`` devuelve el texto tal cual (todas las cifras).
    """
    if cifras is None:
        return texto
    if int(cifras) != cifras or cifras < 1:
        raise ValueError("cifras: entero positivo")
    m = _NUMERO.match(str(texto))
    if not m:
        return texto
    from decimal import ROUND_HALF_UP, localcontext
    d = Decimal(m.group(1))
    cola = m.group(2) or ""
    if d == 0:
        return texto
    with localcontext() as ctx:
        ctx.prec = int(cifras)
        ctx.rounding = ROUND_HALF_UP
        r = +d
    if r == d:
        return texto
    r = r.normalize()
    exp = r.adjusted()
    num = format(r, "f") if -5 <= exp < 15 else format(r, "E").replace("E+", "E")
    return f"≈{num}{cola}"


def calcula(clave: str, campos: dict) -> CalculoView:
    """Resuelve el cálculo `clave` con los `campos` de texto de la UI."""
    if clave not in CALCULOS:
        return CalculoView("INVALID_INPUT", motivo=f"cálculo desconocido: {clave!r}")
    titulo = CALCULOS[clave][0]
    c = {k: (v if v is not None else "") for k, v in (campos or {}).items()}
    try:
        return _calcula(clave, titulo, c)
    except (EntradaInvalida, ValueError, KeyError, TypeError, ArithmeticError) as exc:
        return CalculoView("INVALID_INPUT", titulo, motivo=str(exc))


def _calcula(clave: str, titulo: str, c: dict) -> CalculoView:
    if clave == "mos_subumbral":
        from academic_core.domain.circuits.circuits.dispositivos_ext import calc_mos_subumbral
        return _de_resultado(titulo, calc_mos_subumbral(
            c["i0"], c["vgs"], c["vt"], c.get("n") or "1.5", c.get("vt_termica") or "0.025852 V"))
    if clave == "portadores":
        from academic_core.domain.circuits.circuits.fisica_semiconductores import calc_portadores
        return _de_resultado(titulo, calc_portadores(
            c.get("material", "Si"), c.get("t", "300 K"), c.get("nd", "0 cm-3"), c.get("na", "0 cm-3"),
            _vacio(c.get("ni")), c.get("modelo", "practica") or "practica", _si(c.get("varshni", "no"))))
    if clave == "union":
        from academic_core.domain.circuits.circuits.fisica_semiconductores import calc_union_perfil
        gradual = c.get("perfil", "abrupta").strip().lower() == "gradual"
        return _de_resultado(titulo, calc_union_perfil(
            c.get("perfil", "abrupta"), None if gradual else c.get("na"), None if gradual else c.get("nd"),
            a=_vacio(c.get("a")) if gradual else None, v=c.get("v", "0 V"),
            area=c.get("area", "1e-4 cm2"), ni=c.get("ni", "1e10 cm-3"), fc=c.get("fc", "0.5")))
    if clave == "cristal":
        from academic_core.domain.circuits.circuits.fisica_semiconductores import calc_cristal
        return _de_resultado(titulo, calc_cristal(c.get("red", "diamante"), c.get("h", "1"),
                                                  c.get("k", "0"), c.get("l", "0"), c.get("a", "5.431 Å")))
    if clave == "corriente_inversa":
        from academic_core.domain.circuits.circuits.fisica_semiconductores import calc_corriente_inversa
        return _de_resultado(titulo, calc_corriente_inversa(
            c["i_s"], c["na"], c["nd"], c["vr"], c["area"], c["tau0"], c.get("ni", "1e10 cm-3")))
    if clave == "bandas":
        from academic_core.domain.circuits.circuits.fisica_semiconductores import (
            diagrama_bandas, svg_bandas)
        d = diagrama_bandas(c["na"], c["nd"], c.get("v", "0 V"), c.get("material", "Si"),
                            _vacio(c.get("ni")))
        filas = (("Vbi", _txt(d.vbi)), ("V", _txt(d.v)), ("xp", _txt(d.xp)), ("xn", _txt(d.xn)),
                 ("Eg", _txt(d.eg)), ("q(Vbi − V)", _txt(d.vbi - d.v)))
        return CalculoView("SOLVED", titulo, filas, d.verificacion, (), d.convencion,
                           svg=svg_bandas(d))
    if clave == "opamp_ideal":
        from academic_core.domain.circuits.circuits.opamp_lab import resuelve_opamp
        s = resuelve_opamp(c["montaje"], _pares(c.get("resistencias", "")), _pares(c.get("entradas", "")),
                           vsat=_vacio(c.get("vsat")), a0=_vacio(c.get("a0")))
        filas = (("Montaje", s.montaje), ("Salida ideal", _txt(s.vo)),
                 ("Salida con saturación", _txt(s.vo_final)), ("Ganancia", _txt(s.ganancia)),
                 ("Ri ideal", "∞" if s.ri is None else _txt(s.ri)),
                 ("Unidad de la salida", s.salida), ("MNA con A = 10⁶", _txt(s.vo_mna)),
                 ("MNA con A0", _txt(s.vo_a0)), ("Error con A0", _txt(s.error_a0)),
                 ("Error predicho", _txt(s.error_predicho)))
        pasos = tuple(" · ".join(_txt(x) for x in p) for p in s.pasos)
        return CalculoView("SOLVED", titulo, filas, s.verificacion, pasos, s.convencion)
    if clave == "opamp_real":
        from academic_core.domain.circuits.circuits.opamp_lab import analiza_opamp_real
        a = analiza_opamp_real(
            c.get("montaje", "no_inversor"), c.get("r1", "1k"), c.get("rf", "99k"),
            opamp=c.get("opamp", "741"), r_mas=_vacio(c.get("r_mas")), vc=c.get("vc", "0 V") or "0 V",
            dvs=c.get("dvs", "0 V") or "0 V", vp=_vacio(c.get("vp")), f_senal=_vacio(c.get("f_senal")),
            cl=_vacio(c.get("cl")), f_impedancia=_vacio(c.get("f_impedancia")))
        filas = tuple((n, _txt(v) + (f" {u}" if u else "")) for n, v, u, _d in a.filas)
        filas += (("Ri(f)", _txt(a.ri_f)), ("Ro(f)", _txt(a.ro_f)),
                  ("MNA: ganancia en continua", _txt(a.mna_g0)), ("MNA: fH", _txt(a.mna_fh)))
        pasos = tuple(" · ".join(_txt(x) for x in p) for p in a.pasos)
        return CalculoView("SOLVED", titulo, filas, a.verificacion, pasos, a.convencion)
    if clave == "ruido_entrada":
        from academic_core.domain.circuits.circuits.ruido_circuito import ruido_entrada_opamp
        d = ruido_entrada_opamp(c["en_w"], c["in_w"], c["rs"], c["f_lo"], c["f_hi"],
                                fc=c.get("fc", "0") or "0", fci=c.get("fci", "0") or "0",
                                ganancia_ruido=c.get("ganancia_ruido", "1") or "1")
        return _de_dict(titulo, d)
    if clave == "snr":
        from academic_core.domain.circuits.circuits.ruido_circuito import snr_sistema
        n = _vacio(c.get("n_bits"))
        return _de_dict(titulo, snr_sistema(c["senal_rms"], c["ruido_rms"],
                                            int(n) if n else None, _vacio(c.get("v_fs"))))
    if clave == "adc":
        from academic_core.domain.circuits.circuits import conversion_ad as ca
        f = {"sar": ca.adc_sar, "flash": ca.adc_flash, "pipeline": ca.adc_pipeline}.get(
            c.get("arquitectura", "sar").strip().lower())
        if f is None:
            raise EntradaInvalida("arquitectura: sar, flash o pipeline")
        r = f(c["vin"], c["vref"], c["n"])
        filas = (("Código", str(r.codigo)), ("Binario", r.binario), ("LSB", _txt(r.lsb)),
                 ("Error de cuantización", _txt(r.error)), ("Ciclos", str(r.ciclos)))
        pasos = tuple(_txt(p[-1]) for p in r.pasos)
        return CalculoView("SOLVED", titulo, filas, r.verificacion, pasos, r.convencion)
    if clave == "doble_rampa":
        from academic_core.domain.circuits.circuits.conversion_ad import adc_doble_rampa
        return _de_dict(titulo, adc_doble_rampa(c["vin"], c["vref"], c["n1"]))
    if clave == "sigma_delta":
        from academic_core.domain.circuits.circuits.conversion_ad import sigma_delta
        return _de_dict(titulo, sigma_delta(c.get("amplitud", "0.5"), int(c.get("osr", "32"))))
    if clave == "reconstruccion":
        from academic_core.domain.circuits.circuits.conversion_ad import reconstruccion
        return _de_dict(titulo, reconstruccion(int(c.get("n", "10"))))
    if clave == "ldo":
        from academic_core.domain.circuits.circuits.ldo import compensacion_ldo
        argumentos = {k: c[k] for k in ("aea", "fea", "gmp", "ro_paso", "rl", "cout", "esr",
                                        "r1", "r2", "fp2") if k in c}
        return _de_dict(titulo, compensacion_ldo(**argumentos,
                                                 mf_objetivo=c.get("mf_objetivo", "45") or "45"))
    if clave == "efecto_carga":
        from academic_core.domain.circuits.circuits.amplificacion import efecto_carga
        return _de_dict(titulo, efecto_carga(c["av0"], c["ri"], c["ro"], c["rs"], c["rl"]))
    if clave == "cascada":
        from academic_core.domain.circuits.circuits.amplificacion import cascada
        etapas = [tuple(x.strip() for x in e.split(",")) for e in c["etapas"].split(";") if e.strip()]
        if any(len(e) != 3 for e in etapas):
            raise EntradaInvalida("cada etapa es «Av0, Ri, Ro»")
        return _de_dict(titulo, cascada(etapas, c["rs"], c["rl"]))
    if clave == "generador":
        from academic_core.domain.circuits.circuits.rangos_generador import muestrea
        opciones = {}
        for k, v in _pares(c.get("opciones", "")).items():
            opciones[k] = True if _si(v) else (False if v.lower() in ("no", "false", "0") else v)
        inst = muestrea(c.get("familia", "bjt"), int(c.get("semilla", "1")),
                        serie=c.get("serie", "E12") or "E12", **opciones)
        filas = (("Familia", inst.familia), ("Versión de la plantilla", str(inst.version)),
                 ("Semilla", str(inst.semilla)), ("Serie", inst.serie),
                 ("Intentos", str(inst.intentos)),
                 *((f"· {k}", _txt(v)) for k, v in inst.parametros.items()),
                 *((f"= {k}", _txt(v)) for k, v in inst.derivados.items()))
        return CalculoView("SOLVED", titulo, filas,
                           (("la instancia cumple sus restricciones (§10.23)", True,
                             f"aceptada en el intento {inst.intentos}"),),
                           (), "muestreo sembrado reproducible; rangos y restricciones de §10.23",
                           inst.etiquetas)
    if clave in _NO_VERIFICADOS:
        return _NO_VERIFICADOS[clave](titulo, c)
    raise EntradaInvalida(f"cálculo sin implementar: {clave}")  # pragma: no cover


# -- los ocho «no verificado» de la matriz (CI-AN-13, CI-RF-16/18/19, CI-PW-16/19/20, CI-ME-08)

def _dec(texto, unidad: str, que: str) -> Decimal:
    from academic_core.domain.circuits.circuits.contrato import magnitud
    return magnitud(texto, unidad, que).to_base()


def _complejo(texto: str, que: str):
    """«0.5-0.2j», «-j», «0.72∠-116» o «0.72@-116» (grados) → DecimalComplex."""
    from academic_core.domain.circuits.math import DecimalComplex, make_context
    from academic_core.domain.circuits.math.decimal_complex import complex_from_polar
    from academic_core.domain.circuits.math.trig import decimal_pi
    t = (texto or "").replace(" ", "").replace(",", ".")
    if not t:
        raise EntradaInvalida(f"{que} está vacío")
    try:
        for marca in ("∠", "@"):
            if marca in t:
                mod, ang = (Decimal(x) for x in t.split(marca, 1))
                if not (mod.is_finite() and ang.is_finite()) or mod < 0:
                    raise EntradaInvalida(f"{que}: módulo ≥ 0 y ángulo finitos")
                ctx = make_context()  # el contexto por defecto (28 cifras) dejaría ~1e-28 en cos(90°)
                return complex_from_polar(mod, ctx.divide(ctx.multiply(ang, decimal_pi(ctx)), 180))
        if t[-1] in "jJiI":
            cuerpo = t[:-1]
            corte = max((k for k, ch in enumerate(cuerpo)
                         if ch in "+-" and k > 0 and cuerpo[k - 1] not in "eE"), default=0)
            re_txt, im_txt = cuerpo[:corte], cuerpo[corte:]
            if im_txt in ("", "+", "-"):
                im_txt += "1"
            re, im = Decimal(re_txt or "0"), Decimal(im_txt)
        else:
            re, im = Decimal(t), Decimal(0)
    except ArithmeticError as exc:
        raise EntradaInvalida(f"{que}: «{texto}» no es a+bj ni módulo∠grados") from exc
    if not (re.is_finite() and im.is_finite()):
        raise EntradaInvalida(f"{que}: valores finitos")
    return DecimalComplex(re, im)


def _g(x, cifras: int = 9) -> str:
    """Decimal en `cifras` significativas sin exponentes espurios («5.0E+2» → «500»)."""
    return format(Decimal(format(Decimal(x), "f")), f".{cifras}g")


def _e(x) -> str:
    return "0" if x == 0 else format(Decimal(x), ".3e")


def _ctxt(z) -> str:
    signo = "−" if z.im < 0 else "+"
    return f"{_g(z.re, 12)} {signo} {_g(abs(z.im), 12)}j  (|·| = {_g(z.modulus(), 12)})"


def _cerca(a: Decimal, b: Decimal, rel: Decimal = Decimal("1e-25")) -> bool:
    return abs(a - b) <= rel * max(abs(a), abs(b), Decimal(1))


def _gbw_etapa(titulo, c):
    from academic_core.domain.circuits.circuits.calc_dispositivos import calc_gbw_etapa
    return _de_resultado(titulo, calc_gbw_etapa(c["gm"], c["rpi"], c["cpi"], c["cmu"], c["rs"], c["rl"]))


def _multipuerto(titulo, c):
    from academic_core.domain.circuits.rf import multiport as mp
    canonicos = {"wilkinson": mp.wilkinson, "branch_line": mp.branch_line,
                 "rat_race": mp.rat_race, "circulador": lambda: mp.circulator()}
    nombre = (c.get("canonico") or "").strip().lower()
    if nombre:
        if nombre not in canonicos:
            raise EntradaInvalida("canónico: wilkinson, branch_line, rat_race o circulador")
        s = canonicos[nombre]()
    else:
        filas = [f for f in (c.get("matriz") or "").split(";") if f.strip()]
        if not filas:
            raise EntradaInvalida("escribe la matriz o elige un canónico")
        s = mp.SMatrix(tuple(tuple(_complejo(x, f"S{i + 1}{j + 1}") for j, x in enumerate(f.split(",")))
                             for i, f in enumerate(filas)))
    tol = Decimal((c.get("tolerancia") or "1e-30").strip())
    p = mp.analyse(s, tol)
    n = s.ports
    si = {True: "sí", False: "no"}
    filas_v = [("Puertos", str(n)),
               ("Recíproca", f"{si[p.reciprocal]} (máx |Sij − Sji| = {_e(p.reciprocity_residual)})"),
               ("Sin pérdidas", f"{si[p.lossless]} (‖SᴴS − I‖ = {_e(p.unitarity_residual)})"),
               ("Pasiva", f"{si[p.passive]} (menor principal mínimo de I − SᴴS = {_e(p.passivity_minimum)})"),
               ("Adaptada", f"{si[p.matched]} (máx |Sii| = {_e(p.matching_residual)})"),
               ("Tolerancia", str(tol))]
    filas_v += [(f"S{i + 1}{j + 1}", _ctxt(s.entry(i + 1, j + 1)))
                for i in range(n) for j in range(n) if not s.entry(i + 1, j + 1).is_zero_exact()]
    avisos = [p.reason] if p.reason else []
    # Comprobaciones por otro camino: la potencia de cada columna (diagonal de
    # SᴴS calculada aquí entrada a entrada) frente al veredicto del dominio.
    columnas = [sum((s.entry(i, j).squared_modulus() for i in range(1, n + 1)), Decimal(0))
                for j in range(1, n + 1)]
    ver = []
    texto_columnas = "columnas: " + ", ".join(_g(x, 6) for x in columnas)
    if p.passive:
        ver.append(("pasiva ⇒ Σi |Sij|² ≤ 1 en cada columna", all(x <= 1 + tol for x in columnas),
                    texto_columnas))
    else:
        # Un menor de orden 1 negativo (columna con Σ > 1) basta para no ser pasiva;
        # si la no pasividad está solo en menores mayores, aquí no se confirma.
        alguna = any(x > 1 + tol for x in columnas)
        ver.append(("no pasiva: una columna con Σi |Sij|² > 1", alguna, texto_columnas + (
            "" if alguna else "; solo un menor de orden ≥ 2 es negativo: sin segundo camino aquí")))
    if p.lossless:
        ver.append(("sin pérdidas ⇒ Σi |Sij|² = 1 en cada columna",
                    all(abs(x - 1) <= tol for x in columnas), "potencia conservada puerto a puerto"))
    if n == 3 and p.reciprocal and p.matched:
        ver.append(("teorema del 3 puertos: adaptado y recíproco ⇒ con pérdidas", not p.lossless,
                    p.reason or "—"))
    if n == 4:
        try:
            f = mp.coupler_figures(s)
            filas_v += [("Acoplamiento C (dB)", f"{_g(f.coupling_db, 6)}"),
                        ("Directividad D (dB, signo de Pozar)", f"{_g(f.directivity_db, 6)}"),
                        ("Aislamiento I (dB)", f"{_g(f.isolation_db, 6)}")]
            ver.append(("I = C + D (tres logaritmos por separado)",
                        _cerca(f.isolation_db, f.coupling_db + f.directivity_db), "identidad del acoplador"))
        except ValueError as exc:
            avisos.append(f"acoplador: {exc}")
    return CalculoView("SOLVED", titulo, tuple(filas_v), tuple(ver), (),
                       "residuos frente a una tolerancia explícita; pasividad por todos los menores "
                       "principales (Sylvester); acoplador: 1 entrada, 3 acoplado, 4 aislado",
                       tuple(avisos))


def _rf_ganancias(titulo, c):
    from academic_core.domain.circuits.math import DecimalComplex
    from academic_core.domain.circuits.rf import margins as m
    s = m.SParametersLike(*(_complejo(c[k], k.upper()) for k in ("s11", "s12", "s21", "s22")))
    gs, gl = _complejo(c["gs"], "Γs"), _complejo(c["gl"], "ΓL")
    if gs.modulus() >= 1 or gl.modulus() >= 1:
        raise EntradaInvalida("|Γs| < 1 y |ΓL| < 1 (terminaciones pasivas)")
    uno = DecimalComplex.one()
    est = m.rollett_stability(s)
    carga, fuente = m.stability_circles(s)
    g_in = m.input_reflection_loaded(s, gl)
    g_out = m.output_reflection_loaded(s, gs)
    gt, ga, gp = m.transducer_gain(s, gs, gl), m.available_gain(s, gs), m.power_gain(s, gl)
    gtu = m.unilateral_gain(s, gs, gl)
    u = m.unilateral_figure_of_merit(s)

    def g(x):
        return f"{_g(x.value, 9)}" if x.status == "FINITE" else f"sin definir: {x.reason}"

    def circulo(ci):
        if ci.status == "LINE":
            return ci.reason
        lado = {True: "estable dentro", False: "estable fuera", None: "lado sin decidir"}[ci.stable_inside]
        return f"centro {_ctxt(ci.center)}, radio {_g(ci.radius, 9)}; {lado}"

    filas = (("Δ", _ctxt(est.delta)), ("K de Rollett", f"{_g(est.k, 9)}"), ("µ", f"{_g(est.mu, 9)}"),
             ("Incondicionalmente estable (µ > 1)", "sí" if est.mu > 1 else "no"),
             ("Círculo de estabilidad de carga", circulo(carga)),
             ("Círculo de estabilidad de fuente", circulo(fuente)),
             ("Γin con ΓL", _ctxt(g_in)), ("Γout con Γs", _ctxt(g_out)),
             ("G_T", g(gt)), ("G_A", g(ga)), ("G_P", g(gp)),
             ("G_TU (S12 = 0)", f"{_g(gtu.gtu, 9)} = {_g(gtu.g_source, 6)}·{_g(gtu.g_device, 6)}·{_g(gtu.g_load, 6)}"),
             ("U", f"{_g(u.u, 6)}"),
             ("Cota de G_T/G_TU (diseño conjugado)",
              f"{_g(u.lower, 6)} … " + (f"{_g(u.upper, 6)}" if u.upper is not None else "sin cota superior")))

    def desadapta(a, b):  # (1 − |a|²)(1 − |b|²)/|1 − a·b|²
        return (1 - a.squared_modulus()) * (1 - b.squared_modulus()) / (uno - a * b).squared_modulus()

    ver = []
    if gt.status == "FINITE" and gp.status == "FINITE":
        ver.append(("G_T = G_P · M_in (desadaptación de la entrada)",
                    _cerca(gt.value, gp.value * desadapta(gs, g_in)), "otra fórmula de G_T"))
    if gt.status == "FINITE" and ga.status == "FINITE":
        ver.append(("G_T = G_A · M_out (desadaptación de la salida)",
                    _cerca(gt.value, ga.value * desadapta(gl, g_out)), "otra fórmula de G_T"))
    for ci, nombre, refl in ((carga, "carga", lambda x: m.input_reflection_loaded(s, x)),
                             (fuente, "fuente", lambda x: m.output_reflection_loaded(s, x))):
        if ci.status == "CIRCLE":
            borde = ci.center + DecimalComplex(ci.radius, Decimal(0))
            r = refl(borde).modulus()
            ver.append((f"en el borde del círculo de {nombre}, |Γ| = 1", _cerca(r, Decimal(1), Decimal("1e-20")),
                        f"|Γ| = {_g(r, 15)} en centro + radio"))
    if not ver:  # falla cerrado: nada contrastado no es «verificado»
        ver.append(("segundo camino", False, "ganancias y círculos sin definir con estas Γ: nada contrastado"))
    return CalculoView("SOLVED", titulo, filas, tuple(ver), (),
                       "S en Z0 común; G_A con |Γout| < 1 y G_P con |Γin| < 1; lado estable decidido "
                       "por el origen; U solo acota el diseño conjugado")


def _transformador_nucleo(titulo, c):
    from academic_core.domain.circuits.circuits.calc_ac import calc_transformador_nucleo
    return _de_resultado(titulo, calc_transformador_nucleo(
        c["f"], c["ae"], c["bm"], n=_vacio(c.get("n")), v=_vacio(c.get("v")),
        forma=(c.get("forma") or "seno").strip().lower(), al=_vacio(c.get("al")),
        mur=_vacio(c.get("mur")), le=_vacio(c.get("le")), lg=_vacio(c.get("lg")) or "0 m",
        loc=_vacio(c.get("loc")), lsc=_vacio(c.get("lsc"))))


def _red_termica(titulo, c):
    from academic_core.domain.circuits.circuits.calc_dispositivos import calc_red_termica
    etapas = list(_pares(c.get("etapas", "").replace(";", ",")).items()) or None
    foster = []
    for celula in (c.get("foster") or "").split(";"):
        if celula.strip():
            partes = [x.strip() for x in celula.split(",")]
            if len(partes) != 2:
                raise EntradaInvalida("cada célula de Foster es «Ri, τi»")
            foster.append(tuple(partes))
    return _de_resultado(titulo, calc_red_termica(
        c["p"], c.get("ta", "25") or "25", etapas, foster or None, _vacio(c.get("tp")),
        _vacio(c.get("periodo")), _vacio(c.get("tjmax"))))


def _fotovoltaico(titulo, c):
    from academic_core.domain.circuits.circuits import optoelectronica as op
    from academic_core.domain.circuits.math import make_context
    ns_txt = (c.get("ns") or "1").strip()
    if not ns_txt.isdigit():
        raise EntradaInvalida("Ns: número entero de células")
    rsh = _vacio(c.get("rsh"))
    vt = op.voltaje_termico(_dec(c.get("t", "300 K"), "K", "T"))
    mod = op.modulo_fotovoltaico(_dec(c["iph"], "A", "Iph"), _dec(c["i0"], "A", "I0"),
                                 _dec(c["n"], "1", "n"), vt, _dec(c.get("rs") or "0 ohm", "ohm", "Rs"),
                                 None if rsh is None else _dec(rsh, "ohm", "Rsh"), int(ns_txt))
    filas = (("ISC", f"{_g(mod.isc, 12)} A"), ("VOC", f"{_g(mod.voc, 12)} V"),
             ("V_mpp", f"{_g(mod.v_mpp, 12)} V"), ("I_mpp", f"{_g(mod.i_mpp, 12)} A"),
             ("P_mpp", f"{_g(mod.p_mpp, 12)} W"), ("FF", f"{_g(mod.ff, 9)}"),
             ("VT", f"{_g(vt, 9)} V"), ("|dP/dV| en el MPP", f"{_e(mod.residuo_mpp)} W/V"))
    # Sustitución en la ecuación implícita, escrita aquí aparte del Newton del dominio
    ctx = make_context()
    a = mod.ns * mod.n * mod.vt
    gsh = Decimal(0) if mod.rsh is None else 1 / mod.rsh

    def residuo(v, i):
        x = v + i * mod.rs
        return mod.i_ph - mod.i_0 * (ctx.exp(x / a) - 1) - x * gsh - i

    ver = tuple((f"la ecuación implícita se cumple en {nombre}", abs(residuo(v, i)) <= Decimal("1e-20") * mod.i_ph,
                 f"residuo {_e(residuo(v, i))} A")
                for nombre, v, i in (("ISC", Decimal(0), mod.isc), ("VOC", mod.voc, Decimal(0)),
                                     ("el MPP", mod.v_mpp, mod.i_mpp)))
    ver += (("0 < V_mpp < VOC, 0 < I_mpp < ISC y FF < 1",
             0 < mod.v_mpp < mod.voc and 0 < mod.i_mpp < mod.isc and mod.ff < 1, f"FF = {_g(mod.ff, 6)}"),)
    pasos = tuple(" · ".join(p[1:]) for p in mod.pasos)
    return CalculoView("SOLVED", titulo, filas, ver, pasos, mod.convencion,
                       ("parámetros constantes: sin irradiancia ni temperatura de la célula; sin MPPT",))


def _fv_dimensionado(titulo, c):
    from academic_core.domain.circuits.circuits.optoelectronica import dimensiona_fotovoltaica
    e, pm, hsp, eta, aut, dod, vb, cb = (_dec(c[k], "1", k) for k in (
        "energia", "p_modulo", "hsp", "rendimiento", "autonomia", "dod", "v_bateria", "c_bateria"))
    d = dimensiona_fotovoltaica(e, pm, hsp, eta, aut, dod, vb, cb)
    filas = (("Módulos", str(d.modulos)), ("Energía generada (Wh/día)", f"{_g(d.energia_generada_wh, 9)}"),
             ("Capacidad necesaria (Ah)", f"{_g(d.capacidad_ah, 9)}"), ("Baterías en paralelo", str(d.baterias)))
    por_modulo = pm * hsp * eta
    ver = (("con un módulo menos no se llega al consumo",
            (d.modulos - 1) * por_modulo < e <= d.modulos * por_modulo, f"{_g(por_modulo, 6)} Wh por módulo"),
           ("con una batería menos no se llega a la capacidad",
            (d.baterias - 1) * cb < d.capacidad_ah <= d.baterias * cb, f"{cb} Ah por batería"))
    pasos = tuple(" · ".join(p[1:]) for p in d.pasos)
    return CalculoView("SOLVED", titulo, filas, ver, pasos, d.convencion)


def _galgas(titulo, c):
    from academic_core.domain.circuits.circuits.calc_dc import calc_puente_galgas
    hilos = (c.get("hilos") or "0").strip()
    if hilos not in ("0", "2", "3"):
        raise EntradaInvalida("hilos: 0, 2 o 3")
    return _de_resultado(titulo, calc_puente_galgas(
        c["vs"], c["r"], c["gf"], c["deformacion"], (c.get("configuracion") or "1/4").strip(),
        int(hilos), (c.get("r_hilo") or "0 ohm") if hilos != "0" else "0 ohm"))


def _movilidad(titulo, c):
    from academic_core.domain.circuits.circuits import dispositivos_ext as dx
    n = dx._leer(c["n"], "concentracion", "N") / Decimal("1e6")   # m⁻³ → cm⁻³
    t_txt = _vacio(c.get("t"))
    t = None if t_txt is None else _dec(t_txt, "K", "T")
    mu, modelo, fuente = dx.movilidad(c.get("material", "Ge").strip(), c.get("portador", "p").strip(),
                                      n, t, ionizada=_si(c.get("ionizada", "no")))
    filas = (("µ", f"{_g(mu, 9)} cm²/V·s"), ("Modelo", modelo), ("Fuente", fuente),
             ("T", f"{_g(t if t is not None else 300, 6)} K"), ("N ionizada", f"{_g(n, 6)} cm⁻³"))
    ver = []
    if (c.get("material", "").strip(), c.get("portador", "").strip()) == ("Ge", "p"):
        # Philips de Bradley a 300 K frente a la Caughey–Thomas de la tabla (otro código)
        from academic_core.domain.circuits.circuits.contrato import con_precision
        with con_precision():
            a300 = dx._philips_ge_p(n, Decimal(300))
        b300 = dx.movilidad("Ge", "p", n)[0]
        ver.append(("a 300 K, Philips = Caughey–Thomas de la tabla", _cerca(a300, b300, Decimal("1e-40")),
                    f"{_g(a300, 12)} frente a {_g(b300, 12)}"))
    else:
        ver.append(("segundo camino", False, "solo la ley de 300 K de la tabla: nada contrastado aquí"))
    return CalculoView("SOLVED", titulo, filas, tuple(ver), (),
                       "N = impurezas ionizadas; Ge p: 20–300 K (Bradley 2020); resto: solo 300 K",
                       ("dispersión declarada en T: −32 % frente a Morin; −25…+37 % frente a la "
                        "fig. 3.8(b) de la tesis",) if modelo == "philips" else ())


_NO_VERIFICADOS = {
    "movilidad": _movilidad,
    "gbw_etapa": _gbw_etapa, "multipuerto": _multipuerto, "rf_ganancias": _rf_ganancias,
    "transformador_nucleo": _transformador_nucleo, "red_termica": _red_termica,
    "fotovoltaico": _fotovoltaico, "fv_dimensionado": _fv_dimensionado, "galgas": _galgas,
}


def vista_de_ruido(analisis) -> CalculoView:
    """El `AnalisisRuido` de un circuito como vista (tabla de PSPICE)."""
    filas = [("Salida", analisis.salida), ("Banda", f"{analisis.f_lo} … {analisis.f_hi} Hz"),
             ("Ruido total a la salida (V rms)", _txt(analisis.total_rms))]
    if analisis.entrada_rms is not None:
        filas.append(("Referido a la entrada (V rms)", _txt(analisis.entrada_rms)))
        filas.append(("|H(f_ref)|", _txt(analisis.ganancia_ref)))
    for nombre, v2, pct in analisis.contribuciones:
        filas.append((f"· {nombre}", f"{_txt(v2)} V² ({_g(pct, 4)} %)"))
    return CalculoView("SOLVED", "Ruido del circuito (§10.12)", tuple(filas),
                       (("la cuadratura converge (mitad de paneles)", analisis.certificado,
                         f"diferencia {analisis.error_cuadratura}"),),
                       (), analisis.convencion, motivo=analisis.motivo)

