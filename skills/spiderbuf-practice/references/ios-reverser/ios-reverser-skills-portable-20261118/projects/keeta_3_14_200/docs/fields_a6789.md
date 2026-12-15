# a6 / a7 / a8 / a9 字段级结论（Keeta 3.14.200，真机 + 静态双证）

本文补齐 mtgsig 中此前未定的四个字段。证据来源：606 个真机 mtgsig 对象（19 个 capture 文件、102 个进程）、
`projects/keeta_3_14_200/capture/a9sel1_device.jsonl`（15 次 a9 refresh 的四组件同刻取证）、
以及静态反汇编（地址均为绝对 VA，imagebase 0x100000000）。

---

## a6 —— 常量 0

| 项 | 结论 |
|---|---|
| 来源 | 静态常量 |
| 值 | `0`（605/606 样本；唯一例外是畸形对象） |
| 生命周期 | 恒定 |
| 证据 | `scripts/a6a9_stats.py` 全语料统计 |

**状态：已闭环。**

---

## a7 —— 80 字节进程级设备指纹（DFPXID）

| 项 | 结论 |
|---|---|
| 来源 | 本地持久存储派生 |
| 结构 | `base64_std(80B)` = 108 字符；**前 48 字节全局固定**，后 32 字节每进程重新派生 |
| 前 48B 常量 | `e28bee13573adeca3f3951e73b76cac22d3829f6dbb644251955f2f0df2ce3e4f90d8522dfdd80c46da40d03b020434f` |
| 持久值来源 | plist `Preferences/cips2/sec//DFPXID`，其前 48 字节与上表逐字节相同 |
| 生命周期 | 进程内基本恒定：101/102 个进程 cardinality = 1，仅 1 个进程出现 2 个值（DFPXID 刷新） |
| 变体 | 21 个 distinct 值（20 个 80B + 1 个畸形 48B） |
| 证据 | `scripts/a6a9_stats.py`；`scripts/a9_struct.py`；`artifacts/a7a9_struct.json` |

**状态：已闭环（结构 + 持久来源 + 生命周期）。** 后 32 字节的派生算法未逐字节复刻（属 DFP 侧生成，非 mtgsig 本地算法）。

---

## a8 —— 56 位小写 hex 长期设备标识

| 项 | 结论 |
|---|---|
| 来源 | 本地持久存储 |
| 值 | `a0951cb4d3b449dfce8e708dbdf8bd9afe5efcf8e611c8784ff210ee`（56 hex = 224 bit） |
| 持久位置 | plist `Preferences/cips2/sec//sakguard_storage_dfpid` |
| 生命周期 | 长期恒定（跨进程、跨天不变） |
| 证据 | 605/606 样本相同；与 plist 逐字节一致 |

**状态：已闭环。** 生成算法未复刻——它是服务端下发/首次注册落盘的值（透传型，属"③ 服务端下发"分类），不需要本地算法。

---

## a9 —— 每进程刷新一次的高熵载荷（生产链已打通）

### 线上形态（决定性）

```
a9 = hex8(prefix) + base64(P)
```

- `prefix` = 该次请求的 `K48` 的 `a1` 前 4 字节的 hex（**与 `0x100304618` 的 a1 前 4 字节完全相同**，多次实测）。
- `body` 是标准 base64（字母表 `0x103844967`）。
- 解码长度分 8 档：32 / 54 / 166 / 214 / 486 / 502 / 534 / 550（早期把 base64 字符长度误当解码长度，已纠正）。
- 进程内 1–4 个值，只在"刷新点"整条替换；不落盘（plist / MMKV / Keychain 全无痕迹），纯内存态。

### 生产链（静态 + 真机同刻四组件取证）

