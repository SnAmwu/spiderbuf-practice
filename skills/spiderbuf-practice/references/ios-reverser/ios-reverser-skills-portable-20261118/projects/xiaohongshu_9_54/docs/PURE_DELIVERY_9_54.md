# 小红书 9.54 纯算交付（签名 / 设备注册 / 白盒 / XVM）

> 目标版本：`com.xingin.discover` **9.54 (build 9540813)**
> 主二进制：`ipa/discover.app/discover` thin arm64，397,177,536B，
> sha256 `d50f4fe6ac6d4f5b26e4bc686cfad124799d8ff3e22bb75e9424528083cf1f89`
> 真机锚点：iPhone 7 Plus / iOS 15.8.8 / palera1n rootless
> 交付日期：2026-11-08；判官口径：对真机 capture 逐字节一致（见 §5 验证矩阵）

本文件是**纯算交付主文档**：给定入参，离线生成与真机一致的签名头与设备注册加密字段。
所有结论标注证据级别：A=真机逐字节/指令级实证；B=多源一致但未逐字节；C=结构性推断。

---

## 0. 交付形态与边界（先说清楚）

**形态：解析型（纯算）+ 一处本地全模拟。**
- `pure/` 下所有模块不连设备、不读 `capture/`、不读 `oracle/` 语料、不硬编码样本值；
  动态材料（私钥、salt、u、nonce、m、ctr、env_json 明文）一律由调用方显式传入。
- 唯一例外：`x-mini-s1` 的 token 生成（XVM 0x101a7322c / VM 0x101a1d988）尚未降为可观算法，
  采用**本地二进制全模拟**（unicorn 执行 App 自身代码，`pure/s1_local.py`）——离线、可重复、
  不依赖设备与中间态，等价于 unidbg 形态；其**输入只有 staging（请求材料）与 seed（请求内嵌毫秒）**，
  preset 独立性验收见 devirt `docs/DEVIRT_9_54.md §18.2`。
- 未闭合字段不伪装：见 §6 未逆清单（cfg data blob、96B token 语义、sid 生成式、s1 算法本体等）。

**判官**：1830 条真机 capture 的 `x-mini-sig/nsig/s1` 逐字节 + `x-mini-mua` 94/94 + `d` 3/3。
HTTP 业务语义（服务端是否接受）不在本轮离线判官范围；端到端重放需另设实验（未做）。

---

## 1. 五头签名（请求头）谱系表

统一公式（lane954，A 级；`pure/signer.py` 为唯一入口）：

```
P1  = METHOD + "\n" + path + "\n" + raw_query + "\n" + sha256(body).hex() + "\n" + mua_full
sig = f(sha256(P1)[:16])      || sha256(P1)[16:32]          # hex, 64 chars
P2  = P1 + "\n" + mua.m + "\n" + mua.n + "\n" + S2
nsig= f(S5out[:16])           || HMAC(nk, P2)[16:32]
s1  = std_b64( 00 || LE32(ctr) || out57 )                   # out57 = token_gen(P1 || LE32(ctr))，57B
```

| 字段 | 来源 | 生成算法 | 生命周期与绑定 | 单变量验证 |
|---|---|---|---|---|
| `x-mini-mua` | ①本地生成 | 三段点分：`b64url(JSON)`+`.`+`b64url(blob)`+`.`；k=X25519(session_priv, base9)，s=salt16，n=X25519(priv, PEER_PUB)，o=b64url_nopad(HMAC(tk, nonce_hex‖b64url_nopad(d_blob))[:16])，m=设备毫秒，c=计数器，u=uniform_id；blob=`urlsafe_b64(AES-128-CBC(shared[:16], iv=shared[16:], PKCS7(zlib6(env_json))))` | 每 launch 生成 priv/salt/u 并固定；c 每次签名 +2；m 每次现取；d_blob 每 1s 缓存 | mua 头 94/94 逐字符；blob 9/9；篡改任一字段 mua 解码/服务端语义失败（离线结构验） |
| `x-mini-sig` | ①本地生成 | 前 16B = `f(bankB)`，`bankB=sha256(P1)[:16]`；`f` = 从 9.54 GF 网络（252 GF op/64 XOR2/32 XOR3，两 pass 各注入 16B bank）提取的 16×129B 确定性仿射映射（whitebox key extraction，非经验拟合）；后 16B=`sha256(P1)[16:32]` | 单请求；P2 用 mua.m、mua.n | 1830/1830（1636 旧 + 194 新）；留出法 818/818；指令级互证 G6 |
| `x-mini-nsig` | ①本地生成 | 前 16B = `f(bankA)`，`bankA=S5out[:16]`；后 16B=HMAC-SHA256(nk, P2)[16:32]；S 链：ek=HMAC(ROOT_KEY,"EPOC"+LE32(epoch_day))、nk=HMAC(ek,"NONC"+nonce_ascii)、tk=HMAC(ek,"TOKN"+nonce)、S4=HMAC(tk,msg)、S5=HMAC(nk,P2) | 单请求（nonce 每请求 16B 随机；epoch day 每日变） | 1830/1830；S 链 201→105 条 out 全命中；ROOT_KEY `029e212a…` |
| `x-mini-s1` | ①本地生成（全模拟） | `staging=P1_bytes‖LE32(ctr)`；msg=staging[:-4]；seed=int(json["m"])//1000（staging 内嵌 mua JWT 的 m）；本轮 VM 0x101a1d988 返回 out57=01‖pay56（PRNG=Apple rand_r 16807）；raw62=00‖LE32(ctr)‖out57；`s1=std_b64(raw62)`（0x101a02d90，标准字母表+`=`） | ctr=全局原子 u32（0x114741EE0），每 token 生成 +1；seed 绑定该请求签名毫秒 | 真机 golden 1/1 逐字节 + corpus 重建 50/50 + 独立 80/80；壳/ctr/b64 结构 1830/1830 |

