# 小红书 iOS 9.54 — 动态 oracle 快照（mua 第二段 / as.rnote `d` / sign 帧）

版本锚点：`com.xingin.discover` 9.54 / build 9540813（主二进制 sha256 `d50f4fe6ac6d4f5b26e4bc686cfad124799d8ff3e22bb75e9424528083cf1f89`，thin arm64，cryptid 仅 0x38000 一页）。
设备：iPhone 7 Plus（iPhone9,4）/ iOS 15.8.8（19H422）/ palera1n rootless；UDID `RETIRED_DEVICE_UDID`。
采集时间：2026-11-08 13:32–14:30 CST（设备本地 21:32–22:30 PST）。
用途：给纯算组（mua954 / `pure/mua.py`、`pure/d.py`）提供**输入→输出**字节级 oracle 对；纯算实现不依赖设备。
性质：**只读**。不 wipe/不卸载/不登录新账号；唯一例外是本轮经 Lead 明确授权的"清空数据容器复刻 relogin3 路径"（见 §5，keychain 未动、有全量备份可回滚）。

---

## 1. 环境与注入方式

| 项 | 值 |
|---|---|
| Frida | 宿主项目 `.venv` Frida 17.15.3；设备端魔改 coreservd `127.0.0.1:27045`（原版 27042 未用） |
| SSH | `tidevice relay 2223 22`（2222 本轮失效）；`ssh -i frida-mod/keys/id_ios_acl -p 2223 root@127.0.0.1` |
| 采集器 | `projects/xiaohongshu_9_54/scripts/dyn/xhs954_capture.py --mode spawn --bundle com.xingin.discover --hold N --js <merged.js> --out capture/*.jsonl` |
| 脚本基线 | `hooks/xhs954_fullnet.js`（9 层网络/HTTP/签名 hook，JSONL 落盘） |
| 合并脚本 | `scripts/dyn/merge_oracle_mua.py`、`merge_oracle_d.py`、`merge_oracle_d_gate.py`、`guard_leaf_hooks.py` |

所有 hook 地址换算：`runtime = module.base + (va - 0x100000000)`（`module` 为 `discover`）。本文件 VA 均为未滑动地址（__TEXT 起始 VA 0x100000000）。

---

## 2. Round-1：mua 第二段 oracle（已由 Lead 逐字节复核 9/9）

窗口：spawn 1 次，pid 85021，hold 150s，`crash=false`。
产物：`capture/xhs954_oracle_mua_20261108_1340.jsonl` 627,960 B sha256 `7d7515c4e0466387…`（完整 hash 见 §7）。
脚本：`hooks/xhs954_oracle_mua.js`（merged: `hooks/xhs954_oracle_mua_capture.js` 35,396 B）。

点位与实测：

| 点位 | VA | 实测 |
|---|---|---|
| curve 核心（入/出+LR） | 0x103607844 | 2 对调用；`priv=637259650fa5b770dd64b1b1f17a6e82b87fb9f5bbd265e103db6ded421360a7`；point0=`09…00`(基点) → out=`3ed52385…0a64`；point2=`c9b68adc…3637`(PEER_PUB) → out=`32456705…a57a`（= key‖iv） |
| mua init globs | 0x1035caa90 / 0x1035cab4c | 入口读 globs 全 0（调用 once 包装时尚未写入）；补在 curve_out 读：salt16=`0x114f0ec69`、priv32=`0x114f0ecb8`、k32=`0x11472671e`、key‖iv32=`0x114726747`、u std::string=`0x114f0ed80` |
| env 封装 | 0x1035ca664 | 入 x0/x1 = JSON std::string*，sret x8 = b64 结果；采集到 `od_env` / AUTORELEASE 80 B / env JSON 明文 |
| 字节确认点 | 0x10358eedc / 0x10358f49c / 0x10358f578 | 三站点在 Round-1 因 JS 单参调用 bug 未挂上（`Interceptor` 报 `unable to intercept function at 0x100328000`），Round-2 修复后确认可挂 |

结论（Lead m04566）：mua 第二段 `o` = `base64url(AES-128-CBC(key=ss[:16], iv=ss[16:], PKCS7(zlib(env_json, -1))))`，env_json 为显式入参；**9/9 真机 blob 逐字节复现**。

另：`x-mini-mua` 头在 as.rnote 请求上格式为 `base64(JSON) + "." + 签名`（两段），不带 JWT 第三段；在业务 API 上是 `base64url(JSON).base64url(blob).`（三段末尾点）。实测字段见 §4.3。

---

## 3. Round-2：as.rnote `d` 与 sign 帧（A 窗成功）

### 3.1 窗口

`pid 85347`，spawn，hold 240.6 s，`session_end crash=false detached=null(application-requested)`，20,911 events。
产物：`capture/xhs954_oracle_d_A_20261108_1354.jsonl` **343,275,270 B sha256 `fba9f121879ac609877c10ee4a0590c90c9acff673377da118daf9e833c782b6`**。
UI/登录驱动（任务-4 已验证）：`hooks/xhs954_gate_recover_capture.js` 的 gate hook + checkBox + recoverLogin，+ `hooks/xhs954_oracle_d.js`（oracle 采集），merged = `hooks/xhs954_oracle_d_capture.js` 54,249 B，`node --check` 通过。
事件序列：`gh_call/gh_ret`（隐私门 `+hasNotAgreedPrivacy`→0）→ `rc_box`→`rc_action`→`rc_sel 0→1`→`rc_click via=recoverLogin` → `POST /api/sns/v4/user/login/device_password` 200 → message/config 200、`/user/me/authority` 200、homefeed 200 → `POST https://as.rnote.com/api/v1/profile/ios`（device 已注册，故不重发 register/cfg/prb）。
计数：req=947、resp=1894、sign=90、ssl=4415、gid=126、od_curve×4、od_globs×4、od_env×16、od_wrap 60/181、od_frame×6、rc_* 全命中。

### 3.2 oracle 点与命中情况

