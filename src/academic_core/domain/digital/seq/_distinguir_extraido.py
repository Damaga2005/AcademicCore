# SPDX-License-Identifier: MIT
# GENERADO por tools/coq_a_python.py: NO EDITAR A MANO.
# Es la extracción de las definiciones demostradas en formal/coq/Distinguir.v
# (SHA-256 de Distinguir.v: f5c68ff5137532143dae2c81b3c6b101773f55d2219416e360a4fbb217c21c4e). Lo comprueba tests/test_dl8b_distinguir_coq.py
# (test_el_codigo_es_la_extraccion_de_la_demostracion).
# ruff: noqa
"""Búsqueda y comprobador de ``distinguir``, extraídos de Coq (véase
``formal/README.md``). Valores: tuplas ``(constructor, args…)``."""


def _sin_caso(s):
    raise AssertionError(f'caso imposible en la extracción: {s!r}')

g_negb = (lambda v_b: (lambda s_0: (('False',) if s_0[0] == 'True' else (('True',) if s_0[0] == 'False' else _sin_caso(s_0))))(v_b))

g_fst = (lambda v_p0: (lambda s_1: ((lambda v_x, u_2: v_x)(*s_1[1:]) if s_1[0] == 'Pair' else _sin_caso(s_1)))(v_p0))

g_snd = (lambda v_p0: (lambda s_3: ((lambda u_4, v_y: v_y)(*s_3[1:]) if s_3[0] == 'Pair' else _sin_caso(s_3)))(v_p0))

g_length = (lambda v_l: (lambda s_5: (('O',) if s_5[0] == 'Nil' else ((lambda u_6, v_l_27_: ('S', g_length(v_l_27_),))(*s_5[1:]) if s_5[0] == 'Cons' else _sin_caso(s_5))))(v_l))

g_app = (lambda v_l: (lambda v_m: (lambda s_7: (v_m if s_7[0] == 'Nil' else ((lambda v_a, v_l1: ('Cons', v_a, g_app(v_l1)(v_m),))(*s_7[1:]) if s_7[0] == 'Cons' else _sin_caso(s_7))))(v_l)))

g_add = (lambda v_n: (lambda v_m: (lambda s_8: (v_m if s_8[0] == 'O' else ((lambda v_p0: ('S', g_add(v_p0)(v_m),))(*s_8[1:]) if s_8[0] == 'S' else _sin_caso(s_8))))(v_n)))

g_mul = (lambda v_n: (lambda v_m: (lambda s_9: (('O',) if s_9[0] == 'O' else ((lambda v_p0: g_add(v_m)(g_mul(v_p0)(v_m)))(*s_9[1:]) if s_9[0] == 'S' else _sin_caso(s_9))))(v_n)))

g_leb = (lambda v_n: (lambda v_m: (lambda s_10: (('True',) if s_10[0] == 'O' else ((lambda v_n_27_: (lambda s_11: (('False',) if s_11[0] == 'O' else ((lambda v_m_27_: g_leb(v_n_27_)(v_m_27_))(*s_11[1:]) if s_11[0] == 'S' else _sin_caso(s_11))))(v_m))(*s_10[1:]) if s_10[0] == 'S' else _sin_caso(s_10))))(v_n)))

g_ltb = (lambda v_n: (lambda v_m: g_leb(('S', v_n,))(v_m)))

g_eq_5f_dec = (lambda v_n: (lambda v_m: (lambda s_12: ((lambda s_14: (('Left',) if s_14[0] == 'O' else ((lambda u_15: ('Right',))(*s_14[1:]) if s_14[0] == 'S' else _sin_caso(s_14))))(v_m) if s_12[0] == 'O' else ((lambda v_n0: (lambda s_13: (('Right',) if s_13[0] == 'O' else ((lambda v_n1: g_eq_5f_dec(v_n0)(v_n1))(*s_13[1:]) if s_13[0] == 'S' else _sin_caso(s_13))))(v_m))(*s_12[1:]) if s_12[0] == 'S' else _sin_caso(s_12))))(v_n)))