**注意**：`sig/nsig` 前后两段拼接顺序与旧版不同；`sig[32:64]` 是 sha256(P1) 直接截断，`sig[0:32]` 才是白盒 lane16。

---

## 2. 设备注册链（as.rnote）字段谱系

真相：`as.rnote.com/api/v1/{cfg,register,profile,prb}/ios`，SDK 2.2.42，appid ECFAAF02。

| 字段 | 来源 | 生成算法 | 生命周期与绑定 | 单变量验证 |
|---|---|---|---|---|
| `a` | 静态常量 | `ECFAAF02` | 永久 | 全语料一致 |
| `p` | 静态常量 | `i`（iOS） | 永久 | 全语料一致 |
| `v` | 静态常量 | `2.2.42` | 随 SDK 升级 | 全语料一致 |
| `k` | ①本地生成 | = mua.k（X25519(session_priv, base9)）hex | 每 launch 固定 | mua 头与 body k 同值（94/94） |
| `s` | ①本地生成 | = mua.s（16B salt）hex | 每 launch 固定 | 同上 |
| `d` | ①本地生成 | `urlsafe_b64_nopad( AES-128-CBC(key=ss[:16], iv=ss[16:]) + PKCS7 + zlib6 (env_json) )`；ss=X25519(session_priv, PEER_PUB)（=mua shared） | 每请求现算；env_json 运行期构造 | d 3/3 逐字节；register 512/560/576/592、profile 4976–5280；明文 env_json 已解（§3） |
| `vd` | ①本地生成 | 与 s1 同源 token gen（0x101a7322c）：`staging=ascii(body.d 原字符串)‖LE32(vd_ctr)`，`out57=token_gen(staging, seed=body 构建 epoch 秒)`；`vd=std_b64(00‖LE32(vd_ctr)‖out57)`；msg 来源=静态 0x10359d2bc 调用点（紧邻 body.d 的 std::string 赋值） | 每请求；ctr=全局 u32（0x114741EE0）；seed 受抓包 ms ±1s 影响（27/35 用 ms//1000、8/35 用 −1） | **35/35 逐字节**（mua954 verify_vd.py + Lead 独立 verify_vd_lead.py 35/35，seed_delta_hist={0:27,-1:8}）；反例：空 msg/P1/body/e-JSON 全 0/35 |
| `e.device_id` | ②本地生成+持久化 | 新装首启 UUID（大写 UUID v4 形式，如 `7D36FB45-…`），存容器 MMKV/sqlite；真零态后重新生成 | 每安装；清容器即变 | 首次启动 vs 第二启对照 |
| `e.sid` | ②本地生成（生成式待定） | `session.<19位数字>`（时间/随机组合，未逆） | 每会话 | 每次清态变化 |
| `e.uid` | ③服务端下发 | profile 响应 `u` | 登录态 | 首启 profile 下发 `00000000915f…` |
| `g` | ③服务端下发 | register 响应 `data.g`（56 hex） | 每启动轮换 | register 下发值 == 后续 x-mini-gid |
| `u` | ③服务端下发 | profile 响应 `data.u`（40 hex） | 登录态；与 mua.u 一致 | 同上 |
| `magic` | ①本地随机 | cfg body 4B random int | 每请求 | 现场值与 arc4random 语义一致 |
| `cfg` 响应 `data` | ③服务端下发 | base64 大 blob（约 10.4KB） | 每启动 | **未解**（§6） |

`prb/ios` 的 d = 92B TLV：`[u64 BE 0x20][mua.k 32B][u32 BE 0x30][48B]`（标准 b64 无 pad），已 A 级结构验证（47 请求里 11 prb）；`dvf/ios` 同构（仅注册态出现）。该形态**不是** AES 块，不需要 key。

---

## 2.5 纯算后端契约（s1 token gen 本地全模拟）

- 入口：`pure/s1_local.py: LocalS1Engine()`（默认 synthetic preset，零设备材料）
  → `compute_raw62(staging)` / `compute_from_p1(p1_bytes, ctr)`；构建 1.3–1.6s、单条 2–4.6s。
- 依赖（项目内静态工件）：`binary_analysis/discover.954.bin`、`scripts/devirt/{emu954.py,s1_pure.py}`、
  `artifacts/devirt954/emuimg/`（manifest+segments+data_syms+classes）；unicorn 2.1.4 / numpy / Python 3.11（项目 venv）。
- 最小输入：`staging`（=P1_bytes‖LE32(ctr)）+ seed（staging 内嵌 m//1000，可显式覆盖）；
  PRNG=Apple rand_r 16807（devirt §19 动态实证：设备 70 token/700 rand 调用=每 token 10 次 7+3 两簇，rand_r 转移 6/6、候选对照 rand_r 7/7 vs BSD/glibc/MSVC 全 0/7；把设备 rand 序列回放进 VM `_rand` → out57 **57/57 字节 MATCH**）。**out57 只由 staging+seed 决定**（preset 独立性 5/5，见 devirt §18.2/§18.4）。
- 输出：`out57 = 01‖pay56`；`raw62 = 00‖LE32(ctr)‖out57`；`s1 = std_b64(raw62)`。
- **vd 复用同一引擎**：`staging = ascii(body.d 原字符串)‖LE32(vd_ctr)`、`seed = body 构建 epoch 秒`；
  `pure.signer.build_vd(engine, d_b64, vd_ctr, seed)` → 62B 标准 b64（35/35；seed 校准 {0,-1} 见 §5）。
- 失败模式：engine 构建失败（缺 emuimg/unicorn）、seed 缺失（staging 无内嵌 JSON m）、
  staging 长度/tail 不符、VM 走回退路径（out57 首字节非 0x01）、批量复用过久变慢（建议每 20–30 条重建 engine）。

## 3. env_json 明文（d / mua 第二段的输入）

`env_json` 运行期构造（键名 `@"x%ld"` 动态拼），纯算要求调用方显式提供。真机样例（A 窗，293B）：