| 点 | VA | 命中 | 说明 |
|---|---|---|---|
| curve 核心（白盒 X25519 标量乘） | 0x103607844 | ✅ 4 次（2 对） | priv/point/out + LR；curve_out 时读 globs |
| mua init globs | 0x1035caa90/0x1035cab4c | ✅（经 curve_out 读） | salt16/priv32/k32/ss32/u |
| env JSON builder | 0x1035b4404 | ✅ 16 次 | 入参 std::string 解密 + retval 解码 |
| mua 加密封装 | 0x1035ca664 | ✅（round-1 已证） | sret x8 = b64 |
| AES 站点（共享 ss） | 0x10358f578 | ⏸ 未挂（PIPE_LEAF=false） | Lead 指派的 4 字节点之一，但因前两窗 watchdog 崩溃先禁用叶 hook |
| PKCS7 / zlib 叶函数 | 0x10358f49c / 0x10358eedc | ⏸ 未挂（同上） | 同上 |
| AES 站点（provider key） | 0x1035ee3ac 内 0x1035ee490 | ❌ 未触发 | 本次 as.rnote profile `d` **不走** provider key 链 |
| provider | 0x1035f212c | ❌ 未触发（0 次） | 同上 |
| X25519 链 | 0x1035ee310 | ❌ 未触发（0 次） | 同上 |
| d 封装候选 | 0x1035cccbc / 0x1035ee3ac | ❌ 未触发（0 次） | 同上 |
| **sign 帧 P1（epilogue）** | **0x1035c7708** | ✅ 3 次 | `[sp, sp+0x2680]` 全帧 9,856 B ×3 + x26 区 `[sp+0x1000, sp+0x1400]` |
| **sign 帧 P2（S5 后）** | **0x1035bbaf4** | ✅ 3 次 | 同上 |

P1/P2 每次事件含 `sp/lr/x0..x8/frame_len=0x2680/frame_b64/x26_area_b64`；`frame_b64` 13,144 字符（9,856 B）。3 次 frame 的 `sp` 分别为 `0x16b8a9e20`、`0x16d62fbb0`、`0x16d48b750`。

### 3.3 `d` 实测明文 / key / iv（A 级，本次采集）

`POST https://as.rnote.com/api/v1/profile/ios`，body `{"a":"ECFAAF02","d":"<5008B cipher b64url>"}`：

| 项 | 值 |
|---|---|
| 解码 `d` 后密文长度 | 5,008 B（16 的倍数） |
| AES key | `09d6c8e28eff5aa5c8c5bac1ac5eafc6` = **shared[:16]** |
| AES iv | `08331ac8095f577384b7e6f98b841043` = **shared[16:]**（本次 launch globs `shared_hex=09d6c8e28eff5aa5c8c5bac1ac5eafc608331ac8095f577384b7e6f98b841043`） |
| 明文长度 | 9,545 B（zlib 解压后 env JSON） |
| 明文 sha256 | 见 `asrnote_d.jsonl` 字段 `d_plain_sha256` |
| 明文首部 | `{"x0":"com.xingin.discover","x1":"9.54","x100":"2.608696",…}`（env JSON，键 x0/x1/x1xx 动态构造） |
| mua（同一请求） | `mua_payload = {"a":"ECFAAF02","c":75,"i":2,"k":"da48a8291826cadb014fd0eabbaeacf7a1b27d01ede7cdb0796fa95c6807f00f","m":"1794116899747","n":"6cae8ad99f12266569bd5eefe604c002","o":"YmjgJKMYi9a_D5mOeuBu2A","p":"i","s":"a4c614064c7c6c2a03df2ac712554d75","v":"2.2.42"}` |
| 其它头 | `x-mini-s1=ACcAAAAB1kLyidTs9lk6cjN/T0ca7Sjz3wfblWXj6TCdC6XDURXsdDU6BabgabB5hclYyL0fqy8S2vkJRbM=`；`x-mini-sig=7559d3f9…67c5`；`x-mini-nsig=2f27d1a5…1092` |

**结论（A 级实测）**：as.rnote profile/ios 的 `d` 与 mua 第二段 `o` **同一条链、同一个会话 shared secret**：
`d_b64url = base64url( AES-128-CBC(key=ss[:16], iv=ss[16:], PKCS7(zlib(env_json, -1))) )`。
与静态 `docs/MUA_D_9_54.md` §2.2 的预测一致（d 对应 AES 站点 0x1035cc850 / 0x1035ccce4 所在的 0x1035cc6fc 函数，而非 0x1035ee3ac provider 链）；本次动态证据直接排除"d 用 provider key"假设（provider/x25519chain/d-wrapper 三处 0 命中）。
注意：`d` 的 env_json 与 mua `o` 的 env_json **内容不同**（同一 launch、同一 ss，但键值/长度不同：d 明文 9,545 B；mua env 为 ~293 B 头那类小体），因此 pure 端须以"env_json 显式入参"分别喂两套。

### 3.4 P1/P2 sign 帧的用途

- 3 次连续签名（启动批，ms 间隔 ~120–200）：P1/P2 各取 3 帧，帧内应同时含 62B raw（`00 <ctr> 00 00 00 01` + pay56）、56B pay、S1–S5 out、nonce16、ms/day。
- 帧文件：`artifacts/oracle_d/A_20261108_1354/frame_dumps.jsonl`（6 行，每行含 frame_b64 与 x26_area_b64）。
- 关联：`sign_records.jsonl`（90 条）逐条含 method/url/payload/四头（s1/sig/nsig/gid）+ 解码后 `mua_payload`（c/m/n/k/s/o）。与 frame 用 `_ts` 对齐（frame ts 1794116887.328/.459/.658；对应 sign ts 1794116887.712/.870/.870 批）。
- 第 3 次签名前后的 `mua.c` 实测 1,2,3 递增；`mua.s` = globs salt；`mua.k` = globs k。

### 3.5 C/D/E/S5 组：内存镜像、TIOptions、sign 帧与 HMAC 全量（只读 attach，同日）

Lead m04876 追加的四组只读 dump，在 A 窗**同一进程 pid 85347 上 attach（不重启）**分两次完成：

| 组 | 内容 | 结果 |
|---|---|---|
| C 内存镜像 | `Memory.readByteArray(0x114726000, 0x2000)`（8 KB 串池/XOR 明文域）+ `0x114F0E000`（4 KB BSS glob） | `artifacts/oracle_d/g2_20261108_1400/mem_pool_0x114726000_0x2000.bin` 8,192 B sha256 `2b33a895…`；`mem_glob_0x114F0E000_0x1000.bin` 4,096 B sha256 `910dfbe2…`。**运行态均为 rw- 可读**（module base `0x104550000`，runtime=base+(va-0x100000000)） |
| D TIOptions | `[TIOptions sharedInstance]` 13 个 getter + sigCount/profileCount 采样 | `tioptions.jsonl` 13,467 B sha `3521fd97…`（首次 attach 采样）；第二次 attach 8,155 B sha `4da3f635…` |
| E sign 帧快照 | 0x1035c7708 / 0x1035bbaf4，帧 `[sp,sp+0x2680]` + x26 区 | `frame_dumps_G.jsonl` 1,273 B sha `fe842fa8…`（attach 期间签名 1 次）；完整 6 帧见 A 窗 `frame_dumps.jsonl` |
| S5 修复重抓 | D16 msg 上限 4096 B、key 64 hex 全量 | `hmac_S_fullmsg.jsonl` 2,508 B sha `db361150…`（S1..S5 ×3，S5 msg_len 808/804/801 全量，key 因旧版 Buffer bug 记 null；**F 窗已修正**，见 §3.6） |

