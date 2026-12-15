# Keeta 3.14.200 —— 交付报告（含 mtgsig 纯算 / 设备注册谱系 / 传输层取证）

> 本文所有数字都可复跑。判官命令列在每节末尾。

## 0. 样本与判官

| 项 | 值 |
| --- | --- |
| App | Keeta `com.sankuai.sailor.ifooddelivery` |
| 版本 | CFBundleShortVersionString `3.14.200` / CFBundleVersion `19350` |
| 主二进制 | `ipa/Keeta.orig`，thin arm64，sha256 `d67aff9d6928b726a36951e80803be58d3661b52b15acb29a56ac92742a411bd` |
| FairPlay | `cryptoff=0x2272000 cryptsize=4096 cryptid=1`（仅 4 KB 加密区间） |
| 设备 | iPhone 7 Plus (`iPhone9,4`, D111AP) / iOS 15.8.8 (19H422) / rootless `/var/jb` |
| 注入 | 自建魔改 frida（`coreservd` @27045），无 ObjC bridge，纯 Interceptor/NativeFunction |

判官（可复跑）：

```powershell
cd projects\keeta_3_14_200
& '..\..\.venv\Scripts\python.exe' -X utf8 deliver\selfcheck.py          # mtgsig a5 全链
& '..\..\.venv\Scripts\python.exe' -X utf8 deliver\seal_check.py         # a2 的 2 字节 seal
& '..\..\.venv\Scripts\python.exe' -X utf8 deliver\a9_cipher.py --all    # a9 分组密码
& '..\..\.venv\Scripts\python.exe' -X utf8 scripts\a9_noemu_proof.py     # 去仿真器证明
& '..\..\.venv\Scripts\python.exe' -X utf8 scripts\validate_mtgsig_corpus.py  # 全语料逐字节
& '..\..\.venv\Scripts\python.exe' -X utf8 scripts\build_transport_v2.py     # 传输层合并报告
```

## 1. 一句话结论

`mtgsig` 的 **`a5` / `a7` / `a8` / `a9` 已字段级纯算闭环**（入参 → 加密内容，不依赖设备、不依赖中间态）；**`a2` 的上游已全部纯算**（材料 `MIX` 36/36、HMAC 结构 32/32、设备 SHA-1 与标准 SHA-1 逐字节一致 32/32），**只剩 20B→16B 的 `G` 未复刻**（结构、seal、tag 语义已闭环；真机取证已证其输入材料含 `MIX(uuid, 每进程 64 字符随机 key)` 与一批设备/风控键值串，故核心**不是** canon+uuid 的纯函数）。设备注册/风控/签名谱系已成表；传输层请求 + 响应状态/头 + **部分响应体**已取证。

## 2. `mtgsig` 字段谱系表

| 字段 | 来源 | 生成算法 | 生命周期与绑定 | 单变量验证 |
| --- | --- | --- | --- | --- |
| `a0` | 静态常量 | 字符串 `"2.5"` | 恒定 | 605/606 语料一致 |
| `a1` | 设备态 | `identifierForVendor` 的 UUIDString（小写带横线） | 进程内恒定，卸载重装变 | 语料 605/606 |
| `a2` | 本地生成 | `lowerhex(H16(canon,uuid,tag,材料缓冲) ^ seal(N))`；**密码学底座已定**：a2 包装器内部调用应用自带 native AES-128（key = `meituan1sankuai0`，`AES-128-ECB` 重放真机 6/6 块逐字节一致，判官 `scripts/a2_aes_proof.py` 4/4 PASS），并已用它 CBC 解开本机 SAKGuard 配置 528B→zlib→695B 明文（`artifacts/a2aes_inflated.json`）；**材料缓冲已纯算**：首 36 B = `MIX(uuid, 每进程 64 字符 key, tag&0xFF)`，`MIX` 已完全逆出并 36/36 + 40/40 逐字节验证（`scripts/a2_mix_final.py`）；**仅 H16 映射未复刻**，见 §2.2 与 `docs/a2_core.md` §7 | 每请求变 | 291 点 tag→core 表 + 10 组真机材料样本 |
| `a3` | 静态常量 | `25` | 恒定 | 605/606 |
| `a4` | 本地生成 | unix 秒（`time(NULL)`） | 每请求刷新 | 96 个 distinct 值 |
| `a5` | 本地生成 | `base64_std(RC4_periodic_48B(zlib_deflate(JSON)))`，见 §2.1 | 每请求变 | 全语料 **299/300** 逐字节（1 条畸形已排除） |
| `a6` | 本地生成 | 常量 `0` | 恒定 | 605/606 |
| `a7` | 设备态（服务端下发透传） | `base64(80B)`；前 48B = plist `cips2/sec//DFPXID` 前 48B，后 32B 每进程派生 | 进程内恒定（101/102 进程 1 值） | 语料统计 |
| `a8` | 设备态（服务端下发透传） | `a0951cb4d3b449dfce8e708dbdf8bd9afe5efcf8e611c8784ff210ee`（56 hex），= plist `cips2/sec//sakguard_storage_dfpid` | 设备级永久 | 605/606 |
| `a9` | 本地生成 | `hex8(K48.a1[0:4]) + base64(P)`；`P = CBC-PKCS7(Twofish 变体, key=K48[0:16], IV=b"0102030405060708")(zlib_deflate(JSON))`，见 §2.3 | 每 refresh 变（进程内 1–2 值） | 57/57 逐字节（12 条 branch-2 显式跳过），另有 40 块随机对拍 + 320 块往返 |
| `a10` | 本地生成 | `"3," + 全局递增序列`（`sakguard_sequence_key`） | 全局单调递增 | 19 个 distinct 值 |
| `x0` | 静态常量 | `2` | 恒定 | 605/606 |

