(* SPDX-License-Identifier: MIT *)
(* DL-8b: demostración mecanizada (Coq 8.18) de ``distinguir``
   (``academic_core.domain.digital.seq.fsm``): el comprobador de certificados
   (``verificar_distincion``: ``check_none``, ``check_seq``) y la búsqueda
   (``_distinguir_bfs``: ``bfs``), escritos aquí siguiendo línea a línea el código Python, y
   la especificación igualada a la definición de libro de equivalencia (``wordM``,
   ``wordS``). Véase ``formal/README.md`` para la correspondencia y lo que NO cubre esta
   demostración: que el código Python sea igual a este modelo se contrasta (huella del código
   y pruebas diferenciales contra el modelo extraído a OCaml), no se demuestra.

   Generalidad: estados de A y de B de cualquier tipo con igualdad decidible (sin cota de
   tamaño), cualquier tipo de salida con igualdad decidible, n combinaciones de entrada
   (cualquier n), funciones de transición y de salida cualesquiera. ``moore = true``: las dos
   máquinas son Moore y se compara la salida del estado; ``moore = false``: Mealy o mezcla, y
   se compara la salida de cada paso (en Python, ``FSM.sal``, que para una Moore es la del
   estado: cabe en la función ``sA``/``sB`` cualquiera de aquí). *)

From Coq Require Import List Arith Lia Bool Permutation.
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

(* ===================================================================================== *)
(* La búsqueda (espejo de _distinguir_bfs): por capas, con la secuencia testigo de cada   *)
(* par visitado (``camino`` en Python).                                                   *)
(* ===================================================================================== *)

Definition keys (V : list (P * list nat)) : list P := map fst V.

Definition wit (p : P) (V : list (P * list nat)) : list nat :=
  match find (fun e => if eqP (fst e) p then true else false) V with
  | Some e => snd e
  | None => []
  end.

Inductive res := Found (s : list nat) | Cont (V : list (P * list nat)) (N : list P).

(* «for c in range(n)» sobre un par de la frontera *)
Fixpoint exp_cs (p : P) (w : list nat) (cs : list nat) (V : list (P * list nat))
    (N : list P) : res :=
  match cs with
  | [] => Cont V N
  | c :: cs' =>
      if negb moore && negb (eqm p c) then Found (w ++ [c])
      else if memP (step p c) (keys V) then exp_cs p w cs' V N
      else if moore && negb (eqM (step p c)) then Found (w ++ [c])
      else exp_cs p w cs' (V ++ [(step p c, w ++ [c])]) (N ++ [step p c])
  end.

(* «for (x, y) in frontera» *)
Fixpoint exp_F (F : list P) (V : list (P * list nat)) (N : list P) : res :=
  match F with
  | [] => Cont V N
  | p :: F' =>
      match exp_cs p (wit p V) inputs V N with
      | Found s => Found s
      | Cont V' N' => exp_F F' V' N'
      end
  end.

Inductive bres := BSeq (s : list nat) | BEq (V : list (P * list nat)) | BTimeout.

(* «while frontera»; ``fuel`` solo existe para que Coq acepte la recursión: se demuestra
   abajo que con |pares| + 1 vueltas no se agota nunca (bfs_termina) *)
Fixpoint loop (fuel : nat) (V : list (P * list nat)) (F : list P) : bres :=
  match F with
  | [] => BEq V
  | _ :: _ =>
      match fuel with
      | 0 => BTimeout
      | S f =>
          match exp_F F V [] with
          | Found s => BSeq s
          | Cont V' N => loop f V' N
          end
      end
  end.

Definition bfs (fuel : nat) (p0 : P) : bres :=
  if moore && negb (eqM p0) then BSeq [] else loop fuel [(p0, [])] [p0].

(* --- lemas de la búsqueda ------------------------------------------------------------- *)

Lemma keys_app1 : forall V q w, keys (V ++ [(q, w)]) = keys V ++ [q].
Proof. intros. unfold keys. rewrite map_app. reflexivity. Qed.

Lemma NoDup_snoc : forall (l : list P) x, NoDup l -> ~ In x l -> NoDup (l ++ [x]).
Proof.
  intros l x H Hx. apply Permutation_NoDup with (x :: l).
  - apply Permutation_cons_append.
  - constructor; assumption.
Qed.

Lemma wit_In : forall p V, In p (keys V) -> In (p, wit p V) V.
Proof.
  intros p V H. unfold wit.
  destruct (find (fun e => if eqP (fst e) p then true else false) V) as [[q w]|] eqn:Hf.
  - apply find_some in Hf. destruct Hf as [Hin He]. simpl in He.
    destruct (eqP q p); [subst; exact Hin | discriminate].
  - exfalso. unfold keys in H. apply in_map_iff in H. destruct H as [[q w] [Hq Hin]].
    simpl in Hq. subst q. apply (find_none _ _ Hf) in Hin. simpl in Hin.
    destruct (eqP p p); [discriminate | congruence].
Qed.