```json
{"x0":"com.xingin.discover","x1":"9.54","x2":"9540813","x21":1794116887269,"x296":"",
 "x30":5,"x46":0,"x82":0,"x83":0,"x87":"ei",
 "x97":"{\"s1\":\"\",\"d3\":\"\",\"s4\":\"\",\"d1\":\"\",\"s2\":\"\",\"d4\":\"\",\"s5\":\"\",\"d2\":\"\",\"s3\":\"\",\"d5\":\"\"}",
 "x98":"0","x99":"0000001479128473"}
```

- `x21` = 签名毫秒（NSDate 转 ms）；`x1/x2` = 版本/build；`x30` = 场景码（启动 5 / 其它见 capture）；
  `x97` = TI 环境字段占位（键序在 App 内被字母排序）；`x87` = sdkPoint；`x99` = 设备标识族。
- 键序：**不能**简单按 JSON 序列化顺序拼；需按 App 构建顺序（已由 A 窗明文逐字节对齐 9/9）。

---

## 4. 白盒 / 反混淆结论（配套）

- **GF lane 白盒（sig/nsig 前 16B）**：9.54 把 9.45 的独立 GF 引擎内联进 sign core 0x1035bbb3c–0x1035c72c8；
  252 个 `mov w8,#0x1b` + 64 XOR2 + 32 XOR3 + 32 bank 注入；两 pass 分别注入 bankB (sha256(P1)[:16]) / bankA (S5out[:16])；
  提取 f 为 16×129B 仿射映射（rank 129、incons=0、f(0)=c584b98f…；两 pass 矩阵逐字节相同）。
- **控制流平坦化**：dispatcher MASK=`0xFFFFFFFFF2466780`，槽位 `0x11472AF00+idx*8`，target=fixup(slot)+MASK；
  入口 flag `0x114F0EC40`（0→空返回 0x1035BA52C；1→主流程 0x1035BA00C）。cfg 重建 989 nodes/396 dispatch/923 reachable。
- **SHA256 不是白盒**：0x103606c3c/64/d3c/74c = 标准 SHA256 Init/Update/Transform/Final（9.54 与 9.45 同代码，adrp 差异）。
- **0x103607844 = 白盒 X25519**：与标准 X25519 等价（clamp 在体内），mua/shield 共用。
- **XVM**：AOT 进 native（无 `\0asm`、无 .wasm 资源）；token gen 0x101a7322c 为 CFF 平坦化；VM 运行时 0x101a1d988→0x101a1bcd8→真实计算 0x101a27b60（117 br computed-goto 三 idiom，静态图不可得，emu trace 取 ground truth）。

---

## 5. 验证矩阵（截至 2026-11-08 16:20）

| 项 | 样本 | 结果 | 证据 |
|---|---|---|---|
| sig/nsig（lane16） | 旧 1636 + 新 194 = 1830 | **1830/1830** 逐字节 | lane G1–G5；Lead 独立 test_lane16_integration；留出法 818/818 |
| s1 壳结构/ctr/b64 | 1830 | 1830/1830 结构一致 | lane/Lead 解析 |
| s1 out57（真机 golden） | 1 | 1/1 逐字节 | devirt r13_randr.json |
| s1（corpus 重建，Lead） | 50（ctr=174,1..51，跨 capture） | **50/50** | scripts/lead/verify_s1_lead.py（约 2–6s/条） |
| s1 独立验证（lane954） | A 全量 1830 解析 + B 三批 80 次/59 样本 | A **1830/1830**；B **80/80**（0 error/0 mismatch，7–20 个 capture/批） | docs/S1_PURE_VERIFY_9_54.md；scripts/lane/verify_s1_pure.py（黑盒，不 import devirt 状态） |
| signer 端到端（sig+nsig+s1） | 3 | 3/3 | scripts/lead/test_signer_s1.py |
| mua 头 | 94（跨 3 批/跨 launch） | **94/94** 逐字符 | mua954 verify_mua；pure/mua selftest 11/11 |
| d | 3（A/F 窗） | **3/3** 逐字节 | pure/d.py；Lead 独立 test_pure_d |
| vd（mua954） | 35（asrnote 四端点 47 请求中的 vd） | **35/35 逐字节** | artifacts/mua954/vd_pure_verify.json（seed_delta_hist={0:27,-1:8}）；docs/VD_PURE_9_54.md |
| vd（Lead 独立） | 35 | **35/35 逐字节** | artifacts/vd_lead/verify_vd.json；scripts/lead/verify_vd_lead.py |
| signer build_vd（pure 入口） | 3 | 3/3 | pure/signer.build_vd + LocalS1Engine |
| s1（devirt corpus 回测） | 30（ctr=1..30） | **30/30** | artifacts/devirt954/corpus_backtest.json |
| **signer 全链批量（Lead）** | 30（分层抽样，旧+新语料，synthetic preset） | **sig/nsig/s1 = 30/30/30** | artifacts/signers_batch/verify_30.json（78.0s，15 条重建一次 engine） |
| **pure LocalS1Engine 合成 preset** | 1（corpus r0） | **1/1 MATCH**（零设备材料） | scripts/lead/ + pure/s1_local.py |
| preset 独立性（devirt） | 4 组合成 preset + 采集 preset | **5/5 golden-match、5/5 identical** | artifacts/devirt954/preset_independence.json；§4.1 |
| rand 语义（devirt §19） | 设备 70 token / 700 rand 调用 | rand_r 转移 **6/6**；候选 **rand_r 7/7**；rand 回放 → out57 **57/57** | artifacts/devirt954/{emu_rand_ablation.json, emu_rand_trace.json, r13_payload_replay.json} |
| unicorn 整核四头 | A 窗 1 条 | sig/nsig/mua/gid 逐字节 MATCH（mua 差 o/u 两个输入项，非算法） | devirt §18 |
| 签名链四头（无注入） | 进行中 | devirt `_dbg_e2e_pure.py` | — |

