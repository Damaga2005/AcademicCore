# SPDX-License-Identifier: MIT
"""Calibración con patrón y cadena de trazabilidad metrológica (C-13 / CI-12).

* ``calc_calibracion_patron``: procedimiento de calibración de un instrumento frente a
  un patrón certificado con su incertidumbre propia (U_pat, k_pat, ν_pat), lecturas
  repetidas (tipo A), resolución y deriva (tipo B), error sistemático, corrección,
  incertidumbre combinada y expandida (Welch–Satterthwaite + t de Student al 95 %)
  y error normalizado E_n / conformidad frente a error máximo permitido (EMP).
* ``calc_trazabilidad_metrologica``: cadena metrológica completa
  ``instrumento → calibración (eslabones hasta patrón primario SI) → dato → incertidumbre → informe``
  con presupuesto de contribuciones (suma 100 %), relación TUR y comprobación de cadena
  ininterrumpida.

Aritmética ``Decimal``/``Fraction`` sin ``float`` en entradas ni salidas; cada función
ejecuta un segundo camino independiente que verifica varianzas, porcentajes y correcciones.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits.calc_dispositivos import _num
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.circuits.etapas import _cerca
from academic_core.domain.circuits.circuits.medida import _media, _serie
from academic_core.domain.circuits.gum import calculate_coverage_factor
from academic_core.domain.circuits.math.trig import decimal_sqrt

_NU_INF = Decimal("1e12")


def _dec(f: Fraction) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


def _k_student(nu_eff: Decimal, p: float = 0.95) -> Decimal:
    if nu_eff >= _NU_INF:
        return calculate_coverage_factor(p, float("inf"))
    return calculate_coverage_factor(p, float(nu_eff))


def _welch_satterthwaite(componentes: list[tuple[Decimal, Decimal | None]]) -> Decimal:
    """Grados efectivos de libertad ν_eff = u_c^4 / Σ(u_i^4 / ν_i). ``nu=None`` ⇒ ∞."""
    var_tot = sum((u * u for u, _ in componentes), Decimal(0))
    if var_tot <= 0:
        return _NU_INF
    denom = Decimal(0)
    for u, nu in componentes:
        if u > 0 and nu is not None and nu < _NU_INF:
            denom += (u ** 4) / nu
    if denom == 0:
        return _NU_INF
    return (var_tot * var_tot) / denom


# ---------------------------------------------------------------------------
# C-13: Procedimiento de calibración con patrón e incertidumbre propia
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-calibracion-patron", "medida",
    "Calibración con patrón certificado e incertidumbre propia (GUM)",
    (("lecturas", "lista"), ("valor_patron", "u"), ("u_expandida_patron", "u"),
     ("k_patron", "1"), ("resolucion", "u")),
    ("media", "error_sistematico", "correccion", "u_a", "u_patron", "u_resolucion",
     "u_deriva", "u_c", "nu_eff", "k", "u_expandida", "e_n", "conforme"),
    "E = x̄ − x_pat; C = −E; u_c = √(u_A² + u_pat² + u_res² + u_der²); "
    "U = k(ν_eff, 95 %)·u_c; E_n = |E| / √(U² + U_pat²)",
    "lecturas repetidas independientes bajo repetibilidad; resolución rectangular "
    "(±res/2 → res/√12); deriva rectangular (±d → d/√3); patrón con cobertura normal",
    "recalculo exacto en Fraction de varianzas, balance C + x̄ = x_pat y comprobación "
    "de la suma de pesos del presupuesto (100 %)", "ME"))


def calc_calibracion_patron(
    lecturas: list,
    valor_patron: str,
    u_expandida_patron: str,
    k_patron: str = "2",
    resolucion: str = "0",
    deriva: str = "0",
    nu_patron: str | None = None,
    emp: str | None = None,
):
    """Calibra un instrumento frente a un patrón de referencia certificado."""
    calc = CALC["CI-CALC-calibracion-patron"]
    xs = _serie(lecturas, "lecturas", minimo=2)
    x_pat = _num(valor_patron, "valor_patron")
    U_pat = _num(u_expandida_patron, "u_expandida_patron")
    k_pat = _num(k_patron, "k_patron")
    res = _num(resolucion, "resolucion")
    der = _num(deriva, "deriva")
    if U_pat <= 0 or k_pat <= 0:
        raise EntradaInvalida("u_expandida_patron y k_patron deben ser > 0")
    if res < 0 or der < 0:
        raise EntradaInvalida("resolucion y deriva deben ser ≥ 0")
    nu_pat_val = None
    if nu_patron is not None:
        nu_pat_val = _num(nu_patron, "nu_patron")
        if nu_pat_val <= 0:
            raise EntradaInvalida("nu_patron debe ser > 0")
    emp_val = None
    if emp is not None:
        emp_val = _num(emp, "emp")
        if emp_val <= 0:
            raise EntradaInvalida("emp (error máximo permitido) debe ser > 0")

    tr = Traza()
    with con_precision():
        n = len(xs)
        media = _media(xs)
        ss = sum(((x - media) ** 2 for x in xs), Decimal(0))
        s_exp = decimal_sqrt(ss / (n - 1))
        u_a = s_exp / decimal_sqrt(Decimal(n))
        nu_a = Decimal(n - 1)

        u_pat = U_pat / k_pat
        u_res = res / decimal_sqrt(Decimal(12)) if res > 0 else Decimal(0)
        u_der = der / decimal_sqrt(Decimal(3)) if der > 0 else Decimal(0)

        error_sist = media - x_pat
        correccion = x_pat - media

        tr.anade(
            "tipo_a", "x̄ = Σx_i/n; s = √(Σ(x_i−x̄)²/(n−1)); u_A = s/√n",
            despues=f"x̄ = {media}, u_A = {u_a} (ν_A = {n - 1})",
            motivo="repetibilidad del instrumento evaluada por estadística tipo A",
        )
        tr.anade(
            "tipo_b", "u_pat = U_pat/k_pat; u_res = res/√12; u_der = deriva/√3",
            despues=f"u_pat = {u_pat}, u_res = {u_res}, u_der = {u_der}",
            motivo="incertidumbres tipo B del certificado del patrón, cuantización y deriva",
        )

        var_tot = u_a * u_a + u_pat * u_pat + u_res * u_res + u_der * u_der
        u_c = decimal_sqrt(var_tot)
        componentes: list[tuple[Decimal, Decimal | None]] = [
            (u_a, nu_a),
            (u_pat, nu_pat_val),
            (u_res, None),
            (u_der, None),
        ]
        nu_eff = _welch_satterthwaite(componentes)
        k = _k_student(nu_eff, 0.95)
        u_exp = k * u_c

        e_n = abs(error_sist) / decimal_sqrt(u_exp * u_exp + U_pat * U_pat)
        conforme_en = e_n <= Decimal(1)
        conforme_emp = (abs(error_sist) + u_exp <= emp_val) if emp_val is not None else None
        conforme = conforme_emp if conforme_emp is not None else conforme_en

        presupuesto = {
            "repetibilidad_tipo_a": (u_a * u_a / var_tot) * 100 if var_tot > 0 else Decimal(0),
            "patron_certificado": (u_pat * u_pat / var_tot) * 100 if var_tot > 0 else Decimal(0),
            "resolucion": (u_res * u_res / var_tot) * 100 if var_tot > 0 else Decimal(0),
            "deriva": (u_der * u_der / var_tot) * 100 if var_tot > 0 else Decimal(0),
        }

        tr.anade(
            "combinada", "u_c = √(u_A² + u_pat² + u_res² + u_der²); U = k·u_c",
            despues=f"E = {error_sist}, C = {correccion}, u_c = {u_c}, ν_eff = {nu_eff}, k = {k}, U = {u_exp}",
            motivo="combinación GUM sin correlación y cobertura al 95 % con Welch–Satterthwaite",
        )

    # Segundo camino independiente: aritmética exacta Fraction de varianzas e identidades
    with con_precision():
        f_xs = [Fraction(x) for x in xs]
        f_media = sum(f_xs, Fraction(0)) / len(f_xs)
        f_ss = sum(((x - f_media) ** 2 for x in f_xs), Fraction(0))
        f_ua2 = f_ss / (len(f_xs) * (len(f_xs) - 1))
        f_upat2 = (Fraction(U_pat) / Fraction(k_pat)) ** 2
        f_ures2 = (Fraction(res) ** 2) / 12
        f_uder2 = (Fraction(der) ** 2) / 3
        f_var = f_ua2 + f_upat2 + f_ures2 + f_uder2

        ok_var = _cerca(var_tot, _dec(f_var), Decimal("1e-25"))
        ok_corr = _cerca(media + correccion, x_pat, Decimal("1e-25"))
        ok_pres = _cerca(sum(presupuesto.values(), Decimal(0)), Decimal(100), Decimal("1e-18"))
        ok = ok_var and ok_corr and ok_pres
        detalle = (
            f"Fraction exacto: u_c² coincide={ok_var}, x̄+C=x_pat={ok_corr}, "
            f"Σpresupuesto=100%={ok_pres}"
        )

    valor = {
        "n": n,
        "media": media,
        "s": s_exp,
        "valor_patron": x_pat,
        "error_sistematico": error_sist,
        "correccion": correccion,
        "u_a": u_a,
        "u_patron": u_pat,
        "u_resolucion": u_res,
        "u_deriva": u_der,
        "u_c": u_c,
        "nu_eff": nu_eff,
        "k": k,
        "u_expandida": u_exp,
        "e_n": e_n,
        "conforme": conforme,
        "presupuesto_pct": presupuesto,
    }
    return _res(
        calc,
        "C = x_pat − x̄; U = k(ν_eff)·√(u_A² + u_pat² + u_res² + u_der²)",
        valor,
        f"E={error_sist}, C={correccion}, U={u_exp} (k={k}), E_n={e_n}",
        tr,
        ok,
        detalle,
        hipotesis=("repetibilidad tipo A", "componentes independientes"),
    )


# ---------------------------------------------------------------------------
# C-13: Cadena de trazabilidad metrológica completa
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-trazabilidad-metrologica", "medida",
    "Cadena de trazabilidad metrológica (instrumento → calibración → dato → incertidumbre → informe)",
    (("instrumento", "texto"), ("cadena", "lista"), ("lecturas", "lista"),
     ("correccion_cal", "u"), ("resolucion", "u")),
    ("valor_corregido", "u_cadena", "u_dato", "u_c", "nu_eff", "k", "u_expandida",
     "cadena_integra", "vigente", "tur", "presupuesto_pct", "informe"),
    "y = x̄ + C_cal; u_cadena² = Σ u_eslabon,i²; u_c = √(u_cadena² + u_A² + u_res²); "
    "U = k(ν_eff, 95 %)·u_c; TUR = tolerancia / U",
    "eslabones independientes en la cadena de calibración hasta el patrón primario SI; "
    "corrección aditiva de calibración; distribución rectangular para la resolución",
    "verificación exacta en Fraction de la varianza acumulada por eslabón, suma de "
    "contribuciones del presupuesto al 100 % e identidad y − x̄ = C_cal", "ME"))


def _parse_fecha(txt: str | None, que: str) -> date | None:
    if txt is None or str(txt).strip() == "":
        return None
    try:
        return date.fromisoformat(str(txt).strip())
    except ValueError as exc:
        raise EntradaInvalida(f"{que}: fecha ISO inválida «{txt}» (usa AAAA-MM-DD)") from exc


def calc_trazabilidad_metrologica(
    instrumento: str,
    cadena: list[dict],
    lecturas: list,
    unidad: str = "",
    correccion_cal: str = "0",
    resolucion: str = "0",
    tolerancia: str | None = None,
    fecha_medida: str | None = None,
):
    """Construye y verifica una cadena completa de trazabilidad metrológica hasta el SI.

    Cada elemento de ``cadena`` es un diccionario con:
    - ``nivel``: p. ej. ``"patron_primario_SI"``, ``"patron_trabajo"``, ``"calibracion_instrumento"``
    - ``certificado``: identificador no vacío del certificado de calibración
    - ``u_estandar`` (o bien ``u_expandida`` y ``k``, por defecto ``k="2"``)
    - opcionales: ``nu`` (grados de libertad), ``fecha_emision`` y ``valido_hasta`` (ISO ``AAAA-MM-DD``).
    """
    calc = CALC["CI-CALC-trazabilidad-metrologica"]
    inst = str(instrumento).strip()
    if not inst:
        raise EntradaInvalida("instrumento debe ser un nombre o identificador no vacío")
    if not isinstance(cadena, (list, tuple)) or len(cadena) == 0:
        raise EntradaInvalida("cadena: se requiere al menos un eslabón de calibración trazable")

    xs = _serie(lecturas, "lecturas", minimo=1)
    c_cal = _num(correccion_cal, "correccion_cal")
    res = _num(resolucion, "resolucion")
    if res < 0:
        raise EntradaInvalida("resolucion debe ser ≥ 0")
    tol_val = None
    if tolerancia is not None:
        tol_val = _num(tolerancia, "tolerancia")
        if tol_val <= 0:
            raise EntradaInvalida("tolerancia debe ser > 0")
    f_med = _parse_fecha(fecha_medida, "fecha_medida")

    tr = Traza()
    eslabones_proc = []
    vigente = True
    alertas_vigencia: list[str] = []

    with con_precision():
        componentes: list[tuple[Decimal, Decimal | None]] = []
        var_cadena = Decimal(0)
        for idx, esl in enumerate(cadena):
            if not isinstance(esl, dict):
                raise EntradaInvalida(f"cadena[{idx}]: cada eslabón debe ser un diccionario")
            cert = str(esl.get("certificado", "")).strip()
            nivel = str(esl.get("nivel", f"eslabon_{idx + 1}")).strip()
            if not cert:
                raise EntradaInvalida(
                    f"cadena[{idx}] ({nivel}): certificado ausente — cadena de trazabilidad rota"
                )
            if "u_estandar" in esl and esl["u_estandar"] is not None:
                u_i = _num(str(esl["u_estandar"]), f"cadena[{idx}].u_estandar")
            elif "u_expandida" in esl and esl["u_expandida"] is not None:
                u_exp_i = _num(str(esl["u_expandida"]), f"cadena[{idx}].u_expandida")
                k_i = _num(str(esl.get("k", "2")), f"cadena[{idx}].k")
                if k_i <= 0:
                    raise EntradaInvalida(f"cadena[{idx}].k debe ser > 0")
                u_i = u_exp_i / k_i
            else:
                raise EntradaInvalida(
                    f"cadena[{idx}] ({nivel}): indica u_estandar o u_expandida"
                )
            if u_i <= 0:
                raise EntradaInvalida(f"cadena[{idx}] ({nivel}): incertidumbre debe ser > 0")

            nu_i = None
            if esl.get("nu") is not None:
                nu_i = _num(str(esl["nu"]), f"cadena[{idx}].nu")
                if nu_i <= 0:
                    raise EntradaInvalida(f"cadena[{idx}].nu debe ser > 0")

            f_val = _parse_fecha(esl.get("valido_hasta"), f"cadena[{idx}].valido_hasta")
            if f_med is not None and f_val is not None and f_med > f_val:
                vigente = False
                alertas_vigencia.append(
                    f"{nivel} ({cert}) vencido el {f_val.isoformat()} antes de {f_med.isoformat()}"
                )

            var_cadena += u_i * u_i
            componentes.append((u_i, nu_i))
            eslabones_proc.append({
                "nivel": nivel,
                "certificado": cert,
                "u_estandar": u_i,
                "nu": nu_i,
                "valido_hasta": f_val.isoformat() if f_val else None,
            })

        u_cadena = decimal_sqrt(var_cadena)
        tr.anade(
            "cadena", "u_cadena = √(Σ u_eslabon,i²)",
            despues=f"{len(eslabones_proc)} eslabones certificados; u_cadena = {u_cadena}",
            motivo="cada transferencia en la cadena de calibración añade su varianza de forma independiente",
        )

        # Dato medido (repetibilidad tipo A + resolución tipo B + corrección)
        n = len(xs)
        media = _media(xs)
        if n >= 2:
            ss = sum(((x - media) ** 2 for x in xs), Decimal(0))
            u_a = decimal_sqrt(ss / (n * (n - 1)))
            nu_a: Decimal | None = Decimal(n - 1)
        else:
            u_a = Decimal(0)
            nu_a = None
        u_res = res / decimal_sqrt(Decimal(12)) if res > 0 else Decimal(0)
        var_dato = u_a * u_a + u_res * u_res
        u_dato = decimal_sqrt(var_dato)

        valor_corregido = media + c_cal
        if u_a > 0:
            componentes.append((u_a, nu_a))
        if u_res > 0:
            componentes.append((u_res, None))

        var_tot = var_cadena + var_dato
        u_c = decimal_sqrt(var_tot)
        nu_eff = _welch_satterthwaite(componentes)
        k = _k_student(nu_eff, 0.95)
        u_exp = k * u_c
        tur = (tol_val / u_exp) if (tol_val is not None and u_exp > 0) else None

        presupuesto: dict[str, Decimal] = {}
        for esl in eslabones_proc:
            u_i = esl["u_estandar"]
            clave = f"eslabon:{esl['nivel']}"
            if clave in presupuesto:                    # dos eslabones del mismo nivel no se pisan
                clave += f" [{esl['certificado']}]"
            presupuesto[clave] = presupuesto.get(clave, Decimal(0)) + (u_i * u_i / var_tot) * 100
        if u_a > 0:
            presupuesto["dato:repetibilidad_tipo_a"] = (u_a * u_a / var_tot) * 100
        if u_res > 0:
            presupuesto["dato:resolucion"] = (u_res * u_res / var_tot) * 100

        tr.anade(
            "dato_e_incertidumbre", "y = x̄ + C_cal; u_c = √(u_cadena² + u_A² + u_res²); U = k·u_c",
            despues=f"y = {valor_corregido} {unidad}, u_c = {u_c}, U = {u_exp} (k = {k})",
            motivo="el resultado final combina la corrección de calibración y todas las fuentes de incertidumbre",
        )

        # Informe trazable estructurado
        suf = f" {unidad}".rstrip()
        lineas_informe = [
            f"Instrumento: {inst}",
            f"Cadena de trazabilidad ({len(eslabones_proc)} eslabones): "
            + " → ".join(f"{e['nivel']} [{e['certificado']}]" for e in eslabones_proc),
            f"Vigencia de certificados: {'vigente' if vigente else 'VENCIDO (' + '; '.join(alertas_vigencia) + ')'}",
            f"Dato bruto (n={n}): x̄ = {media}{suf}; corrección = {c_cal}{suf}",
            f"Resultado trazable: y = ({valor_corregido} ± {u_exp}){suf} (k = {k}, ν_eff = {nu_eff}, 95 %)",
        ]
        if tur is not None:
            lineas_informe.append(f"Relación de incertidumbre de ensayo (TUR): {tur}")
        informe_texto = "\n".join(lineas_informe)

    # Segundo camino independiente: suma exacta Fraction de varianzas y presupuesto
    with con_precision():
        f_var_cad = sum((Fraction(e["u_estandar"]) ** 2 for e in eslabones_proc), Fraction(0))
        f_xs = [Fraction(x) for x in xs]
        f_media = sum(f_xs, Fraction(0)) / len(f_xs)
        f_ua2 = (
            sum(((x - f_media) ** 2 for x in f_xs), Fraction(0)) / (len(f_xs) * (len(f_xs) - 1))
            if len(f_xs) >= 2 else Fraction(0)
        )
        f_ures2 = (Fraction(res) ** 2) / 12
        f_var_tot = f_var_cad + f_ua2 + f_ures2

        ok_var = _cerca(var_tot, _dec(f_var_tot), Decimal("1e-25"))
        ok_corr = _cerca(valor_corregido - media, c_cal, Decimal("1e-25"))
        ok_pres = _cerca(sum(presupuesto.values(), Decimal(0)), Decimal(100), Decimal("1e-18"))
        ok = ok_var and ok_corr and ok_pres
        detalle = (
            f"Fraction exacto: varianza total ok={ok_var}, y−x̄=C_cal ok={ok_corr}, "
            f"Σpresupuesto=100% ok={ok_pres}"
        )

    valor = {
        "instrumento": inst,
        "unidad": unidad,
        "eslabones": tuple(eslabones_proc),
        "cadena_integra": True,
        "vigente": vigente,
        "alertas_vigencia": tuple(alertas_vigencia),
        "media_bruta": media,
        "correccion_cal": c_cal,
        "valor_corregido": valor_corregido,
        "u_cadena": u_cadena,
        "u_dato": u_dato,
        "u_a": u_a,
        "u_resolucion": u_res,
        "u_c": u_c,
        "nu_eff": nu_eff,
        "k": k,
        "u_expandida": u_exp,
        "tur": tur,
        "presupuesto_pct": presupuesto,
        "informe": informe_texto,
    }
    return _res(
        calc,
        "y = x̄ + C_cal; U = k(ν_eff)·√(Σu_eslabon² + u_A² + u_res²)",
        valor,
        f"{inst}: ({valor_corregido} ± {u_exp}) {unidad}".strip(),
        tr,
        ok,
        detalle,
        unidades=unidad,
        hipotesis=("cadena ininterrumpida de certificados", "eslabones independientes"),
    )


__all__ = ["calc_calibracion_patron", "calc_trazabilidad_metrologica"]