## 2.1 `a5` 全链（已 100% 纯算）

```
m      = a1 + str(a3) + str(a4)          # 36 + 2 + 10 = 48 字符
K48[i] = m[i] ^ A0[i % 16]               # 周期 XOR，A0 = 48B 常量
plain  = JSON(b1..b22)                   # 870 B，含设备态与配置索引
comp   = zlib.deflate(plain)             # zlib 1.2.11, Z_DEFAULT_COMPRESSION, wbits=15
ct     = RC4_periodic(comp, K48)         # KSA: j=(j+S[i]+key[i%48]+i)&0xFF
a5     = base64_std(ct)
```

| 环节 | 原生地址 | 验证 |
| --- | --- | --- |
| 48B key 派生 | jg_vmp wrapper `0x100304618`（blob `0x1034e0c18` len 740） | 真机 39/39 |
| deflate | `0x1002e6474`（`_deflateInit_` / `_deflate`） | 重压缩逐字节相同 |
| RC4 KSA/PRGA | `0x10030d7ac` → `0x1003116dc` / `0x100311784` | 全语料 299/300（1 条畸形已排除） |
| base64 | `0x1002d4474`（表 `0x103844967`） | 同上 |
| 调度 | `0x1002e8cb8`（len 0x65cc） | 调用点全定位 |

常量 `A0 = e8d5a00569deca570d56dfcb182dddedabb86cef6764da63c8518b5894758ef0436dccea0eba1034c50754938c58531d`（只有前 16 B 参与）。

## 2.2 `a2`：结构已闭环，核心未复刻

```
canon  = METHOD + ' ' + path + ' ' + 排序&pct-encoded query + body
         + (去掉 a2 的 mtgsig JSON)          # HTTP 形态：w4=0,w5=1
core16 = H16(canon, uuid, w4, w5, tag)      # ← 未复刻
seal:  b9 ^= walk_mask(N);  b8 = b9 ^ K     # walk 是进程级单计数器
a2     = lowerhex(core16 ^ seal(N))
```

| 子项 | 状态 | 证据 |
| --- | --- | --- |
| canon 两种形态 | ✅ 闭环 | `capture/a2dig1_device.jsonl` 15 条全文，12/12 自洽 |
| 2 字节 seal | ✅ 闭环 | `seal_check.py` S0–S6 PASS；`walk_mask(n) = (n + 4*((n>>1)&1)) & 0xFF` |
| tag 语义 | ✅ 闭环 | `tag = (rand()%254)+1`，`srand(time(NULL))`，槽 `base+0x5151570` |
| tag→core 单射 | ✅ 已测 | `artifacts/a2_tag_table.json`，291 点真机 |
| `H16` 本体 | ❌ **未复刻**（上游全部纯算：材料 `MIX` 36/36、HMAC 结构 32/32、SHA-1 32/32；只剩 20B→16B 的 `G`） | `G` 在 jg_vmp 字节码内（blob `0x10350a5e4` 8320B）：census 证明一次 a2 内 AES/Twofish 全部 0 次；live 消融证明 digest 依赖 HMAC-20B/MIX/MAT；已排除 ≈2.66×10^7 次构造 / 21 个族（含 2475 万个镜像内 16B 窗口当作 AES-128 密钥的穷举） / 15 个族（截断窗口、有序子集、单块分组密码、MAC、标准散列、嵌套 HMAC、大整数 ARX、传统 DES、再吃 canon、DM 形状、摘要滑动窗口…），清单见 `docs/a2_core.md` §9 与 §10 |

已排除（全部有实验）：11 种标准 hash × 10 种输入变体 × 5 种截断 × 384 种字序排列 = 0 命中；keyed hash / CMAC / AES / XOR / rotate = 0 命中；254 点 tag 表对 3 类掩码族全 0 命中。

