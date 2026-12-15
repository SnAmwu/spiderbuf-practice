# a9 body transform — byte-level algorithm description

Status: **SOLVED — pure-Python byte-exact reimplementation, no emulator**
(2026-11-15).  `deliver/a9_cipher.py` reproduces real-device `P` from
`(comp, key16, branch)` with zero emulator/device dependencies:

* 30/30 captured `(comp, key16, branch) → P` pairs byte-identical, and
  **30/30 decrypt back to the original zlib stream** (`artifacts/verify_pure_proof.py`,
  `unicorn imported: False`)
* `deliver/a9_cipher.py --all` → **57 PASS / 0 FAIL / 12 SKIP** (12 SKIP =
  `tag%3==2`, the one unreconstructed branch)
* 27/27 device battery vectors; 320/320 block round-trips
* self-contained: runs with `artifacts/` deleted (`artifacts/check_standalone.py`)

Algorithm identity: **a Twofish variant** (§13.1).  §1–§11 record the forensic
path and the measured evidence for each claim; §12 is an intermediate snapshot
(superseded); §13–§14 are the authoritative final description, incl. the exact
key schedule, T-table construction, branch difference and padding rule.

Project: `projects/keeta_3_14_200` (Keeta, iOS). Binary `ipa/Keeta.orig`
(arm64, imagebase `0x100000000`). All addresses are absolute VAs.

---

## 1. Call graph (as executed)

```
0x1002f4654  selector (tag%3)
   ├─ reads *(int*)0x105151570 (per-process tag); tag%3 == 0 -> branch 0 (w5=1)
   │                                              tag%3 == 1 -> branch 1 (w5=0)
   └─ 0x10038d56c(ctx_obj, in_ptr, in_len, &key_std_string, out_len_ptr, w5)
        ├─ 0x10038d508  singleton getter: SAKGuard-decrypts 16 B from
        │                0x10350dc10 seed 0x85 -> b"0102030405060708" (fixed IV)
        ├─ 0x10038b7b0  vm276 wrapper -> jg_vmp blob 0x10350c834 (276 B)
        │                args (ctx, key16, iv16, 1, branch_flag)
        │                = builds the cipher context (~62.6 k emulated insns)
        ├─ 0x10038d358  vm700 wrapper -> jg_vmp blob 0x10350c948 (700 B)
        │                args (ctx, in_ptr, in_len, out_ptr, out_cap)
        │                = runs the block loop
        ├─ 0x10038d344  out_cap = (((*(u32*)(ctx+0x10b0)) & 1) << 4 + in_len) & ~0xF
        └─ malloc(out_cap) -> returns P   (P = the base64 payload of `a9`)
```

The 5th selector argument `w5` is **not** a padding/capacity flag — it is the
branch flag handed to vm276 (which value 1 → branch 0, 0 → branch 1). Proven by
`artifacts/flag_sweep.py`: same (key, IV, input) with vm276 arg4 = 1 yields the
`a9ctx1` device bytes, with arg4 = 0 the `a9blk1` device bytes.

`jg_vmp` is a typed-bytecode VM (`N6jg_vmp4TypeE`, `N6jg_vmp11IntegerTypeE`,
`StructType`, `PointerType`, `FunctionType`, `ArrayType`, `VectorType` typeinfo
at `0x104fbf178..0x104fbf390`), but the cipher mathematics lives in ordinary
native functions it calls through the globals function-pointer table
`0x1042adb00`:

| slot | address | role |
|---|---|---|
| +0x000 | `0x10038b7b0` | vm276 wrapper |
| +0x008 | `0x10038b61c` | S-box init |
| +0x010 | `0x10504eed5` | S-box A (256 B) |
| +0x020 | `0x10038b7f0` | key schedule (len 0x348) |
| +0x030 | `0x10038c1ec` | ENCRYPT (len 0x8a4) |
| +0x038 | `0x10038ca90` | DECRYPT (len 0x8a4) — never reached by the a9 blobs |
| +0x040 | `0x10038d358` | vm700 wrapper |
| +0x050 | `0x104fbf010` | 64-byte nibble table A |
| +0x058 | `0x10038bb38` | round function (len 0x288, 4 T-table lookups) |
| +0x080 | `0x10038d3d8` | S-box expander (64 nibbles → 256 B) |
| +0x088 | `0x10038b69c` | T-table builder (len 0x114) |
| +0x090 | `0x10038d344` | out_cap = round16(in_len + 16·flag) |
| +0x098 | `0x10038bdc0` | second table builder (len 0x42c) |

Measured native dispatch counts per run (`artifacts/round_probe.py`, key
`89e2c53c5db8fb35551b86894b6d9588`, branch 0):

* setup (vm276): sbox-init ×1, key-schedule ×1, **round function ×40**,
  T-table builder ×1, table builder 2 ×1, sbox expander ×2
* block phase (vm700): **ENCRYPT ×1.00 per 16-byte block** (2/3/6 blocks →
  2/3/6 calls)

⇒ the 40 round-function calls happen *once, during key setup*; the per-block
work is entirely `0x10038c1ec`.

---

## 2. Context layout (measured, `artifacts/a9_ctx_anatomy.json`)

Allocated by `0x10038d56c` as a `0x10C0`-byte stack scratch (`mov x8,sp;
mov x9,#-0x10c0; add x24,x8,x9; mov sp,x24` at `0x10038d684`) and used
directly as the cipher context by both blobs.

| range | content |
|---|---|
| `ctx[0x0000:0x0010]` | CBC chaining state: **IV on entry**, last cipher block on exit |
| `ctx[0x0010:0x0410]` | T-table T0 — 256 little-endian u32 |
| `ctx[0x0410:0x0810]` | T-table T1 |
| `ctx[0x0810:0x0C10]` | T-table T2 |
| `ctx[0x0C10:0x1010]` | T-table T3 |
| `ctx[0x1010:0x1090]` | round-key words 0..31 (see §4 for the 40-word split) |
| `ctx[0x1090:0x10B0]` | round-key words 32..39 — *in the same 40-word block* |
| `ctx[0x10B0:0x10B4]` | tail flag word = `0x00000001` after vm276; feeds `0x10038d344` |

