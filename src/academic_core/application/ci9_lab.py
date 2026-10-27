# SPDX-License-Identifier: MIT
"""CI-9 (olas 32–36): los cálculos de dispositivos y analógico para la UI.

Un único punto de entrada para la vista: ``CALCULOS`` describe cada cálculo
(campos con su valor por defecto) y ``calcula(clave, campos)`` lo resuelve
con el dominio y devuelve una ``CalculoView`` de **texto**: la vista no ve
objetos del dominio (como en el resto de `application.engineering`).

Las claves cubren lo nuevo de CI-9.1 (portadores, unión, cristal, corriente
inversa, bandas), CI-9.6 (op-amp ideal y real), CI-9.10 (ruido de entrada,
SNR, conversores, Σ-Δ, reconstrucción, LDO), CI-9.11 (efecto de carga,
cascada y el generador sembrado). Los osciladores de RF y cristal ya se
verifican en el diálogo de osciladores (ola 32) y el op-amp real en los
filtros (ola 31); el ruido de un circuito guardado va por
`EngineeringService.ruido_de_circuito`.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida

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


def _de_resultado(titulo: str, r) -> CalculoView:
    """De un `Resultado` del contrato CI-0 a la vista."""
    valor = r.valor if isinstance(r.valor, dict) else {"valor": r.valor}
    filas = tuple((k, _txt(v)) for k, v in valor.items() if k != "avisos")
    avisos = tuple(valor.get("avisos", ())) if isinstance(valor, dict) else ()
    pasos = tuple(p.linea() for p in getattr(r.traza, "pasos", ()))
    return CalculoView("SOLVED", titulo, filas,
                       ((r.sello.metodo, r.sello.ok, r.sello.detalle),),
                       pasos, r.validez, avisos)


def _de_dict(titulo: str, d: dict, quitar=("verificacion", "convencion")) -> CalculoView:
    filas = tuple((k, _txt(v)) for k, v in d.items() if k not in quitar)
    return CalculoView("SOLVED", titulo, filas, tuple(d.get("verificacion", ())),
                       (), str(d.get("convencion", "")))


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
    if clave == "portadores":
        from academic_core.domain.engineering.circuits.fisica_semiconductores import calc_portadores
        return _de_resultado(titulo, calc_portadores(
            c.get("material", "Si"), c.get("t", "300 K"), c.get("nd", "0 cm-3"), c.get("na", "0 cm-3"),
            _vacio(c.get("ni")), c.get("modelo", "practica") or "practica", _si(c.get("varshni", "no"))))
    if clave == "union":
        from academic_core.domain.engineering.circuits.fisica_semiconductores import calc_union_perfil
        gradual = c.get("perfil", "abrupta").strip().lower() == "gradual"
        return _de_resultado(titulo, calc_union_perfil(
            c.get("perfil", "abrupta"), None if gradual else c.get("na"), None if gradual else c.get("nd"),
            a=_vacio(c.get("a")) if gradual else None, v=c.get("v", "0 V"),
            area=c.get("area", "1e-4 cm2"), ni=c.get("ni", "1e10 cm-3"), fc=c.get("fc", "0.5")))
    if clave == "cristal":
        from academic_core.domain.engineering.circuits.fisica_semiconductores import calc_cristal
        return _de_resultado(titulo, calc_cristal(c.get("red", "diamante"), c.get("h", "1"),
                                                  c.get("k", "0"), c.get("l", "0"), c.get("a", "5.431 Å")))
    if clave == "corriente_inversa":
        from academic_core.domain.engineering.circuits.fisica_semiconductores import calc_corriente_inversa
        return _de_resultado(titulo, calc_corriente_inversa(
            c["i_s"], c["na"], c["nd"], c["vr"], c["area"], c["tau0"], c.get("ni", "1e10 cm-3")))
    if clave == "bandas":
        from academic_core.domain.engineering.circuits.fisica_semiconductores import (
            diagrama_bandas, svg_bandas)
        d = diagrama_bandas(c["na"], c["nd"], c.get("v", "0 V"), c.get("material", "Si"),
                            _vacio(c.get("ni")))
        filas = (("Vbi", _txt(d.vbi)), ("V", _txt(d.v)), ("xp", _txt(d.xp)), ("xn", _txt(d.xn)),
                 ("Eg", _txt(d.eg)), ("q(Vbi − V)", _txt(d.vbi - d.v)))
        return CalculoView("SOLVED", titulo, filas, d.verificacion, (), d.convencion,
                           svg=svg_bandas(d))
    if clave == "opamp_ideal":
        from academic_core.domain.engineering.circuits.opamp_lab import resuelve_opamp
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
        from academic_core.domain.engineering.circuits.opamp_lab import analiza_opamp_real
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
        from academic_core.domain.engineering.circuits.ruido_circuito import ruido_entrada_opamp
        d = ruido_entrada_opamp(c["en_w"], c["in_w"], c["rs"], c["f_lo"], c["f_hi"],
                                fc=c.get("fc", "0") or "0", fci=c.get("fci", "0") or "0",
                                ganancia_ruido=c.get("ganancia_ruido", "1") or "1")
        return _de_dict(titulo, d)
    if clave == "snr":
        from academic_core.domain.engineering.circuits.ruido_circuito import snr_sistema
        n = _vacio(c.get("n_bits"))
        return _de_dict(titulo, snr_sistema(c["senal_rms"], c["ruido_rms"],
                                            int(n) if n else None, _vacio(c.get("v_fs"))))
    if clave == "adc":
        from academic_core.domain.engineering.circuits import conversion_ad as ca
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
        from academic_core.domain.engineering.circuits.conversion_ad import adc_doble_rampa
        return _de_dict(titulo, adc_doble_rampa(c["vin"], c["vref"], c["n1"]))
    if clave == "sigma_delta":
        from academic_core.domain.engineering.circuits.conversion_ad import sigma_delta
        return _de_dict(titulo, sigma_delta(c.get("amplitud", "0.5"), int(c.get("osr", "32"))))
    if clave == "reconstruccion":
        from academic_core.domain.engineering.circuits.conversion_ad import reconstruccion
        return _de_dict(titulo, reconstruccion(int(c.get("n", "10"))))
    if clave == "ldo":
        from academic_core.domain.engineering.circuits.ldo import compensacion_ldo
        argumentos = {k: c[k] for k in ("aea", "fea", "gmp", "ro_paso", "rl", "cout", "esr",
                                        "r1", "r2", "fp2") if k in c}
        return _de_dict(titulo, compensacion_ldo(**argumentos,
                                                 mf_objetivo=c.get("mf_objetivo", "45") or "45"))
    if clave == "efecto_carga":
        from academic_core.domain.engineering.circuits.amplificacion import efecto_carga
        return _de_dict(titulo, efecto_carga(c["av0"], c["ri"], c["ro"], c["rs"], c["rl"]))
    if clave == "cascada":
        from academic_core.domain.engineering.circuits.amplificacion import cascada
        etapas = [tuple(x.strip() for x in e.split(",")) for e in c["etapas"].split(";") if e.strip()]
        if any(len(e) != 3 for e in etapas):
            raise EntradaInvalida("cada etapa es «Av0, Ri, Ro»")
        return _de_dict(titulo, cascada(etapas, c["rs"], c["rl"]))
    if clave == "generador":
        from academic_core.domain.engineering.circuits.rangos_generador import muestrea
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
    raise EntradaInvalida(f"cálculo sin implementar: {clave}")  # pragma: no cover


def vista_de_ruido(analisis) -> CalculoView:
    """El `AnalisisRuido` de un circuito como vista (tabla de PSPICE)."""
    filas = [("Salida", analisis.salida), ("Banda", f"{analisis.f_lo} … {analisis.f_hi} Hz"),
             ("Ruido total a la salida (V rms)", _txt(analisis.total_rms))]
    if analisis.entrada_rms is not None:
        filas.append(("Referido a la entrada (V rms)", _txt(analisis.entrada_rms)))
        filas.append(("|H(f_ref)|", _txt(analisis.ganancia_ref)))
    for nombre, v2, pct in analisis.contribuciones:
        filas.append((f"· {nombre}", f"{_txt(v2)} V² ({pct:.4g} %)"))
    return CalculoView("SOLVED", "Ruido del circuito (§10.12)", tuple(filas),
                       (("la cuadratura converge (mitad de paneles)", analisis.certificado,
                         f"diferencia {analisis.error_cuadratura}"),),
                       (), analisis.convencion, motivo=analisis.motivo)

