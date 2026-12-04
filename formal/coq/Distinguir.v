(* SPDX-License-Identifier: MIT *)
(* DL-8b: demostración mecanizada (Coq 8.18) de la corrección y la completitud del
   comprobador de certificados de ``distinguir``
   (``academic_core.domain.digital.seq.fsm.verificar_distincion``).

   El comprobador se escribe aquí como funciones booleanas ``check_none`` y ``check_seq``
   que siguen línea a línea el código Python (véase ``formal/README.md`` para la
   correspondencia y lo que NO cubre esta demostración: que el código Python sea igual a este
   modelo se contrasta con pruebas diferenciales, no se demuestra).

   Generalidad: estados de A y de B de cualquier tipo con igualdad decidible (sin cota de
   tamaño), cualquier tipo de salida con igualdad decidible, n combinaciones de entrada
   (cualquier n), funciones de transición y de salida cualesquiera. ``moore = true``: las dos
   máquinas son Moore y se compara la salida del estado; ``moore = false``: Mealy o mezcla, y
   se compara la salida de cada paso (en Python, ``FSM.sal``, que para una Moore es la del
   estado: cabe en la función ``sA``/``sB`` cualquiera de aquí). *)

From Coq Require Import List Arith Lia Bool.
Import ListNotations.

Section Distinguir.

Variables SA SB O : Type.
Hypothesis eqA : forall x y : SA, {x = y} + {x <> y}.
Hypothesis eqB : forall x y : SB, {x = y} + {x <> y}.
Hypothesis eqO : forall x y : O, {x = y} + {x <> y}.

Variable n : nat.                      (* número de combinaciones de entrada: 0 .. n-1 *)
Variable dA : SA -> nat -> SA.         (* transiciones *)
Variable dB : SB -> nat -> SB.
Variable moore : bool.
Variable mA : SA -> O.                 (* salida del estado (Moore) *)
Variable mB : SB -> O.
Variable sA : SA -> nat -> O.          (* salida del paso (Mealy o mezcla: FSM.sal) *)
Variable sB : SB -> nat -> O.

Definition P := (SA * SB)%type.

Definition eqP (x y : P) : {x = y} + {x <> y}.
Proof. decide equality. Defined.   (* transparente: Coq tiene que poder evaluarla *)

Definition step (p : P) (c : nat) : P := (dA (fst p) c, dB (snd p) c).
Definition run (p : P) (s : list nat) : P := fold_left step s p.

Definition eqM (p : P) : bool := if eqO (mA (fst p)) (mB (snd p)) then true else false.
Definition eqm (p : P) (c : nat) : bool :=
  if eqO (sA (fst p) c) (sB (snd p) c) then true else false.

Definition inputs : list nat := seq 0 n.
Definition valid (s : list nat) : Prop := Forall (fun c => c < n) s.

(* --- semántica: qué es «s distingue» ------------------------------------------------- *)

