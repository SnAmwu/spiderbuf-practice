# The Keeta `mtgsig.a9` block cipher — recovered algorithm

Target: `projects/keeta_3_14_200/ipa/Keeta.orig` (thin arm64 Mach-O, `__TEXT` vm = `0x100000000`).
Everything below was recovered **offline** (static disassembly + an offline unicorn
emulation of the app's own instructions) and is validated against real device output.
No device, no network, no frida is needed to reproduce it.

Deliverable implementation: [`deliver/a9cipher_pure.py`](../deliver/a9cipher_pure.py)
(standard library only, `python deliver/a9cipher_pure.py` runs the self-test).

Related documents: [`docs/a9_transform.md`](a9_transform.md) — call graph / JG-VM
wrappers / how the key material is obtained.  This file is the cipher itself.

---

## 1. What the cipher is

| property | value |
|---|---|
| block size | 128 bit (4 × u32, little-endian in memory) |
| key size | 128 bit (16 bytes) — the app always uses 16 |
| rounds | 16, fully unrolled in the binary |
| round structure | ARX + 8 table lookups per round: ADD mod 2³², XOR, rotate right |
| tables | four 256-entry u32 T-tables, **rebuilt from the key** at setup time |
| subkeys | 40 u32 words: 4 in-whitening, 4 out-whitening, 32 round keys |
| mode | CBC, fixed IV = `b"0102030405060708"`, PKCS#7 padding |

It is **not** AES, **not** SM4, and not RC5/CAST/XTEA.  It is a bespoke design that
combines two 8-bit S-boxes (expanded from 64-byte nibble tables), a byte-mixing
T-table construction with a GF(2)-ish bit mix, and an ARX round core
(`+`, `^`, `ror`) over the four state words — TEA-family arithmetic with an
AES-style table-driven implementation shape.  Two state words are updated per
round, the other two serve as index arguments, which is what makes 16 rounds cover
all four words four times each.

### Native addresses

| VA | size | role |
|---|---|---|
| `0x10038d3d8` | 0xd4 | 64-byte nibble table → 256-byte S-box (`S_A`, `S_B`) |
| `0x10038b61c` | 0x80 | one-shot init: expands both S-boxes, builds the static T-tables |
| `0x10038b69c` | 0x114 | static T-table builder (uses `ctx[0x1000]`, `ctx[0x1004]`) |
| `0x10038b7f0` | 0x348 | key schedule: key16 → 40 subkey words |
| `0x10038bb38` | 0x288 | byte-mixing helper, called 40× by the schedule (case 2) |
| `0x10038ba68` | — | expands the key into the 20-byte seed for the keyed tables |
| `0x10038bdc0` | 0x42c | keyed T-table rebuild (case 2 is the live one) |
| `0x10038c1ec` | 0x8a4 | block encrypt |
| `0x10038ca90` | 0x8a4 | block decrypt (mirror; never called by the app) |
| `0x104fbf010` / `0x104fbf050` | 64 | nibble tables for `S_A` / `S_B` (file-backed `__DATA`) |
| `0x1034d3f18` | 8 | `00 00 00 00 BC 00 00 00` — static-table whitening pair, branch 0 |

---

## 2. Context layout

The device keeps a 0x10C0-byte scratch context.  The block cipher consumes:

```
ctx[0x0000 .. 0x0FFF]   T0, T1, T2, T3   (4 × 256 u32, 0x400 bytes each)
ctx[0x1000 .. 0x100F]   in-whitening words  KC[0..3]
ctx[0x1010 .. 0x101F]   out-whitening words KC[4..7]
ctx[0x1020 .. 0x109F]   round keys KC[8..39]  (2 per round, 16 rounds)
ctx[0x10B0]             tail flag (1 = padding/length bookkeeping, not cipher input)
```

The JG-VM wrapper passes the *same* context shifted by one block
(`table base = ctx+0x10`, `round keys = ctx+0x1010`); running the native
`0x10038c1ec` at `ctx+0x10` reproduced the device output byte-for-byte
(`scripts/a9_core_test.py`), which is what proves the two paths are one cipher.

---

## 3. S-boxes

Both S-boxes come from 64-byte nibble tables via `0x10038d3d8`.  For `i` in 0..255
(`src` = the 64-byte table, `ror4` = 4-bit rotate **right**):

```
hi = (i >> 4) & 0xF ; lo = i & 0xF
w11  = ((i >> 1) & 7) | ((lo & 1) << 3)
s_a  = src[0x00 + (lo ^ hi)]
s_c  = src[0x10 + ((w11 ^ hi ^ ((hi & 1) << 3)) & 0xF)]
d    = ror4(s_c, 1) ^ ((s_a & 1) << 3) ^ s_a
s_b  = src[0x20 + ((s_c ^ s_a) & 0xF)]
s_d  = src[0x30 + d]
out[i] = s_b | (s_d << 4)
```

`S_A` (from `0x104fbf010`) starts `a9 67 b3 e8 04 fd a3 76 9a 92 80 78 e4 dd d1 38 …`
`S_B` (from `0x104fbf050`) starts `75 f3 c6 f4 db 7b fb c8 4a d3 e6 6b 45 7d e8 4b …`

`S_B` equals `inv(S_A)` composed with a fixed per-byte XOR constant.  Neither is the
AES or SM4 S-box; max differential probability of the difference distribution
table is 10 (i.e. max DDT entry 10/256).

---

## 4. Static T-tables (`0x10038b69c`)

`W = (ctx[0x1000], ctx[0x1004])` — for the **static** build the orchestrator copies
the 8 bytes at `0x1034d3f18` into that slot first:

```
branch 0:  W = (0x00000000, 0x000000BC)      # the literal constants in the binary
branch 1:  W = (0x00000000, 0x000000B4)      # measured: branch-1 wrapper uses B4
```

Then, for `i` in 0..255:

```
s  = S_A[i]
a  = (W[s & 1]      ^ (s >> 1)) & 0xFF
b  = (W[a & 1]      ^  s       ^ (a >> 1)) & 0xFF
c  = (b ^ a) & 0xFF
T1[i] = ((b << 16) | (s << 24) | c | (c << 8)) & 0xFFFFFFFF
T3[i] = ( b        | (s <<  8) | (b << 24) | (c << 16)) & 0xFFFFFFFF

s2 = S_B[i]
a2 = (W[s2 & 1]     ^ (s2 >> 1)) & 0xFF
b2 = (W[a2 & 1]     ^  s2        ^ (a2 >> 1)) & 0xFF
c2 = (b2 ^ a2) & 0xFF
T0[i] = ((b2 <<  8) | s2 | (c2 << 16) | (c2 << 24)) & 0xFFFFFFFF
T2[i] = ( b2        | (s2 << 16) | (c2 << 24) | (c2 << 8)) & 0xFFFFFFFF
```

Branch-0 result for index 0: `T0=b0b03675  T1=a9dd3535  T2=b075b036  T3=dd35a9dd`.

---

## 5. Key schedule (`0x10038b7f0`)

Correct argument convention (established from an in-process trace of the wrapper,
then re-proved by making the native result equal the device context):

```
0x10038b7f0(x0 = key_ptr, w1 = key_len, x2 = dst_ctx, x3 = table_ctx)
```

`nkeys = max(2, (key_len + 7) >> 3)` → 2 for a 16-byte key.

### 5.1 Subkey words

The schedule copies the key into a zeroed 0x44-byte frame buffer and runs:

```
for k in 0..19:
    A  = helper(x = 2k,     buf, off = 0, T)      # 40 calls total: x = 0..0x27
    B  = helper(x = 2k + 1, buf, off = 4, T)
    rb = ror32(B, 24)
    KC[8 + 2k] = (rb + A)                  & 0xFFFFFFFF
    KC[8 + 2k + 1] = ror32((KC[8+2k] + rb) & 0xFFFFFFFF, 23)
```

so the 40 words are written as one contiguous window starting at `ctx[0x1000]`
(which is why the same 40 words serve as in-whitening, out-whitening and round keys).

`helper` (`0x10038bb38`) with the only count a 16-byte key uses, `w2 = 2`
(argument `x = index`, `buf` = the key buffer, `off` = 0 or 4):

```
a = S_A[ S_A[x] ^ buf[off+8] ] ^ buf[off+0]
b = S_A[ S_B[x] ^ buf[off+9] ] ^ buf[off+1]
c = S_B[ S_A[x] ^ buf[off+A] ] ^ buf[off+2]
d = S_B[ S_B[x] ^ buf[off+B] ] ^ buf[off+3]
return T0[a & 0xFF] ^ T1[b & 0xFF] ^ T2[c & 0xFF] ^ T3[d & 0xFF]
```

(The binary also contains count = 3 and count = 4 variants of the same shape; with a
16-byte key `w2` is always 2, so those never execute.  They are implemented for
completeness but **not** validated against live data.)

### 5.2 Keyed T-table seed (`0x10038ba68`)

The 20-byte seed that drives the keyed rebuild is computed from the same 0x44-byte
frame buffer (the key at offset 0) with a backward, four-way byte chain.  Constants:
`C24 = (0x00000000, 0x0000014D)` at VA `0x10350c824`,
`C2C = (0x00000000, 0x000000A6)` at VA `0x10350c82c`.

```
buf = key16 || 0…0                      # 0x44 bytes
dst_off, mix_off, src_off = 0x20, 0x00, nkeys*8
loop:
    src_off -= 8
    buf[dst_off .. dst_off+3]   = 0
    buf[dst_off+4 .. dst_off+11] = buf[src_off .. src_off+7]
    for j = 0x2B down to 0x24:            # 8 bodies per pass
        w10 = buf[mix_off + j]
        w11 = C24[(w10 >> 7) & 1] ^ ((w10 << 1) & 0xFFFFFFFF)
        w12 = C2C[w10 & 1] ^ (w10 >> 1) ^ w11
        buf[mix_off+j-1] ^= w12 & 0xFF
        buf[mix_off+j-2] ^= w11 & 0xFF
        buf[mix_off+j-3] ^= w12 & 0xFF
        buf[mix_off+j-4] ^= w10 & 0xFF
    dst_off += 8 ; mix_off += 8
until src_off <= 0
src = buf[0x20 : 0x34]                  # 20 bytes
```

Measured seeds: key `89e2c53c5db8fb3551b86894b6d9588` → `978395a4970d4c8ec15ac30dc153255cbd382d35`;
zero key → 20 zero bytes; key `000102…0f` → `1a7904f21a40906ed72a062fd704ef4b5becad07`.
(The seed is branch-independent; only the *static* tables depend on the branch.)

### 5.3 Keyed T-table rebuild (`0x10038bdc0`, case 2)

```
for i in 0..255:
    T0[i] = ST0[ src[0] ^ S_A[ S_A[i] ^ src[8]  ] ]
    T1[i] = ST1[ src[1] ^ S_A[ S_B[i] ^ src[9]  ] ]
    T2[i] = ST2[ src[2] ^ S_B[ S_A[i] ^ src[A]  ] ]
    T3[i] = ST3[ src[3] ^ S_B[ S_B[i] ^ src[B]  ] ]
```

where `ST*` are the static tables of §4 (all indices masked to 0xFF).  This is the
step that makes the tables key-dependent — the T-tables of two different keys differ
in ~4086 of 4096 bytes, which falsifies the natural assumption that they are constant.

---

## 6. Round function

Write the tables as `t0..t3` (the keyed ones) and the 40 subkey words as `KC[0..39]`.
Define the two byte-indexing forms:

```
P(x) = t0[ x        & 0xFF] ^ t1[(x >>  8) & 0xFF]
     ^ t2[(x >> 16) & 0xFF] ^ t3[(x >> 24) & 0xFF]

R(x) = t0[(x >> 24) & 0xFF] ^ t1[ x        & 0xFF]
     ^ t2[(x >>  8) & 0xFF] ^ t3[(x >> 16) & 0xFF]
```

Note `R(x) == P(ror32(x, 24))` — the second argument word is used with its bytes
rotated by one, which is why the native code fetches the rotated word's bytes
`1,2,3,0`.

State: `a = X0 ^ KC[0]`, `b = X1 ^ KC[1]`, `c = X2 ^ KC[2]`, `d = X3 ^ KC[3]`.

```
for h in 0..14:                          # 15 two-word halves …
    even h:  p = a if h == 0 else ror32(a, 1) ; q = b   # writes c, d
    odd  h:  p = ror32(c, 1)                  ; q = d   # writes a, b
    t = P(p) ; u = R(q)
    X1 = (t + u               + KC[8 + 2h])     & 0xFFFFFFFF
    X2 = (t + ((u << 1) & M32) + KC[9 + 2h])    & 0xFFFFFFFF
    first target  ^= X1 ^ ror32(first target,  0 while h < 2 else 1)
    second target ^= X2 ^ ror32(second target, 31)

# … final half (round 15), same p/q shape, keys KC[38], KC[39], both targets a, b
t = P(ror32(c, 1)) ; u = R(d)
a = ((t + u               + KC[38]) & M32) ^ ror32(a, 1)
b = ((t + ((u << 1) & M32) + KC[39]) & M32) ^ ror32(b, 31)

OUT0 = KC[4] ^ ror32(c, 1)
OUT1 = KC[5] ^ d
OUT2 = KC[6] ^ ror32(a, 1)
OUT3 = KC[7] ^ b
```

Two details that are easy to get wrong and are load-bearing:

* **Rounds 0 and 1 XOR the *unrotated* first target** (`h < 2` above).  From round 2
  on it is `ror(target, 1)`.  The compiler folded the first two rotates into the
  index arithmetic instead of writing them back into the state, so a naive
  "always rotate" restatement is wrong (0/200 match).
* `OUT2`/`OUT3` come from the round-15 intermediates (`ror(a,1)`, `b` after the
  final half), not from the same words as `OUT0`/`OUT1`.
* Words are stored little-endian; the 16 output bytes are written with 16 `strb`.

Per block the device performs exactly 128 T-table reads (16 rounds × 8), 40 subkey
reads, 16 single-byte ctx reads and one tail-flag read — matching the
unrolled code (`docs/a9_transform.md` §6 measured the same census).

## 7. Decryption

`0x10038ca90` is the exact mirror: peel the output whitening, undo the final half,
then halves 14…0.  Each half wrote exactly one word pair and left the other pair
untouched, so the untouched pair reproduces `P`/`R` and the written pair is
un-rotated (`rol 1` instead of `ror 1`; the `h < 2` halves are un-rotated both ways).
Implemented in `deliver/a9cipher_pure.py::decrypt_words` and validated by
decrypting three real device ciphertexts back to the captured deflate stream.

## 8. CBC, padding, IV

```
P = CBC_Encrypt_K( PKCS7( deflate(json) ) )        # what mtgsig.a9 carries (base64)
IV = b"0102030405060708"                          # ASCII, NOT bytes.fromhex(...)
pad: n = 16 - (len % 16); append n bytes of value n   (always adds 1..16 bytes)
```

The IV is the ASCII string: the captured context head reads
`30 31 30 32 30 33 30 34 30 35 30 36 30 37 30 38`, and the oracle battery's
`snap.head` starts with exactly those bytes.  The device keeps the chaining value
in `ctx[0..15]` and the current plaintext block in `ctx+0x10`, which is why the
first 16 bytes of a dumped context look like a corrupted T0 entry.

---

## 9. Evidence ledger — what is proven, what is inferred

### Proven by byte-exact match

| claim | evidence | result |
|---|---|---|
| nibble table → S-box formula (incl. 4-bit rotate **right**) | reproduced `S_A`/`S_B` from the binary tables | 512/512 bytes |
| static T-table builder `0x10038b69c` | native build under unicorn vs Python build | 1024/1024 words |
| branch constants: `BC` (branch 0) / `B4` (branch 1) | branch-0 and branch-1 static buffers | 1024/1024 + 40/40 words each |
| subkey recurrence (40 words) | device context `ctx[0x1010..0x10AF]` | 40/40 words |
| `helper` case 2 | pure model vs native in-hook capture of the schedule | 40/40 helper results |
| keyed seed (`0x10038ba68`) | frame-buffer dump after every mixing body | 3/3 keys identical |
| keyed table rebuild `0x10038bdc0` case 2 | native vs Python, four tables | 256/256 × 4 |
| **full cipher, chosen-input probes** | `artifacts/a9_oracle_vectors.json` (12 probes, key `89e2c53c…`, branch 0) | **12/12** |
| **full cipher, real app traffic** | `artifacts/a9_blk_vectors2.json` (14 captures, per-vector key, branch 1) | **14/14** |
| `decrypt_block` | 3 real device ciphertexts → captured deflate stream | **3/3** |
| encrypt/decrypt are inverses | 8 lengths 0…479 | 8/8 |
| compact round function == instruction-by-instruction transliteration | 2000 random keys × blocks, both branches, enc+dec | 2000/2000 |
| readout of `E(0^16)` for the oracle key | device VM | `c8f7007fc4266c08ccd1928be96f11cd` |

The mechanical transliteration used as the equivalence oracle is
`artifacts/a9_core_gen.py` (generated by `scripts/a9_gen_core.py`, one Python
statement per AArch64 instruction, 553 instructions per direction); the readable
restatement is `scripts/a9_cipher_canon.py` (200/200 vs the mechanical copy).

### Inferred / not validated

* **branch 2** (`tag % 3 == 2`, different wrapper `0x100304088`, blob `0x1034de8a8`):
  no a9 capture has used it; the implementation accepts `branch=2` and treats it
  like branch 1 (`B4` constants) purely as a placeholder — unproven.
* **key lengths other than 16**: the schedule handles up to 32 bytes by design
  (`nkeys` up to 4, helper cases 3/4), but no live path was ever observed with a
  non-16-byte key, so those branches are transcribed but untested.
* **decrypt on device**: the DECRYPT slot (`0x1042adb00 + 0x38`) is never called;
  patching it in does not work as a drop-in because the VM only prepares
  encrypt-mode tables (`docs/a9_transform.md` §7.2).  Decryption is therefore
  validated only against the pure model + real ciphertexts, which is sufficient
  for a mathematical inverse but is not a device-observed code path.
* **the tail flag** `ctx[0x10B0]` participates in output-length bookkeeping
  (`(flag & 1) << 4`), not in the block transform; not modelled as cipher state.

### Falsified hypotheses (kept so they are not retried)

* T-tables are constant / key-independent — false: they are rebuilt from a
  key-derived seed (`0x10038bdc0`), and rebuilding them from the whitening pair
  gives 0/256.
* The static-table constants could be read from the dumped context — false: by dump
  time the schedule has overwritten `ctx[0x1000]`; the real constants are the
  8 file-backed bytes at `0x1034d3f18`.
* `ctx` in a captured dump is the block-cipher context as-is — false: the VM context
  is shifted by `+0x10` relative to the layout the native cipher takes.
* The passive vectors' key is the `SEL` string — false: the `SEL` `std::string` holds
  `K48[1:17]`; the cipher key is `K48[0:16]` (an off-by-one that produced 12/14 and
  then 14/14 once corrected).

---

## 10. Reproduce

```bat
cd projects\keeta_3_14_200
..\..\.venv\Scripts\python.exe deliver\a9cipher_pure.py          :: 38 PASS / 0 FAIL
..\..\.venv\Scripts\python.exe scripts\a9_pure_validate.py       :: 37 PASS / 0 FAIL
..\..\.venv\Scripts\python.exe scripts\a9_cipher_canon.py        :: 200/200 vs mechanical
..\..\.venv\Scripts\python.exe scripts\a9_tables_final.py        :: 1024/1024 + 40/40 vs device dump
```

Script inventory:

| file | role |
|---|---|
| `deliver/a9cipher_pure.py` | **the deliverable**: `A9Cipher`, `pad_pkcs7`/`unpad_pkcs7`, `cbc_encrypt`/`cbc_decrypt`, `a9_encrypt`/`a9_decrypt`, self-test |
| `scripts/a9_pure.py` | development model (same math, verbose step-by-step construction) |
| `scripts/a9_cipher_canon.py` | canonical round-function restatement, proven == mechanical |
| `scripts/a9_gen_core.py` → `artifacts/a9_core_gen.py` | instruction-level transliteration (equivalence oracle) |
| `scripts/a9_pure_validate.py` | independent 37-case validator incl. key attribution rules |
| `scripts/a9_tables_final.py` → `artifacts/a9_tables.json` | STEP-1 table extraction + device-dump proof |
| `scripts/a9_branch_ctx_probe.py` | proves the `BC`/`B4` branch constants |
| `scripts/a9_keyed_probe.py` | in-hook capture of the keyed-table rebuild arguments |
| `scripts/a9_tail_mix.py` | frame-buffer dump that pinned `make_src` |
| `scripts/a9_core_test.py` | proves the native core == the device VM core (ctx+0x10) |