C 组实测：串池含 `x-mini-mua`/`x-mini-nsig`/`x-mini-s1`/`x-mini-sig`、`UIDevice.currentDevice`、`CTTelephonyNetworkInfo.*`、`2.2.42`、`TIDylibCheckV1`、`CFBundleIdentifier` 等明文；glob：`flag@0x114F0EC40=1`、`salt@0x114F0EC69=a4c614064c7c6c2a03df2ac712554d75`、`priv@0x114F0ECB8=3bd8ba76…d8bd`；pool：`k@0x11472671E=da48a829…7f00f`、`ss@0x114726747=09d6c8e2…1043`（与 §3.3 的 d key/iv 前缀一致）。
D 组实测：`appID=ECFAAF02`、`cVersion="10"`、`sdkPoint="ei"`、`gid=""`、`appHost/channel/vw/xyCommonHeader/currentXYCommonHeader=nil`、`riskResult={"s1":"0|0|0|0|0","d1":"121|122","s2":"1|0",…}`、`riskItem` 14,444 字符、`abRequest=0`、`isOverseaHost=1`、`sigCount=191`、`profileCount=1`。

> 注意：modded Frida agent **无 Node `Buffer`**，宿主侧 base64/hex 解码须用纯 JS（`Uint8Array` + 手写表），否则内存页 `b64=null`（首窗现象，已在第二窗修复）。idle（`Ts` 挂起）时 attach 110 s 无签名事件，E/S5 需冷启动或活跃窗口。

### 3.6 F 窗：as.rnote 四端点齐发 + register `d` + F1–F6 / S1–S5（冷启动，crash=false）

窗口：`pid 85647`，spawn，hold 151.0 s，`crash=false`，7,244 events。
产物：`capture/xhs954_oracle_f_20261108_1414.jsonl` **9,072,376 B sha256 `361e2729da2e11403d885c8fbe1459baa363354b0f0071575fa417ee6cd6a2fd`**。
合并脚本：`hooks/xhs954_oracle_f.js`（44,282 B）+ `hooks/xhs954_gate_bypass2_capture.js` → `hooks/xhs954_oracle_f_capture.js`（`node --check` 通过）。

**as.rnote 四端点全打**（本 launch 的 C 组内存镜像 `artifacts/oracle_d/g_f_20261108_1426/`，pool sha `a695ed66…`、glob sha `a45b19e0…`）：

| 端点 | body 概览 | `d` |
|---|---|---|
| `cfg/ios` | 175 B，`did=00000000309b364649526ed82ba5f0026627b152` | 无 |
| `register/ios` | 1,072 B；`e={device_id A4A86D77-FD4E-42AA-B450-E286166ABF79, sid session.1794116898542080655725}`；`k=570b8eaf…2b09`、`s=15b4dfe5…7ae29`、`u=00000000309b…b152`、`vd=ACEAAAAB…nYY=` | `d` b64url 683 字符 → raw **512 B**；同 ss 本地解密 → zlib 明文 **849 B**，头 `{"x10":"19H422","x11":"iPhone9,4","x13":"1080,1920","x23":"2…` |
| `profile/ios` | 7,535 B | `d` b64url 7,083 字符 → raw **5,312 B** → 明文 **10,103 B**，头 `{"x0":"com.xingin.discover","x1":"9.54","x10":"19H422","x100":…` |
| `prb/ios` | 608 B | — |

F launch 的 shared secret/globs（同日实测）：`ss_hex=625f5c9249e95855c864cb44c23f4fe82eb03e47e73b12b306bd2d48bb5cab4d`、`k_hex=570b8eaf…2b09`（=register body k）、`salt=15b4dfe5…7ae29`（=register body s）、`priv=852c9563…4de`。
**双对拍**：同 launch、同 ss，register 512 B 与 profile 5,312 B 两段不同明文各自加密；**Lead 2026-11-08 14:06 独立解密复算一致**（register 849 B、profile 10,103 B，同 `ss=625f5c92…`），三条 d（A profile 9,545 B + F register 849 B + F profile 10,103 B）已合并为 `oracle/d_corpus.jsonl` 60,527 B sha256 `abc7cc86…`，mua954 跑 3/3 终验。

**prb/ios**：`d` raw **92 B**，非 AES——结构为 `[u64 BE 0x20=32][k32][u32 BE 0x30=48][48 B 尾段]`（k 与同 launch `570b8eaf…2b09` 一致，尾段首 `34f6673b…`），与静态 `docs/MUA_D_9_54.md` §2.3 的 92 B TLV 口径一致；本窗**无** `dvf/ios` 端点（四端点=cfg/register/profile/prb，见 §3.6 表）。

**F1–F6 点位命中（本窗实测，pid 85647）**：

| 点 | VA | 命中 | 说明 |
|---|---|---|---|
| F1 base64_encode | 0x1035ee634 | ❌ 0 | — |
| F2 aes（enc，三参） | 0x1035ee3ac | ❌ 0 | d 链不走该封装 |
| F2 aes_decrypt | 0x1035ee4fc | ✅ 2 | 入参 `x0=0x11d31ba08`；len 读数异常（489 MB，签名布局不符）仅证被调用 |
| F3 rsa_make_key | 0x1035ee170 | ❌ 0 | — |
| F3 generate_key | 0x1035ee310 | ❌ 0 | — |
| F4 material provider | 0x1035f212c | ✅ 9 | obj=`0x11d31ba08`；slot1 返回 44/172/128/160/155/32 B（含 `https://cgljdhvyzxm.xhscdn.com/c/99174202b39e2aee6d746e980afa0dd3.enc?sign=…`）；slot2 返回 32 B `ZJYXZNdwKBoaA5fIuREsEeteNrPfCyz0bXLnhlzeTqQ=` |
| F5 crypt/hybrid ctor | 0x1035ed9e0 / 0x1035eec6c | ✅ 2 / 2 | `x0=0x11d31ba08 x1=0x1319c8610 x2=1 x3=0` |
| F6 TA 桥 | 0x101a19980/9a00/9a20/9a6c | ✅ 2/2/1/2 | 全部在启动 14:14:03 前后，早于签名窗口，与 d 无时间关联 |

