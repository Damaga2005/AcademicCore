# SPDX-License-Identifier: MIT
"""Inventario de certificacion de SignalsLab (una fila por familia del alcance).

Cada item IMPLEMENTADO exige su fichero de tests existente; cada item
FRONTERA exige un motivo explicito (frontera entre laboratorios o limite
documentado de alcance, no una implementacion a medias). Lo lee
`tools/signals_cert_gate.py`.
"""

from __future__ import annotations

ESTADOS = ("IMPLEMENTADO", "FRONTERA")

# (id, familia, alcance, estado, evidencia/motivo)
ITEMS = [
    ("S-01", "SST", "Biblioteca de señales, modelo y audio", "IMPLEMENTADO", "tests/test_signals_domain_core.py"),
    ("S-02", "SST", "Sistemas LTI, convolución y funciones de transferencia", "IMPLEMENTADO", "tests/test_signals_inverse_read_and_lti.py"),
    ("S-03", "SST", "Espectro, DTFT y lectura inversa", "IMPLEMENTADO", "tests/test_signals_exhaustive_audit.py"),
    ("S-04", "SST", "Ventanas y medidas espectrales", "IMPLEMENTADO", "tests/test_signals_domain_core.py"),
    ("S-05", "SST", "Muestreo, reconstruccion, cuantizacion y punto fijo DSP", "IMPLEMENTADO", "tests/test_signals_fixed_point_dsp.py"),
    ("S-06", "SST", "Modulacion AM/FM (con demod FM), FDM y TDM", "IMPLEMENTADO", "tests/test_signals_trs.py"),
    ("S-07", "SST", "FIR por ventanas/muestreo en frecuencia y Parks-McClellan (Remez)", "IMPLEMENTADO", "tests/test_signals_fir_parks_mcclellan.py"),
    ("S-08", "SST", "IIR completo: Butterworth, Chebyshev I/II y eliptico a SOS", "IMPLEMENTADO", "tests/test_signals_iir_prototypes.py"),
    ("S-09", "SST", "Parks-McClellan: alternancia, convergencia y longitud minima", "IMPLEMENTADO", "tests/test_signals_fir_parks_mcclellan.py"),
    ("S-10", "SST", "STFT/ISTFT (WOLA/COLA) y Welch", "IMPLEMENTADO", "tests/test_signals_audit_fixes.py"),
    ("S-11", "SST", "Multirrate directo y polifasico con caracterizacion", "IMPLEMENTADO", "tests/test_signals_polyphase_multirate.py"),
    ("TRS-1", "TRS", "Procesos discretos: AR/MA/ARMA, autocorrelacion, PSD, ergodicidad", "IMPLEMENTADO", "tests/test_signals_stochastic_processes.py"),
    ("TRS-2", "TRS", "Deteccion binaria/M-aria, ROC, coloreado y energia", "IMPLEMENTADO", "tests/test_signals_signal_detection.py"),
    ("TRS-3", "TRS", "Estimacion ML/MAP/LS, CRB, AR (YW/Burg/cov) y canal LS/MMSE", "IMPLEMENTADO", "tests/test_signals_parameter_estimation.py"),
    ("TRS-4", "TRS", "Wiener causal/no causal, prediccion, cancelacion y espectral", "IMPLEMENTADO", "tests/test_signals_wiener_filtering.py"),
    ("TRS-5", "TRS", "Adaptativo LMS/NLMS/RLS con misadjustment y seguimiento", "IMPLEMENTADO", "tests/test_signals_adaptive_filtering.py"),
    ("TRS-6", "TRS", "DCT/KLT/wavelets/QMF y compresion imagen/video/audio/LPC", "IMPLEMENTADO", "tests/test_signals_media_compression.py"),
    ("TRS-7", "TRS", "Arrays de sensores: DAS/MVDR/DoA/TDOA/Kalman", "IMPLEMENTADO", "tests/test_signals_sensor_array_processing.py"),
    ("COM-1", "COMMS", "Sincronizacion: Kay CFO, PLL, Gardner y timing ML", "IMPLEMENTADO", "tests/test_signals_carrier_symbol_synchronization.py"),
    ("COM-2", "COMMS", "FEC: convolucional/Viterbi, Hamming, LDPC PEG+BP, polar SC, turbo BCJR", "IMPLEMENTADO", "tests/test_signals_channel_coding.py"),
    ("COM-3", "COMMS", "OFDM: IFFT/CP, multipath, pilotos, CFO, PAPR y BER", "IMPLEMENTADO", "tests/test_signals_ofdm_modulation.py"),
    ("COM-4", "COMMS", "MIMO: capacidad, precodificacion, Alamouti y diversidad", "IMPLEMENTADO", "tests/test_signals_mimo_communications.py"),
    ("COM-5", "COMMS", "Deterioros avanzados, EVM/MER y Monte Carlo BER", "IMPLEMENTADO", "tests/test_signals_trs_advanced.py"),
    ("X-05", "TRANSVERSAL", "Contrato de adquisicion y procedencia: registro/replay, WAV con metadatos, exportaciones con version y digest, incertidumbre separada de la discrepancia (SIG-GAP-05)", "IMPLEMENTADO", "tests/test_signals_data_contract.py"),
    ("X-06", "TRANSVERSAL", "Perfiles multimedia admitidos: JPEG baseline gris real (codificador/decodificador JFIF contrastado con libjpeg y Wallace 1992), compensacion de movimiento por bloques, SSIM/SNR segmental/bpp, rechazos fuera de perfil (SIG-GAP-06)", "IMPLEMENTADO", "tests/test_signals_media_profiles_inventory.py"),
    ("X-07", "TRANSVERSAL", "Fronteras con otros Labs: RF/lineas/S/stubs/Touchstone delegados en circuits.rf sin centinelas, Friis/FSPL/EIRP/G/T en satcom, Q/constelaciones/Gray en comms, cuantizador biquad en fixed_point_dsp con FIXED_POINT_CONVENTIONS, separacion TRS 230918/comunicaciones e inventario AST de 77 nombres frontera con aritmetica float local justificada (cuerpo y auxiliares privados), recuento de operadores revisado y delegacion dinamica trazada de los 49 DELEGA; ampliacion 2026-12-20: doble stub, atenuadores T/pi (rf.attenuators) y barrido de dos puertas con S generalizada delegados, conversion float->Decimal exacta (<= 1 ulp medido frente a mpmath en muestras; cota demostrada para Friis y VSWR desde la carga en SIGNALS_FLOAT_DECIMAL_BOUND.md), regla 11 en RF (T y renormalizacion S), punto fijo contrastado con oraculos independientes, enumeracion exhaustiva acotada y cuantizador a nivel de puertas en circuits.digital, eficiencia de Shannon corregida, AE-1 (G/T con Lrx) y AE-12 (friis_noise_factor unico) resueltos; tercera ronda 2026-12-21: redondeo correcto certificado por llamada (Ziv, intervalos racionales, circuits.certified) de Gamma, VSWR, RL/ML/IL, Zin, FSPL, Friis, Q, RC/RRC, BER y Shannon con dB->lineal exacto y sin banda de 8 eps (terminacion y signo de cero no demostrados); cuarta ronda: tambien balance de enlace, angulo de Gamma, stubs simple y doble, S/Z/Y/ABCD, linea, barrido y atenuadores (SIG-GAP-07)", "IMPLEMENTADO", "tests/test_signals_lab_boundaries_inventory.py"),
    ("SG23-RF1", "SG23", "Conversiones S/ABCD/Z/Y y cascada delegadas a rf.sparams/rf.networks (Decimal canonico)", "IMPLEMENTADO", "tests/test_signals_sg23_delegation.py"),
    ("SG23-RF2", "SG23", "Touchstone delegada a circuits.touchstone (v1/v2, conversion Y/Z/H/G a S)", "IMPLEMENTADO", "tests/test_signals_sg23_delegation.py"),
    ("SG23-RF3", "SG23", "Stub matching (simple/doble) validado contra el cascado canonico y calc_doble_stub", "IMPLEMENTADO", "tests/test_signals_sg23_delegation.py"),
    ("SG23-COM1", "SG23", "q_func, pulsos RC/RRC y BER exacta delegados a comms (Decimal)", "IMPLEMENTADO", "tests/test_signals_sg23_delegation.py"),
    ("SG23-COM2", "SG23", "Geometria de constelaciones delegada a comms con adaptador de etiquetas Gray", "IMPLEMENTADO", "tests/test_signals_sg23_delegation.py"),
    ("FR-RF", "FRONTERA", "Ownership RF/líneas/Smith/Touchstone n-puertos: CircuitsLab canonico", "FRONTERA", "SignalsLab delega Γ, Zin, VSWR/RL/ML/IL, Smith, stub simple, stubs reactivos, conversiones S/ABCD/Z/Y, Rollett y Touchstone en circuits.rf/circuits.touchstone (adaptadores float, SIG-GAP-07, docs/labs/SIGNALS_LAB_BOUNDARIES.md). Desde 2026-12-20 delegan tambien el doble stub (circuits.rf_lineas.calc_doble_stub), los atenuadores T/pi (circuits.rf.attenuators) y el barrido del stub, ahora red de dos puertas con S generalizada de Kurokawa (rf.sparams.abcd_to_s_generalized); Touchstone renormaliza a R_ref. rf_sistemas.calc_ruido_rf usa satcom.noise.friis_noise_factor (AE-12)."),
    ("FR-COMMS", "FRONTERA", "Motor unico comms: primitivas canonicas en comms; composicion QAM exacta y etiquetado Gray de SignalsLab como adaptador", "FRONTERA", "comms es canonico para Q (gaussian_q, reexportada por trs_digital), pulsos, BER exacta, geometrias (BPSK/QPSK/16QAM de OFDM, 256QAM) y Gray; la SER exacta de QAM cuadrado, las etiquetas historicas y la geometria APSK 4+12 (inexistente en comms) son capa adaptadora documentada, no un segundo motor (SIG-GAP-07)."),
    ("FR-VIDEO", "FRONTERA", "Video avanzado normalizado (MPEG/H.26x/HEVC/AV1: medio pixel, frames B, entropia contextual, flujo de bits)", "FRONTERA", "Fuera del nucleo: el alcance implementado es DCT intra + prediccion DPCM o compensacion de movimiento por bloques 8x8 con vectores enteros, PSNR/SSIM y tasa estimada por entropia (media_compression.compress_video_dct, motion_compensation; perfiles video.dct-dpcm-gray y video.dct-mc-gray en SIGNALS_MEDIA_PROFILES.md)."),
    ("FR-TURBO", "FRONTERA", "Terminacion de cola en turbo", "FRONTERA", "Convencion del bloque: segmento truncado sin cola, estados finales libres en BCJR; la decodificacion es exacta para esa definicion del codigo (channel_coding.turbo_encode/decode)."),
    ("FR-HW", "FRONTERA", "Sintesis FPGA/ASIC y flats DSP", "FRONTERA", "Ownership de DigitalDesignLab: SignalsLab aporta punto fijo, coste/latencia y generacion de codigo (CodeGenerator); no sintetiza hardware."),
    ("FR-MATH", "FRONTERA", "Matematica pura de senales simbolica", "FRONTERA", "Ownership de MathLab segun la frontera fijada en SIGNALS_LAB seccion 3.1: SignalsLab consume su motor y aporta escenas, simulacion y visualizacion."),
]