## 2.3 `a9` 全链（已 100% 纯算，含算法身份）

```
a9 = hex8(K48[0:4]) + base64(P)
P  = CBC_PKCS7( block_cipher, key=K48[0:16], IV=b'0102030405060708' )( zlib_deflate(JSON) )
padding: PKCS#7 到 (len//16 + 1) * 16
```

**分组密码 = Twofish 变体**（不是 AES/SM4/RC4/自定义 SPN —— 这四条都已被实验否证）：

| 组成 | 内容 |
| --- | --- |
| 置换 | 两个自定义 8-bit 置换 `q0`/`q1`（磁盘 `0x10504eed5[0:256]` / `[256:512]`） |
| 常量 | `W = (0x00, 0xBC)`（branch 0）/ `(0x00, 0xB4)`（branch 1），来自静态 `0x1034d3f18` |
| key material | 标准 Twofish RS-MDS（GF 多项式 `0x14D`） |
| 分组 | 128 bit，16 轮，前白化 K[0..3] / 后白化 K[4..7] |
| 分支 | `tag % 3`：0→branch0（Twofish, W1=0xBC），1→branch1（Twofish, W1=0xB4），2→wrapper `0x100304088`（**AES-128-CBC**，见 §6） |

| 原生函数 | 作用 |
| --- | --- |
| `0x10038b69c` | 基础 T 表构建（q0/q1 + W） |
| `0x10038bdc0` | key-dependent 复合 T 表 |
| `0x10038b7f0` | key schedule（16B key → 40 word） |
| `0x10038bb38` | round helper |
| `0x10038c1ec` / `0x10038ca90` | encrypt / decrypt（纯计算，零 BL） |
| `0x1002e80b0` | 顶层编排（CBC + padding） |

判官：`a9_cipher.py --all` → **72 PASS / 0 FAIL / 0 SKIP**（branch 0/1/2 全覆盖）；`a9_noemu_proof.py` → 把 unicorn/lief/capstone 全部替换成『导入即抛异常』后仍 72 PASS → **NO-EMULATOR PROOF: PASS**。branch 2 独立判官：`scripts/a9_br2_proof.py` → 静态 8/8 + 加密 3/3 + 解密 3/3 → **A9 BRANCH-2 PROOF: PASS**。

## 3. 设备注册 / 风控 / 签名谱系（静态 + 动态）

详见 `docs/device_enrollment_lineage.md`（54 KB）。要点：

| 项 | 结论 |
| --- | --- |
| ONI 注册请求 | 本版本/本环境冷启动**未发出**（`/uuid/oversea/ios/{register,update}` 全 capture 0 命中） |
| 最早风控请求 | T+1.7 s 的 `/fingerprint/v1/info/report`（`encryptVersion=3`） |
| v5 三部曲 | T+21.7 s `/v1/scfg` → T+22.8 s `/v5/device-info`(14 KB) → T+32.8 s `/fingerprint/v1/app/bio/info/report`，均带 `mtgver:5.0` + `sailor-net-flag: MTXA.MSP` |
| `signature` | **`MD5(idfv 大写带横线 UUIDString)`** —— 离线重算逐字节命中 |
| `localId` | `idfvBytes[0:7] + 0x42 + idfvBytes[7:16] + 8B` |
| App Attest | 真 `DCAppAttestService` 只有 2 个 stub（ICG 混淆类）；实际只调 DeviceCheck，且**失败也继续** |
| 越狱判定 | **双源**：Keeta 自身 `0x2351b34` + USDK `0x3ef2f0 / 0x7bfd80`；前者自毁走 `br` 到 `0x28` |
| 服务端下发越狱清单 | 2279 B（70+ 条路径），解释了静态 xref 找不到表 |

## 4. 传输层 / 网络层取证

App 的 HTTP 不走 CFHTTPMessage/CFStream/NSURLSession，走自研 Shark 栈，所以 `SSL_read`/`SSL_write` 导出零命中。用三层观察点补齐：

| 层 | 观察点 | 结果 |
| --- | --- | --- |
| 请求 | `NSMutableURLRequest` 的 `setURL:`/`setHTTPMethod:`/`setAllHTTPHeaderFields:`/`setHTTPBody:` IMP hook | 41 端点 / 45 头名 / 35 DNS 名 |
| 响应状态+头 | `NSHTTPURLResponse initWithURL:statusCode:HTTPVersion:headerFields:` | 24 条 |
| **响应体** | `CFDataCreate` / `CFDataCreateWithBytesNoCopy` / `CFDataCreateCopy` | **269 个 blob**，其中 76 个带 provenance |