结论：**d 链不走 provider / rsa_make_key / base64_encode / enc-AES 这些候选点**；F4 material provider 只在启动材料加载期被调用（URL/证书类），与 d 加密无直接关系；**env 组装者仍未定位**（F 组未命中）。

**S1–S5（本窗 535 条 = 107 签名 × 5，key 64 hex + msg ≤4096 B 全量在 `f_events.jsonl`）**：

| 站点 | 次数 | key | msg_len |
|---|---|---|---|
| S1 | 107 | 固定 `029e212a…0a48c60f` | 8（`EPOC`+epoch） |
| S2 | 107 | 固定 `48845fb8…3650e476` | 36 |
| S3 | 107 | 同 S2 | 36 |
| S4 | 107 | **每次不同**（107 个 32 B） | 523 / 587 / 630 |
| S5 | 107 | **每次不同**（107 个 32 B） | 1022 / 1028 / 1029 / 1030 / 1031 / 1035 |

P1/P2 帧：`of_frame=214=107×2`；sigCount 204→216（20 s 采样），profileCount=1 恒定。F 窗的内存镜像只出 C 组；E/S5 全量事件在 capture 内（`of_frame`/`of_hmac`），不在 `g_f_20261108_1426/` 的 jsonl（该目录只含两次 C 组 dump 与 tipotions）。

---

## 4. 产物与用法

### 4.1 目录

```text
projects/xiaohongshu_9_54/
├── capture/xhs954_oracle_mua_20261108_1340.jsonl      # round-1（mua）
├── capture/xhs954_oracle_d_A_20261108_1354.jsonl      # round-2 A 窗（d + P1/P2）
├── capture/xhs954_oracle_d_20261108_1342.jsonl        # 崩溃窗 1（证据）
├── capture/xhs954_oracle_d2_20261108_1345.jsonl       # 崩溃窗 2（证据）
├── capture/xhs954_oracle_d3_gateonly_20261108_1347.jsonl  # 崩溃窗 3（无 driver，证据）
├── capture/xhs954_dump_cd_20261108_1356.jsonl / dump_cd2_20261108_1400.jsonl  # C/D attach 两窗
├── capture/xhs954_oracle_f_20261108_1414.jsonl        # F 窗（四端点 + register d + F1–F6 + S1–S5）
├── artifacts/oracle_d/A_20261108_1354/
│   ├── summary.json            # 计数、globs、frames 摘要、sign_records、asrnote_d 结果
│   ├── frame_dumps.jsonl       # P1/P2 全帧（6 条）
│   ├── asrnote_d.jsonl         # as.rnote 请求：四头 + payload + d 解密（key/iv/plain/cipher）
│   ├── sign_records.jsonl      # 90 条 sign：method/url/payload/四头/解码 mua
├── artifacts/oracle_d/g2_20261108_1400/               # C/D attach：2 个内存镜像 + tioptions + hmac_S_fullmsg(旧) + frame_dumps_G
├── artifacts/oracle_d/g_f_20261108_1426/              # F 窗 C 组内存镜像（pool/glob）
├── artifacts/oracle_d/F_20261108_1414/                # F 窗抽取：f_events/asrnote_events/d_corpus(草稿)/d_plain_profile
├── artifacts/oracle_d/run1_od_events.jsonl / run2_od_events.jsonl  # 崩溃窗 od_* 事件
├── artifacts/oracle_d/crash_*.ips                     # 崩溃报告
├── artifacts/oracle_d/hashes_20261108.{json,md}       # 全产物 size+sha256 表
├── artifacts/backup_20261108_1352/                    # 清容器前全量备份 + MANIFEST.md
└── docs/ORACLE_MUA_9_54.md                            # 本文
```

### 4.2 用 d 记录做 pure 对拍

```python
import base64, json, zlib
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

rec = [json.loads(l) for l in open('artifacts/oracle_d/A_20261108_1354/asrnote_d.jsonl', encoding='utf-8')][0]
key = bytes.fromhex(rec['d_key_hex']); iv = bytes.fromhex(rec['d_iv_hex'])
ct = base64.urlsafe_b64decode(rec['payload_json']['d'] + '=' * (-len(rec['payload_json']['d']) % 4))
pt = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor().update(ct)
pad = pt[-1]; pt = pt[:-pad]
env_json = zlib.decompress(pt)          # 9545 B，sha256 见 rec['d_plain_sha256']
pure_d = base64.urlsafe_b64encode(
    Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor().update(
        zlib.compress(env_json) + bytes([16 - len(zlib.compress(env_json)) % 16]) * (16 - len(zlib.compress(env_json)) % 16)
    )).rstrip(b'=')
assert pure_d.decode() == rec['payload_json']['d']))   # 需按 PKCS7 规则补字节后加密
```

（生产对拍时 `env_json` 是运行期采集结构；pure 端以显式入参 + 同样 `ss` 即可逐字节复现。）

### 4.3 头格式备注

- 业务 API `x-mini-mua` = `base64url(JSON) . base64url(blob) .`（三段、末尾点）。
- as.rnote `x-mini-mua` = `base64(JSON) . 签名`（两段）；本窗实测 2 段。
- `x-mini-gid` 本窗为 None（该请求未带）；`x-mini-sig/nsig` 均为 64 hex。

---

## 5. 崩溃证据与 A 窗成功条件（重要）

Round-2 前三个窗口（gate hook + recover driver、非清空容器）在 ~20 s 被 iOS watchdog 杀：

| 窗 | pid | capture | 崩溃 |
|---|---|---|---|
| oracle_d #1 | 85128 | `xhs954_oracle_d_20261108_1342.jsonl` | `discover-2026-11-07-214123.ips`：FRONTBOARD `0x8BADF00D` scene-create watchdog 19.16 s，SIGKILL，main-thread |
| oracle_d #2 | 85183 | `xhs954_oracle_d2_20261108_1345.jsonl` | `discover-2026-11-07-214317.ips`：同签名，19.15 s |
| gate-only（无 driver） | 85253 | `xhs954_oracle_d3_gateonly_20261108_1347.jsonl` | 同签名，21.2 s |

归因（A 级）：**gate 绕过 + 非清空容器（残留旧登录态）**组合触发主线程阻塞；与 driver 是否在场无关（无 driver 窗同样崩）。对照：Round-1（不绕 gate）稳定 150 s；relogin3/A 窗（先清空容器）稳定 240 s。
处置：经 Lead 授权，先做 fresh backup（`artifacts/backup_20261108_1352/`，container_full 623,605,760 B sha `1e8861f2…`），`dev_rezero.sh` 清空数据容器（14,447→1 files；keychain 未动），killall cfprefsd，再 spawn → **A 窗 240.6 s 无崩溃、登录成功、as.rnote d 全链路落盘**。

