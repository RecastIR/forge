; QF_BV definitions for argv_proof.py. D is a machine dword, Q a qword.
(set-logic QF_BV)
(define-sort D () (_ BitVec 32))
(define-sort Q () (_ BitVec 64))
(define-fun none () D #xffffffff)
(define-fun zero () D #x00000000)
(define-fun one () D #x00000001)
(define-fun null () Q #x0000000000000000)
(define-fun four () Q #x0000000000000004)
(define-fun eight () Q #x0000000000000008)
(define-fun inc ((x D)) D (bvadd x one))
(define-fun wide ((x D)) Q ((_ sign_extend 32) x))
(define-fun scale ((x D)) Q (bvshl (wide x) #x0000000000000003))
(define-fun between ((lo D) (x D) (hi D)) Bool (and (bvsle lo x) (bvsle x hi)))

(declare-const n D)
(declare-const i D)
(declare-const a D)
(declare-const b D)
(declare-const c D)
(define-fun count-ok () Bool (between one n #x00007fff))
(define-fun idle ((x D) (y D)) Bool (and (= x none) (= y none)))
(define-fun paired ((x D) (y D)) Bool (and (bvsle one x) (bvslt x y)))
; At da8a the pending option run, if any, is strictly behind the cursor.
(define-fun scan ((x D) (y D) (p D)) Bool
  (and (between one p n)
       (or (idle x y)
           (and (bvsle one x) (bvslt x p) (= y none))
           (and (paired x y) (bvslt y p)))))
; At db26, including resuming a nonempty short cluster, the run can start here.
(define-fun active ((x D) (y D) (p D)) Bool
  (and (bvsle one p) (bvslt p n)
       (or (idle x y) (and (paired x y) (bvsle y p)))))
(define-fun ordered ((x D) (y D) (z D)) Bool
  (and (paired x y) (bvslt y z) (bvsle z n)))
(define-fun rewind ((x D) (y D) (z D)) D (bvsub z (bvsub y x)))
(define-fun second () D (inc (inc i)))
(define-fun mark () D (ite (and (distinct a none) (= b none)) i b))

; Allocation at 1322. Arithmetic is sign extended before adding to a guest VA.
(declare-const image Q)
(declare-const v Q)
(define-fun image-end () Q (bvadd image #x000000000008a000))
(define-fun cell () Q (bvadd image #x000000000001c1e0))
(define-fun global-v () Q (bvadd image #x0000000000024030))
(define-fun global-n () Q (bvadd image #x0000000000024038))
(define-fun stack () Q #x0000000070000000)
(define-fun stack-end () Q #x0000000070001000)
(define-fun saved-n () Q #x0000000070000ef0)
(define-fun saved-v () Q #x0000000070000ef8)
(define-fun bytes () Q (scale (inc n)))
(define-fun end () Q (bvadd v bytes))
(define-fun slot ((x D)) Q (bvadd v (scale x)))
(define-fun apart ((p Q) (hi Q) (q Q) (limit Q)) Bool
  (or (bvule hi q) (bvule limit p)))
(define-fun layout () Bool
  (and (bvult image image-end) (apart image image-end stack stack-end)))
(define-fun separate () Bool
  (and (distinct v null) (bvult v end)
       (apart v end image image-end) (apart v end stack stack-end)))
(define-fun in-vector ((x D)) Bool
  (and (bvule v (slot x)) (bvult (slot x) (bvadd (slot x) eight))
       (bvule (bvadd (slot x) eight) end)))
(define-fun misses ((p Q) (where Q)) Bool
  (apart p (bvadd p eight) where (bvadd where eight)))
(define-fun interior ((x D)) Bool
  (and (in-vector x) (bvule (slot one) (slot x))
       (bvule (bvadd (slot x) eight) (slot n))
       (misses (slot x) cell) (misses (slot x) saved-v) (misses (slot x) saved-n)))

; A load after a possible partial overwrite yields an arbitrary value on overlap.
(declare-const dest Q)
(declare-const width Q)
(declare-const unknown-q Q)
(declare-const unknown-d D)
(define-fun untouched ((loc Q) (size Q)) Bool
  (apart dest (bvadd dest width) loc (bvadd loc size)))
(define-fun reload-v ((loc Q)) Q (ite (untouched loc eight) v unknown-q))
(define-fun reload-n ((loc Q)) D (ite (untouched loc four) n unknown-d))
(define-fun write-ok () Bool (bvult dest (bvadd dest width)))
(define-fun off-image () Bool (apart dest (bvadd dest width) image image-end))
(define-fun off-stack () Bool (apart dest (bvadd dest width) stack stack-end))
(define-fun off-heap () Bool (apart dest (bvadd dest width) v end))

; Object identity is an address space and allocation ID, never a guest VA.
(declare-const space Q)
(declare-const id Q)
(declare-const current-space Q)
(declare-const current-id Q)
(declare-const current-size Q)
(declare-const current-base Q)
(declare-const private-live Bool)
(declare-const sentinel Q)
(define-fun token ((ptr Q) (count D)) Bool
  (and private-live (distinct id null) (= current-space space) (= current-id id)
       (= current-base v) (= current-size bytes) (= ptr v) (= count n) (= sentinel null)))

; d4e2-d578. g ranges over a conservative superset of the Euclidean outputs.
(declare-const g D)
(declare-const j D)
(declare-const k D)
(define-fun left () D (bvsub b a))
(define-fun right () D (bvsub c b))
(define-fun span () D (bvsub c a))
(define-fun limit () D (bvadd b g))
(define-fun next () D (ite (bvslt k b) (bvadd k right) (bvsub k left)))