Definition dist (p0 : P) (s : list nat) : Prop :=
  if moore then eqM (run p0 s) = false
  else exists s' c, s = s' ++ [c] /\ eqm (run p0 s') c = false.

(* --- el comprobador (espejo de verificar_distincion) ---------------------------------- *)

Definition memP (q : P) (l : list P) : bool :=
  existsb (fun r => if eqP q r then true else false) l.

(* rama «equivalentes»: (ea, eb) ∈ pares; en cada par, salidas iguales y sucesores dentro *)
Definition check_none (p0 : P) (pares : list P) : bool :=
  memP p0 pares &&
  forallb (fun p => (negb moore || eqM p) &&
                    forallb (fun c => (moore || eqm p c) && memP (step p c) pares) inputs)
          pares.

(* capas: L0 = [p0], L(k+1) = sucesores de Lk (sin repetidos, como el conjunto de Python) *)
Definition succs (l : list P) : list P :=
  nodup eqP (flat_map (fun p => map (step p) inputs) l).

(* bucle «for k in range(len(cx))» sobre las capas *)
Fixpoint chk (k fuel m : nat) (capa : list P) : bool :=
  match fuel with
  | 0 => true
  | S f =>
      forallb (fun p => (negb moore || eqM p) &&
                        (moore || negb (k + 1 <? m) || forallb (eqm p) inputs)) capa &&
      chk (S k) f m (succs capa)
  end.

(* la simulación final: la última salida difiere *)
Definition final (p0 : P) (cx : list nat) : bool :=
  if moore then negb (eqM (run p0 cx))
  else match cx with
       | [] => false
       | _ => negb (eqm (run p0 (removelast cx)) (last cx 0))
       end.

Definition check_seq (p0 : P) (cx : list nat) : bool :=
  forallb (fun c => c <? n) cx && chk 0 (length cx) (length cx) [p0] && final p0 cx.

(* --- lemas ----------------------------------------------------------------------------- *)

Lemma memP_In : forall q l, memP q l = true <-> In q l.
Proof.
  intros q l. unfold memP. rewrite existsb_exists. split.
  - intros [r [Hr He]]. destruct (eqP q r); [subst; exact Hr | discriminate].
  - intros H. exists q. split; [exact H|]. destruct (eqP q q); [reflexivity | congruence].
Qed.

Lemma eqM_true : forall p, eqM p = true <-> mA (fst p) = mB (snd p).
Proof. intros p. unfold eqM. destruct (eqO _ _); split; congruence. Qed.

Lemma eqm_true : forall p c, eqm p c = true <-> sA (fst p) c = sB (snd p) c.
Proof. intros p c. unfold eqm. destruct (eqO _ _); split; congruence. Qed.

Lemma In_inputs : forall c, In c inputs <-> c < n.
Proof. intros c. unfold inputs. rewrite in_seq. lia. Qed.

Lemma run_app1 : forall p s c, run p (s ++ [c]) = step (run p s) c.
Proof. intros. unfold run. rewrite fold_left_app. reflexivity. Qed.

Lemma valid_app1 : forall s c, valid (s ++ [c]) <-> valid s /\ c < n.
Proof.
  intros s c. unfold valid. rewrite Forall_app. split.
  - intros [H1 H2]. inversion H2. auto.
  - intros [H1 H2]. auto.
Qed.

(* toda secuencia no vacía es s' ++ [c] *)
Lemma snoc_cases : forall (s : list nat), s = [] \/ exists s' c, s = s' ++ [c].
Proof.
  intros s. destruct s as [|x s] using rev_ind; [left; reflexivity|].
  right. exists s, x. reflexivity.
Qed.

(* --- rama «equivalentes» -------------------------------------------------------------- *)

Lemma check_none_spec : forall p0 l,
  check_none p0 l = true <->
  In p0 l /\
  (forall p, In p l -> (moore = true -> eqM p = true) /\
     forall c, c < n -> (moore = false -> eqm p c = true) /\ In (step p c) l).
Proof.
  intros p0 l. unfold check_none. rewrite andb_true_iff, memP_In, forallb_forall.
  split.
  - intros [H0 H]. split; [exact H0|]. intros p Hp. specialize (H p Hp).
    rewrite andb_true_iff, forallb_forall in H. destruct H as [H1 H2]. split.
    + intros Hm. rewrite Hm in H1. exact H1.
    + intros c Hc. specialize (H2 c (proj2 (In_inputs c) Hc)).
      rewrite andb_true_iff, memP_In in H2. destruct H2 as [H2 H3]. split; [|exact H3].
      intros Hm. rewrite Hm in H2. exact H2.
  - intros [H0 H]. split; [exact H0|]. intros p Hp. specialize (H p Hp).
    destruct H as [H1 H2]. rewrite andb_true_iff, forallb_forall. split.
    + destruct moore; simpl; [apply H1; reflexivity | reflexivity].
    + intros c Hc. apply In_inputs in Hc. specialize (H2 c Hc).
      rewrite andb_true_iff, memP_In. destruct H2 as [H2 H3]. split; [|exact H3].
      destruct moore; simpl; [reflexivity | apply H2; reflexivity].
Qed.

(* Corrección: si se acepta un conjunto de pares, ninguna secuencia distingue. *)
Theorem check_none_sound : forall p0 l,
  check_none p0 l = true -> forall s, valid s -> ~ dist p0 s.
Proof.
  intros p0 l Hc. apply check_none_spec in Hc. destruct Hc as [H0 H].
  assert (Hin : forall s, valid s -> In (run p0 s) l).
  { intros s. induction s as [|c s IH] using rev_ind; intros Hv.
    - exact H0.
    - apply valid_app1 in Hv. destruct Hv as [Hv Hc]. rewrite run_app1.
      apply (proj2 (H _ (IH Hv)) c Hc). }
  intros s Hv Hd. unfold dist in Hd. destruct moore eqn:Hm.
  - rewrite (proj1 (H _ (Hin s Hv)) eq_refl) in Hd. discriminate.
  - destruct Hd as [s' [c [Hs He]]]. subst s. apply valid_app1 in Hv. destruct Hv as [Hv Hc].
    rewrite (proj1 (proj2 (H _ (Hin s' Hv)) c Hc) eq_refl) in He. discriminate.
Qed.

(* Completitud: si ninguna secuencia distingue, el conjunto de pares alcanzables (el que da
   la búsqueda, ``previo`` de ``_distinguir_bfs``) se acepta. *)
Theorem check_none_complete : forall p0 l,
  (forall q, In q l <-> exists s, valid s /\ run p0 s = q) ->
  (forall s, valid s -> ~ dist p0 s) ->
  check_none p0 l = true.
Proof.
  intros p0 l Hl Hnd. apply check_none_spec. split.
  - apply Hl. exists []. split; [constructor | reflexivity].
  - intros p Hp. apply Hl in Hp. destruct Hp as [s [Hv Hr]]. subst p. split.
    + intros Hm. destruct (eqM (run p0 s)) eqn:He; [reflexivity|].
      exfalso. apply (Hnd s Hv). unfold dist. rewrite Hm. exact He.
    + intros c Hc. split.
      * intros Hm. destruct (eqm (run p0 s) c) eqn:He; [reflexivity|].
        exfalso. apply (Hnd (s ++ [c])); [apply valid_app1; auto|].
        unfold dist. rewrite Hm. exists s, c. auto.
      * apply Hl. exists (s ++ [c]). split; [apply valid_app1; auto | apply run_app1].
Qed.

(* --- rama «secuencia» ----------------------------------------------------------------- *)

Fixpoint layer (p0 : P) (k : nat) : list P :=
  match k with 0 => [p0] | S k' => succs (layer p0 k') end.

Lemma In_succs : forall q l,
  In q (succs l) <-> exists p c, In p l /\ c < n /\ q = step p c.
Proof.
  intros q l. unfold succs. rewrite nodup_In, in_flat_map. split.
  - intros [p [Hp Hq]]. apply in_map_iff in Hq. destruct Hq as [c [Hq Hc]].
    exists p, c. apply In_inputs in Hc. auto.
  - intros [p [c [Hp [Hc Hq]]]]. exists p. split; [exact Hp|].
    apply in_map_iff. exists c. split; [auto | apply In_inputs; exact Hc].
Qed.

(* Lk son exactamente los pares alcanzados por las secuencias válidas de longitud k *)
Lemma In_layer : forall p0 k q,
  In q (layer p0 k) <-> exists s, valid s /\ length s = k /\ run p0 s = q.
Proof.
  intros p0 k. induction k as [|k IH]; intros q; simpl.
  - split.
    + intros [Hq|[]]. exists []. split; [constructor|]. auto.
    + intros [s [_ [Hl Hr]]]. destruct s; [|discriminate]. left. exact Hr.
  - rewrite In_succs. split.
    + intros [p [c [Hp [Hc Hq]]]]. apply IH in Hp. destruct Hp as [s [Hv [Hl Hr]]].
      exists (s ++ [c]). rewrite valid_app1, run_app1, app_length, Hr. simpl.
      repeat split; auto; lia.
    + intros [s [Hv [Hl Hr]]]. destruct (snoc_cases s) as [->|[s' [c ->]]];
        [discriminate|].
      rewrite app_length in Hl. simpl in Hl. apply valid_app1 in Hv.
      destruct Hv as [Hv Hc]. exists (run p0 s'), c. rewrite run_app1 in Hr.
      repeat split; auto. apply IH. exists s'. repeat split; auto; lia.
Qed.

Definition layer_ok (m j : nat) (q : P) : Prop :=
  (moore = true -> eqM q = true) /\
  (moore = false -> j + 1 < m -> forall c, c < n -> eqm q c = true).

Lemma chk_spec : forall fuel k m p0,
  chk k fuel m (layer p0 k) = true <->
  forall j, k <= j < k + fuel -> forall q, In q (layer p0 j) -> layer_ok m j q.
Proof.
  induction fuel as [|f IH]; intros k m p0; simpl.
  - split; [intros _ j Hj; lia | reflexivity].
  - rewrite andb_true_iff, forallb_forall.
    change (succs (layer p0 k)) with (layer p0 (S k)). rewrite IH. split.
    + intros [H1 H2] j Hj q Hq. destruct (Nat.eq_dec j k) as [->|Hne].
      * specialize (H1 q Hq). rewrite andb_true_iff in H1. destruct H1 as [Ha Hb].
        split.
        -- intros Hm. rewrite Hm in Ha. exact Ha.
        -- intros Hm Hlt c Hc. rewrite Hm in Hb. simpl in Hb.
           apply Nat.ltb_lt in Hlt. rewrite Hlt in Hb. simpl in Hb.
           rewrite forallb_forall in Hb. apply Hb, In_inputs, Hc.
      * apply H2; [lia | exact Hq].
    + intros H. split.
      * intros q Hq. destruct (H k ltac:(lia) q Hq) as [Ha Hb].
        rewrite andb_true_iff. split.
        -- destruct moore; simpl; [apply Ha; reflexivity | reflexivity].
        -- destruct moore eqn:Hm; simpl; [reflexivity|].
           destruct (k + 1 <? m) eqn:Hlt; simpl; [|reflexivity].
           apply Nat.ltb_lt in Hlt. rewrite forallb_forall. intros c Hc.
           apply (Hb eq_refl Hlt c), In_inputs, Hc.
      * intros j Hj q Hq. apply H; [lia | exact Hq].
Qed.

(* Ninguna secuencia más corta que m distingue ⇔ todas las capas j < m están bien *)
Lemma shorter_spec : forall p0 m,
  (forall j, j < m -> forall q, In q (layer p0 j) -> layer_ok m j q) <->
  (forall s, valid s -> length s < m -> ~ dist p0 s).
Proof.
  intros p0 m. split.
  - intros H s Hv Hl Hd. unfold dist in Hd. destruct moore eqn:Hm.
    + destruct (H (length s) Hl (run p0 s)) as [Ha _];
        [apply In_layer; exists s; auto|].
      rewrite (Ha Hm) in Hd. discriminate.
    + destruct Hd as [s' [c [-> He]]]. apply valid_app1 in Hv. destruct Hv as [Hv Hc].
      rewrite app_length in Hl. simpl in Hl.
      destruct (H (length s') ltac:(lia) (run p0 s')) as [_ Hb];
        [apply In_layer; exists s'; auto|].
      rewrite (Hb Hm ltac:(lia) c Hc) in He. discriminate.
  - intros H j Hj q Hq. apply In_layer in Hq. destruct Hq as [s [Hv [Hl Hr]]]. subst q.
    split.
    + intros Hm. destruct (eqM (run p0 s)) eqn:He; [reflexivity|].
      exfalso. apply (H s Hv ltac:(lia)). unfold dist. rewrite Hm. exact He.
    + intros Hm Hlt c Hc. destruct (eqm (run p0 s) c) eqn:He; [reflexivity|].
      exfalso. apply (H (s ++ [c])).
      * apply valid_app1. auto.
      * rewrite app_length. simpl. lia.
      * unfold dist. rewrite Hm. exists s, c. auto.
Qed.

Lemma final_spec : forall p0 cx, final p0 cx = true <-> dist p0 cx.
Proof.
  intros p0 cx. unfold final, dist. destruct moore.
  - rewrite negb_true_iff. reflexivity.
  - destruct (snoc_cases cx) as [->|[s' [c ->]]].
    + split; [discriminate|]. intros [s' [c [Hs _]]].
      destruct s'; discriminate.
    + destruct (s' ++ [c]) eqn:Hsc; [destruct s'; discriminate|].
      rewrite <- Hsc, removelast_last, last_last, negb_true_iff. split.
      * intros He. exists s', c. auto.
      * intros [s'' [c' [Heq He]]]. apply app_inj_tail in Heq. destruct Heq as [-> ->].
        exact He.
Qed.

Lemma forall_lt_valid : forall cx, forallb (fun c => c <? n) cx = true <-> valid cx.
Proof.
  intros cx. unfold valid. rewrite forallb_forall, Forall_forall. split;
    intros H c Hc; [apply Nat.ltb_lt | apply Nat.ltb_lt]; auto.
Qed.

(* acepta(cx) ⇔ cx es válida, distingue y ninguna secuencia más corta distingue *)
Theorem check_seq_correct : forall p0 cx,
  check_seq p0 cx = true <->
  valid cx /\ dist p0 cx /\ (forall s, valid s -> length s < length cx -> ~ dist p0 s).
Proof.
  intros p0 cx. unfold check_seq. rewrite !andb_true_iff, forall_lt_valid, final_spec.
  change [p0] with (layer p0 0). rewrite chk_spec, <- shorter_spec. split.
  - intros [[Hv Hc] Hd]. split; [exact Hv|]. split; [exact Hd|].
    intros j0 Hj0. apply Hc. lia.
  - intros [Hv [Hd Hs]]. split; [split; [exact Hv|]|exact Hd].
    intros j0 Hj0. apply Hs. lia.
Qed.

End Distinguir.

(* Para las pruebas diferenciales contra el código Python (formal/README.md): instancia
   con estados, salidas y entradas naturales y máquinas dadas por tablas (listas). *)
Definition nth0 (l : list nat) (i : nat) : nat := nth i l 0.

Definition tabla_check_none (n : nat) (moore : bool) (dA dB mA mB sA sB : list nat)
  (nA nB : nat) (p0 : nat * nat) (pares : list (nat * nat)) : bool :=
  check_none nat nat nat Nat.eq_dec Nat.eq_dec Nat.eq_dec n
    (fun x c => nth0 dA (x * n + c)) (fun y c => nth0 dB (y * n + c)) moore
    (nth0 mA) (nth0 mB) (fun x c => nth0 sA (x * n + c)) (fun y c => nth0 sB (y * n + c))
    p0 pares.

Definition tabla_check_seq (n : nat) (moore : bool) (dA dB mA mB sA sB : list nat)
  (p0 : nat * nat) (cx : list nat) : bool :=
  check_seq nat nat nat Nat.eq_dec Nat.eq_dec Nat.eq_dec n
    (fun x c => nth0 dA (x * n + c)) (fun y c => nth0 dB (y * n + c)) moore
    (nth0 mA) (nth0 mB) (fun x c => nth0 sA (x * n + c)) (fun y c => nth0 sB (y * n + c))
    p0 cx.

Print Assumptions check_none_sound.
Print Assumptions check_none_complete.
Print Assumptions check_seq_correct.