---
| rand 种子链（devirt §19 + §28.1） | 设备 libc rand/srand 指令级 + 70 token 序列 | rand_r 转移 6/6；候选 rand_r 7/7；libc rand 首值 **7/7**；rand 回放 out57 **57/57** | capture/xhs954_rand2_*.json（148 srand/740 rand/71 s1 map 写）、artifacts/devirt954/emu_rand_*.json |

## 6. 未逆清单（字段粒度）

1. **`cfg` 响应 data**：~10,464B base64 blob，非会话 AES 族（已试 ss/半段/generate_key/SHA256×AES-128/256-CBC/ECB/CTR/GCM 全失败），需独立 oracle 或服务端语义；当前不参与纯算。
2. **`e.sid` 生成式**：`session.<19位>` 的时间/随机构成未逆（②类，可在真零态采一次）。
3. **96B `currentToken`**：③服务端下发透传（XYSSAccountSskClient +acceptResponse 解出写 Keychain），请求侧只 +setToken:，无需重算。
4. **Xy-Ter-Str**：①本地生成但实现点静态不可达（witness/thunk 0x10006eacc→…→0x10ff1e0c0 无算法体），需动态/内存取证。
5. **s1 token gen 算法本体**：现为本地全模拟（unicorn）；未降为可观算法（VM 语义已定 payload_len=57/PRNG=rand_r，但 VM 字节码未展开）。这是“纯算形态”的唯一例外，已声明。
6. **h3 wire 加密（Cronet QUIC）**：业务 API 响应明文已通过 ObjC 层取证，wire 级未解；请求构造不依赖它。
7. **`u` 刷新 TTL / `device_password` 生命周期**：③透传值，登录后轮换；纯算不依赖。
8. **launch_id / session 其它动态头**：未逐字段核（多数为本地随机或服务端下发，见 capture）。
9. **env_json 明文生成器**：运行期由 TI/设备状态构造（键名 @"x%ld"、传感器/时间），pure 以显式入参处理，未还原完整生成式。

> 已闭合项（2026-11-08）：s1（`00‖LE32(ctr)‖out57`，PRNG=rand_r 16807、seed=请求内嵌 m//1000）、vd（msg=body.d ASCII、seed=body 构建 epoch 秒）、mua 第二段、d、sig/nsig lane16。

## 7. 复现入口

```powershell
# 0) 环境：项目 .venv（unicorn 已装）
$py = "F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe"

# 1) 纯模块自测
& $py projects\xiaohongshu_9_54\scripts\lead\test_lane16_integration.py   # 1830/1830
& $py projects\xiaohongshu_9_54\scripts\lead\test_pure_mua.py             # 9/9
& $py projects\xiaohongshu_9_54\scripts\lead\test_pure_d.py               # 3/3

# 2) s1 纯算（本地全模拟）
& $py projects\xiaohongshu_9_54\scripts\lead\verify_s1_lead.py 20          # corpus 重建 20/20
& $py projects\xiaohongshu_9_54\scripts\lead\accept_all.py --n-sign 10 --n-vd 5  # 一键验收（1830/10/9/3/5 全 PASS）
& $py projects\xiaohongshu_9_54\scripts\lead\test_signer_s1.py             # sig/nsig/s1 3/3

# 3) 生成器 API（pure/signer.py）
from pure import signer, s1_local
eng = s1_local.LocalS1Engine()          # ~1.5s，可复用；每条 compute 约 2–4s
h = signer.build_headers("POST", "/api/sns/v6/homefeed", "", body,
                         launch=launch, env_json=env_json_bytes,
                         mua_c=7, mua_m_ms="1794...", s1_engine=eng, s1_ctr=93)
h["x-mini-mua"], h["x-mini-sig"], h["x-mini-nsig"], h["x-mini-s1"]
```

依赖：
- `pure/lane16.py`（f 系数内嵌，无外部数据）
- `pure/mua.py`、`pure/d.py`（X25519/AES/zlib，标准库+cryptography）
- `pure/xvm.py`（壳/ctr/b64/常量）
- `pure/s1_local.py` + `scripts/devirt/s1_pure.py` + `emu954.py` + `binary_analysis/discover.954.bin`（本地全模拟后端；synthetic preset 见 devirt §18.2）

---

## 8. 版本锚点与失效表现

- 版本锚点：App 9.54 / build 9540813 / 二进制 sha256 上注；GF 区 0x1035bbb3c–0x1035c72c8、token gen 0x101a7322c、VM 0x101a1d988、b64 0x101a02d90、dispatcher MASK 0xFFFFFFFFF2466780。
- 失效表现：App 升级后上述 VA 全部移位、ROOT_KEY/PEER_PUB/字母表地址变化 → sig/nsig/s1 立即全错；mua.k/s/u 每次 launch 由真机随机生成，纯算需调用方提供（禁止硬编码）。
- 工作条件：纯算不需要设备/网络；s1 需项目内二进制与 unicorn；env_json/ctr/m/salt/priv/u 需调用方显式给（来源见 §1/§3/§9）。

---

## 9. 字段来源四分类汇总（防"硬编码动态字段"）

| 类别 | 字段 | 说明 |
|---|---|---|
| ① 本地生成 | mua.k/s/n/o、sig、nsig、s1、d、vd(结构)、magic | 算法/密钥已还原或本地全模拟 |
| ② 设备采集（只需一次） | device_id、idfv、env_json 中设备项、preset 中的 ObjC 状态 | 本交付以显式入参处理，不在 pure 内采集 |
| ③ 服务端下发透传 | g、u、96B token、sid、cfg data | 纯算不做算法还原，按请求链透传；时效需自管 |
| ④ 常量 | appid、p、v、PEER_PUB、ROOT_KEY、base9、b64 字母表 | 值+提取处见上表锚点 |

> 任何"抓包来的值"都应视为重放值+时效炸弹；本交付的 pure 模块不内嵌任何样本值。