g_in_5f_dec = (lambda v_h: (lambda v_a: (lambda v_l: (lambda s_16: (('Right',) if s_16[0] == 'Nil' else ((lambda v_y, v_l0: (lambda v_s: (lambda s_17: (('Left',) if s_17[0] == 'Left' else (g_in_5f_dec(v_h)(v_a)(v_l0) if s_17[0] == 'Right' else _sin_caso(s_17))))(v_s))(v_h(v_y)(v_a)))(*s_16[1:]) if s_16[0] == 'Cons' else _sin_caso(s_16))))(v_l))))

g_nth = (lambda v_n: (lambda v_l: (lambda v_default: (lambda s_18: ((lambda s_21: (v_default if s_21[0] == 'Nil' else ((lambda v_x, u_22: v_x)(*s_21[1:]) if s_21[0] == 'Cons' else _sin_caso(s_21))))(v_l) if s_18[0] == 'O' else ((lambda v_m: (lambda s_19: (v_default if s_19[0] == 'Nil' else ((lambda u_20, v_t: g_nth(v_m)(v_t)(v_default))(*s_19[1:]) if s_19[0] == 'Cons' else _sin_caso(s_19))))(v_l))(*s_18[1:]) if s_18[0] == 'S' else _sin_caso(s_18))))(v_n))))

g_last = (lambda v_l: (lambda v_d: (lambda s_23: (v_d if s_23[0] == 'Nil' else ((lambda v_a, v_l0: (lambda s_24: (v_a if s_24[0] == 'Nil' else ((lambda u_25, u_26: g_last(v_l0)(v_d))(*s_24[1:]) if s_24[0] == 'Cons' else _sin_caso(s_24))))(v_l0))(*s_23[1:]) if s_23[0] == 'Cons' else _sin_caso(s_23))))(v_l)))

g_removelast = (lambda v_l: (lambda s_27: (('Nil',) if s_27[0] == 'Nil' else ((lambda v_a, v_l0: (lambda s_28: (('Nil',) if s_28[0] == 'Nil' else ((lambda u_29, u_30: ('Cons', v_a, g_removelast(v_l0),))(*s_28[1:]) if s_28[0] == 'Cons' else _sin_caso(s_28))))(v_l0))(*s_27[1:]) if s_27[0] == 'Cons' else _sin_caso(s_27))))(v_l))

g_map = (lambda v_f: (lambda v_l: (lambda s_31: (('Nil',) if s_31[0] == 'Nil' else ((lambda v_a, v_t: ('Cons', v_f(v_a), g_map(v_f)(v_t),))(*s_31[1:]) if s_31[0] == 'Cons' else _sin_caso(s_31))))(v_l)))

g_flat_5f_map = (lambda v_f: (lambda v_l: (lambda s_32: (('Nil',) if s_32[0] == 'Nil' else ((lambda v_x, v_t: g_app(v_f(v_x))(g_flat_5f_map(v_f)(v_t)))(*s_32[1:]) if s_32[0] == 'Cons' else _sin_caso(s_32))))(v_l)))

g_fold_5f_left = (lambda v_f: (lambda v_l: (lambda v_a0: (lambda s_33: (v_a0 if s_33[0] == 'Nil' else ((lambda v_b, v_t: g_fold_5f_left(v_f)(v_t)(v_f(v_a0)(v_b)))(*s_33[1:]) if s_33[0] == 'Cons' else _sin_caso(s_33))))(v_l))))

g_existsb = (lambda v_f: (lambda v_l: (lambda s_34: (('False',) if s_34[0] == 'Nil' else ((lambda v_a, v_l0: (lambda s_35: (('True',) if s_35[0] == 'True' else (g_existsb(v_f)(v_l0) if s_35[0] == 'False' else _sin_caso(s_35))))(v_f(v_a)))(*s_34[1:]) if s_34[0] == 'Cons' else _sin_caso(s_34))))(v_l)))

g_forallb = (lambda v_f: (lambda v_l: (lambda s_36: (('True',) if s_36[0] == 'Nil' else ((lambda v_a, v_l0: (lambda s_37: (g_forallb(v_f)(v_l0) if s_37[0] == 'True' else (('False',) if s_37[0] == 'False' else _sin_caso(s_37))))(v_f(v_a)))(*s_36[1:]) if s_36[0] == 'Cons' else _sin_caso(s_36))))(v_l)))