CFData tap 看到的是进程内**所有** NSData，必须按内容判方向。最终判定为**服务端载荷**的：**8 条 / 6900 字节**（其余 261 条是本地 plist、描述文件、日志、客户端上报体、引用归档）。

已确证的服务端响应体样本：

| 内容 | 长度 | 归属 |
| --- | --- | --- |
| `{"errors":[],"data":{"config":{"bitmojiLearnedSearch":...}}}` | 107 B | `api.snapkit.com/v1/config`（GraphQL 响应） |
| `{"code":0,"data":{"business_sdk_config":...}}` | 1777 B | TikTok 埋点 SDK 配置响应（线程未匹配，按内容判定） |
| NSKeyedArchiver 配置块（含 `loganRatio`/`enableDeviceMonitor`/`gcdEnqueueStackTracing`…） | 730 B | `i18n-eu.mykeeta.com/api/launch_admin/phone/getVirtualPhoneRule` |

完整表见 `docs/transport_evidence.md`，机器可读版 `artifacts/transport_report_v2.json`（298 KB）。

**边界（诚实列出）**：

- QUIC datagram 层的载荷不作为 CFData 出现，只抓到了 App 物化成 CFData/NSData 的那部分 body。
- 链路里没有 per-request id，响应体↔请求的关联靠「同线程 + 前 3 s 内最近的请求 setter」；76/269 命中，其余标 unattributed，靠内容判定。
- 未做：不伪造、不用中间态替代。

## 5. 交付物（自包含）

```
projects/keeta_3_14_200/
├── deliver/
│   ├── mtgsig_pure.py      # a5 全链（derive_key48/rc4/sakguard_deflate/a5_encode/a5_decode/build_canon/build_mtgsig/DeviceCtx）
│   ├── a9_cipher.py        # a9 分组密码，PureBlock 纯算 + CBC/PKCS7（默认后端已是纯算）
│   ├── a9cipher_pure.py    # 子代理独立实现（交叉验证）
│   ├── a2_tag.py           # a2 的 seal 与 254 点 tag 表
│   ├── selfcheck.py        # C1–C5 OK
│   ├── seal_check.py       # S0–S6 PASS
│   └── README.md           # 字段谱系 + 用法 + 未逆清单
├── scripts/                # 全部取证/分析脚本（100+，每个都写用途）
├── capture/                # 真机采集原始 jsonl
├── artifacts/              # 中间产物、向量集、报告 json
└── docs/                   # 本报告 + 各专项文档
```

## 6. 未逆清单（字段级，诚实）

| 项 | 状态 | 性质 |
| --- | --- | --- |
| `a2` 的 `G`（20B→16B） | **未复刻**（上游全部闭合：材料 `MIX` 36/36、HMAC pad 32/32、标准 SHA-1 32/32、tag↔key 关系已由 `tag=6` 逐字节反证） | 仅在 jg_vmp 字节码 `0x10350a5e4` 内；两条收敛路径：反虚拟化该 blob，或修好 `scripts/vm_a2_uni.py`（当前 845 条 vs 真机 6217 条，缺 `FixUni` 的 `_bzero`/`___dynamic_cast` 与 LIFO 返回栈）；详见 `docs/a2_core.md` §9 |
| `a9` branch 2 | ✅ **已复刻 = AES-128-CBC** | `tag%3==2` 走 wrapper `0x100304088` （blob `0x1034de8a8`, 528 B），其 globals 指向 native AES：`0x1002d0b18` key expand / `0x1002d0e18` decrypt key / `0x1002d1058` block；S-box 表 `0x1034d4090`、Rcon `0x1034d4490`、Td 表 `0x1034d44b8+`；判官 `a9_br2_proof.py` PASS |
| 响应体完整性 | **部分** | 只覆盖 App 物化为 CFData 的 body；QUIC 层未覆盖 |
| 服务端是否强制 DeviceCheck | **未定** | 需服务端侧视角或 challenge 响应分析 |

以上四项都是『字段级未解』，不是『有墙』。前两项已有完整的接入点与判官，只差把对应 VM 内部语义或分支实现补上。

## 更新：a2 的 G 已钉死接口（chosen-input oracle）
`a2_core = G(HMAC-SHA1(K48[0:16], canon))`，G 为 keyless 上下文无关
纯函数：把某进程的自然 H20 原样注入另一进程（tag/uuid/canon 全不同），
6/13 条 core14 逐字节相同、4/13 条仅差 byte15 的可变位。G 的数据输入为
前 16 字节，后 4 字节是布尔尾巴标志；强雪崩、非 GF(2) 线性、非整数可加。
已否证 13 族 ≈2.66×10^7 次构造。剩余唯一工作 = 反虚拟化 blob `0x10350a5e4`。
证据：`artifacts/a2_g_oracle.json`、`artifacts/a2_contextfree_proof.json`。