> **Correction to the earlier working note**: the T-tables start at `ctx+0x10`,
> not `ctx+0x0`, and the round keys start at `ctx+0x1010`, not `ctx+0x1000`.
> The 16 bytes at `ctx+0x0` are the CBC state. Everything is shifted by exactly
> `0x10` because the VM reserves the IV/chaining word at the front.

Tables (branch 0, key `89e2c53c…`):

```
T0 word0 = 3d3d50da   T1 word0 = 679c1313
T2 word0 = ad1aada0   T3 word0 = f090c0f0
```

* each table has 256 distinct u32 words;
* per table the four byte lanes are `[256,64,256,256]` (T0), `[256,256,64,256]`
  (T1), `[64,256,256,256]` (T2), `[64,256,256,64]` (T3) distinct values — i.e.
  the classic T-table `(S[x]·M)` shape where two of the four byte lanes repeat;
* lane-equal pairs inside a table: `T0: lane2==lane3`, `T1: lane0==lane1`,
  `T2: lane1==lane3`, `T3: lane0==lane3` → each table is built from **one
  256-byte S-box** plus a rotation/byte-duplication pattern (a AES-style T-box,
  but with a custom S-box and a custom rotation);
* tables are **key-dependent**: two different 16-byte keys give 4086/4096
  differing T-table bytes ⇒ the T-tables are rebuilt from the key, they are not
  a static constant.