g_find = (lambda v_f: (lambda v_l: (lambda s_38: (('None',) if s_38[0] == 'Nil' else ((lambda v_x, v_tl: (lambda s_39: (('Some', v_x,) if s_39[0] == 'True' else (g_find(v_f)(v_tl) if s_39[0] == 'False' else _sin_caso(s_39))))(v_f(v_x)))(*s_38[1:]) if s_38[0] == 'Cons' else _sin_caso(s_38))))(v_l)))

g_nodup = (lambda v_decA: (lambda v_l: (lambda s_40: (('Nil',) if s_40[0] == 'Nil' else ((lambda v_x, v_xs: (lambda s_41: (g_nodup(v_decA)(v_xs) if s_41[0] == 'Left' else (('Cons', v_x, g_nodup(v_decA)(v_xs),) if s_41[0] == 'Right' else _sin_caso(s_41))))(g_in_5f_dec(v_decA)(v_x)(v_xs)))(*s_40[1:]) if s_40[0] == 'Cons' else _sin_caso(s_40))))(v_l)))

g_seq = (lambda v_start: (lambda v_len: (lambda s_42: (('Nil',) if s_42[0] == 'O' else ((lambda v_len0: ('Cons', v_start, g_seq(('S', v_start,))(v_len0),))(*s_42[1:]) if s_42[0] == 'S' else _sin_caso(s_42))))(v_len)))

g_eqP = (lambda v_eqA: (lambda v_eqB: (lambda v_x: (lambda v_y: (lambda s_43: ((lambda v_a, v_b: (lambda s_44: ((lambda v_s, v_s0: (lambda s_45: (v_eqB(v_b)(v_s0) if s_45[0] == 'Left' else (('Right',) if s_45[0] == 'Right' else _sin_caso(s_45))))(v_eqA(v_a)(v_s)))(*s_44[1:]) if s_44[0] == 'Pair' else _sin_caso(s_44)))(v_y))(*s_43[1:]) if s_43[0] == 'Pair' else _sin_caso(s_43)))(v_x)))))

g_step = (lambda v_dA: (lambda v_dB: (lambda v_p0: (lambda v_c: ('Pair', v_dA(g_fst(v_p0))(v_c), v_dB(g_snd(v_p0))(v_c),)))))

g_run = (lambda v_dA: (lambda v_dB: (lambda v_p0: (lambda v_s: g_fold_5f_left(g_step(v_dA)(v_dB))(v_s)(v_p0)))))

g_eqM = (lambda v_eqO: (lambda v_mA: (lambda v_mB: (lambda v_p0: (lambda s_46: (('True',) if s_46[0] == 'Left' else (('False',) if s_46[0] == 'Right' else _sin_caso(s_46))))(v_eqO(v_mA(g_fst(v_p0)))(v_mB(g_snd(v_p0))))))))

g_eqm = (lambda v_eqO: (lambda v_sA: (lambda v_sB: (lambda v_p0: (lambda v_c: (lambda s_47: (('True',) if s_47[0] == 'Left' else (('False',) if s_47[0] == 'Right' else _sin_caso(s_47))))(v_eqO(v_sA(g_fst(v_p0))(v_c))(v_sB(g_snd(v_p0))(v_c))))))))

g_inputs = (lambda v_n: g_seq(('O',))(v_n))

g_memP = (lambda v_eqA: (lambda v_eqB: (lambda v_q: (lambda v_l: g_existsb((lambda v_r: (lambda s_48: (('True',) if s_48[0] == 'Left' else (('False',) if s_48[0] == 'Right' else _sin_caso(s_48))))(g_eqP(v_eqA)(v_eqB)(v_q)(v_r))))(v_l)))))