## 10. 2026-11-08 17:18 追加：cfg data blob 与 e.sid 闭合（A 级）

本节为 §6 未逆清单中「cfg 响应 data blob」「e.sid 生成式」两项的闭合记录（原条目以本节为准）。

### 10.1 cfg data blob（A 级）

- 形态：`/api/v1/cfg/ios` 响应 JSON `data` 字段 = 标准 base64 → **AES-128-CBC(PKCS7)** → 美化 JSON（无压缩层）。
- 静态 key/iv（__RODATA 常量，xref 唯一）：
  - key `0c0bda827b5bc7c6d87988f52e5a2609` @VA 0x1156b88e0（file 0x14f3c8e0）
  - iv  `d361a1f7dbb7465618fe38865a417c24` @VA 0x1156b88f0（file 0x14f3c8f0，=key+0x10）
- 解密链：`0x103597194`（包装）→ `0x10358d854`（base64 decode，OLLVM 平坦化）→ `0x10358fd44`（AES-CBC decrypt，dispatcher 表 0x114725600；x0=data,x1=key,w2=0x10,x3=iv,w4=0x10）→ `0x10358f50c`（PKCS7 unpad）→ stringWithCString。
- 消费链：`0x1035b2b40`（HTTP 200 → JSON → data）→ ①`0x1035d649c` → TIOptions `setRiskItem`(原始 data b64)/`setVw`(json vw)；②`0x1035b2e2c` → c8.b/c8.c/c8.d dict 缓存全局 0x114f0e000+0xbe8；③`0x1035b3528` 异步应用。
- 明文（10,454B）：version("14")、blocklist、tr、x97、vw、c8.c(128B)、c8.d(32B)。
  - x97 = 反越狱/反注入规则表：s.1 14 路径、d.1 130 dylib/plist 路径、d.2 55 dylib 名、d.3 7 包名、**d.4 10 端口 = 22/4444/6000/6100/8100/10080/10081/18500/18924/27042（与 DYNAMIC_CHAIN §6 JFTD 自检端口集完全一致）**、d.5 5 组类/方法探针、d.6 ["HKSubstitutor"]。
  - vw = 10 个 host→路径白名单（edith 14 条、rec 1、apm-fe 1、referee 2、其余 "*"）。
- 验证（Lead 独立）：raw sha256=a01c2a32bf1ad82bba36f0b022fe4558645ea571797f7d1454ad09abdecd8793 → AES-CBC → pad 0x0a×10 → plaintext 10,454B sha256=cc034b1b1df7f5f2d55bfe83e02f68a0680316ac436e61682442d8683e78d698；JSON 键/version/vw host 数/x97 键断言通过。三窗口（probe5/zero/F）密文逐字节相同 → 静态 key 解释。
- 纯算实现：`pure/cfg.py`（decrypt_cfg_blob/decrypt_cfg_blob_plain/decrypt_cfg_b64/decrypt_cfg_response_body，内嵌 key/iv/VA/file_off/known hash，CLI --raw/--b64/--body/--json）；回归 `scripts/lead/verify_cfg_pure.py` → cfg_pure OK；accept_all 新增 check → 1/1 PASS。
- 边界：x97→TI env riskItem 的消费链（reader 0x1035d59e4/0x1035d64d0/0x1035e6888）为 B 级待补（task-21）；c8.c(128B)/c8.d(32B)/tr=1000 语义未解。

### 10.2 e.sid（A/B 级）

- 公式：**`e.sid = "session." + decimal(ns*1000 + r)`**
  - ns = 创建时刻 epoch 纳秒（19 位）；r = 创建时随机 0..999（3 位，B 级：PRNG 源未静态确认）
- 样本 round-trip（3/3）：session.1794116898542080655725 → ns=1794116898542080655（2026-11-08 13:48:18.542 CST）/r=725；session.1794059018422744553371 → ns=1794059018422744553/r=371；session.1790089477626406567929 → ns=1790089477626406567/r=929。
- 生命周期（A）：创建一次后随 shield 会话缓存复用——同一 sid 出现在 A/F/17:05/17:12 四个跨多次 kill/重启的 capture 中；容器明文 grep 0 命中 → 缓存在 keychain/shield 侧。
- 静态线索：字面量 `session.%@ ` VA 0x115d2b750，唯一 adrp+add 引用 0x103ca68c4（函数 0x103ca67d0–0x103ca68e4），调用者 0x103c73764；r 源待 xvm954 静态确认（task-22）。
- 纯算实现：`pure/sid.py`（make_sid/parse_sid/render_sid；生成用 time.time_ns() + secrets.randbelow(1000)）；`pure/signer.py` 新增 build_e(device_id, sid=None, uid=None, epoch_ns=None, r=None)；accept_all 新增 round-trip check → 3/3 PASS。
- 边界：r 随机源 = arc4random_uniform(1000)/rand()%1000 待静态判定（不影响纯算：任意 0..999 均可）；sid 服务端语义 = 不透明客户端会话标识。

### 10.3 更新后的未逆清单（字段级，其余不变）

- 已闭合（本节）：cfg 响应 data blob（A）、e.sid 生成式（A/B）。
- 仍开放：96B token（③服务端下发透传）、Xy-Ter-Str（①但实现点静态不可达）、s1 token gen 算法本体（本地全模拟形态）、h3 wire 加密细节、env_json 生成式（显式入参）、o（16B 每请求随机）与 u（nil 语义）按输入项、x97→TI env riskItem 消费链（task-21 B 级）、c8.c/c8.d/tr 语义。

### 10.4 新增文件与 hash