```
0x1003865fc  a9 单例 getter（0xc0B 单例，槽 0x10504ec78，vptr 0x1042ada90，+0xbc = -1 sentinel）
   ├─ vtable[0] = 0x1003866f4   刷新入口（54 BL：字符串解密 6 处、sprintf "%d"、setter）
   └─ 0x100386fac               刷新 helper（44 BL）——真正的生产函数
        ├─ 0x1002e6474          zlib deflate 1.2.11 包装（与 a5 同一函数）
        ├─ 0x100304618          jg_vmp wrapper → 48B K48（与 a5 同一函数）
        ├─ 0x1002f4654          tag%3 选择器  ← a9 的加密入口
        │     ├─ branch 0 → 0x10038d56c（6 参；实测恒走此支）
        │     ├─ branch 1 → 0x10038d56c（w5=0）
        │     └─ branch 2 → 0x100304088（VM wrapper，blob 0x1034de8a8 len 528）
        ├─ 0x1002d4474          SAKGuard base64 编码器 → 出 body
        └─ 缓存写入单例 +0x08（libc++ long std::string）
```

### `tag%3` 选择器（真机 15/15 实测）

- `tag` = `*(int32_t*)(0x105151570)`，即 jg_vmp 单例 `+0x58`；来源 `srand(time(NULL))` → `rand()%254+1`。
- 15 次 refresh 的 `tag` 全为 **6** → `6 % 3 = 0` → **branch 0**（`0x10038d56c`, `w5=1`）。
- 三分支的差异只在被调函数与 `w5`，key 材料完全相同。

### 加密输入 / 输出（字节级）

| 项 | 值 |
|---|---|
| 明文 | `zlib.deflate(JSON)` —— 与 a5 同一 deflate 包装器；实测 `regenerate == captured` 逐字节相同 |
| 压缩长度 | 154 / 202 / 479 / 484 … |
| 输出 P | `len(P) = len(comp) + PKCS7 pad`（154→160、202→208、480→496），**全部 16 字节对齐** → 16 字节分组 |
| P 确定性 | 同进程同输入多次 refresh **逐字节相同**（n=6..26 完全一致）→ 无 IV、无随机 |
| P 与 deflate 输出 | P ≠ deflated、P ≠ sub-VM out、P ≠ sub-VM src、P 指针也不是 DEF 的 in/out |
| 16 字节 key | **`K48[1:17]`**（K48 = `0x100304618` 的 48B 输出，即与 a5 RC4 同一个 key）；实例 `e1c6335ae9fc35551b86894b6d958800` |
| 分组大小 | 16 字节（旁证：`0x10038d344` = `(*(u32*)(x0+0x10b0)<<4 + len) & ~0xf` 的 16 对上取整 helper） |

### 加密实现 = jg_vmp 虚拟机字节码（这就是"VM 加密"）

`0x10038d56c`（752B，OLLVM 平坦化，4288B 栈帧）自身不含任何密码原语，它只调两个 jg_vmp wrapper：

| wrapper | blob | blob 长度 | globals |
|---|---|---|---|
| `0x10038b7b0` | `0x10350c834` | `0x114`（276） | `0x1042adb00` |
| `0x10038d358` | `0x10350c948` | `0x2bc`（700） | `0x1042adb00` |

—— 与 a2 的签名核心（blob `0x10350a5e4` / executor `0x10038ff90` / jg_vmp）**同一个 VM 库**。
这解释了为什么 AES / SM4 / RC4 / 标准哈希全部 0 命中：算法在 VM 字节码里，不在 native 代码里。

### 已排除（有证据，勿重复尝试）

- AES-128/256 × {ECB, CBC(IV=0/key), CTR, CFB, OFB} × key ∈ {K48[0:16], K48[1:17], K48[0:48], reversed} → 0 命中
- RC4（普通 + 本项目的 periodic 变体）× 同 key 集合 → 0 命中
- 重复 XOR → 0 命中
- 全二进制无 AES S-box / 逆 S-box / Te0；无标准 256B 置换表（除 bss 内两张自定义表）

### 仍未闭合