g_check_5f_none = (lambda v_eqA: (lambda v_eqB: (lambda v_eqO: (lambda v_n: (lambda v_dA: (lambda v_dB: (lambda v_moore: (lambda v_mA: (lambda v_mB: (lambda v_sA: (lambda v_sB: (lambda v_p0: (lambda v_pares: (lambda s_49: (g_forallb((lambda v_p1: (lambda s_50: (g_forallb((lambda v_c: (lambda s_51: (g_memP(v_eqA)(v_eqB)(g_step(v_dA)(v_dB)(v_p1)(v_c))(v_pares) if s_51[0] == 'True' else (('False',) if s_51[0] == 'False' else _sin_caso(s_51))))((lambda s_52: (('True',) if s_52[0] == 'True' else (g_eqm(v_eqO)(v_sA)(v_sB)(v_p1)(v_c) if s_52[0] == 'False' else _sin_caso(s_52))))(v_moore))))(g_inputs(v_n)) if s_50[0] == 'True' else (('False',) if s_50[0] == 'False' else _sin_caso(s_50))))((lambda s_53: (('True',) if s_53[0] == 'True' else (g_eqM(v_eqO)(v_mA)(v_mB)(v_p1) if s_53[0] == 'False' else _sin_caso(s_53))))(g_negb(v_moore)))))(v_pares) if s_49[0] == 'True' else (('False',) if s_49[0] == 'False' else _sin_caso(s_49))))(g_memP(v_eqA)(v_eqB)(v_p0)(v_pares)))))))))))))))

g_succs = (lambda v_eqA: (lambda v_eqB: (lambda v_n: (lambda v_dA: (lambda v_dB: (lambda v_l: g_nodup(g_eqP(v_eqA)(v_eqB))(g_flat_5f_map((lambda v_p0: g_map(g_step(v_dA)(v_dB)(v_p0))(g_inputs(v_n))))(v_l))))))))

g_chk = (lambda v_eqA: (lambda v_eqB: (lambda v_eqO: (lambda v_n: (lambda v_dA: (lambda v_dB: (lambda v_moore: (lambda v_mA: (lambda v_mB: (lambda v_sA: (lambda v_sB: (lambda v_k: (lambda v_fuel: (lambda v_m: (lambda v_capa: (lambda s_54: (('True',) if s_54[0] == 'O' else ((lambda v_f: (lambda s_55: (g_chk(v_eqA)(v_eqB)(v_eqO)(v_n)(v_dA)(v_dB)(v_moore)(v_mA)(v_mB)(v_sA)(v_sB)(('S', v_k,))(v_f)(v_m)(g_succs(v_eqA)(v_eqB)(v_n)(v_dA)(v_dB)(v_capa)) if s_55[0] == 'True' else (('False',) if s_55[0] == 'False' else _sin_caso(s_55))))(g_forallb((lambda v_p0: (lambda s_56: ((lambda s_57: (('True',) if s_57[0] == 'True' else (g_forallb(g_eqm(v_eqO)(v_sA)(v_sB)(v_p0))(g_inputs(v_n)) if s_57[0] == 'False' else _sin_caso(s_57))))((lambda s_58: (('True',) if s_58[0] == 'True' else (g_negb(g_ltb(g_add(v_k)(('S', ('O',),)))(v_m)) if s_58[0] == 'False' else _sin_caso(s_58))))(v_moore)) if s_56[0] == 'True' else (('False',) if s_56[0] == 'False' else _sin_caso(s_56))))((lambda s_59: (('True',) if s_59[0] == 'True' else (g_eqM(v_eqO)(v_mA)(v_mB)(v_p0) if s_59[0] == 'False' else _sin_caso(s_59))))(g_negb(v_moore)))))(v_capa)))(*s_54[1:]) if s_54[0] == 'S' else _sin_caso(s_54))))(v_fuel))))))))))))))))

g_final = (lambda v_eqO: (lambda v_dA: (lambda v_dB: (lambda v_moore: (lambda v_mA: (lambda v_mB: (lambda v_sA: (lambda v_sB: (lambda v_p0: (lambda v_cx: (lambda s_60: (g_negb(g_eqM(v_eqO)(v_mA)(v_mB)(g_run(v_dA)(v_dB)(v_p0)(v_cx))) if s_60[0] == 'True' else ((lambda s_61: (('False',) if s_61[0] == 'Nil' else ((lambda u_62, u_63: g_negb(g_eqm(v_eqO)(v_sA)(v_sB)(g_run(v_dA)(v_dB)(v_p0)(g_removelast(v_cx)))(g_last(v_cx)(('O',)))))(*s_61[1:]) if s_61[0] == 'Cons' else _sin_caso(s_61))))(v_cx) if s_60[0] == 'False' else _sin_caso(s_60))))(v_moore)))))))))))