| 文件 | 大小 | sha256 |
|---|---|---|
| pure/cfg.py | 5060 | 9aaec281e5148fac41a0e862aa8307284b447ad3921cfb45abeea7651b332a1f |
| pure/sid.py | 3030 | 5143dd784fff2c7bd7173160f3741aa6563a455532ebaab44d8b38dd8d32354d |
| pure/signer.py（新增 build_e） | 11124 | 31233e2b6be843a458736045e167acced4499208627f091576cac9f668611db5 |
| scripts/lead/verify_cfg_pure.py | 1874 | c3f514acd8454fd1294db606d7b42bf3279c2e9faadbbfe5b3fcbc4ec62c4d87 |
| docs/CFG_BLOB_9_54.md | 11183 | a23bb0e1592d7b462182d4e1c45676ee06d6551f7265a568fff80033d16c48ec |
| artifacts/mua954/cfg_blob_analysis.json | 9227 | 6abb9d9c0bbd16ca3d4950758bcb120b1b7ec9b4ecd4effd0e1f0699b08370a2 |
| artifacts/mua954/cfg_plain_10454.json | 10454 | @@CFG_PLAIN_FILE_SHA@@ |
| artifacts/cfg_full/20261108_F/cfg_data_raw.bin | 10464 | a01c2a32bf1ad82bba36f0b022fe4558645ea571797f7d1454ad09abdecd8793 |
| artifacts/sidgen/SUMMARY_20261108.md | 6890 | c3037f8f9e0c00e149f7cba22d08df1911a71fef2f328df7932ffb749eda2112 |
| scripts/lead/accept_all.py（+cfg/sid checks） | 6595 | e153320625216d6bc65ffc81620ae4fd96514950de5f7254f34f1c8a41708626 |
| artifacts/accept/accept_20261108_171808.json | 766 | affbca171657d272883af1b817f3b2cd5bf17817f7415ea7fd1f72444f9363e8 |

一键验收（2026-11-08 17:18）：**ALL_PASS=True, 50.0s**，7 项检查全 PASS（lane16 1830/1830、signer 10/10、mua 9/9、d 3/3、vd 5/5、cfg 1/1、sid 3/3）。

## 11 纯算 E2E register 对拍（2026-11-08 17:26，A）

**脚本**：`scripts/lead/pure_e2e_register.py`（直 import pure/ 模块；只取 1 条真机记录作目标 + 显式 launch 材料，不读 oracle 判定）。
**目标**：F 窗 `capture/xhs954_oracle_f_20261108_1414.jsonl` 的 register 记录（ms=1794117644719，POST /api/v1/register/ios，s1_ctr=34，body 1072B）+ 同 ms d_corpus（ss=625f5c92…）。

**11 项全 PASS**：P1 body sha256、x-mini-sig、x-mini-nsig、x-mini-mua、body.d、d encrypt、d decrypt、e.sid、x-mini-s1 62B、vd 62B、`build_headers` 五头 sig/nsig/s1。

**关键口径（A）**：`pure.d.decrypt_d(ss, d_b64)` 返回的是「解密+解压」后的最终明文；mua 第二段 env 直接用 `decrypt_d(ss, mua_blob_b64)` 取 652B JSON，不可再 zlib 解一次。

**产物**：`artifacts/pure_e2e/e2e_register_F.json`（all_pass=true, 11/11）。

**纳入一键验收**：`scripts/lead/accept_all.py` 第 8 项（subprocess 调 e2e 脚本 + 校验 artifact all_pass）→ 8 项 ALL_PASS，56.9s，证据 `artifacts/accept/accept_20261108_172913.json`。

### 10.6 x97 → TI env 消费链补完（task-21，A 级到字段，2026-11-08 17:29）

- **谱系**：cfg.x97（v14 规则表）→ 消费者① `0x1035d649c` 写 `TIOptions.riskItem`（原始 b64）→ 本地判定器 **s 组** `0x1035d5904–0x1035d5ef8`（6 个 checker → 键 `/s1../s5`）与 **d 组** `0x1035e6808`（6 个 provider → `/d1../d4`，JFTD 文件/hook 计数）→ `TIOptions.riskResult` → 字符串化 JSON 写入 env.x97 → 随 mua 第二段 / body.d 上行 as.rnote。
- **判定性质**：本地采集 → 本地判定 → 上报；服务端是否二次判定无证据（B/未解）。
- **时序实证**（F 窗 d env，10,103B / 100 键）：cfg/register 的 mua env x97 全空 → profile 填 s 组（`s1="0|0|0|0|0"`、`s2="1|0"`、`s3="0|0"`、`s4="0|0|0|0"`、`s5="0|0"`）→ prb 追加 `d1="121|122"` 与 d6 键；A 窗 90 条 mua env 全空（10 键）。
- **交叉锚点**：x97.d.4 的 10 端口（22,4444,6000,6100,8100,10080,10081,18500,18924,27042）与 `DYNAMIC_CHAIN_9_54.md` §6 JFTD 自检端口集 **10/10 一致**。
- **键解码**：`0x101a004ac`/`0x101a01914` 惰性 XOR getter 解出 s1..s5、d1..d6、x97、open/stat/fname 等隐藏键串。
- 详见 `docs/CFG_BLOB_9_54.md` §10（21,114B sha256 77a74c97…）。

### 10.7 e.sid 生成器静态复核与语义修正（task-22，A 格式 / B r 源，2026-11-08 17:50）