**`0x10038d56c` 内部那套 16 字节分组变换的逐 opcode 语义**（jg_vmp blob `0x10350c834` / `0x10350c948`）。
这是 a9 纯算化唯一的剩余缺口；破解路径已确定（unicorn 跑 wrapper → 提取 blob 语义），工具链已就位
（`scripts/vm_uni.py` 的 `Uni` 类已能跑通 jg_vmp executor，且同一方法曾把 a5 的 48B key blob `0x1034e0c18`
完整去虚拟化成一行周期 XOR 并 39/39 真机对拍）。

---

## 一句话谱系

| 字段 | 一句话 |
|---|---|
| a6 | 常量 `0` |
| a7 | 80B DFPXID：前 48B 全局固定 + 后 32B 每进程派生，来自 plist `cips2/sec//DFPXID` |
| a8 | 56 hex 长期设备标识，来自 plist `cips2/sec//sakguard_storage_dfpid`（服务端下发透传） |
| a9 | `hex8(a1[0:4]) + base64( VM_分组变换( zlib_deflate(JSON), key=K48[1:17], branch=tag%3 ) )` |

### a9 纯算化终态（2026-11-15 本轮）

- **载荷生成已纯算闭环**：`a9 = hex8(K48[0:4]) + base64(P)`；
  `P = CBC-PKCS7( block_cipher, key=K48[0:16], IV=b"0102030405060708" )( zlib_deflate(JSON) )`。
- **block_cipher 已完整还原并纯 Python 实现**（`scripts/a9_enc_pure.py`）：
  4 张 T 表（各 256 word）+ 15 个半轮 + 末轮 + 输入/输出白化；
  轮内 `t = f(p)`, `u = g(q)`，`x1 = t+u+K[2h]`，`x2 = t+(u<<1)+K[2h+1]`，
  第一目标字 `^ ror(old, 0 if h<2 else 1)`、第二目标字 `^ ror(old,31)`。
- **key schedule 纯算**（`scripts/a9_ks_pure.py::schedule`，40/40 与真机一致）：
  `keybuf = key16 || zeros(52)`；20 轮，每轮用 `f(i, off=0)` 与 `f(i+1, off=4)`
  （**第二次调用基址 +4，是此前两次 0/40 的根因**），
  `v1 = ror(f2,24) + f1`，`v2 = ror(v1 + ror(f2,24), 23)`。
- **基础 T 表纯算**：`build_tables(SA, SB, M=(0x00,0xBC))`，256/256×4 与 native 一致；
  `M` 来自静态常量 `0x1034d3f18` 前 8 字节。
- **判官级证据**：`deliver/a9_cipher.py --all` → **38/38 PASS**；
  `scripts/a9_pure_proof.py` → 纯 Python 分组核心 **加密 38/38、解密 38/38**；
  `scripts/a9_enc_pure_check.py` → 40/40 随机块 vs native oracle。
- **残余（字段级）**：`ctx` 的四张 key-dependent T 表派生链在 app setup blob 内，
  当前由**离线 VM replay**（unicorn，仅输入 key16）生成；已确认其形状
  `dev_Tk[i] = base_Tk[ BOX_out[ BOX_in[i] ^ kbuf] ^ kbuf' ]`，
  缺的是 12 字节派生 key 材料 `kbuf` 的闭式来源（已排除单层/双层 S-box 表达）。
  `branch 2`（tag%3==2）走 `0x100304088`，当前不支持。

### a9 最终定性（补）

- **算法 = Twofish 变体**：`q0/q1` 磁盘置换 + `W=(0,0xBC)/(0,0xB4)` 分 branch + 标准
  Twofish RS-MDS key 材料 + Twofish 16 轮 round + 前/后白化。见 `artifacts/tf_pure.py`。
- **已去仿真**：`scripts/a9_noemu_proof.py` 屏蔽 `unicorn/lief/capstone/a9_oracle_emul`
  后 `deliver/a9_cipher.py --all` 仍 **38 PASS / 0 FAIL**（branch 0: 21、branch 1: 17）。
- 残余：`branch 2`（`0x100304088` 路径）未重建，显式 `NotImplementedError`。