---

## 6. 未解 / 后续

1. **register/ios 的 `d`**：A 窗设备已注册只发 profile；**F 窗（§3.6）已取得 register `d`**（new identity `u=00000000309b…`，raw 512 B→明文 849 B，同 launch ss 解密成功），已交 Lead 补 `oracle/d_corpus.jsonl`。「首启登录态下 register e 带 uid」这一变体的 `d` 仍无 oracle（F 窗 e 无 uid），如需可再开一窗但本轮不重放。
2. **cfg/prb 的 body 加密**：F 窗已抓到 cfg（175 B 明文 body，无 d）与 prb（608 B，body 待与 MUA_D §2.3 的 92 B 容器对齐）；prb `d` 明细仍未抽。
3. **provider 链（0x1035ee3ac/0x1035ed9e0/0x1035f212c/0x1035ee310）**：A/F 两窗实测证明 as.rnote `d` **不走**该链；F4 provider 仅在启动材料加载期被调用（URL/证书类）；env 组装者（`__ti_collect__` 类）仍未定位。
4. **AES/pad/zlib 叶 hook**：本轮默认关闭（PIPE_LEAF=false）以规避主线程长占用；如静态组需要叶站点现场参数，可在 A 窗稳定路径下改用 onLeave 轻量采样再验证（非本轮必须）。
5. P1/P2 帧的解析（62B raw / 56B pay / S 值）由 sign 算法侧使用，本轮只保证 3 次连续采样与关联字段齐全。

---

## 7. 全产物 size + sha256

见 `artifacts/oracle_d/hashes_20261108.md`（本轮全部 capture/artifacts）。关键条目：

| 文件 | size | sha256 |
|---|---|---|
| capture/xhs954_oracle_mua_20261108_1340.jsonl | 627,960 | `7d7515c4e0466387…`（全值见 md） |
| capture/xhs954_oracle_d_A_20261108_1354.jsonl | 343,275,270 | `fba9f121879ac609877c10ee4a0590c90c9acff673377da118daf9e833c782b6` |
| capture/xhs954_oracle_f_20261108_1414.jsonl | 9,072,376 | `361e2729da2e11403d885c8fbe1459baa363354b0f0071575fa417ee6cd6a2fd` |
| capture/xhs954_dump_cd2_20261108_1400.jsonl | 24,422 | `378fe79609ac03d5…` |
| capture/xhs954_dump_cd_20261108_1356.jsonl | 16,841 | `033a364a…` |
| artifacts/oracle_d/A_20261108_1354/summary.json | 10,292 | `9bbbde7f6f8856eb…`（全值见 md） |
| artifacts/oracle_d/A_20261108_1354/frame_dumps.jsonl | 89,425 | `23c4f6baa29af245…` |
| artifacts/oracle_d/A_20261108_1354/asrnote_d.jsonl | 31,317 | `d414f08c7a929637…` |
| artifacts/oracle_d/A_20261108_1354/sign_records.jsonl | 157,974 | `6d70a5b45c2a46f8…` |
| artifacts/oracle_d/g2_20261108_1400/mem_pool_0x114726000_0x2000.bin | 8,192 | `2b33a8953e7909d917d35cd0e96257801cbeaab8dc289588e435b90651725ab0` |
| artifacts/oracle_d/g2_20261108_1400/mem_glob_0x114F0E000_0x1000.bin | 4,096 | `910dfbe20b5a4a90d3b1958a450710dd22a4d0c51a770cc7c6ddf2f87d483f18` |
| artifacts/oracle_d/g2_20261108_1400/tioptions.jsonl | 8,155 | `4da3f63505b0323b82c2a20d3bbf31ab3235bfcdfa1e1a49d267d9afaf20df32` |
| artifacts/oracle_d/g2_20261108_1400/frame_dumps_G.jsonl | 1,273 | `fe842fa8024d1dc0ce86a9d51c8d5e3dbd54e2934ed65814cfcd4b9b9db2e155` |
| artifacts/oracle_d/g2_20261108_1400/hmac_S_fullmsg.jsonl | 2,508 | `db361150104eb32ed7dd3204d6a991b67e447526edf75791d856f0ea64c07930` |
| artifacts/oracle_d/g_f_20261108_1426/mem_pool_0x114726000_0x2000.bin | 8,192 | `a695ed66112c38d163c886346e8a9b789cba5ba9e4d07806d38114a2896bf628` |
| artifacts/oracle_d/g_f_20261108_1426/mem_glob_0x114F0E000_0x1000.bin | 4,096 | `a45b19e0b2a0bf99cd112faf4ccf4f1b4bb0743e1b0b9e9acaffc5265743c149` |
| artifacts/oracle_d/F_20261108_1414/f_events.jsonl | 1,296,456 | `ffff183ef32d4fff393870b9a3f9797b741febebedb8f8bd9b968fa1e079dc57` |
| artifacts/oracle_d/F_20261108_1414/asrnote_events.jsonl | 77,006 | `897d29a6378c6a74b1eda6251b8aae9a070d39b1b946d43442cc71ee35b65495` |
| artifacts/oracle_d/F_20261108_1414/d_corpus.jsonl（F 窗草稿，Lead 另有正式版） | 37,157 | `ec409b8b9a4b047e60cb731817d7c5a87f93290a36450e2f6b1c7d59030f4dc3` |
| artifacts/oracle_d/F_20261108_1414/d_plain_profile_F_20261108_1414.json | 10,103 | `33a88c61982ba710e5cdecf72a65015c8f5230237ab643a24b0531eb2f02edbc` |
| artifacts/backup_20261108_1352/container_full.tar | 623,605,760 | `1e8861f21905afed…` |
| artifacts/l4_s1_lr/l4_hits.jsonl | 55,571 | `C6AAE3731622CFC13A5FEABA6F58A5233661CFF296E8DBFC14FED1FEA75189D7` |
| artifacts/l4_s1_lr/s1_vd_frame_check.json | 894 | `2CB8FE264687E0A1C900FDD6E15658AA4D722249592CD488B1878DC4B1D3AB33` |

（本文自身的终值 size+sha256 以本轮交付消息为准；`artifacts/oracle_d/hashes_20261108.{json,md}` 记录全部 capture/artifacts 终值。）

---