g_check_5f_seq = (lambda v_eqA: (lambda v_eqB: (lambda v_eqO: (lambda v_n: (lambda v_dA: (lambda v_dB: (lambda v_moore: (lambda v_mA: (lambda v_mB: (lambda v_sA: (lambda v_sB: (lambda v_p0: (lambda v_cx: (lambda s_64: (g_final(v_eqO)(v_dA)(v_dB)(v_moore)(v_mA)(v_mB)(v_sA)(v_sB)(v_p0)(v_cx) if s_64[0] == 'True' else (('False',) if s_64[0] == 'False' else _sin_caso(s_64))))((lambda s_65: (g_chk(v_eqA)(v_eqB)(v_eqO)(v_n)(v_dA)(v_dB)(v_moore)(v_mA)(v_mB)(v_sA)(v_sB)(('O',))(g_length(v_cx))(g_length(v_cx))(('Cons', v_p0, ('Nil',),)) if s_65[0] == 'True' else (('False',) if s_65[0] == 'False' else _sin_caso(s_65))))(g_forallb((lambda v_c: g_ltb(v_c)(v_n)))(v_cx))))))))))))))))

g_keys = (lambda v_v: g_map(g_fst)(v_v))

g_wit = (lambda v_eqA: (lambda v_eqB: (lambda v_p0: (lambda v_v: (lambda s_66: ((lambda v_e: g_snd(v_e))(*s_66[1:]) if s_66[0] == 'Some' else (('Nil',) if s_66[0] == 'None' else _sin_caso(s_66))))(g_find((lambda v_e: (lambda s_67: (('True',) if s_67[0] == 'Left' else (('False',) if s_67[0] == 'Right' else _sin_caso(s_67))))(g_eqP(v_eqA)(v_eqB)(g_fst(v_e))(v_p0))))(v_v))))))

g_exp_5f_cs = (lambda v_eqA: (lambda v_eqB: (lambda v_eqO: (lambda v_dA: (lambda v_dB: (lambda v_moore: (lambda v_mA: (lambda v_mB: (lambda v_sA: (lambda v_sB: (lambda v_p0: (lambda v_w: (lambda v_cs: (lambda v_v: (lambda v_n: (lambda s_68: (('Cont', v_v, v_n,) if s_68[0] == 'Nil' else ((lambda v_c, v_cs_27_: (lambda s_69: (('Found', g_app(v_w)(('Cons', v_c, ('Nil',),)),) if s_69[0] == 'True' else ((lambda s_70: (g_exp_5f_cs(v_eqA)(v_eqB)(v_eqO)(v_dA)(v_dB)(v_moore)(v_mA)(v_mB)(v_sA)(v_sB)(v_p0)(v_w)(v_cs_27_)(v_v)(v_n) if s_70[0] == 'True' else ((lambda s_71: (('Found', g_app(v_w)(('Cons', v_c, ('Nil',),)),) if s_71[0] == 'True' else (g_exp_5f_cs(v_eqA)(v_eqB)(v_eqO)(v_dA)(v_dB)(v_moore)(v_mA)(v_mB)(v_sA)(v_sB)(v_p0)(v_w)(v_cs_27_)(g_app(v_v)(('Cons', ('Pair', g_step(v_dA)(v_dB)(v_p0)(v_c), g_app(v_w)(('Cons', v_c, ('Nil',),)),), ('Nil',),)))(g_app(v_n)(('Cons', g_step(v_dA)(v_dB)(v_p0)(v_c), ('Nil',),))) if s_71[0] == 'False' else _sin_caso(s_71))))((lambda s_72: (g_negb(g_eqM(v_eqO)(v_mA)(v_mB)(g_step(v_dA)(v_dB)(v_p0)(v_c))) if s_72[0] == 'True' else (('False',) if s_72[0] == 'False' else _sin_caso(s_72))))(v_moore)) if s_70[0] == 'False' else _sin_caso(s_70))))(g_memP(v_eqA)(v_eqB)(g_step(v_dA)(v_dB)(v_p0)(v_c))(g_keys(v_v))) if s_69[0] == 'False' else _sin_caso(s_69))))((lambda s_73: (g_negb(g_eqm(v_eqO)(v_sA)(v_sB)(v_p0)(v_c)) if s_73[0] == 'True' else (('False',) if s_73[0] == 'False' else _sin_caso(s_73))))(g_negb(v_moore))))(*s_68[1:]) if s_68[0] == 'Cons' else _sin_caso(s_68))))(v_cs))))))))))))))))

