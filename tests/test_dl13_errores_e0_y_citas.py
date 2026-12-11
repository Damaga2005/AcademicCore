"""DL-13 corte 24: dos decisiones de diseño, con pruebas.

1. **Los 6 errores de ``execution/digital.py``** (motor F8-Q, contrato E0) dejan ``str(exc)``
   en inglés: el contrato E0 y sus pruebas buscan ese texto. Lo que ve la persona no es
   ``str(exc)`` sino ``TX.error(exc)``, que sale de la plantilla del ``detalle``: aquí se
   comprueba, error a error, que en español es el texto español, en inglés el inglés, y que
   ``str(exc)`` no cambia con el idioma.
2. **Los valores que escribe la persona entre comillas** («…») se muestran tal como los
   escribió: son su texto, no un número de la aplicación, y reescribirlos cambiaría lo que
   escribió (p. ej. «0.5» → «0,5» haría creer que lo escribió con coma). Aquí se comprueba
   que no se tocan con ninguna región ni idioma, y que los números que da el motor, en cambio,
   sí salen con la región.
"""

from __future__ import annotations

import pytest

from academic_core.ui import textos_digital as TX


@pytest.fixture(scope="module")
def captura():
    from academic_core.application.digital_service import (
        AnalyzerRequest,
        DigitalAnalysisService,
    )
    from academic_core.application.explain_service import ExplainService
    svc = DigitalAnalysisService()
    tr = ExplainService(None, digital=svc).capture_trace(
        AnalyzerRequest("half_adder", ("a", "b", "sum", "carry"), "0", "6"), True)
    return svc, tr


def _errores(svc, tr):
    """Los 6 errores, cada uno provocado por la entrada pública que lo da."""
    from academic_core.domain.execution import digital as ED
    from academic_core.domain.execution.model import TraceValue
    circuito = svc.new_circuit("half_adder")
    config, _ = ED.config_from_inputs({n: v.text for n, v in tr.inputs})
    from academic_core.domain.execution.model import EventKind, TraceRecorder

    def traza(operacion, entradas):
        """Una traza válida del modelo E0 con esas entradas de texto."""
        r = TraceRecorder(operacion)
        ids = [r.input(n, TraceValue(text=v)) for n, v in entradas]
        r.event(EventKind.RESULT, "r", refs=tuple(ids), result=TraceValue(text="r"))
        return r.finish()
    grabadas = [(n, v.text if v.text is not None else format(v.number, "f")) for n, v in tr.inputs]
    otra = traza("otra.operacion", grabadas)
    sin_config = traza(ED.OPERATION, [(n, v) for n, v in grabadas if n not in ED.CONFIG_INPUTS])
    modo_raro = traza(ED.OPERATION, [(n, v) for n, v in grabadas if n != ED.MODE_INPUT] + [(ED.MODE_INPUT, "raro")])
    return {
        "ex.dig.e.necesita_circuito": lambda: ED.explain_capture(None, None),
        "ex.dig.e.delta_pedagogico": lambda: ED.explain_capture(circuito, config, delta=True),
        "ex.dig.e.contexto_reservado": lambda: ED.explain_capture(circuito, config,
                                                                  context=((ED.MODE_INPUT, "x"),)),
        "ex.dig.e.no_es_traza": lambda: ED.replay_capture(otra, lambda ctx: circuito),
        "ex.dig.e.sin_configuracion": lambda: ED.replay_capture(sin_config, lambda ctx: circuito),
        "ex.dig.e.modo_desconocido": lambda: ED.replay_capture(modo_raro, lambda ctx: circuito),
    }


def test_los_seis_errores_e0(captura):
    from test_dl13_idioma_en import restos

    from academic_core.domain.digital import mensajes as MM
    svc, tr = captura
    casos = _errores(svc, tr)
    assert len(casos) == 6
    vistos = {}
    for clave, f in casos.items():
        with pytest.raises(Exception) as e:
            f()
        exc = e.value
        assert exc.detalle.clave == clave
        contrato = str(exc)
        assert not restos(contrato), contrato                # contrato E0: en inglés
        es = TX.error(exc)
        assert es == str(exc.detalle) and es == MM.PLANTILLAS[clave].format(
            **{k: TX.mensaje(v) if isinstance(v, str) else v for k, v in exc.detalle.campos.items()})
        TX.usar("en")
        try:
            en = TX.error(exc)
        finally:
            TX.usar("es")
        assert en != es and not restos(en), (clave, en)
        assert str(exc) == contrato                          # el idioma no cambia str(exc)
        vistos[clave] = en
    assert set(vistos) == {k for k in MM.PLANTILLAS if k.startswith("ex.dig.e.")}


def test_la_vista_muestra_el_error_traducido():
    """El analizador muestra ``TX.error``, no ``str(exc)``."""
    import inspect

    from academic_core.ui import logic_analyzer as LA
    fuente = inspect.getsource(LA)
    assert "TX.error(" in fuente
    assert "str(exc)" not in fuente and "str(e)" not in fuente


@pytest.mark.parametrize("idioma", ["es", "en"])
def test_lo_citado_no_se_toca_y_el_numero_del_motor_si(qapp, idioma):
    from PySide6.QtCore import QLocale

    from academic_core.domain.digital import mensajes as MM
    antes = QLocale()
    QLocale.setDefault(QLocale(QLocale.Language.Spanish, QLocale.Country.Spain))   # coma decimal
    request_fin = lambda: QLocale.setDefault(antes)
    # un error del motor que cita lo que escribió la persona: «0.5» sale tal cual
    x = MM.m("app.lab.escribe_entrada_0_entrada", que=MM.palabra("desde"), trozo=MM.valor("a=0.5"))
    TX.usar(idioma)
    try:
        r = TX.mensaje(x)
    finally:
        TX.usar("es")
    assert "«a=0.5»" in r
    # un número que da el motor como dato sí lleva la región
    from decimal import Decimal
    y = MM.m("ieee.error_relativo", err=MM.campo(Decimal("0.5")))
    TX.usar(idioma)
    try:
        r2 = TX.mensaje(y)
    finally:
        TX.usar("es")
    request_fin()
    assert "0,5" in r2 and "0.5" not in r2