## 8. task-11 L4：`x-mini-s1` / `vd` 生产者调用者 LR（只读 attach，2026-11-08）

目的：xvm954 静态反汇编出 `s1` / `vd` 头字段的生产者。212 个字符串池 leaf thunk 中 `'x-mini-s1'` thunk=`0x1019fdc48`、`'vd'` thunk=`0x1019fdfd8` 静态 0 引用，故用一次正常 sign 的运行期间接调用取调用者 LR。

- 窗口：attach 现有 App（`ipid=86017`，登录态发现页，未 kill/未清容器/未改状态），`--hold 80`，`crash=false`，`detached=application-requested`；模块基址 `base=0x100428000`；hook 219 项（212 pool thunk + 5 名字 thunk + O5a `0x10358f0d4` + O4 wrapper `0x103591bc0`），`0x10d78f2b4` / `0x10e961450` / `0x10e960f30` 三个候选 attach 失败（属数据区，不可拦截）。
- 触发：App 启动/前台首轮正常 sign（非注入调用、非重放），窗口内单次 sign 即出全部名字 thunk。
- 调用者 LR（runtime → 模块 VA = runtime − base + 0x100000000）：

| 名字 thunk | thunk VA | hits | 调用者 LR (runtime) | **调用者 VA** | x0 | x1 | x2 | x3 | sp |
|---|---|---|---|---|---|---|---|---|---|
| x-mini-s1 | 0x1019fdc48 | 3 | 0x1039e9664 | **0x1035C1664** | 0x118791400 | 0xda03 | 0xda03 | 0x119b07200 | 0x170e0b4f0 / 0x1711e04e0 |
| vd | 0x1019fdfd8 | 2 | 0x1039c5308 | **0x10359D308** | 0x1711e2ae0 | 1 | 0xfffffffffffffff5 | 0x283362c55 | 0x1711e24c0 |
| x-mini-sig | 0x1019fddd8 | 3 | 0x1039ef304 | 0x1035C7304 | — | — | — | — | — |
| x-mini-nsig | 0x1019fdb6c | 3 | 0x1039e9424 | 0x1035C1424 | — | — | — | — | — |
| x-mini-mua | 0x1019fd9fc | 3 | 0x1039e30b8 | 0x1035BB0B8（贴近 S5 `0x1035bbaf4`） | — | — | — | — | — |

- 同窗其他池 thunk 调用者（VA，便于对齐 mua 组装者）：`'a'`=0x1035CA16C、`'c'`=0x1035CA1DC、`'k'`=0x1035CA2F8、`'u'`=0x1035CA238、`'s'`=0x1035CA290、`'i'`=0x1035CA104、`'p'`=0x1035CA124、`'v'`=0x1035CA0D8、`'2.2.42'`=0x1035CA0B8；完整 68 项见 `artifacts/l4_s1_lr/summary.json` 的 `thunk_hit_table`。
- O5a b64 编码候选 `0x10358f0d4`：7 次命中，len ∈ {92, 201, 295, 448}（**无 56/57/62**）；调用者 VA=0x1035BAE5C、0x1035CA36C、0x1035CA864、0x1035CC8C0（后两个在 `0x1035cc6fc`/`0x1035cc850` AES 站点附近）。
- O4 wrapper `0x103591bc0`（`TITiny +signWithMethod:url:payload:`）：2 次命中，调用者 VA=0x1042FA284、0x10359E560；返回对象 ret=0x2816bf320 / 0x2816af040，已 dump 0x200B。
- 帧：5 个名字 thunk 命中时 `[sp, sp+0x400]` 已 hex dump（`data_hex`，每帧 2048 hex 字符）；`s1`/`vd` 三次/两次命中 LR 分别恒为 `0x1035C1664`/`0x10359D308`（同一函数）。帧内 qword 扫描未发现 `[ptr, len∈{56,57,62}]` 形状的缓冲对（`s1_vd_frame_check.json`），即 62B/56B raw 不在该栈帧窗口内，xvm 侧以 LR=0x1035C1664 / 0x10359D308 反汇编为准。
- 结论：**`x-mini-s1` 生产者调用点 = 0x1035C1664；`vd` 生产者调用点 = 0x10359D308**（ARM64 VA，主模块，base 任意）。xvm954 可对这两个地址及其 caller 链反汇编。
- 产物：`capture/xhs954_l4_s1_lr4_20261108_1417.jsonl` 118,445B sha256=25602A91DD37F555527906B34B6EE50E6EC1827B7A89D821F34C859D827DCA72；`artifacts/l4_s1_lr/{summary.json 17,593B sha256=DAE79C17EB950F9E00BFB88C8708FFC99EAA452D7E26825CD76F4810F6C3C6DD, l4_hits.jsonl 55,571B sha256=C6AAE3731622CFC13A5FEABA6F58A5233661CFF296E8DBFC14FED1FEA75189D7, s1_vd_frame_check.json 894B sha256=2CB8FE264687E0A1C900FDD6E15658AA4D722249592CD488B1878DC4B1D3AB33}`；旁证窗口 `xhs954_l4_s1_lr2_20261108_1416.jsonl` 86 hits（lr 修复前，lr=None）保留。

## 8b. task-14：XVM 实例 / guest 函数 / 57B 黄金向量（只读 attach，2026-11-08）

目的：为 devirt954 的「离线重建 XVM 实例」提供真机对照（实例 dump、guest 入口、staging、out57）。
完整记录 + 全量 hash 见 `artifacts/xvm_vm/README.md`（本小节为摘要）。

### 8b.1 窗口结果

| 窗口 | pid | 脚本 | 结果 |
|---|---|---|---|
| W1 (task-13) | 86017 | `hooks/xhs954_l4_enc.js` | b64 真 body=`0x10358f0d4`（`0x10358f0c8` 为 12B thunk：`mov w2,#0; mov w3,#0; b 0x10358f0d4`；`0x10358f490` 是 urlsafe 变体 `mov w2,#1`）；b64i 命中 len∈{201,448,295,5824} 全 x2=1(urlsafe)，**无 56/57/62**；名字 thunk 顺序 mua→nsig→s1→sig；门面 0x10359cc74 / wrapper 0x1035ca7f4 各命中 |
| W2 | 86860 | `hooks/xhs954_vm.js` | 4 个函数入口 hook OK（`prod_0x101a7322c`/`ret_0x101a73ea4`/`vmentry_0x101a1d988`/`fn_0x101a1bcd8`）；**12 个指令级 hook 全被拒**（`Error: unable to intercept function at 0x…; please file a bug`，含 callsite `0x101a73ea0` 与 11 个 blr 点；base=0x104b10000、pc=0x10652d988=R(0x101a1d988) 证明地址换算正确）；3 组 VM 调用 ctr=101/102/103，out57 首字节均 0x01，staging_len==msg_len+4 |
| W3 | 86978 | `hooks/xhs954_vm3_full.js` | 1 组完整向量：prod(ctr=93)→vm_entry(ctr=94, staging 1116B)→vm_entry_ret(out57 首字节 0x01)→fn；**Stalker 一执行 agent 即死**（0 call 事件，capture 29 行定格）；App 未崩、无 .ips |
| W4 | 87232 | `hooks/xhs954_vm4_full.js` | 未登录态：仅 1 条 `vm4_prod`（ctr=56，x5=0x15=21，P1=`POST /api/sns/v1/note/detailfeed/preload`），**无 sign tag / 无 vm_entry**；启动后 App 被 iOS 挂起；收尾 runner 挂死 kill 后 agent wedge |