g_exp_5f_F = (lambda v_eqA: (lambda v_eqB: (lambda v_eqO: (lambda v_n: (lambda v_dA: (lambda v_dB: (lambda v_moore: (lambda v_mA: (lambda v_mB: (lambda v_sA: (lambda v_sB: (lambda v_f: (lambda v_v: (lambda v_n0: (lambda s_74: (('Cont', v_v, v_n0,) if s_74[0] == 'Nil' else ((lambda v_p0, v_f_27_: (lambda s_75: ((lambda v_s: ('Found', v_s,))(*s_75[1:]) if s_75[0] == 'Found' else ((lambda v_v_27_, v_n_27_: g_exp_5f_F(v_eqA)(v_eqB)(v_eqO)(v_n)(v_dA)(v_dB)(v_moore)(v_mA)(v_mB)(v_sA)(v_sB)(v_f_27_)(v_v_27_)(v_n_27_))(*s_75[1:]) if s_75[0] == 'Cont' else _sin_caso(s_75))))(g_exp_5f_cs(v_eqA)(v_eqB)(v_eqO)(v_dA)(v_dB)(v_moore)(v_mA)(v_mB)(v_sA)(v_sB)(v_p0)(g_wit(v_eqA)(v_eqB)(v_p0)(v_v))(g_inputs(v_n))(v_v)(v_n0)))(*s_74[1:]) if s_74[0] == 'Cons' else _sin_caso(s_74))))(v_f)))))))))))))))

g_loop = (lambda v_eqA: (lambda v_eqB: (lambda v_eqO: (lambda v_n: (lambda v_dA: (lambda v_dB: (lambda v_moore: (lambda v_mA: (lambda v_mB: (lambda v_sA: (lambda v_sB: (lambda v_fuel: (lambda v_v: (lambda v_f: (lambda s_76: (('BEq', v_v,) if s_76[0] == 'Nil' else ((lambda u_79, u_80: (lambda s_77: (('BTimeout',) if s_77[0] == 'O' else ((lambda v_f0: (lambda s_78: ((lambda v_s: ('BSeq', v_s,))(*s_78[1:]) if s_78[0] == 'Found' else ((lambda v_v_27_, v_n0: g_loop(v_eqA)(v_eqB)(v_eqO)(v_n)(v_dA)(v_dB)(v_moore)(v_mA)(v_mB)(v_sA)(v_sB)(v_f0)(v_v_27_)(v_n0))(*s_78[1:]) if s_78[0] == 'Cont' else _sin_caso(s_78))))(g_exp_5f_F(v_eqA)(v_eqB)(v_eqO)(v_n)(v_dA)(v_dB)(v_moore)(v_mA)(v_mB)(v_sA)(v_sB)(v_f)(v_v)(('Nil',))))(*s_77[1:]) if s_77[0] == 'S' else _sin_caso(s_77))))(v_fuel))(*s_76[1:]) if s_76[0] == 'Cons' else _sin_caso(s_76))))(v_f)))))))))))))))

