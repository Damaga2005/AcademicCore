registra(Calculadora(
    "CI-CALC-balance-flujo", "potencia",
    "Balance de flujo en push-pull: deriva de B por desbalance de voltios-segundo (PW-12)",
    (("Vin", "V"), ("D1", "1"), ("D2", "1"), ("desbalance", "1"), ("f", "Hz"), ("N", "1"),
     ("Ae", "mm2"), ("Bsat", "T"), ("ciclos", "1")),
    ("dB_ciclo", "dB_swing", "deriva_total", "Bmax_sim", "ciclos_a_bsat", "satura"),
    "Δλ_neto/ciclo = Vin·T·(D1 − desbalance·D2); ΔB_neto = Δλ/(N·Ae); el flujo deriva esa cantidad por ciclo",
    "push-pull simétrico con desbalance relativo en el segundo semiciclo; sin resistencia ni "
    "saturación suave (la saturación se declara al alcanzar Bsat)",
    "simulación ciclo a ciclo de los voltios-segundo por semiciclo frente a la fórmula cerrada", "PW"))


def calc_balance_flujo(vin: str, d1: str, d2: str, f: str, n: str, ae: str, bsat: str,
                       ciclos: str, desbalance: str = "1"):
    """Deriva (walking flux) del núcleo en un push-pull con desbalance de voltios-segundo."""
    calc = CALC["CI-CALC-balance-flujo"]
    V, F = _q(vin, "V", "Vin"), _q(f, "Hz", "f")
    D1, D2, Des = _num(d1, "D1"), _num(d2, "D2"), _num(desbalance, "desbalance")
    Nn, Ae = _num(n, "N"), _area(ae, "Ae")
    Bsat = _num(bsat.replace("T", "").strip(), "Bsat")
    Cic = _num(ciclos, "ciclos")
    if min(V, F, Nn, Ae, Bsat, Des) <= 0 or not (0 < D1 < 1) or not (0 < D2 < 1) \
            or Cic != Cic.to_integral_value() or not (1 <= Cic <= 100000):
        raise EntradaInvalida("Vin, f, N, Ae, Bsat, desbalance > 0; 0<D1,D2<1; ciclos entero 1..100000")
    tr = Traza()
    with con_precision():
        T = Decimal(1) / F
        dlam1 = V * D1 * T
        dlam2 = V * D2 * Des * T
        dB_neto = (dlam1 - dlam2) / (Nn * Ae)
        dB_swing = dlam1 / (Nn * Ae)
        deriva = dB_neto * Cic
        b, bmax = D0, D0
        for _ in range(int(Cic)):
            b += dlam1 / (Nn * Ae)
            bmax = max(bmax, abs(b))
            b -= dlam2 / (Nn * Ae)
            bmax = max(bmax, abs(b))
        ciclos_bsat = (Bsat / abs(dB_neto)) if dB_neto != 0 else None
        satura = bmax >= Bsat
        ok = _cerca(b, deriva, Decimal("1e-30")) and bmax <= abs(deriva) + dB_swing
        res = {"dB_ciclo": dB_neto, "dB_swing": dB_swing, "deriva_total": deriva,
               "Bmax_sim": bmax, "ciclos_a_bsat": ciclos_bsat, "satura": satura}
        tr.anade("balance", "Δλ_neto = Vin·T·(D1 − desbalance·D2); ΔB = Δλ/(N·Ae)",
                 despues=f"ΔB/ciclo = {dB_neto} T, deriva en {int(Cic)} ciclos = {deriva} T, Bmax sim = {bmax} T",
                 motivo="si los voltios-segundo de los dos semiciclos no se cancelan, el flujo camina hacia la saturación")
    det = ("simulación ciclo a ciclo y fórmula cerrada coinciden" if ok else "DIFIERE")
    return _res(calc, "ΔB = Vin·T·(D1 − desbalance·D2)/(N·Ae)", res,
                f"Vin={vin}, D1={d1}, D2={d2}, f={f}, N={n}, Ae={ae}", tr, ok, det, "T",
                hipotesis=("sin resistencia en el devanado", "sin saturación suave: Bsat es umbral duro"))