### 8b.2 W3 黄金向量（已交 Lead）

- staging（1116B）sha256=`26E72C47EA45F132247BE4869878456B7E93339D466131CA21DA76856E8865D5`；
  前 96B=`POST\n/api/sns/v1/system_service/device_params_info\n\n28a8fe1bb69bf7109b991bdfe7744b49bf7ffcb22e55`
- out57（57B）=`01fd285d19a8d2e962410a78453de974f9392f1c18f227e3fb5d123aceae2ae686b0d5f29ef8a25982349a6fe33bbcd3d024400205d855e470`
- 壳结构：`s1_62 = 00 || LE32(ctr) || out57`（62B → 标准 base64）。Lead 候选 A(ctr=93)=`AF0AAAAB/ShdGajS6WJBCnhFPel0+TkvHBjyJ+P7XRI6zq4q5oaw1fKe+KJZgjSab+M7vNPQJEACBdhV5HA=`、B(ctr=94)=`AF4AAAAB/Shd…`（同尾）；**真机同请求 s1 未捕获 → A/B 未实证**。
- 实例 dump 512B×3 相同 sha256=`7BA26118BF667366C94D75AE49474039CE9718D2A1FAC5F2565378677BAAF24D`；0x1a0 处 ASCII `wasn_uni`/`table`（疑 wasm 类运行时表，供 devirt 参考）；512B 内无 AOT 区代码指针。

### 8b.3 关键失败结论（可复用）

1. 本机魔改 agent 的 **Stalker 在 VM 线程不可用**：`Stalker.follow(threadId,{events:{call:true}})` 后 agent 整体死亡（App 不崩）；不要再用 Stalker 枚举 guest 调用。
2. **指令级 attach 被拒**（`unable to intercept function at …; please file a bug`）：只能挂函数入口。
3. **agent wedge 复现**：非干净 detach（runner 挂死后 kill job）→ 该 pid attach 可成功但 `sess.create_script` 恒 `frida.TransportError: timeout was reached`；`kill -CONT`/重启 coreservd 无效，只有重启 App 进程恢复。
4. 未登录态启动无完整 sign 链（W4）：1 条 prod、无 sign tag、无 vm_entry。

### 8b.4 未解

- 同请求真机 `x-mini-s1` 与 (staging, out57, ctr) 的配对（A=93/B=94 未实证）。
- guest x8 归属（W3 fn 入口 x8=0x114baa070 非主模块，Module.findModuleByAddress 未采）。
- 实例字段解引用 dump（`[inst+8/10/18/40/58]` 各 16KB、holder `0x114F11460`、ctr 全局）、deps 未执行（W4 后 agent wedge，按 Lead 不再重启）。
- W4 未触发 vm_entry 的原因（未登录 + 启动挂起）：`vm4_prod` token-only 分支未解析。

产物路径：`capture/xhs954_l4_enc_20261108_1426.jsonl`（47,267B sha256=D3FE7203CEBC59DE9A0FBCB0BAA4ADED0127398657051AB9132E57795F07236E）、`capture/xhs954_vm_20261108_1457.jsonl`（23,143B sha256=04372BB915A8BC75019D2AEFC714C94F197B0601ADA8A09F4D78AFC5837A2ED3）、`capture/xhs954_vm3_20261108_1459.jsonl`（19,618B sha256=B124520281FD7D5035A3C6EB906A8EEBB61723213E80CEB068E411D3FEBD8FDA）、`capture/xhs954_vm4_20261108_1510.jsonl`（167,691B sha256=E7BA7C8AAF3E3ED78B183B902C2AE5F1D0DE92CA5E61981354169600A59D3841）、`artifacts/xvm_vm/*`（README.md + staging_1.bin/inst_*.bin/out_post_1.bin/prod_x2_struct_1.bin/w4_prod_arg.bin/w4_prod_x2.bin/summary.json 6,807B sha256=1B594759356C09F007CAB1AD7C3B43017014F72A2DC801EEB4EDBC0B28E64C84）。

设备收尾：pid 87232 存活（未 kill/未重启），容器/keychain 未动；后续如需 dep/实例纯 dump 窗口由 Lead 明确再开。

## 9. 边界与声明

- 本文所有结果为**本机、本设备、本版本、本次授权窗口**的实测；历史会话/摘要不替代本节证据。
- `d`/mua 的"可复现"仅指**加密/编码链与 key 来源**；`env_json` 的生产者是 shield/运行期环境采集，pure 端按显式入参处理（不在本文宣称 env 生成算法）。
- 不包含任何服务端判因、风控结论；响应 code 只记录观测值。
- 崩溃与恢复证据保留在 `capture/` 与 `artifacts/oracle_d/run*_od_events.jsonl`、`artifacts/crashpull_1345/`；备份在 `artifacts/backup_20261108_1352/`（可回滚）。

## 10. e.sid 缓存证据与窗口 B 负结果

> 日期：2026-11-08（CST）。任务：Lead m06195 窗口 B（e.sid 生成式）；结论采 A（接受公式），C（抹容器重建）不授权。
> 详细证据见 `artifacts/sidgen/SUMMARY_20261108.md`。

### 10.1 A 级主证：e.sid 创建后缓存复用