Lemma In_keys : forall q w V, In (q, w) V -> In q (keys V).
Proof. intros q w V H. unfold keys. apply in_map_iff. exists (q, w). auto. Qed.

Lemma keys_unique : forall V q w w',
  NoDup (keys V) -> In (q, w) V -> In (q, w') V -> w = w'.
Proof.
  induction V as [|[k v] V IH]; intros q w w' Hn H1 H2; [destruct H1|].
  simpl in Hn. inversion Hn as [|? ? Hk Hn']. subst.
  destruct H1 as [H1|H1]; destruct H2 as [H2|H2].
  - congruence.
  - inversion H1; subst. exfalso. apply Hk. eapply In_keys. exact H2.
  - inversion H2; subst. exfalso. apply Hk. eapply In_keys. exact H1.
  - eapply IH; eauto.
Qed.

Lemma exp_cs_found : forall cs p w V N s,
  exp_cs p w cs V N = Found s ->
  exists c, In c cs /\ s = w ++ [c] /\
    ((moore = false /\ eqm p c = false) \/ (moore = true /\ eqM (step p c) = false)).
Proof.
  induction cs as [|c cs IH]; simpl; intros p w V N s H; [discriminate|].
  destruct (negb moore && negb (eqm p c)) eqn:H1.
  - inversion H; subst. exists c. repeat split; auto. left.
    apply andb_true_iff in H1. destruct H1 as [Ha Hb].
    apply negb_true_iff in Ha, Hb. auto.
  - destruct (memP (step p c) (keys V)).
    + destruct (IH _ _ _ _ _ H) as [c' [Hc ?]]. exists c'. auto.
    + destruct (moore && negb (eqM (step p c))) eqn:H2.
      * inversion H; subst. exists c. repeat split; auto. right.
        apply andb_true_iff in H2. destruct H2 as [Ha Hb].
        apply negb_true_iff in Hb. auto.
      * destruct (IH _ _ _ _ _ H) as [c' [Hc ?]]. exists c'. auto.
Qed.

Lemma exp_cs_cont : forall cs p w V N V' N',
  exp_cs p w cs V N = Cont V' N' ->
  (forall e, In e V -> In e V') /\
  (forall e, In e V' -> In e V \/ exists c, In c cs /\ e = (step p c, w ++ [c])) /\
  (forall q, In q (keys V') <-> In q (keys V) \/ exists c, In c cs /\ q = step p c) /\
  (forall q, In q N' <-> In q N \/ (In q (keys V') /\ ~ In q (keys V))) /\
  (moore = true -> forall q, In q (keys V') -> ~ In q (keys V) -> eqM q = true) /\
  (moore = false -> forall c, In c cs -> eqm p c = true) /\
  (NoDup (keys V) -> NoDup (keys V')).
Proof.
  induction cs as [|c cs IH]; simpl; intros p w V N V' N' H.
  - inversion H; subst. repeat split; auto; firstorder.
  - destruct (negb moore && negb (eqm p c)) eqn:H1; [discriminate|].
    assert (Hm : moore = false -> eqm p c = true).
    { intros Hm. rewrite Hm in H1. simpl in H1. apply negb_false_iff in H1. exact H1. }
    destruct (memP (step p c) (keys V)) eqn:Hmem.
    + apply memP_In in Hmem.
      destruct (IH _ _ _ _ _ _ H) as [E1 [E2 [E3 [E4 [E5 [E6 E7]]]]]].
      repeat split; auto.
      * intros e He. destruct (E2 e He) as [?|[c' [? ?]]]; auto. right. exists c'. auto.
      * intros Hq. apply E3 in Hq. destruct Hq as [?|[c' [? ?]]]; auto.
        right. exists c'. auto.
      * intros [Hq|[c' [[<-|Hc] ->]]]; apply E3; auto. right. exists c'. auto.
      * apply E4.
      * apply E4.
      * intros Hmo c' [<-|Hc]; auto.
    + assert (Hnot : ~ In (step p c) (keys V)).
      { intros Hin. apply memP_In in Hin. congruence. }
      destruct (moore && negb (eqM (step p c))) eqn:H2; [discriminate|].
      destruct (IH _ _ _ _ _ _ H) as [E1 [E2 [E3 [E4 [E5 [E6 E7]]]]]].
      rewrite keys_app1 in E3, E4, E5, E7.
      assert (Hsub : forall q, In q (keys V) -> In q (keys V')).
      { intros q Hq. apply E3. left. apply in_or_app. auto. }
      assert (Hnew : In (step p c) (keys V')).
      { apply E3. left. apply in_or_app. right. left. reflexivity. }
      repeat split.
      * intros e He. apply E1. apply in_or_app. auto.
      * intros e He. destruct (E2 e He) as [He'|[c' [? ?]]].
        -- apply in_app_or in He'. destruct He' as [?|[<-|[]]]; auto.
           right. exists c. auto.
        -- right. exists c'. auto.
      * intros Hq. apply E3 in Hq. destruct Hq as [Hq|[c' [? ?]]].
        -- apply in_app_or in Hq. destruct Hq as [?|[<-|[]]]; auto.
           right. exists c. auto.
        -- right. exists c'. auto.
      * intros [Hq|[c' [[<-|Hc] ->]]]; auto. apply E3. right. exists c'. auto.
      * intros Hq. apply E4 in Hq. destruct Hq as [Hq|[Hq Hn]].
        -- apply in_app_or in Hq. destruct Hq as [?|[<-|[]]]; auto.
        -- right. split; auto. intros Hin. apply Hn. apply in_or_app. auto.
      * intros [Hq|[Hq Hn]]; apply E4.
        -- left. apply in_or_app. auto.
        -- destruct (eqP q (step p c)) as [->|Hne].
           ++ left. apply in_or_app. right. left. reflexivity.
           ++ right. split; auto. intros Hin. apply in_app_or in Hin.
              destruct Hin as [?|[?|[]]]; [contradiction | congruence].
      * intros Hmo q Hq Hn. destruct (eqP q (step p c)) as [->|Hne].
        -- rewrite Hmo in H2. simpl in H2. apply negb_false_iff in H2. exact H2.
        -- apply E5; auto. intros Hin. apply in_app_or in Hin.
           destruct Hin as [?|[?|[]]]; [contradiction | congruence].
      * intros Hmo c' [<-|Hc]; auto.
      * intros Hnd. apply E7. apply NoDup_snoc; auto.
Qed.

Section Busqueda.

Variable p0 : P.

Definition EntOK (B : nat) (V : list (P * list nat)) : Prop :=
  forall q w, In (q, w) V -> valid w /\ run p0 w = q /\ length w <= B.
Definition reach (k : nat) (q : P) : Prop :=
  exists s, valid s /\ length s <= k /\ run p0 s = q.
Definition reach_lt (k : nat) (q : P) : Prop :=
  exists s, valid s /\ length s < k /\ run p0 s = q.
Definition reachable (q : P) : Prop := exists s, valid s /\ run p0 s = q.

Lemma EntOK_mono : forall B B' V, B <= B' -> EntOK B V -> EntOK B' V.
Proof. intros B B' V Hb H q w Hi. destruct (H q w Hi) as [? [? ?]]. repeat split; auto; lia. Qed.

Lemma exp_F_spec : forall F V N k Vk,
  (forall e, In e Vk -> In e V) -> EntOK k Vk -> EntOK (S k) V -> NoDup (keys V) ->
  (forall p, In p F -> In p (keys Vk)) ->
  match exp_F F V N with
  | Found s => valid s /\ length s <= S k /\ dist p0 s
  | Cont V' N' =>
      EntOK (S k) V' /\ NoDup (keys V') /\ (forall e, In e V -> In e V') /\
      (forall q, In q (keys V') <->
                 In q (keys V) \/ exists p c, In p F /\ c < n /\ q = step p c) /\
      (forall q, In q N' <-> In q N \/ (In q (keys V') /\ ~ In q (keys V))) /\
      (moore = true -> forall q, In q (keys V') -> ~ In q (keys V) -> eqM q = true) /\
      (moore = false -> forall p c, In p F -> c < n -> eqm p c = true)
  end.
Proof.
  induction F as [|p F IH]; intros V N k Vk Hsub HVk HV Hnd HF; simpl.
  - repeat split; auto; firstorder.
  - (* el testigo de p es el que tenía en Vk *)
    assert (Hp : In p (keys Vk)) by (apply HF; left; reflexivity).
    unfold keys in Hp. apply in_map_iff in Hp. destruct Hp as [[q w0] [Hq Hin0]].
    simpl in Hq. subst q.
    destruct (HVk _ _ Hin0) as [Hw0v [Hw0r Hw0l]].
    assert (Hwit : wit p V = w0).
    { apply (keys_unique V p); auto.
      - apply wit_In. eapply In_keys. apply Hsub. exact Hin0. }
    rewrite Hwit.
    destruct (exp_cs p w0 inputs V N) as [s|V1 N1] eqn:He.
    + destruct (exp_cs_found _ _ _ _ _ _ He) as [c [Hc [-> Hd]]].
      apply In_inputs in Hc. split; [apply valid_app1; auto|]. split.
      * rewrite app_length. simpl. lia.
      * unfold dist. destruct Hd as [[Hm Hd]|[Hm Hd]]; rewrite Hm.
        -- exists w0, c. rewrite Hw0r. auto.
        -- rewrite run_app1, Hw0r. exact Hd.
    + destruct (exp_cs_cont _ _ _ _ _ _ _ He) as [E1 [E2 [E3 [E4 [E5 [E6 E7]]]]]].
      assert (HV1 : EntOK (S k) V1).
      { intros q w Hi. destruct (E2 _ Hi) as [Hi'|[c [Hc Heq]]].
        - apply HV. exact Hi'.
        - injection Heq as -> ->. apply In_inputs in Hc.
          rewrite valid_app1, run_app1, Hw0r, app_length. simpl. repeat split; auto; lia. }
      specialize (IH V1 N1 k Vk ltac:(auto) HVk HV1 (E7 Hnd)
                     ltac:(intros p' Hp'; apply HF; right; exact Hp')).
      destruct (exp_F F V1 N1) as [s|V' N'].
      * exact IH.
      * destruct IH as [I1 [I2 [I3 [I4 [I5 [I6 I7]]]]]].
        assert (Hk1 : forall q, In q (keys V1) -> In q (keys V')).
        { intros q Hq. apply I4. auto. }
        split; [exact I1|]. split; [exact I2|]. split; [intros e Hei; apply I3, E1, Hei|].
        repeat split.
        -- intros Hq. apply I4 in Hq. destruct Hq as [Hq|[p' [c [Hp' [Hc ->]]]]].
           ++ apply E3 in Hq. destruct Hq as [?|[c [Hc ->]]]; auto.
              right. exists p, c. apply In_inputs in Hc. repeat split; auto.
           ++ right. exists p', c. repeat split; auto.
        -- intros [Hq|[p' [c [[<-|Hp'] [Hc ->]]]]].
           ++ apply Hk1. apply E3. auto.
           ++ apply Hk1. apply E3. right. exists c. split; auto. apply In_inputs. exact Hc.
           ++ apply I4. right. exists p', c. auto.
        -- intros Hq. apply I5 in Hq. destruct Hq as [Hq|[Hq Hn]].
           ++ apply E4 in Hq. destruct Hq as [?|[Hq Hn]]; auto.
           ++ right. split; auto. intros Hin. apply Hn. apply E3. auto.
        -- intros [Hq|[Hq Hn]].
           ++ apply I5. left. apply E4. auto.
           ++ destruct (in_dec eqP q (keys V1)) as [H1|H1].
              ** apply I5. left. apply E4. right. auto.
              ** apply I5. right. auto.
        -- intros Hm q Hq Hn. destruct (in_dec eqP q (keys V1)) as [H1|H1].
           ++ apply E5; auto.
           ++ apply I6; auto.
        -- intros Hm p' c [<-|Hp'] Hc.
           ++ apply E6; auto. apply In_inputs. exact Hc.
           ++ apply I7; auto.
Qed.

(* invariante al empezar la vuelta k: V son los pares a distancia ≤ k con testigo, F los de
   distancia exactamente k, y ninguna secuencia de longitud ≤ k distingue *)
Definition Inv (k : nat) (V : list (P * list nat)) (F : list P) : Prop :=
  EntOK k V /\ NoDup (keys V) /\
  (forall q, In q (keys V) <-> reach k q) /\
  (forall q, In q F <-> In q (keys V) /\ ~ reach_lt k q) /\
  (forall q, In q (keys V) -> In q F \/ reach_lt k q) /\
  (forall s, valid s -> length s <= k -> ~ dist p0 s) /\
  (F <> [] -> S k <= length (keys V)).

Lemma Inv_init : (moore = true -> eqM p0 = true) -> Inv 0 [(p0, [])] [p0].
Proof.
  intros Hm. unfold Inv.
  split.
  { intros q w [Hq|[]]. injection Hq as <- <-. repeat split; [constructor|simpl; lia]. }
  split.
  { simpl. constructor; [intros []|constructor]. }
  split.
  { intros q. split.
    - intros [Hq|[]]. subst. exists []. repeat split; [constructor|simpl; lia].
    - intros [s [Hv [Hl Hr]]]. destruct s; [|simpl in Hl; lia]. left. exact Hr. }
  split.
  { intros q. split.
    - intros [Hq|[]]. subst q. split; [left; reflexivity|]. intros [s [_ [Hl _]]]. lia.
    - intros [Hq _]. exact Hq. }
  split.
  { intros q Hq. left. exact Hq. }
  split.
  { intros s Hv Hl Hd. destruct s; [|simpl in Hl; lia]. unfold dist in Hd.
    destruct moore eqn:Hmo.
    - unfold run in Hd. simpl in Hd. rewrite (Hm eq_refl) in Hd. discriminate.
    - destruct Hd as [s' [c [Hs _]]]. destruct s'; discriminate. }
  intros _. simpl. lia.
Qed.

Lemma reach_mono : forall k k' q, k <= k' -> reach k q -> reach k' q.
Proof. intros k k' q Hk [s [Hv [Hl Hr]]]. exists s. repeat split; auto. lia. Qed.

(* sucesor de un par alcanzado con una secuencia de longitud < k: a distancia ≤ k *)
Lemma reach_lt_step : forall k q c, reach_lt k q -> c < n -> reach k (step q c).
Proof.
  intros k q c [t [Hv [Hl Hr]]] Hc. exists (t ++ [c]).
  rewrite valid_app1, run_app1, Hr, app_length. simpl. repeat split; auto; lia.
Qed.

Lemma final_case : forall k V, Inv k V [] ->
  (forall q, In q (keys V) <-> reachable q) /\ (forall s, valid s -> ~ dist p0 s).
Proof.
  intros k V [HE [Hnd [Hk [HF [HF2 [Hnd2 _]]]]]].
  assert (Hlt : forall q, In q (keys V) -> reach_lt k q).
  { intros q Hq. destruct (HF2 q Hq) as [[]|?]; auto. }
  assert (Hall : forall s, valid s -> In (run p0 s) (keys V)).
  { intros s. induction s as [|c s IHs] using rev_ind; intros Hv.
    - apply Hk. exists []. split; [constructor|]. split; [simpl; lia | reflexivity].
    - apply valid_app1 in Hv. destruct Hv as [Hv Hc]. rewrite run_app1.
      apply Hk. apply reach_lt_step; auto. }
  split.
  - intros q. split.
    + intros Hq. apply Hk in Hq. destruct Hq as [s [Hv [_ Hr]]]. exists s. auto.
    + intros [s [Hv Hr]]. subst q. apply Hall. exact Hv.
  - intros s Hv Hd. unfold dist in Hd. destruct moore eqn:Hm.
    + destruct (Hlt _ (Hall s Hv)) as [t [Htv [Htl Htr]]].
      apply (Hnd2 t Htv ltac:(lia)). unfold dist. rewrite Hm, Htr. exact Hd.
    + destruct Hd as [s' [c [-> He]]]. apply valid_app1 in Hv. destruct Hv as [Hv Hc].
      destruct (Hlt _ (Hall s' Hv)) as [t [Htv [Htl Htr]]].
      apply (Hnd2 (t ++ [c])).
      * apply valid_app1. auto.
      * rewrite app_length. simpl. lia.
      * unfold dist. rewrite Hm. exists t, c. rewrite Htr. auto.
Qed.

Lemma step_case : forall k V F, Inv k V F -> F <> [] ->
  match exp_F F V [] with
  | Found s => check_seq p0 s = true
  | Cont V' N => Inv (S k) V' N
  end.
Proof.
  intros k V F [HE [Hnd [Hk [HF [HF2 [Hnd2 Hlen]]]]]] HFne.
  pose proof (exp_F_spec F V [] k V ltac:(auto) HE (EntOK_mono k (S k) V ltac:(lia) HE)
                Hnd ltac:(intros p Hp; apply HF; exact Hp)) as X.
  destruct (exp_F F V []) as [s|V' N].
  - destruct X as [Hv [Hl Hd]]. apply check_seq_correct. repeat split; auto.
    + intros s' Hv' Hl' Hd'. apply (Hnd2 s' Hv'); auto.
      assert (length s > k) by (intros; destruct (Nat.le_gt_cases (length s) k);
                                  [exfalso; apply (Hnd2 s Hv H Hd) | exact H]). lia.
  - destruct X as [I1 [I2 [I3 [I4 [I5 [I6 I7]]]]]].
    assert (HkV : forall q, In q (keys V) -> In q (keys V')).
    { intros q Hq. apply I4. auto. }
    assert (Hreach : forall q, In q (keys V') <-> reach (S k) q).
    { intros q. split.
      - intros Hq. apply I4 in Hq. destruct Hq as [Hq|[p [c [Hp [Hc ->]]]]].
        + apply Hk in Hq. apply (reach_mono k); auto.
        + apply HF in Hp. destruct Hp as [Hp _]. apply Hk in Hp.
          destruct Hp as [t [Htv [Htl Htr]]]. exists (t ++ [c]).
          rewrite valid_app1, run_app1, Htr, app_length. simpl. repeat split; auto; lia.
      - intros [s [Hv [Hl Hr]]]. subst q.
        destruct (Nat.le_gt_cases (length s) k) as [Hle|Hgt].
        + apply HkV. apply Hk. exists s. auto.
        + destruct (snoc_cases s) as [->|[s' [c ->]]]; [simpl in Hgt; lia|].
          rewrite app_length in Hl, Hgt. simpl in Hl, Hgt.
          apply valid_app1 in Hv. destruct Hv as [Hv Hc]. rewrite run_app1.
          assert (Hq' : In (run p0 s') (keys V)) by (apply Hk; exists s'; repeat split; auto; lia).
          destruct (HF2 _ Hq') as [Hin|Hlt].
          * apply I4. right. exists (run p0 s'), c. auto.
          * apply HkV. apply Hk. apply reach_lt_step; auto. }
    assert (HltS : forall q, reach_lt (S k) q <-> In q (keys V)).
    { intros q. rewrite Hk. split.
      - intros [s [? [? ?]]]. exists s. repeat split; auto; lia.
      - intros [s [? [? ?]]]. exists s. repeat split; auto; lia. }
    unfold Inv. split; [exact I1|]. split; [exact I2|]. split; [exact Hreach|].
    split.
    { intros q. split.
      - intros Hq. apply I5 in Hq. destruct Hq as [[]|[Hq Hn]]. split; auto.
        rewrite HltS. exact Hn.
      - intros [Hq Hn]. apply I5. right. split; auto. rewrite <- HltS. exact Hn. }
    split; [|split].
    + intros q Hq. destruct (in_dec eqP q (keys V)) as [H1|H1].
      * right. apply HltS. exact H1.
      * left. apply I5. right. auto.
    + intros s Hv Hl Hd. destruct (Nat.le_gt_cases (length s) k) as [Hle|Hgt].
      * exact (Hnd2 s Hv Hle Hd).
      * unfold dist in Hd. destruct moore eqn:Hm.
        -- assert (Hq : In (run p0 s) (keys V')) by (apply Hreach; exists s; auto).
           destruct (in_dec eqP (run p0 s) (keys V)) as [H1|H1].
           ++ apply Hk in H1. destruct H1 as [t [Htv [Htl Htr]]].
              apply (Hnd2 t Htv Htl). unfold dist. rewrite Hm, Htr. exact Hd.
           ++ rewrite (I6 eq_refl _ Hq H1) in Hd. discriminate.
        -- destruct Hd as [s' [c [-> He]]]. apply valid_app1 in Hv. destruct Hv as [Hv Hc].
           rewrite app_length in Hl, Hgt. simpl in Hl, Hgt.
           assert (Hq' : In (run p0 s') (keys V)) by (apply Hk; exists s'; repeat split; auto; lia).
           destruct (HF2 _ Hq') as [Hin|[t [Htv [Htl Htr]]]].
           ++ rewrite (I7 eq_refl _ c Hin Hc) in He. discriminate.
           ++ apply (Hnd2 (t ++ [c])).
              ** apply valid_app1. auto.
              ** rewrite app_length. simpl. lia.
              ** unfold dist. rewrite Hm. exists t, c. rewrite Htr. auto.
    + intros HN. destruct N as [|q N']; [congruence|].
      assert (Hq : In q (q :: N')) by (left; reflexivity).
      apply I5 in Hq. destruct Hq as [[]|[Hq Hn]].
      assert (S (length (keys V)) <= length (keys V')).
      { change (S (length (keys V))) with (length (q :: keys V)).
        apply NoDup_incl_length.
        - constructor; auto.
        - intros x [<-|Hx]; auto. }
      assert (S k <= length (keys V)) by (apply Hlen; exact HFne). lia.
Qed.

Lemma loop_spec : forall allP : list P, (forall q, In q allP) ->
  forall fuel k V F, Inv k V F ->
  match loop fuel V F with
  | BSeq s => check_seq p0 s = true
  | BEq V' => (forall q, In q (keys V') <-> reachable q) /\
              (forall s, valid s -> ~ dist p0 s)
  | BTimeout => k + fuel <= length allP
  end.
Proof.
  intros allP Hall. induction fuel as [|f IH]; intros k V F HI;
    destruct F as [|p F'] eqn:HFe; simpl; try (apply (final_case k V); exact HI).
  - destruct HI as [_ [Hnd [_ [_ [_ [_ Hlen]]]]]].
    assert (S k <= length (keys V)) by (apply Hlen; discriminate).
    assert (length (keys V) <= length allP).
    { apply NoDup_incl_length; auto. intros q _. apply Hall. }
    lia.
  - pose proof (step_case k V (p :: F') HI ltac:(discriminate)) as X. simpl in X.
    destruct (exp_cs p (wit p V) inputs V []) as [s|V1 N1]; [exact X|].
    destruct (exp_F F' V1 N1) as [s|V' N]; [exact X|].
    specialize (IH (S k) V' N X). destruct (loop f V' N); auto. lia.
Qed.

End Busqueda.

(* --- la búsqueda, entera ------------------------------------------------------------- *)

(* Corrección: la respuesta de la búsqueda la acepta siempre el comprobador (así que
   ``distinguir`` nunca falla por la comprobación), y si dice «equivalentes», el conjunto que
   devuelve son exactamente los pares alcanzables. *)
Theorem bfs_correct : forall allP : list P, (forall q, In q allP) -> forall fuel p0,
  match bfs fuel p0 with
  | BSeq s => check_seq p0 s = true
  | BEq V => check_none p0 (keys V) = true /\ (forall q, In q (keys V) <-> reachable p0 q)
  | BTimeout => fuel <= length allP
  end.
Proof.
  intros allP Hall fuel p0. unfold bfs.
  destruct (moore && negb (eqM p0)) eqn:H0.
  - apply andb_true_iff in H0. destruct H0 as [Hm He]. apply negb_true_iff in He.
    apply check_seq_correct. repeat split; [constructor| |].
    + unfold dist. rewrite Hm. exact He.
    + intros s _ Hl. simpl in Hl. lia.
  - assert (Hm : moore = true -> eqM p0 = true).
    { intros Hm. rewrite Hm in H0. simpl in H0. apply negb_false_iff in H0. exact H0. }
    pose proof (loop_spec p0 allP Hall fuel 0 _ _ (Inv_init p0 Hm)) as X.
    destruct (loop fuel [(p0, [])] [p0]) as [s|V|]; [exact X| |simpl in X; lia].
    destruct X as [Hr Hnd]. split; [|exact Hr].
    apply check_none_complete; [exact Hr | exact Hnd].
Qed.

(* Terminación: con |pares| + 1 vueltas, el bucle no se agota (el «while» de Python acaba). *)
Theorem bfs_termina : forall allP : list P, (forall q, In q allP) -> forall p0,
  bfs (S (length allP)) p0 <> BTimeout.
Proof.
  intros allP Hall p0 Ht. pose proof (bfs_correct allP Hall (S (length allP)) p0) as X.
  rewrite Ht in X. lia.
Qed.

(* ===================================================================================== *)
(* La especificación, contra la definición de libro: dos máquinas son equivalentes si dan  *)
(* la misma sucesión de salidas con toda sucesión de entradas. Se escribe sobre cada        *)
(* máquina por separado (sin máquina producto ni «último paso»).                           *)
(* ===================================================================================== *)

(* Moore: salida del estado de partida y de cada estado alcanzado (|s| + 1 salidas) *)
Fixpoint wordM {S : Type} (d : S -> nat -> S) (o : S -> O) (x : S) (s : list nat)
    : list O :=
  o x :: match s with [] => [] | c :: s' => wordM d o (d x c) s' end.

(* Mealy (o mezcla, con FSM.sal): la salida de cada paso (|s| salidas) *)
Fixpoint wordS {S : Type} (d : S -> nat -> S) (o : S -> nat -> O) (x : S) (s : list nat)
    : list O :=
  match s with [] => [] | c :: s' => o x c :: wordS d o (d x c) s' end.

Definition word_eq (p0 : P) (s : list nat) : Prop :=
  if moore then wordM dA mA (fst p0) s = wordM dB mB (snd p0) s
  else wordS dA sA (fst p0) s = wordS dB sB (snd p0) s.

Lemma wordM_snoc : forall {S : Type} (d : S -> nat -> S) o s x c,
  wordM d o x (s ++ [c]) = wordM d o x s ++ [o (fold_left d (s ++ [c]) x)].
Proof.
  intros S d o s. induction s as [|a s IH]; intros x c; simpl; [reflexivity|].
  f_equal. destruct s as [|b s'].
  - simpl. reflexivity.
  - rewrite IH. reflexivity.
Qed.

Lemma wordS_snoc : forall {S : Type} (d : S -> nat -> S) o s x c,
  wordS d o x (s ++ [c]) = wordS d o x s ++ [o (fold_left d s x) c].
Proof.
  intros S d o s. induction s as [|a s IH]; intros x c; simpl; [reflexivity|].
  rewrite IH. reflexivity.
Qed.

Lemma run_fst : forall s p, fst (run p s) = fold_left dA s (fst p).
Proof. induction s as [|c s IH]; intros p; simpl; [reflexivity|]. apply IH. Qed.

Lemma run_snd : forall s p, snd (run p s) = fold_left dB s (snd p).
Proof. induction s as [|c s IH]; intros p; simpl; [reflexivity|]. apply IH. Qed.

Lemma word_eq_nil : forall p0, word_eq p0 [] <-> ~ dist p0 [].
Proof.
  intros p0. unfold word_eq, dist. destruct moore; simpl.
  - unfold run. simpl. split.
    + intros H He. injection H as H1. apply (proj2 (eqM_true p0)) in H1. congruence.
    + intros H. destruct (eqM p0) eqn:He; [|contradiction].
      apply eqM_true in He. rewrite He. reflexivity.
  - split; [|reflexivity]. intros _ [s' [c [Hs _]]]. destruct s'; discriminate.
Qed.

Lemma word_eq_snoc : forall p0 s c,
  word_eq p0 (s ++ [c]) <-> word_eq p0 s /\ ~ dist p0 (s ++ [c]).
Proof.
  intros p0 s c. unfold word_eq, dist. destruct moore.
  - rewrite !wordM_snoc. split.
    + intros H. apply app_inj_tail in H. destruct H as [H1 H2]. split; auto.
      rewrite <- run_fst, <- run_snd in H2. apply eqM_true in H2. congruence.
    + intros [H1 H2]. rewrite H1. f_equal. f_equal.
      destruct (eqM (run p0 (s ++ [c]))) eqn:He; [|contradiction].
      apply eqM_true in He. rewrite run_fst, run_snd in He. exact He.
  - rewrite !wordS_snoc. split.
    + intros H. apply app_inj_tail in H. destruct H as [H1 H2]. split; auto.
      intros [s' [c' [Hs He]]]. apply app_inj_tail in Hs. destruct Hs as [<- <-].
      rewrite <- run_fst, <- run_snd in H2. apply eqm_true in H2. congruence.
    + intros [H1 H2]. rewrite H1. f_equal. f_equal.
      destruct (eqm (run p0 s) c) eqn:He.
      * apply eqm_true in He. rewrite run_fst, run_snd in He. exact He.
      * exfalso. apply H2. exists s, c. auto.
Qed.

(* la definición de libro, en términos de «distinguir»: las salidas coinciden con s ⇔
   ningún prefijo de s distingue *)
Lemma word_eq_prefixes : forall p0 s,
  word_eq p0 s <-> forall t u, s = t ++ u -> ~ dist p0 t.
Proof.
  intros p0 s. induction s as [|c s IH] using rev_ind.
  - rewrite word_eq_nil. split.
    + intros H t u Htu. symmetry in Htu. apply app_eq_nil in Htu. destruct Htu as [-> _].
      exact H.
    + intros H. apply (H [] []). reflexivity.
  - rewrite word_eq_snoc, IH. split.
    + intros [H1 H2] t u Htu. destruct (snoc_cases u) as [->|[u' [c' ->]]].
      * rewrite app_nil_r in Htu. subst t. exact H2.
      * rewrite app_assoc in Htu. apply app_inj_tail in Htu. destruct Htu as [Htu _].
        apply (H1 t u'). exact Htu.
    + intros H. split.
      * intros t u Htu. apply (H t (u ++ [c])). rewrite Htu, app_assoc. reflexivity.
      * apply (H (s ++ [c]) []). rewrite app_nil_r. reflexivity.
Qed.

Lemma valid_prefix : forall t u, valid (t ++ u) -> valid t.
Proof. intros t u H. unfold valid in *. apply Forall_app in H. tauto. Qed.

(* Equivalencia: ninguna secuencia distingue ⇔ las salidas coinciden con toda secuencia *)
Theorem spec_equivalentes : forall p0,
  (forall s, valid s -> ~ dist p0 s) <-> (forall s, valid s -> word_eq p0 s).
Proof.
  intros p0. split.
  - intros H s Hv. apply word_eq_prefixes. intros t u ->. apply H.
    eapply valid_prefix. exact Hv.
  - intros H s Hv. apply (proj1 (word_eq_prefixes p0 s) (H s Hv) s []).
    rewrite app_nil_r. reflexivity.
Qed.

(* Secuencia más corta: «distingue y ninguna más corta distingue» ⇔ «las salidas difieren
   y con toda secuencia más corta coinciden» *)
Theorem spec_mas_corta : forall p0 s, valid s ->
  (dist p0 s /\ forall s', valid s' -> length s' < length s -> ~ dist p0 s') <->
  (~ word_eq p0 s /\ forall s', valid s' -> length s' < length s -> word_eq p0 s').
Proof.
  intros p0 s Hv. split.
  - intros [Hd Hs]. split.
    + intros Hw. apply (proj1 (word_eq_prefixes p0 s) Hw s []); auto.
      rewrite app_nil_r. reflexivity.
    + intros s' Hv' Hl. apply word_eq_prefixes. intros t u ->. apply Hs.
      * eapply valid_prefix. exact Hv'.
      * rewrite app_length in Hl. lia.
  - intros [Hw Hs]. split.
    + destruct (final p0 s) eqn:Hf; [apply final_spec; exact Hf|].
      exfalso. apply Hw. destruct (snoc_cases s) as [->|[s' [c ->]]].
      * apply word_eq_nil. intros Hd. apply final_spec in Hd. congruence.
      * apply word_eq_snoc. split.
        -- apply Hs; [eapply valid_prefix; exact Hv | rewrite app_length; simpl; lia].
        -- intros Hd. apply final_spec in Hd. congruence.
    + intros s' Hv' Hl Hd. apply (proj1 (word_eq_prefixes p0 s') (Hs s' Hv' Hl) s' []); auto.
      rewrite app_nil_r. reflexivity.
Qed.

(* Los resultados, en términos de la definición de libro *)
Corollary check_none_libro : forall p0 l,
  check_none p0 l = true -> forall s, valid s -> word_eq p0 s.
Proof. intros p0 l H. apply spec_equivalentes. apply (check_none_sound p0 l H). Qed.

Corollary check_seq_libro : forall p0 cx,
  check_seq p0 cx = true <->
  valid cx /\ ~ word_eq p0 cx /\
  (forall s, valid s -> length s < length cx -> word_eq p0 s).
Proof.
  intros p0 cx. rewrite check_seq_correct. split.
  - intros [Hv H]. split; auto. apply spec_mas_corta; auto.
  - intros [Hv H]. split; auto. apply spec_mas_corta; auto.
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

Definition tabla_bfs (n : nat) (moore : bool) (dA dB mA mB sA sB : list nat)
  (nA nB : nat) (p0 : nat * nat) : bres nat nat :=
  bfs nat nat nat Nat.eq_dec Nat.eq_dec Nat.eq_dec n
    (fun x c => nth0 dA (x * n + c)) (fun y c => nth0 dB (y * n + c)) moore
    (nth0 mA) (nth0 mB) (fun x c => nth0 sA (x * n + c)) (fun y c => nth0 sB (y * n + c))
    (S (nA * nB)) p0.

Print Assumptions check_none_sound.
Print Assumptions check_none_complete.
Print Assumptions check_seq_correct.
Print Assumptions bfs_correct.
Print Assumptions bfs_termina.
Print Assumptions spec_equivalentes.
Print Assumptions spec_mas_corta.
Print Assumptions check_none_libro.
Print Assumptions check_seq_libro.