- **旧数值模型否证（A）**：样本 e.sid 为 22 位十进制（≈1.79e21），超过 u64 上限（20 位）→ 客户端必为**十进制串拼接**，不存在 u64 的 `ns*1000+r` 运算；旧写法仅在 nsec 恰为 9 位且无前导零时数值等价。
- **修正后结构**：`sid = "session." + str(sec) + %09d % nsec + %03d % r`（秒变长 + 纳秒 9 位零填充 + 随机 3 位）。3 样本拆分：`…0655725`→(sec 1794116898, nsec 542080655, r 725)；`…4553371`→(1794059018, 422744553, 371)；`…567929`→(1790089477, 626406567, 929)。`pure/sid.py` 已改为拼接语义并提供 `render_sid_parts(sec,nsec,r)`，保留 `render_sid(ns,r)` 兼容入口；前导零场景已验证。
- **静态锚点修正（A）**：`0x103ca68c4` 实为 adrp/add → 0x115D2B750，cstring=`'XYGSLBHTTPDNS-dualLink recovery end'`（GSLB/DNS 日志），**非 sid 生成器**；真实 `"session.%@ "` CFString 对象 = `0x111DD6180`（ptr 0x1164A7750，len 0xa，无尾空格），语义 `[NSString stringWithFormat:@"session.%@"]`；全库 9 处 adrp+add 引用；消费侧 `fn 0x10D7E18FC`（userInfo["new_sid"]→format→length≤107→post `sid_rotated`→`setSessionId:`）与 `fn 0x10D7EAF80`；生产者不在该族，首建 getter 静态未定位。
- **r 源（B 未定）**：全库唯一 `arc4random_uniform(1000)`=0x10D39B2A4（fn 0x10D39B1F0），但组合为 `(elapsed_ms<<10)|r`（const 0x115B95F20=1000.0）→ 非 sid 后缀；已排除 clock_gettime（全 clockid=6 日志）、clock_gettime_nsec_np（0 调用）、gettimeofday×1000（ns 末位非 000）、double 秒×1e9（ulp≈477ns 不符）、mach×125/3。
- **缓存**：shield session 对象内存属性（objc property store 0x110163FC0 + setSessionId: + sid_rotated 通知），非 keychain 写。
- 交付：`docs/XVM_9_54.md` §11.12（80,701B / 953 行 sha256 ef6f73a5…）、`artifacts/xvm954/sidgen_contract.json`（4,274B sha256 0eae4e74…）；task-22 completed rev3。

---

## 11. shield / Xy-Ter-Str 218 字符头纯算闭合（A，2026-11-09 03:25，task-23/24）

> 本节推翻 §10.3/§12.6 旧结论「Xy-Ter-Str 算法本体静态不可达」——9.54 的真实请求头名是 **`shield`**（`Xy-Ter-Str` 是 9.38/9.45 遗留名），算法本体已完整还原并接入 pure。

### 11.1 结构

```
shield_header = "XY" + base64(raw162)          # 218 字符，标准 b64 无 padding（216 chars -> 162B）
raw162        = 8e fe | stream160
stream160     = PT160 XOR KS160                 # 逐字节流异或，非分组加密
```

### 11.2 PT160 布局（A，36 条 c12 真机好配对 142/142 结构位唯一）

| 偏移 | 内容 |
|---|---|
| [0:5) | `02 af fa ec 01`（常量头） |
| [5]=0x0a, [6]=0x07 | tag + len(7)，后接 `"9540813"`（CFBundleVersion） |
| [14]=0x24 | len(36)，后接 device_id（UUID 文本，如 `A4A86D77-FD4E-42AA-B450-E286166ABF79`） |
| [51]=0x10 | len(16)，后接 x5 = random16 |
| [68]=0x04, [69]=0x14 | len(20)，后接 x6 = SHA1(x5 ‖ x7) |
| [90]=0x05, [91]=0x18 | len(24)，后接 x7 = r7(4B random) ‖ SHA1(const44_ascii ‖ r7) |
| [116]=0x06, [117]=0x16 | len(22)，后接 e.sid 的 digits 部分 |
| [140]=0x07, [141]=0x08 | tag + len(8) |
| [142:144) | f2（2B，随机输入项） |
| [144:160) | trailer（16B 会话材料输入项；03:01 窗 PT 值 `8480660ddd48a03bc5fc8eb4599a7157`） |

常量：`const44_ascii = "RCQFjxiJjREgJtkZaFhBtMAUZe9mZlRB5XelAoxHE9Y="`（= raw32 `4424058f…8c4713d6`），跨会话恒定。

### 11.3 KS160

- 前 142B 由真机（c12 41 条、36 好配对）「PT XOR raw」唯一位反解，0 冲突；
- 末 18B 用 devirt unicorn emu 锚定（emu raw322 = `[8efe][streamA][0007][streamB]`，真机 = `[8efe][0007][streamA]`）；
- 证据：`artifacts/devirt954/xyter_ks160.json`、`xyter_pt160_layout.json`（hash 见终表）。

### 11.4 验证

- `pure/xyter.py::build_shield()` 输出 218 字符、"XY" 前缀、`decode_shield()` 回解一致。
- `scripts/lead/verify_xyter_pure.py` 对 c12 41 条逐字节：**36/41 match**；5 条 FAIL 恰为已知 core↔ra 错配对的 idx35-39（其真值由 dynamic 配对表可正确定位）。
- devirt 独立复核 `scripts/devirt/verify_xyter.py`：剔除 idx34-38 后 **PURE RAW MATCH 36/36**（`artifacts/devirt954/verify_xyter.json`）。
- 交叉验证：`pure/xyter.py` 自测输出前缀 `XYjv4AB1Vpm4am16` 与 86 条真机 218 样本一致。
- `scripts/lead/accept_all.py` 已加 check⑧（shield xyter 36/36）：**9 项 ALL_PASS=True（56.9s）**，证据 `artifacts/accept/accept_20261109_032728.json`。

### 11.5 边界（字段级）

- f2（2B）：随机输入项；写入指令未静态定位（不影响纯算，入参可显式给）。
- trailer（16B）：会话材料输入项；03:01 窗内 41/41 恒定，跨窗口 [154:156] 段变化；写入点未静态定位。
- `0x10d797588` 的 sp8 参数：动态证明对输出零差异（非分支判据），去向未定。
- KS160 静态表：二进制内 0 命中（运行期生成/解密）——pure 直接内置已恢复的 160B 常数，属「白盒抽取常量」，不依赖设备。

### 11.6 交付