S-boxes (statically derivable, no device needed — lead's derivation, cross-checked
against the emulator's live ctx):

```
S-box A = a967b3e804fda3769a928078e4ddd1380dc6359818f7ec6c43753726fa139448…
S-box B = 75f3c6f4db7bfbc84ad3e66b457de84bd632d8fd3771f1e1300ff81b87fa063f…
nibble table A @0x104fbf010 = 0801070d060f0302000b05090e0c0a040e0c0b08010203050f040a06070009
                              0d0b0a050e060d09000c080f03020407010d070f040102060e090b030008050c0a
nibble table B @0x104fbf050 = 02080b0d0f07060e03010904000a0c05010e020b040c0307060d0a050f090008
                              040c07050106090a000e0d08020b030f0b0905010c030d0e0604070f0200080a
```

---

## 3. Round structure (measured by read tracing)

`artifacts/probe_seq.py` — ordered ctx access log for one 16-byte block
(IV = `0102030405060708`, plaintext = 15 zero bytes + PKCS#7 `0x01`):

```
RK40  X[0..15]  RK00 RK01 RK02 RK03
[T0 T1 T2 T3] [T0 T1 T2 T3]  RK08 RK09
[T0 T1 T2 T3] [T0 T1 T2 T3]  RK10 RK11
...                                   (16 groups of 8 lookups)
[T0 T1 T2 T3] [T0 T1 T2 T3]  RK38 RK39
RK04 RK05 RK06 RK07
```

Counts per 16-byte block, identical for every length class tested (15/16/31/32/63
bytes ⇒ 1/2/2/3/4 blocks):

| item | per block |
|---|---|
| 4-byte T-table lookups | **128** |
| round-key word reads | **40** |
| 1-byte ctx reads (CBC state copy) | 16 |
| tail flag read (`ctx+0x10B0`) | 1 |
| ENCRYPT native calls | **1** |

⇒ **16 rounds per block, 8 T-lookups (2 output words = 8 bytes) per round,
2 round-key words per round**, plus 16 bytes of input whitening and 16 bytes of
output whitening (see §4). 16 × 8 = 128 lookups ✓, 2 × 16 = 32 round-key words
+ 8 whitening words = 40 ✓.

### 3.1 Exact round-1 mapping (differentially proven)

`artifacts/probe_map.py`: IV = 0 (so the CBC state equals the plaintext), flip
each plaintext byte by `0x01`, and see which lookup index moves. All-zero block
gives the whitened byte directly (`idx == rk_byte`) because `p^0 ^ rk = rk`.

Round 1, lookups 0..7 (tables in order `T0,T1,T2,T3` twice):

| lookup | table | index source |
|---|---|---|
| 0 | T0 | `p[0] ^ rk0` |
| 1 | T1 | `p[1] ^ rk1` |
| 2 | T2 | `p[2] ^ rk2` |
| 3 | T3 | `p[3] ^ rk3` |
| 4 | T0 | `p[7] ^ rk7` |
| 5 | T1 | `p[4] ^ rk4` |
| 6 | T2 | `p[5] ^ rk5` |
| 7 | T3 | `p[6] ^ rk6` |

i.e. **word A = T0[b0]^T1[b1]^T2[b2]^T3[b3]** with `b_i = state[i]^rk_i`, and
**word B = T0[b7]^T1[b4]^T2[b5]^T3[b6]** — state word 1 with its byte order
rotated by one (`b3,b0,b1,b2`). The four bytes of the second lookup word never
mix with bytes 4..7 of another word: round 1 consumes exactly `state[0..8)`.

Round 2 (lookups 8..15) reacts to every bit of `p[0..7]` (because it consumes
round-1's output) **and** to exactly one byte of `p[8..16)` per lookup:

| lookup | extra plaintext byte |
|---|---|
| 8 | p[9] |
| 9 | p[10] |
| 10 | p[11] |
| 11 | p[8] |
| 12 | p[15] |
| 13 | p[12] |
| 14 | p[13] |
| 15 | p[14] |

⇒ each round XORs a *rotated* word of the not-yet-consumed half into the
substitution input before the table lookup (the same rotate-by-one shape as
round 1). The halves alternate: odd rounds consume `state[0..8)`, even rounds
consume `state[8..16)`, 16 rounds total. This is **not** AES: AES's T-table
rounds mix one byte from each of four words (`w0,w5,w10,w15`), while here each
lookup word uses four bytes of a *single* 32-bit word plus a rotated word from
the other half.

**OPEN (small)**: the exact F-algebra of rounds 3..16 (the rotation constants and
which half feeds which) is not needed to use the transform and is being pinned by
the lead's native port of `0x10038c1ec`; the emulator remains the authority and
the read traces above are the acceptance vectors.

---

## 4. Key schedule (measured shape)

The key schedule `0x10038b7f0` runs once per context (inside vm276) and calls the
round function `0x10038bb38` **exactly 40 times**, writing **40 u32 words** at
`ctx[0x1010:0x10B0)`. The 40 words are not consumed in linear order; the read
order per block is

```
RK00 RK01 RK02 RK03 | RK08 RK09 | RK10 RK11 | … | RK38 RK39 | RK04 RK05 RK06 RK07
```

which gives the intended layout:

| words | meaning |
|---|---|
| `RK00..RK03` (`ctx[0x1010:0x1020)`) | **pre-whitening** round key (16 bytes, XORed with the CBC state before round 1) |
| `RK08..RK39` (`ctx[0x1020:0x10A0)`) | 16 round keys × 2 words, in round order |
| `RK04..RK07` (`ctx[0x10A0:0x10B0)`) | **post-whitening** round key (16 bytes, XORed after round 16) |

Measured round keys (key `89e2c53c5db8fb35551b86894b6d9588`, branch 0):

```
00: 2aa5e42e 7f86946c 7192665a f6711d8a 8cf5d0ba c00dba69 301ccf6e dfc47410
08: 1178ff06 9957871c 4cd562f4 0180f932 376264bb 5d56fd47 e5495871 3a7d3b30
16: d8be7993 74c6e256 a91ac99e 0564fe58 69f5bcf8 3b942cd6 830c31d0 496b14e8
24: ba6a971e afa92883 2134aab1 8f1f043d 3a878042 90f030ec e879fcd0 31df3a16
32: e373853a 9c2c2fb3 74ed9cd6 7b1e0dc1 59ade45e 2fe6a4aa 565b2604 01fe2770
```

Key material actually consumed:

* **exactly 16 bytes** — `ctx[0x10:0x10B0)` is bit-identical when key bytes
  16..47 are changed (`artifacts/round_probe.py` P2). The selector's key
  *string* is 16 bytes long (`cmp x9,#0x10` at `0x10038d72c`), and the 48-byte
  K48 buffer it points into is sliced by the caller.
* the 16 bytes fed to vm276 are **`K48[0:16]`**, i.e. one byte *before* the
  `std::string` data pointer the selector passes (`K48[1:17]`). Verified inside
  a capture: `SEL.key=e4913d0cb8a861551b86894b6d9588 00` ←
  `KEY.key=d8e4913d0cb8a861551b86894b6d9588…`, 15/15 SEL rows
  (`artifacts/chk_keysel.py`).
* **How the 16 key bytes are produced** (`artifacts/verify_key16.py`, run over
  **all 233** a9 `KEY` records in `capture/`): the key wrapper `0x100304618`
  returns a 48-byte buffer, but only its **first 16 bytes** are written by the
  transform:

  ```
  key16  = K48[0:16] = a1_bytes ^ A0[0:16]
  A0     = e8d5a00569deca570d56dfcb182ddded
           abb86cef6764da63c8518b5894758ef0
           436dccea0eba1034c50754938c58531d          (48 B)
  a1     = KEY.a1, 16 ASCII bytes = 8 hex chars + "XMYBS@He"
  ```
  Measured: `K48[0:16] == a1 ^ A0[0:16]` **233/233**; the `a3=25`/`a4="He"`
  continuation `(a1+"25He")[i] ^ A0[i%16]` matches **0/233** at bytes 16..20 and
  beyond — `K48[16:48]` is *not* derived at all (it is partly uninitialised heap
  content: variants contain recurring pointer-looking words `0x00003251`,
  `0x000021a1`, and one variant is all zero). So `a3`/`a4` only influence bytes
  that nothing consumes; **the cipher key is fully determined by `a1`.**
* Consequence: `key16[8:16] = "XMYBS@He" ^ A0[8:16]` is a **constant**
  `551b86894b6d9588` for every key, and `key16[0:8]` is the only variable part.
  All 45 distinct keys observed have that same tail, which is why every observed
  key16 ends in `551b86894b6d9588` (e.g. `d8e4913d0cb8a861` + `551b86894b6d9588`).
* The selector's `std::string` holds `K48[1:17]` (one byte *after* the true key
  start), which is why `SEL.key` alone is insufficient and the first key byte
  must be reconstructed.

**SOLVED** (2026-11-15): the derivation is the generic Twofish `h()` key schedule —
`Me=key16[0:16]`, `Mo=key16[4:16]`, `A=g(2m,Me)`, `B=ROL8(g(2m+1,Mo))`,
`K[2m]=A+B`, `K[2m+1]=ROL9(A+2B)`; verified `0/40 bad` against the 40 measured words
for 7 `(key,branch)` pairs. Implementation: `artifacts/tf_pure.py::key_schedule`,
shipped inside `deliver/a9_cipher.py::_tables_and_keys`. See §13.1/§14.2.

### 4.1 Branch 0 vs branch 1

Same key, same IV, same input ⇒ different output. Measured difference in the
built context (`artifacts/a9_ctx_anatomy.json` Q3):

| region | differing bytes |
|---|---|
| CBC state `ctx[0:16]` | 0 / 16 |
| T-tables `ctx[0x10:0x1010]` | 2304 / 4096 |
| round keys `ctx[0x1010:0x10B0]` | 139 / 160 |
| tail flag | 0 / 16 |

Per-table lane diff for branch 0 vs 1:
`T0 [0,192,192,192]`, `T1 [192,192,192,0]`, `T2 [192,192,0,192]`,
`T3 [192,0,192,192]` — i.e. exactly **192 of 256 entries in three lanes of every
table change, while one lane never changes**, and the unchanged lane is precisely
the one duplicated inside that table.

**Refined cause (2026-11-15, after the pure port):** the branch difference is a
*single* build1 constant. The base-table builder `0x10038b69c` takes
`W=(W0,W1)`; the VM passes `W=(0,0xBC)` for `tag%3==0` and `W=(0,0xB4)` for
`tag%3==1`. Everything downstream (RS key material, the `h()` maps of build2, the
40 subkeys) is **identical** across branches — `artifacts/sched3.json` shows the
same `h[lane]` permutations for both branches of a key, and the same
`K[0..39]`; only the four base tables (and hence the final tables) move. So
branch 1 is *not* "a different S-box set", it is the same construction with one
16-bit MDS-multiply constant changed (`0xBC` vs `0xB4`).

`enc(0^16)` with IV = 0:
branch 0 → `f21536124cf1b7eaf26ea7d281fdd213`,
branch 1 → `0594ae367f7254f67f1378a0f449d546`.

Both branches share the CBC mode, the PKCS#7 rule, and the 16-round /
128-lookup / 40-round-key structure.

---

## 5. Mode of operation, padding, output length

* **CBC**, chaining state at `ctx[0:16]`. Proof (`artifacts/round_probe.py` P4):
  `E(IV=A, P=0)[0:16] == E(IV=B, P=A^B)[0:16] == aedbd6401a6629efbc055e7153f38477`.
* **IV is a fixed constant, not random**: `0x10038d508` SAKGuard-decrypts 16
  bytes from `0x10350dc10` with seed `0x85` → `0102030405060708` (ASCII). This
  is why the transform is deterministic across refreshes.
  (`0x10350d0c0`, 0x58 earlier, decrypts to a different constant
  `7cf56964be84d9f0b6f8a74f157e7021` — it is *not* the IV; using it was the
  original bug in my first harness.)
* **Padding**: always PKCS#7 with a full block added when the input is already
  aligned. Formula (from `0x10038d344`, `ldr w8,[x0,#0x10b0]; ubfiz
  w8,w8,#4,#1; add x8,x8,x1; and x0,x8,#~0xF`) and verified for both branches:

  ```
  out_len = ((flag & 1) << 4) + in_len   &  ~0xF      (flag = ctx[0x10B0] & 1 = 1)
  ```

  Measured: 15→16, 16→32, 31→32, 32→48, 43→48, 63→64, 154→160, 202→208,
  478→480, 479→480, 480→496, 483→496, 532→544, 536→544. Equivalently
  `out_len = (in_len // 16 + 1) * 16`.
* vm700's 5th argument is the **output capacity in bytes**; the caller passes
  exactly `out_len`. If capacity < required, the native returns immediately and
  writes nothing (measured: 48 for a 160-byte output ⇒ 37 253 emulated insns,
  zero output bytes). Capacity ≥ required is accepted (160 and 688 both work).
* The pad bytes are encrypted (output has ~99 % non-zero bytes), so the PKCS#7
  trailer is not visible on the wire.

---

## 6. Where the `a9` bytes come from

```
DEF.deflated (zlib)  --[a9 block transform, branch b]-->  P  --[SAKGuard b64]-->
plaintext a9 = hex8(prefix) + base64(P)
```

* `len(P) = (len(comp)//16 + 1) * 16`
* branch selection = `*(int*)0x105151570 % 3`: 0 → branch 0 (`w5=1`),
  1 → branch 1 (`w5=0`), 2 → a different VM path
  (`0x100304088`, blob `0x1034de8a8`, 528 B) not covered here.
* key16 = `K48[0:16]`, `K48` as in §4.

---

## 7. Proof: emulation oracle vs real device bytes

`artifacts/a9_oracle_emul.py` exposes

```python
encrypt(key16: bytes, iv16: bytes, data: bytes, branch: int) -> bytes
decrypt(key16: bytes, iv16: bytes, blob: bytes, branch: int) -> bytes
```

with **no captured context** as input: it runs vm276 (blob `0x10350c834`) to
build the context from `(key16, iv16, branch)`, then vm700 (blob `0x10350c948`)
over `data`. It needs two stub implementations that `scripts/vm_uni.py` lacks —
`_bzero` and `___dynamic_cast` (itanium single-inheritance base walk). Without
them the interpreter loops forever and only the first output block is written.

Validation (`artifacts/oracle_validate_stdout.txt`):

```
candidate VM keys: 42 ; device IV = 30313032303330343035303630373038
=== battery 1: artifacts/a9_oracle_vectors.json (chosen inputs, a9oracle8 capture)
  OE_SNAP regenerated ctx[0:0x30] matches device snapshot: True
  OE_VEC  inLen=43 cap=48 PASS
  OE_T    12/12 PASS  (base, b0_01, b0_80, b5_01, b15_01, b16_01, b42_01,
                       lin_A, lin_B, lin_X, base2, b0_01_on2)
=== battery 2: artifacts/a9_blk_vectors2.json (14 real-traffic vectors, all branch 1)
  [00] 43→48 (8ce1996…), [01][03][04][05][06][07][08] 479→480 (dce2c13…),
  [02] 154→160 (d8e4913…), [09][10] 532→544 (dee6c53…),
  [11][12][13] 536→544 (8eb1983…) — ALL PASS
ORACLE VALIDATION TOTAL: 27 PASS / 0 FAIL / 0 SKIP
```

Structural checks on the oracle (all consistent with a strong block cipher, not
a stream/permutation):

* not affine over GF(2) (`E(a)^E(b) != E(a^b)^E(0)`)
* one input bit change ⇒ all 16 output bytes change (full diffusion)
* sweeping one input byte over 0..255 gives 256 distinct outputs; out[0] takes
  161 distinct values ⇒ no byte-permutation / no per-byte independent map

### 7.1 Second, independent battery: `deliver/a9_cipher.py` self-test

`deliver/a9_cipher.py` re-derives the triples straight from the raw hook
captures (no pre-baked JSON) and re-checks them.  Result of the final pure
backend (`artifacts/a9_cipher_final_all.txt`):

```
  a9sel1_device.jsonl          -> 4 testable pairs (SEL.key==K48[1:17]: 4/4)
  a9blk1_device.jsonl          -> 3 testable pairs (SEL.key==K48[1:17]: 3/3)
  ... (14 captures with a9 pairs) ...
  batteries (2 json files)     -> 27 testable pairs
SELFTEST: 57 PASS / 0 FAIL / 12 SKIP
```

The 12 SKIPs are `tag%3==2` rows (branch 2, the other VM wrapper) — counted, not
silently dropped.  Coverage of the PASS set: both branches (branch 0 from
a9sel1/a9ctx1/a9oracle8, branch 1 from a9blk1/blk_vectors2) and every observed
length class — 43→48, 154→160, 202→208, 478→480, 479→480, 480→496, 483→496,
532→544, 536→544.  Encryption **and** decryption are exercised (see §13.2).

Two capture-join traps had to be fixed to get there; both are properties of the
hook data, not of the cipher:

1. **Pointer addresses are reused across refreshes.**  Mapping
   `SEL_OUT.ret → B64` globally mis-pairs rows (a9sel1 reuses `0x108345da0` for
   two different outputs, 33 ms apart).  Join by append order instead:
   `SEL` → next `SEL_OUT` with the same `n` → next `B64`, and locate the `DEF`
   by the nearest preceding row with `outPtr == SEL.x0`.
2. **Some captures interleave K48 records from the separate key-VM self-test**
   (their `a1` is a UUID-like 40-char string and their K48 is not the a9 key).
   The a9 records are exactly the ones with `a1` = 8 hex chars + `"XMYBS@He"`
   (16 bytes) and a 48-byte K48.  With that filter, `SEL.key == K48[1:17]`
   cross-checks 11/11 testable pairs.

### 7.2 Decryption is not reachable through the blobs

The captured blobs only ever call the ENCRYPT native `0x10038c1ec`. The inverse
native `0x10038ca90` exists (same size, globals slot `0x1042adb00+0x38`, idx 7)
but no observed bytecode path selects it.  Experiment
(`artifacts/dec_via_native.py`): patch the ENCRYPT slot (`0x1042adb00+0x30`,
idx 6) to point at `0x10038ca90` and feed a captured `P` back through vm700 —
output is all zeros, i.e. the native is not a drop-in (the VM prepares
encrypt-mode tables/state only).  So `a9_decrypt` needs the pure-Python port of
the block core, which is exactly what inverts it.

**RESOLVED (2026-11-15):** the pure inverse is implemented and proven —
`deliver/a9_cipher.py::a9_decrypt` runs `_dec_block` (exact inverse of
`_enc_block`) + CBC + PKCS#7 unpad, and `artifacts/verify_pure_proof.py` shows
**30/30 captured `P` decrypt back to `comp`, all 30 zlib-valid**, plus 320/320
random block round-trips.  No emulator involved.

---

## 8. Proven vs open

Proven (address + byte diff for each):

1. iv = `0102030405060708` from `0x10350dc10` seed `0x85` (`0x10038d508`).
2. key16 = `K48[0:16]`, K48 formula, 15/15 SEL↔KEY cross-check.
3. ctx layout: CBC state @0, four 256-word T-tables @0x10/0x410/0x810/0xC10,
   40 round-key words @0x1010, tail flag @0x10B0.
4. 16 rounds × 8 T-lookups × 4-byte = 128 lookups per block; ENCRYPT native
   called exactly once per block; 40 round-function calls during key setup.
5. round-1 and round-2 byte→lookup mapping (differential trace).
6. pre/post whitening assignment of round-key words 0..3 and 4..7.
7. CBC linkage; fixed IV; `out_len = (in_len//16 + 1) * 16`; PKCS#7 with full
   block; capacity semantics.
8. branch flag = vm276 arg 4 (1 → branch 0, 0 → branch 1); the branch difference
   is exactly one build1 constant `W1` (`0xBC` vs `0xB4`), everything downstream
   identical (§4.1).
9. End-to-end: 27/27 device outputs reproduced from `(key16, iv16, data, branch)`
   by `artifacts/a9_oracle_emul.py --validate`; **57 PASS / 0 FAIL / 12 SKIP**
   by `deliver/a9_cipher.py --all` (pure backend, captures parsed from scratch);
   and 30/30 encrypt + 30/30 decrypt in `artifacts/verify_pure_proof.py` with
   zero emulator imports.
10. Key attribution: `key16 = K48[0:16]` with `SEL.key == K48[1:17]`, verified
    on every joinable pair (11/11) after filtering out the key-VM self-test K48
    records by their `a1` shape.

Open:

* branch 2 (`tag%3 == 2`, wrapper `0x100304088` / blob `0x1034de8a8`, 528 B) —
  the only unreconstructed path; `a9_encrypt`/`a9_decrypt` raise
  `NotImplementedError` for it.

**Closed since this list was written (2026-11-15, see §13/§14):** the full round
algebra (it is a textbook 16-round Twofish Feistel with register rotation, not a
bespoke schedule), the round-key derivation from `key16`, the four key-dependent
T-tables, and the pure-Python `a9_encrypt` **and** `a9_decrypt` (32/32 block
round-trips + 30/30 device pairs decrypt back to a zlib stream).

## 8.1 Deliverables

| path | what |
|---|---|
| `deliver/a9_cipher.py` | **交付入口（纯算，无仿真器）**：`a9_encrypt(comp, key16, branch=0)`, `a9_decrypt(P, key16, branch=0)`, `pad_len`, `pkcs7_pad/unpad`, `k48_from_text`, `key16_from_sel`, `verify`, capture pairing + `__main__` self-test（`--all` = 57 PASS / 0 FAIL / 12 SKIP）；内部 `PureBlock` 自带 q0/q1、RS、T-table、轮密钥、16 轮 Twofish 变体 |
| `artifacts/tf_pure.py` | 纯实现的**参考版/证明工具**：`--check` 对照 7 组 `(key16,branch)` 的 native setup 状态（tables 0/1024 bad、subkeys 0/40 bad）与块输出 |
| `artifacts/verify_pure_proof.py` | 零仿真器判官：屏蔽 `unicorn`/`vm_uni`/`a9_oracle_emul` 后跑全链（30/30 + 27/27 + 320/320） |
| `artifacts/check_standalone.py` | 自包含判官：无 `artifacts/` 目录也能跑 `a9_cipher.py --all` |
| `scripts/vm_a9_uni.py` | 仿真 harness（取证/复核用，非交付依赖）：`--validate` (27/27), `--selftest` (57 PASS/12 SKIP), `--dumpctx KEYHEX [BRANCH]`, `--pair N`, `--pad` |
| `artifacts/a9_oracle_emul.py` | binary-exact oracle：`encrypt(key16, iv16, data, branch)` / `setup_ctx` / `run_ctx`；`--validate` = 27/27；`KeyMap` 把捕获 ctx 反解成 `(key16, branch)` |
| `artifacts/a9_oracle_vectors.json`, `artifacts/a9_blk_vectors2.json` | 两份真机 battery（仅测试输入，非运行依赖） |
| `artifacts/probe_seq.py`, `artifacts/probe_map.py`, `artifacts/probe_tables.py`, `artifacts/ctx_anatomy.py` | §3/§4 的测量脚本 |
| `artifacts/sched3.json`, `artifacts/base_tables.json`, `artifacts/rfcapture.json`, `artifacts/qperm.json` | 反向工程中间证据（h 映射、基础表、round_fn 调用、q0/q1 快照） |

---

## 9. Reproduction commands

```powershell
$env:PYTHONIOENCODING='utf-8'
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\keeta_3_14_200
$py = 'F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe'

& $py -X utf8 -u scripts\vm_a9_uni.py --validate            # 27/27 PASS
& $py -X utf8 -u scripts\vm_a9_uni.py --selftest            # 57 PASS / 12 SKIP
& $py -X utf8 -u scripts\vm_a9_uni.py --pad                 # out-length rule, 11/11
& $py -X utf8 -u scripts\vm_a9_uni.py --dumpctx d8e4913d0cb8a861551b86894b6d9588 0
& $py -X utf8 -u scripts\vm_a9_uni.py --pair 0             # one capture pair
& $py -X utf8 -u artifacts\a9_oracle_emul.py --validate   # 27/27 PASS
& $py -X utf8 -u artifacts\a9_oracle_emul.py --dumpctx    # print ctx layout
& $py -X utf8 -u artifacts\round_probe.py                 # structure probes P1-P7
& $py -X utf8 -u artifacts\ctx_anatomy.py                 # read counts, table algebra
& $py -X utf8 -u artifacts\probe_seq.py                   # ordered access log
& $py -X utf8 -u artifacts\probe_map.py                   # differential round-1 map
```

Supporting artifacts: `a9_oracle_vectors.json`, `a9_blk_vectors2.json`,
`a9_vm_vectors.json`, `a9_pairs.json`, `a9_structure_probe.json`,
`a9_ctx_anatomy.json`, `probe_tables.json`, `probe_map.json`,
`oracle_validate_stdout.txt`.

## 12. 纯算化状态（本轮更新，2026-11-15）

> **注意**：§12 是中途状态（当时分组核心仍依赖 `scripts/a9_enc_pure.py` /
> `a9_ks_pure.py` 这套中间实现，且四张 key-dependent T 表尚未纯算化）。
> **最终形态与权威公式以 §13、§14 为准**；本节保留作过程记录与公式对照。

### 12.1 已逐字节闭环（判官 = 真机 hook 捕获 + unicorn native oracle）

| 环节 | 实现 | 对拍 |
|---|---|---|
| 分组核心 encrypt | `scripts/a9_enc_pure.py::Cipher.encrypt` | 3/3 golden + 40/40 随机块 vs native oracle |
| 分组核心 decrypt | `scripts/a9_enc_pure.py::Cipher.decrypt` | 38/38 往返（`a9_pure_proof.py`），另 20/20 随机块 |
| key schedule（16B key → 40 word） | `scripts/a9_ks_pure.py::schedule` | 40/40 与真机 `ctx[0x1000..]` 逐字一致 |
| 基础 T 表（4×256 word） | `scripts/a9_ks_pure.py::build_tables(SA,SB,M=(0x00,0xBC))` | 256/256 × 4 与 native 完全一致 |
| a9 载荷全链 `comp → P → base64` | `deliver/a9_cipher.py` | 本轮当时 38/38 PASS；收官后同命令为 **57 PASS / 0 FAIL / 12 SKIP**（见 §13.2/§14） |

### 12.2 关键公式（纯 Python 可直接复现）

轮函数（`0x10038bb38`）：`f(x) = T0[S_A[x0]] ^ T1[S_A[x1]] ^ T2[S_A[x2]] ^ T3[S_A[x3]]`、
`g(x) = f(ror(x,24))`；`SA/SB` 见 `artifacts/a9_sboxes_derived.json`（`sbox_a`/`sbox_b`）。

key schedule（`0x10038b7f0`）：`keybuf = key16 || 0x00*52`，20 轮 `i = 0,2,..,0x26`：
```
fi = f(i, 0)      # off=0 → 读 kbuf[0..11]
fj = f(i+1, 4)    # off=4 → 读 kbuf[4..15]（第二次调用基址 +4，这是此前 0/40 的根因）
t2 = ror(fj,24); v1 = t2 + fi; v2 = ror(v1 + t2, 23)
ctx[0x1000+i*4] = v1 ; ctx[0x1004+i*4] = v2
```
其中 `f(j,off)`：
```
a = SA[(SA[j] ^ kbuf[off+8])] ^ kbuf[off+0]
b = SA[(SB[j] ^ kbuf[off+9])] ^ kbuf[off+1]
c = SB[(SA[j] ^ kbuf[off+10])] ^ kbuf[off+2]
d = SB[(SB[j] ^ kbuf[off+11])] ^ kbuf[off+3]
return T0[a] ^ T1[b] ^ T2[c] ^ T3[d]
```

分组加密（`0x10038c1ec`）：15 个半轮 + 末轮，状态 (a,b,c,d)；
半轮 A 更新 (c,d)、半轮 B 更新 (a,b)，交替；第 h 个半轮：
```
p = a (h==0) / ror(a,1) (偶数轮) / ror(c,1) (奇数轮)   # 被 f 消费的一对
t,u = f(p), g(q)
x1 = t + u + K[2h] ; x2 = t + (u<<1) + K[2h+1]
目标字1 = x1 ^ ror(目标字1, 0 if h<2 else 1) ; 目标字2 = x2 ^ ror(目标字2, 31)
```
输入白化 `ctx[0x1000..0x100C]`、输出白化 `ctx[0x1010..0x101C]`；
CBC 链状态 = `ctx[0:16]`，IV = `b"0102030405060708"`；PKCS#7 补齐到 `(n//16+1)*16`。

### 12.3 残余（字段级，已显形）——以下结论已被 §13/§14 取代

> 2026-11-15 收官纠正：本节原有的"四张 key-dependent T 表尚未改写成纯 Python、
> 仍需本地离线 VM replay"已**不再成立**。`deliver/a9_cipher.py` 现在自带完整纯实现
> （`_base_tables` + `_tables_and_keys`），T 表与 40 个轮密钥均由 `key16+branch`
> 直接推出，运行时**不导入 unicorn / 不依赖任何捕获状态**。证据见 §13、§14。

- `branch 2`（`tag%3 == 2`）走另一条 VM wrapper（`0x100304088`，blob `0x1034de8a8`，
  528 B），仍未重建；纯算入口显式抛 `NotImplementedError`，不静默出错。

## 13. 算法身份与去仿真终态（2026-11-15 收官）

### 13.1 身份：**Twofish 变体**（不是 AES/SM4/RC4/自定义 ARX 拼装）

`artifacts/tf_pure.py` 用纯 Python 完整重建了 setup，并逐字节对照 native emulator：

| 环节 | 地址 | 实现要点 |
|---|---|---|
| 基础 T 表 | `0x10038b69c` | 两张磁盘置换 `q0/q1`（`0x10504eed5[0:256]`、`[256:512]`）+ `W=(0,0xBC)`（branch 0）/`(0,0xB4)`（branch 1）；`mix()` = Twofish 的 `t=(W[a&1]^(a>>1))`, `u=(W[t&1]^a^(t>>1))` |
| key 材料 | — | **标准 Twofish RS 矩阵**（GF 多项式 `0x14D`）：`rs_encode(key[8:16])`、`rs_encode(key[0:8])` → `{w0,0,w1,0}` 结构 |
| key-dependent T 表 | `0x10038bdc0` | `T[lane][i] = base[lane][ K[lane] ^ q_out[ K[8+lane] ^ q_in[i] ] ]`，lane 的 `(q_in,q_out)` = `(q0,q0),(q1,q0),(q0,q1),(q1,q1)` |
| key schedule | `0x10038b7f0` | `Me=key[0:16]`、`Mo=key[4:16]`（Twofish Me/Mo 拆分）；20 轮 `A=g(2m,Me)`、`B=ROL(g(2m+1,Mo),8)`、`K[2m]=A+B`、`K[2m+1]=ROL(A+2B,9)` |
| round | `0x10038c1ec` | **16 轮** Twofish round + 前白化 `K[0..3]` / 后白化 `K[4..7]`；每轮后寄存器 `r0,r1,r2,r3 = r2,r3,r0,r1`（末轮不换） |

⇒ 之前从反汇解读出的"15+1 个半轮、4×T 查表 + `add`/`ror1`/`ror31`"是 Twofish round
在编译后**循环展开 + 寄存器轮换**的形态；纯 Python 按 Twofish 规范写即可，无需展开式。

### 13.2 去仿真判官证据（纯 Python，零仿真器依赖）

`deliver/a9_cipher.py` 的 `PureBlock` **自带**全部数学：`Q0/Q1` 置换常量、`RS` 矩阵、
`_base_tables`、`_tables_and_keys`、`_enc_block`/`_dec_block`。交付文件里没有任何
`import unicorn/tf_pure/a9_enc_pure/a9_oracle_emul/vm_uni` 路径。

**(a) 导入屏蔽式证明**（`artifacts/verify_pure_proof.py`：`builtins.__import__` 守卫，
任何 `unicorn`/`vm_uni`/`a9_oracle_emul` 导入立即抛异常）：

```
A. capture pairs, pure a9_encrypt == device P : 30/30
B. capture pairs, pure a9_decrypt == comp      : 30/30 (zlib-valid: 30)
C. battery vectors (encrypt+decrypt)           : 27 PASS / 0 FAIL
D. branch-2 rows seen (other VM, out of scope) : 12
E. block round-trip over 40 keys x 2 branches  : 320/320
unicorn imported: False
RESULT: ALL PASS (pure Python, no unicorn)
```

**(b) 自包含性证明**（`artifacts/check_standalone.py`）：只把 `deliver/a9_cipher.py`
拷进一个**没有 `artifacts/` 目录**的临时工程树（仅提供 `capture/*.jsonl`），再在
`unicorn` / `tf_pure` / `a9_enc_pure` / `a9_oracle_emul` / `vm_uni` / `vm_a9_uni*` /
`a9_ks_pure` 全部屏蔽的条件下运行其自测：

```
temp tree: deliver/a9_cipher.py + capture/ (26 jsonl), no artifacts/
SELFTEST: 4 PASS / 0 FAIL / 0 SKIP
standalone exit code: 0
RESULT: STANDALONE OK
```

**(c) 全量自测**：`deliver/a9_cipher.py --all`（枚举 `capture/a9*_device.jsonl`）

```
SELFTEST: 57 PASS / 0 FAIL / 12 SKIP
```

57 = 真机/电池向量（branch 0 与 branch 1 都有），12 SKIP = `tag%3==2` 的 branch-2 行
（另一条 VM wrapper，见 §13.4）。

### 13.3 交叉校验（pure vs native oracle）

| 检查 | 命令 | 结果 |
|---|---|---|
| setup 状态逐字节 | `artifacts/tf_pure.py --check` | 7 组 `(key16,branch)`：tables **0/1024 bad**、subkeys **0/40 bad**，块加密与 native oracle 相同 → `CHECK: ALL PASS` |
| 分组核心 vs native | `artifacts/enc_interp_check.py` | 30/30（3 keys × 2 branches × 5 blocks，`enc_interp` 直接解释 native `0x10038c1ec` 的汇编） |
| 分组核心 vs oracle | `artifacts/tf_pure.py --check`（同上） | 逐字节一致 |
| 全链（纯算） | `deliver/a9_cipher.py --all` | **57 PASS / 0 FAIL / 12 SKIP** |
| 全链（纯算，屏蔽仿真器） | `artifacts/verify_pure_proof.py` | 30/30 + 27/27 + 320/320，`unicorn imported: False` |
| 自包含 | `artifacts/check_standalone.py` | `RESULT: STANDALONE OK`（无 `artifacts/` 目录亦可运行） |

### 13.4 残余（字段级，已显形）

1. **`branch 2`**（`tag % 3 == 2`，走另一条 VM wrapper `0x100304088`）未重建；
   纯算入口显式抛 `NotImplementedError`，不静默出错。真机语料里 branch 2 仅 1/3 概率出现。
2. 电池打分文件（`artifacts/a9_oracle_vectors.json`、`artifacts/a9_blk_vectors2.json`）
   只是**测试输入**，不是运行依赖：`a9_encrypt`/`a9_decrypt` 不需要它们，
   缺失时自测会少打 27 分但加密结果不变（`check_standalone.py` 已验证无 `artifacts/` 也可跑）。

## 14. 终态：纯算交付（2026-11-15 收官）

### 14.1 交付入口

```python
from a9_cipher import a9_encrypt, a9_decrypt

P  = a9_encrypt(comp_zlib_bytes, key16, branch=0)   # → a9 的 P（base64 前）
cp = a9_decrypt(P, key16, branch=0)                 # → 原 zlib 流（PKCS#7 已剥）
```

`key16` 的来路（已逐条验证）：

```
key16 = K48[0:16]
K48[i] = a1[i] ^ A0[i % 16]            # i < 16，实测 233/233
a1     = <8 位 hex 串> + b"XMYBS@He"   # 选择器拿到的 std::string 数据
A0     = e8d5a00569deca570d56dfcb182dddedabb86cef6764da63c8518b5894758ef0
         436dccea0eba1034c50754938c58531d
```

（`K48[16:48]` 是未初始化堆字节，不被消费；`SEL.key == K48[1:17]`，比 `key16` 偏移 1。）

### 14.2 算法身份（一句话）

**Twofish 变体**：同一套 `q0/q1` 置换、同一 RS-MDS k=2 key 材料、同一 16 轮 Feistel 与
`(A+B, ROL9(A+2B))` 轮密钥递推；差异只有两处 ——

1. Twofish 固定的 MDS 矩阵列被换成由 branch 选定的两个 16 bit 常量
   `W=(0,0xBC)`（`tag%3==0`）/`(0,0xB4)`（`tag%3==1`）；
2. 四张 T 表是 key-dependent 的（`build1` 基础表 + `build2` 用 Twofish `h()` 复合），
   轮密钥则直接走 `h()` 的通用形式。

### 14.3 模式与长度

- CBC，IV 固定 = ASCII `b"0102030405060708"`（源码 `0x10350dc10` seed `0x85`，非随机）。
- 补齐全块 PKCS#7：`out_len = (n//16 + 1) * 16`（已对齐时也再多一整块）。
- `a9` wire = `hex8(prefix) + base64(P)`；`prefix` 来自 KEY 记录那条 8 位 hex 串。

### 14.4 复现命令

```powershell
$py = "F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe"
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\keeta_3_14_200

& $py -X utf8 -u deliver\a9_cipher.py                 # 4 PASS（a9sel1）
& $py -X utf8 -u deliver\a9_cipher.py --all           # 57 PASS / 0 FAIL / 12 SKIP
& $py -X utf8 -u artifacts\verify_pure_proof.py       # 30/30 + 27/27 + 320/320，零 unicorn
& $py -X utf8 -u artifacts\check_standalone.py        # STANDALONE OK（无 artifacts/）
& $py -X utf8 -u artifacts\tf_pure.py --check         # tables 0/1024 bad, subkeys 0/40 bad
& $py -X utf8 -u scripts\vm_a9_uni.py --validate      # 仿真 oracle 27/27（仅取证用，非交付依赖）
```