- 同一 sid 字符串 `session.1794116898542080655725` 出现在 4 个不同时间的 capture（跨多次 kill/重启）：
  - `capture/xhs954_oracle_d_A_20261108_1354.jsonl`（343,275,270B sha256=fba9f121879ac609877c10ee4a0590c90c9acff673377da118daf9e833c782b6，~13:54 CST 首次出现）
  - `capture/xhs954_oracle_f_20261108_1414.jsonl`（9,072,376B sha256=361e2729da2e11403d885c8fbe1459baa363354b0f0071575fa417ee6cd6a2fd）
  - `capture/_spawntest_1705.jsonl`（4,555,337B sha256=5c1182f3d96401135ddeb3b56d514f4294ce8f848a912d6edb16d9dbd9c014e2，17:05 CST 对照窗）
  - `capture/xhs954_spawn_20261108_171237.jsonl`（4,784,732B sha256=a1b8bfcd8c2a042c3ee7c2f256149c032010d6bfbbcc1f12853577ba3fd0b337，17:12 CST 对照窗 pid 90005）
- sid 前缀 `1794116898542080655`（ns）折算 = **2026-11-08 13:48:18.542 CST**（与该 sid 首次创建窗口吻合）→ 前缀=创建时刻 realtime_ns；创建后随 shield 会话持久化，正常 launch 不再重新生成。
- 3 样本（ns 前缀 → r 尾 3 位）：1794116898542080655→725（ns 低 3 位 655）；1794059018422744553→371（553）；1794060768201702972→338（972）→ tail 与 ns 低 3 位不相关。

### 10.2 结论（A 级格式与生命周期 / B 级 r 来源）

- **A 级**：`e.sid = "session." + decimal(realtime_ns × 1000 + r)`，`realtime_ns`=创建时刻 epoch ns，`r ∈ [0,999]` 首次创建时生成；字符串持久化复用。纯算模块可生成 `session.<now_ns*1000 + randint(0,999)>` 作为 opaque client session id。
- **B 级（未定）**：r 的具体随机源未定（`arc4random_uniform(1000)` / `rand()%1000` / 其他），交 xvm954 静态反汇编确认。

### 10.3 窗口 B 负结果（动态观测 r 生成点失败）

- spawn 预挂 libc 时间/熵源 hook（clock_gettime/gettimeofday/rand/srand/arc4random_buf/uniform）→ **process-launch watchdog 0x8BADF00D（20s）**：pid 89674（~20.7s）、89728（~20.9s）、89829（~20.0s）三次均被杀；main-thread 卡 std::mutex → dispatch_once → start。
- 崩溃原件：`artifacts/crashpull_1700/discover-2026-11-08-010047.ips.forced-by-corea`，29,969B，sha256=08144b1dcb911ca1ac33f101e55d523ae59e6cabd877ff4fc432af4a1dd7c86f。
- 对照：只挂 `hooks/xhs954_fullnet.js` 的同 flow spawn 正常（pid 90005，12.1s，crash=false，2,925 events，req=135/sign=92）→ 问题为 spawn 期 libc hook 而非采样流程。
- 两段式（resume 后 create_script 装 hooks，pid 89896）：`phase1 loaded` 后 flush 挂死、agent wedge（create_script timeout），App 存活 → 不可用。
- 因 sid 创建后不再重生成，正常 launch 窗口无法观测 r 的生成代码；不重建/不抹容器则动态侧观测不到（该选项 Lead 不授权）。

### 10.4 静态线索（交 xvm954）

- 字面量 `session.%@`：VA `0x115d2b750`，全二进制唯一直接引用 `0x103ca68c4`；所在函数 `0x103ca67d0–0x103ca68e4`；唯一调用者 `0x103c73764`（上下文含 ObjC/CF 网络与 auth 代码）。
- `0x1035b1eec` 静态核验为某函数**中段**（非 prologue；其后 `bl 0x10359e310` 清栈返回），不可直接 attach（Lead 亦确认只作近邻锚点）。

### 10.5 产物

- `artifacts/sidgen/SUMMARY_20261108.md`（本任务自述记录）；`artifacts/sidgen/summary_20261108.json`（3,242B，sha256=681346288d3a0e37d0adeadb5d0cb1fb6650235febd19aba139672a26bd21d03，含 4 capture size/sha、3 样本、崩溃证据、静态线索）。
- 负窗口 capture：`capture/xhs954_sidgen_20261108_170026.jsonl`（3,373B）、`...170203.jsonl`（3,365B）、`...170534.jsonl`（3,293B）。
- 脚本：`scripts/dyn/sidtime_run.py`、`sidtime_run2.py`、`sidgen_summary.py`；hooks：`hooks/xhs954_sidtime.js`、`hooks/xhs954_sidtime_full.js`。

设备收尾：App pid 90005 存活（Ts），容器/keychain 未动，relay 已停，不再开窗口。



---

## 11. c12 core oracle：41–42 对「真入参 → 216 字符输出」（dynamic-hook，2026-11-09 03:01）

- 窗口：`xyter12_run.py` 轮询 attach 0.33s，hold 45.9s，crash=false，pid=2991（`tidevice launch` 后 1–3s 内 attach）。
- capture：`projects/xiaohongshu_9_54/capture/xhs954_xyter12_20261109_030115.jsonl` 160,680B sha256=7CF627167DC039780BE780D10E6867E84B49F946D4A8A91194C08E14C6E3645A
- 对拍产物：`artifacts/xyter/c12_cores_20261109_030115.jsonl` 54,517B sha256=10C0AD4DE3BC066613D0ED4B62BC88F333C16C042B8F67FAE10FAA6644155D91（42 条：x0/x2/x3、x1="9540813"、x4=device_id UUID、x5 16B、x6 20B、x7 24B、[sp]=22 位 sid、out216_utf8、raw162 hex/sha）
- 哈希链（42/42 全中）：`x7 = r7(4B) || SHA1(const44_ascii || r7)`；`x6 = SHA1(x5 || x7)`；`const44_ascii="RCQFjxiJjREgJtkZaFhBtMAUZe9mZlRB5XelAoxHE9Y="`（raw32 `4424058f18898d112026d919685841b4c01465ef66665441e577a5028c4713d6`）。SHA1 站点 init/update/final：0x10d780108 / 0x10d780438 / 0x10d780dfc。
- 结论：`0x10d79752c` 即 shield core；输出在 `sp+0x150`（216 字符，无 "XY" 前缀），wrapper 前置 "XY" → `ra218 = "XY" + out216`，即请求头 `shield` 值 = "XY"+216（218 字符）。
- 收口记录：`artifacts/xyter/SUMMARY_20261109_0301.md`（窗口/命令/产物 sha/公式/未解/坑位）。
- 未解（字段级）：x5(16B)/r7(4B) 随机源类型（B 级边界：本地随机、服务端不可验证）；const44_ascii 来源（硬编码 or token/SSK 派生）；core 内部 216/162B 算法（devirt 用 c12_cores 对拍）。