- `pure/xyter.py`（7,599B sha256 `93596db8cae32b5176b1c9cdc8f5c606bd73cd36e0b1b41e8408eeb78e8945c6`）
- `scripts/lead/verify_xyter_pure.py`
- `docs/XYTER_PURE_9_54.md`；算法长文 `docs/XYTER_9_54.md`（devirt）；结构静态 `docs/XYTER_STRUCT_9_54.md`（mua954，task-30）

### 11.7 task-30 静态补证：f2/trailer 来源与 KS160 生成器（B+，2026-11-09 03:42）

- 独立复核（mua954，36 条 good 逐字节）：raw162/PT160 布局、`x6=SHA1(x5‖x7)`、`x7=r7‖SHA1(const44‖r7)`、`build_raw` 36/36 全部与 pure 一致；`out216=b64(raw162)`、`shield="XY"+out216`。
- **f2（PT[142:144)，2B）**：静态定位到 core 0x10d79752c 尾段 u64 v1 的低 2B（经 XOR），v1 来自运行时 VM 状态（非静态常量）→ pure 作为显式输入项正确。
- **trailer（PT[144:160)，16B）**：= (v1[2:8] ‖ `08 08` tag/len ‖ u64 v2) XOR KS；跨 launch 变化位 raw[146]/raw[154]（会话材料）；静态字节 0 命中 → v2 亦为运行时状态。
- **KS160 生成器**：定位为 **RC4 PRGA 变体，地址 0x10d796140**（B+；key/初始 S 来源未定，二进制无静态 KS 表 0 命中）。pure 内嵌抽取常量不影响 36/36 结果。
- 交付：`docs/XYTER_STRUCT_9_54.md`（11,442B sha256 `98DC8847…56EECEB`）+ `artifacts/mua954/xyter_struct.json`（14,828B sha256 `2382BD2D…3AF65FA8`）+ `xyter_struct_verify.json`（189B sha256 `96BD2385…CAA6378`）；判级 A（布局/派生链）+ B+（f2/trailer/KS 生成器来源）。

#### 11.7.1 task-30 补充静态锚点（2026-11-09 03:48）

- **f2/trailer 填入点（B+）**：`0x10d799f8c` 取 8B 运行期值 v1（VM 槽 ctx+0x6a8，源 ctx+0x6a0 解引用）；`0x10d79a064` 用 serializer helper `0x101b2fae8` 序列化 v1（push 点 0x101b2fb04/fb10/fb1c/fb28/fb34/fb40/fb4c/fb58/fb64）；`0x10d79a0b0–0x10d79a0c4` 序列化 v2（同槽）。PT[140:150)=`07 08 <v1 LE>`、PT[150:160)=`08 08 <v2 LE>`；raw[144:146)=low2(v1)^KS[142:144)、raw[146:162)=(v1[2:8]‖08 08‖v2)^KS[144:160)。
- v1 高 6B 会话/进程级、低 2B 请求级；emu 未模拟该全局时 v1=0、v2=0x8000000000000000；gettimeofday 在序列化前被调用但与 ms/us 编码不符（0/86）。
- **KS160 生成器（B+）**：RC4 PRGA，0x10d796140 起 8x 展开（store PC 0x10d79617c/1c4/1fc/23c/284/2bc/2fc/33c；上下文函数 0x10d796024 疑容器解析+RC4）。二进制无静态表（0 命中，确认）；RC4 key 候选穷举 0 命中（const44/device_id/build/app/token128/白盒 16B 常量 `9ead4e7657c31cc7a2f380698b1aa272`，drop∈{0,256,768,1024,3072}）→ key/初始 S 疑白盒解密，未解；KS 值恒定，pure 内嵌不影响 36/36。
- 未解（字段级）：RC4 KSA/key 来源；u64 v1/v2 语义与生成点（时间已排除）；PT 头 `02 af fa ec 01` 语义与 type 不对称格式。

### 11.8 task-31 收尾静态定罪（2026-11-09 03:52）

- **writer 外层「单份裁剪+0007 插入」= 负结果（A）**：`00 07` 不是插入，而是 XOR 结果——PT[0:4]=x2 LE32（真机 `02 af fa ec`=0xECFAAF02）、PT[4]=x3（真机 1）；raw[2:6]=PT[0:4]^KS[0:4]=`00 07 55 69`；raw[0:2]=`8e fe` 固定前缀。reqAuthority 尾段 0x10d77ad90–0x10d77ae30 逐条核过：只有 SSO 读 → `+[NSString stringWithCString:encoding:4]` → `+stringByAppendingString:` 拼前缀 "XY"；无 substr/长度搬移/插入。⇒ 322B vs 162B 差异在 core 内部状态（B）。
- **sp8 去向（A 静态/B 行为）**：0x10d797588 `ldr w8,[x29,#0x18]` → 0x10d79758c `str w8,[x19,#0x3c]`；唯一消费点 0x10d798674 在 0x10d798640–690 的不透明谓词保护下 append 到 ctx+0x508 的 std::string。emu 两次直跑（dummy+真机实参）该点未执行（code_pcs 13,406 不含）→ 与 dynamic 六取值零差异一致；真机是否执行未定，若执行也不影响 raw。
- **f2/trailer（B 级未定+已排除）**：tail 写入来自 helper 0x101b2fae8（push tag 0x07 → push 0x08 → push 8B value ×8）→ `<07><08><8B value>`；真机实参 emu 跑该 8B value 全 0（不由 6 输入决定）。已排除：静态常量 0/86、1267 组输入/摘要组合 0/36、简单摘录 0/36 → 判为 core 外全局/会话材料。
- 交付：`docs/XYTER_9_54.md` §23（47,125B sha256 08374acc…）；`artifacts/devirt954/xyter_tail_static.json`（53,300B sha256 57309db4…）。
- 剩余建议（字段级）：dynamic 在 0x10d77ad8c 前 dump core ctx（+0x3c、+0x618/+0x6e8/+0x508）；对比真机/emu ctx 前 0x60 字段定位单份路径；sp8 分支命中计数。