g_bfs = (lambda v_eqA: (lambda v_eqB: (lambda v_eqO: (lambda v_n: (lambda v_dA: (lambda v_dB: (lambda v_moore: (lambda v_mA: (lambda v_mB: (lambda v_sA: (lambda v_sB: (lambda v_fuel: (lambda v_p0: (lambda s_81: (('BSeq', ('Nil',),) if s_81[0] == 'True' else (g_loop(v_eqA)(v_eqB)(v_eqO)(v_n)(v_dA)(v_dB)(v_moore)(v_mA)(v_mB)(v_sA)(v_sB)(v_fuel)(('Cons', ('Pair', v_p0, ('Nil',),), ('Nil',),))(('Cons', v_p0, ('Nil',),)) if s_81[0] == 'False' else _sin_caso(s_81))))((lambda s_82: (g_negb(g_eqM(v_eqO)(v_mA)(v_mB)(v_p0)) if s_82[0] == 'True' else (('False',) if s_82[0] == 'False' else _sin_caso(s_82))))(v_moore)))))))))))))))

g_nth0 = (lambda v_l: (lambda v_i: g_nth(v_i)(v_l)(('O',))))

g_tabla_5f_check_5f_none = (lambda v_n: (lambda v_moore: (lambda v_dA: (lambda v_dB: (lambda v_mA: (lambda v_mB: (lambda v_sA: (lambda v_sB: (lambda u_83: (lambda u_84: (lambda v_p0: (lambda v_pares: g_check_5f_none(g_eq_5f_dec)(g_eq_5f_dec)(g_eq_5f_dec)(v_n)((lambda v_x: (lambda v_c: g_nth0(v_dA)(g_add(g_mul(v_x)(v_n))(v_c)))))((lambda v_y: (lambda v_c: g_nth0(v_dB)(g_add(g_mul(v_y)(v_n))(v_c)))))(v_moore)(g_nth0(v_mA))(g_nth0(v_mB))((lambda v_x: (lambda v_c: g_nth0(v_sA)(g_add(g_mul(v_x)(v_n))(v_c)))))((lambda v_y: (lambda v_c: g_nth0(v_sB)(g_add(g_mul(v_y)(v_n))(v_c)))))(v_p0)(v_pares)))))))))))))

g_tabla_5f_check_5f_seq = (lambda v_n: (lambda v_moore: (lambda v_dA: (lambda v_dB: (lambda v_mA: (lambda v_mB: (lambda v_sA: (lambda v_sB: (lambda v_p0: (lambda v_cx: g_check_5f_seq(g_eq_5f_dec)(g_eq_5f_dec)(g_eq_5f_dec)(v_n)((lambda v_x: (lambda v_c: g_nth0(v_dA)(g_add(g_mul(v_x)(v_n))(v_c)))))((lambda v_y: (lambda v_c: g_nth0(v_dB)(g_add(g_mul(v_y)(v_n))(v_c)))))(v_moore)(g_nth0(v_mA))(g_nth0(v_mB))((lambda v_x: (lambda v_c: g_nth0(v_sA)(g_add(g_mul(v_x)(v_n))(v_c)))))((lambda v_y: (lambda v_c: g_nth0(v_sB)(g_add(g_mul(v_y)(v_n))(v_c)))))(v_p0)(v_cx)))))))))))

g_tabla_5f_bfs = (lambda v_n: (lambda v_moore: (lambda v_dA: (lambda v_dB: (lambda v_mA: (lambda v_mB: (lambda v_sA: (lambda v_sB: (lambda v_nA: (lambda v_nB: (lambda v_p0: g_bfs(g_eq_5f_dec)(g_eq_5f_dec)(g_eq_5f_dec)(v_n)((lambda v_x: (lambda v_c: g_nth0(v_dA)(g_add(g_mul(v_x)(v_n))(v_c)))))((lambda v_y: (lambda v_c: g_nth0(v_dB)(g_add(g_mul(v_y)(v_n))(v_c)))))(v_moore)(g_nth0(v_mA))(g_nth0(v_mB))((lambda v_x: (lambda v_c: g_nth0(v_sA)(g_add(g_mul(v_x)(v_n))(v_c)))))((lambda v_y: (lambda v_c: g_nth0(v_sB)(g_add(g_mul(v_y)(v_n))(v_c)))))(('S', g_mul(v_nA)(v_nB),))(v_p0))))))))))))

tabla_check_none = g_tabla_5f_check_5f_none
tabla_check_seq = g_tabla_5f_check_5f_seq
tabla_bfs = g_tabla_5f_bfs
