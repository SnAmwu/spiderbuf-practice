# 小红书 9.54 iOS 字段级谱系表（LINEAGE_9_54）

> 目标：`com.xingin.discover` 9.54 / build 9540813；主二进制 `../ipa/discover.app/discover`（397,177,536B，sha256 `d50f4fe6…3cf1f89`，thin arm64，UUID `6c42053d5acc3f17bb0ccab9d7b71c92`）。
> 配套文档：`SIG_WHITEBOX_9_54.md`（定位过程与证据细节）、`ANCHORS_FOR_DYNAMIC.md`（动态可执行锚点）、`STATIC_ENTRY_9_54.md`（结构基线）。
> 所有地址为 9.54 文件内 VA；设备 hook 换算 `runtime = moduleBase + (VA - 0x100000000)`。动态现场值来自 dynamic-hook 只读快照（2026-11-07）。

## 0. 读法

**来源三分类（逆向准则 §5）**
- **① 纯算**：算法在客户端二进制内（HMAC/白盒/GF/编码）。
- **② 设备指纹/本地材料**：一次性采集或本机生成并持久化（UUID、install id、硬件容量、传感器校准…）。
- **③ 服务端下发/透传**：接口返回后原样使用（token、gid、sid、attest 结果…），注意时效与刷新。

**置信度**：**A** = 现场值/逐字节证实或跨来源交叉确认；**B** = 静态锚点充分但缺一次现场对拍；**C** = 只有命名/字符串线索，生产点未定位。

**验证方式列**：`现场A` = dynamic-hook 只读实测已对上；`静态A` = 静态逐字节/元数据确定；`待动态` = 已设计实验（编号 D#，见 SIG 文档 §10）。

---

## 1. x-mini 签名族

| 字段 | 来源 | 生成算法 | 生命周期与绑定 | 验证方式 | 证据锚点（9.54） |
|---|---|---|---|---|---|
| `x-mini-sig` | **① 纯算** | 64 hex = `firsthalf16.hex()` + `SHA256(P1).hex()[32:]`；`P1 = method\npath\nquery\nsha256(body)hex\nmua_full`；前 16 hex 为 16B 混合 lane（旧 B-lane：HMAC[:16] XOR SHA256(P1)[:16]，+ GF 引擎 X26 4096B 状态/INJ 16 offset） | 每请求一次；绑定 method/url/query/body 全文 + mua_full（→ 间接绑定会话 key/时间） | **P1 公式 A（四窗口 [sign] 共 420 条，其中 10 条 URL 被落盘截断在 1200 字符不可验，排除后有效 410 条全部命中；query 用原始百分号编码串）**；前 16 hex lane 未复算（B） | 入口 `TITiny +signWithMethod:url:payload:` imp 0x103591bc0（cls 0x113680da0）→ 核心 **0x1035b9f8c**；hex 编码器 **0x10358f024**（表 "0123456789abcdef" @VA 0x115cf5013，调用 4 次 32B→64hex）；HMAC-SHA256 **0x1035ca544**（ipad 0x36/opad 0x5c，调用 4 次 site 0x1035ba2a4/3a0/494/adc） |
| `x-mini-nsig` | **① 纯算** | 64 hex；后 32 hex = `HMAC(nk, P2)[16:32].hex()`，`P2 = P1 + "\n" + ts_ms + "\n" + nonce_hex + "\n" + "S2"`（末行字面量就是 `S2`）；密钥链 `ek=HMAC(ROOT_KEY,"EPOC"‖LE_u32(day))`、`nk=HMAC(ek,"NONC"‖nonce_hex)`、`tk=HMAC(ek,"TOKN"‖nonce_hex)`，`day=mua.m//86400000`、`ts_ms=mua.m`；前 16 hex 为 A-lane（HMAC[:16] XOR SHA256(body)[:16] + GF 引擎） | 每请求；时间戳 ms 与 nonce 使单次有效 | **后半 A（四窗口 420 条 sign 中 10 条截断排除后 410/410 命中，`scripts/sig/t_nsig.py` + `t_probe5.py`）：ROOT_KEY 未换代（`029e212a…c60f`），derive 链与旧 `xhs_sign` 完全相同；`nsig[32:64]==HMAC(nk,P2)[16:32].hex()`（HMAC 输出 bytes16..32，非 full digest）；query 原样/截断样本已处理（D15 关闭）**；前 16 hex lane 未复算（旧 GF lane 引擎 0/103） | 同上；D16 现场实值：S1 key=ROOT_KEY、msg=`"EPOC"‖LE_u32(20764)`→ek=`1d991468…60d6`；S2 key=ek、msg=`"NONC"‖nonce`→nk；S3 key=ek、msg=`"TOKN"‖nonce`→tk=`41be4a21…843d`；S5 **未闭合**：仅采到 key（=nk 派生材料）与 msg（probe6 2857B，形如 `METHOD.path.query.` 的规范化签名原像），**out 未捕获**，候选语义（nsig 尾 / mua 第二段 / s1 原料）并列；S4 key=tk、msg=`nonce_hex(32B)+mua cipher b64`，长度随窗口/请求变化（zero 523=32+491；probe6 分布 {566:8,587:39,630:50}），用途待定（probe6 重算 HMAC==out 97/97，消费点仍未知，D22） |
| `x-mini-s1` | **① 纯算** | `b64( LE_u16(ctr*256) + b"\x00\x00\x00\x01" + pay56 )`，raw 62B；`pay56` 由 `SHA256(P1 ‖ LE_u32(ctr))` 经 XVM 字节码 `dig_to_pay56` 产出（旧 `s1_xvm_interp.py`） | 每请求；ctr 单调步进（现场 ctr=0xAE=174） | **外壳 A（现场解码证实 62B）**；pay56 算法 B/C（9.54 未复算） | 现场样本（SIG §3.4）：`00ae00000001` + 56B；base64 编码器 **0x10358f0d4**（(len+2)/3*4 序列）；生产者候选=sign core 出口（D1/D13） |
| `x-mini-mua` | **① 纯算**（内含 ② 安装 id） | `base64url(JSON{"a":"ECFAAF02","c":ctr,"i":2,"k":<X25519 公钥 hex>,"m":<ms 字符串>,"n":<nonce hex>,"o":<b64url 16B 随机>,"p":"i","s":<salt hex>,"u":<install/uniform id>,"v":"2.2.42"}) + "." + base64url(cipher) + "."`；cipher=`AES-128-CBC(X25519(priv,PEER_PUB)[:16], iv [16:], zlib(env_json,9))` | 会话级：k/s 每会话（`session_priv=arc4random(32)`）；c 每次 +2（现场 333）；m 每请求 | 结构 A（现场 JWT payload 键集完全一致）；密钥 A（PEER_PUB 未换）；密文/序列化 B | 核心 0x1035b9f8c 内：`_SecRandomCopyBytes` site 0x1035ba1b8（16B）、`_arc4random_buf` site 0x1035ba1f0（16B）、`std::to_string(ull)` site 0x1035ba224（m）；PEER_PUB **VA 0x1156b89f0**（32B hex，全文唯一）；注册链 0x1035cab4c–0x1035cacec；白盒装载 **0x103607844** |
| `x-mini-gid` | **③ 服务端下发**（设备存储复用） | 不现算：`TITiny +getGid` 读全局会话存储返回 56 hex | 持久：注册/cfg 阶段下发后落 UDS `ti.store.gid`；跨请求不变 | **A（现场）：动态 getGid 与头值完全相等** | `TITiny +getGid` imp 0x103591e54（`ldr x0,[0x1135a000+0x458]` → 0x107ce08ac → 0x107ca9050）；tihalo 键 `ti.store` @VA 0x1156b88b4 |

> 头名事实：`x-mini-sig/mua/gid` 仅出现在 header 白名单簇 VA 0x11633b9f4；`x-mini-nsig`/`x-mini-s1` 无静态字面量（Swift small-string 内联）→ 头名不进静态搜索，只作"仍在用"证据。签名器**不用 CommonCrypto**（`_CCCrypt` 真实调用点 0x10a7a6274 / 0x10b3b5240 与 x-mini 无关）。

---

> 地址口径（QA C3）：端点/URL 的 CFString 一律以**结构体起点**表示（register `0x111b944e0`、cfg `0x111b94560`、profile `0x111b94580`、prb `0x111b94ce0`、dvf/gch `0x111b94400`）；**cstr 字段 = 结构体 + 0x10**（`0x111b944f0` 等为 +0x10 字段，勿混用）。

## 2. shield 链（`Xy-Ter-Str` / XYSS）

| 字段 | 来源 | 生成算法 | 生命周期与绑定 | 验证方式 | 证据锚点（9.54） |
|---|---|---|---|---|---|
| `Xy-Ter-Str`（shield token 头） | **① 纯算**（输入含 ③ 下发的 96B token/32B SSK） | 旧 9.38 已还原：`sign_str = path+query+xy-common-params+xy-direction+xy-platform-info+xy-scene+body`（iOS path/query 间无 '?'）+ iOS XYData 头（`00 01 00 02 00 00 00 01 00 00 00 53 00 00 00 53`，f1=2）+ app_id=ECFAAF02 + (build_id+device_id) 参与白盒（AES+变种 MD5+RC4） | 每请求；依赖 currentToken(96B)+SSK(32B)+build_id+device_id | API A（类方法表已解）；算法 B（9.54 未 61/61 对拍） | 生产入口 `XYSSHandle +reqAuthorityWithHeaders:request:bodyData:` imp **0x10006eacc**（cls 0x1140eec68）；实例封装 `XYSSHandleWrapper -reqAuthority…` imp 0x1000d03d0（thunk 0x107cc6c60→0x10f9e26bc→0x10ff1e0c0） |
| `XYSSHandle.currentToken`（96B，非线上字段但签名输入） | **③ 服务端铸发 → ② 持久化**（待 D11 定） | 不透明白盒主 token；旧 9.45 结论=406 响应头铸发后存 `xy_sc_sh_tk` | 长周期（设备级）；与 SSK/build/device 绑定 | **A（现场）：raw 96B `e23e9910…747d47`，与旧 `xy_sc_sh_tk` 同族** | `XYSSHandle +currentToken` imp 0x10006ea78；`+setToken:` 0x10006ea7c；字符串面 `xy_sc_sh_sid_ssk_v3`（VA 0x1160ac46c） |
| `XYSSHandle` SSK（32B，签名输入） | **③ 服务端下发**（v4：AES-GCM 加密下发） | v4：客户端 X25519 keypair → `clientPublicKeyBase64` 上报 → 服务端回 `encryptedSskBase64`(+sid) → `X25519 shared secret` + AES-GCM 解出 SSK=32B | 设备/账号级；迁移期兼容 legacy 明文 SSK 槽 | **A（现场）：`storedSsk` raw 32B `bbf5431e…73cec6`；`storedSidSskPair=null` → 当前 legacy 模式** | `+setSsk:` 0x10006ea94（types `v24@0:8@16`）；`XYSSAccountSskClient` cls 0x1140eed08：**`+createRequestWithError:` 实际 imp 0x101b22484（方法表 imp+0x268）**、`+acceptResponseAndStoreWithClientPublicKeyBase64:encryptedSskBase64:completion:` 0x101b22598、4 参变体 `…:sid:completion:` 0x101b226a4、`+hasStoredSsk` 0x101b22c38、`+storedSsk` 0x101b22c3c、`+storedSidSskPair` 0x101b22c40；`XYSSX25519KeyExchange +sharedSecretWithServer:error:` 0x101b2370c、`+decryptSskWithPrivateKey:encryptedSsk:error:` 0x101b237bc；**keychain 落盘点：`xy_sc_sh_sid_ssk_v3` 读 0x101b1c310 / 写 0x101b1fbec** |
| `SID`（shield v4 会话 id） | **③ 服务端下发** | 字符串（串 `stored SID must be a non-empty string`）；与 SSK 成对 | v3 pair：`xy_sc_sh_sid_ssk_v3` JSON `{sid,ssk}`；本机 pair=null | A（API/串）+ A（现场 null） | `XYSSSidSskPair -initWithSid:ssk:` 0x101b1ba68；`XYAccountSskStorageProvider -storeSid:ssk:forKey:error:` 0x10d7c53b8、`-readSidSskPairForKey:error:` 0x10d7c5778 |
| 客户端 X25519 keypair（shield） | **② 本地生成** | `generate client key pair`；私钥存 `com.xingin.shield.x25519`（含 `.pending` 进行态） | 设备级，轮换由握手驱动 | B（串+API） | `XYSSX25519KeyPair` cls 0x1140eed30 `-initWithPrivateKey:publicKey:` 0x101b22f64；串 `com.xingin.shield.x25519`、`X25519 scalar multiplication failed`、`X25519 shared secret is all zero` |

**keychain 现场快照（A 级，抹态实验 `capture/xhs954_wipe_20261107_1930c.jsonl`）**：
- 服务名 **`com.xinying.kysvc.tk`**（agrp `6E5E8VY4L7.app.share`，pdmn `ak`? 实为 ak 类）下三条 **legacy 槽仍在**：
  `xy_sc_sh_tk_k` = 36B `99985CD0-8E19-4FB3-995B-D688F2C4703C`（shield kid/setup key，与 UDS device、growthInfo device_id 同值）；
  `xy_sc_sh_tk` = 96B raw `e23e9910…304747d47`（= 现场 `currentToken`）；
  `xy_sc_sh_ssk` = 44B b64 `u/VDHl5MBM2+YT6+WYYkFZhpI5L/Q0n78FXecZ5zzsY=`（raw 32B `bbf5431e…`）。
- **新服务名 `xy_sc_sh_sid_ssk_v3` 未出现在 keychain**（全 bin 仅静态串 1 处），与 `storedSidSskPair=null` 一致 → v4 未在本机触发。
- 另有 `com.xywareinfo.uuid.keychain.servicename` = 296B NSKeyedArchiver → `0F516E41-7999-4C7B-98FE-4965968D470F`（不是 IDFV `2144B83C-…`，也不是 shield kid `99985CD0-…`）。
- `com.tiny.info` = `{com.xingin.discover: "87f74bb5449e25758212482398601bf4f54cf9f2847359f7f77c7f5a6"}`（= 前导 "8" + gid 56hex）→ tiny 指纹由 gid 派生。
- **抹态结论（A，Lead 已核）：该 dump 15 项全部 agrp=`6E5E8VY4L7.app.share`，`com.xinying.kysvc.tk` 三件套就在组内、随后被全部删除（ks_del status=0、ks_verify n=0、ks_left=0，无存活项）**；因此零态 `e.device_id=99985CD0…`/`sid=session.…` 不是 keychain 存活，而是**容器缓存/重建**（第二启可见 SecItemCopyMatching×2、SecItemUpdate×1 支持重建）。

---

## 3. body 加密字段（`d` / `vd`）

| 字段 | 来源 | 生成算法 | 生命周期与绑定 | 验证方式 | 证据锚点 |
|---|---|---|---|---|---|
| `body.d`（register/profile） | **① 纯算**（payload 含 env 指纹） | `b64url( AES-128-CBC( key=X25519(priv, PEER_PUB)[:16], iv=X25519(…)[16:], PKCS7(zlib(env_json, 9)) ) )`；`priv=arc4random(32)`；`mua.k = X25519(priv, 9)` 同会话 | 每请求；绑定会话 X25519 对（mua.k）+ env_json 内容（长度随 env 变化） | 密钥 A（PEER_PUB 未换）；**结构 A：零态 register 512B / profile 5248B；probe5 register **592B** / profile **5280B**（`capture/xhs954_probe5_20261107.jsonl`），全部 16 倍数、高熵；实现 B（`+securityEncrypt:`→`0x1035ca904` 为 Swift witness 动态派发，静态无实现体）** | PEER_PUB VA 0x1156b89f0；白盒装载 0x103607844（ldp q0,q1 从 0x1156b89d0）；`+securityEncrypt:` imp 0x103591eb8 → witness 查询 `0x1035cd1b8` → `br x3`（0x1035ca904）；tihalo 请求体统一经 nlohmann json（`0x10324f134`=operator[]）构造 |
| `body.vd`（9.54 新增） | **① 纯算** | 与 s1 同壳 `LE_u16(ctr*256)+00000001+pay56`（raw 62B）；`dig` 公式同 s1；**ctr 与同请求 s1.ctr 无硬关系（独立递增计数器）**：零态窗口 register 36→37、profile 54→55、prb 104→105（恰 +1）；**probe5 窗口 register 5→10、profile 61→63、prb 107→108（s1 可超前 1~5）→ 旧「vd.ctr+1==s1.ctr」不成立，降级为窗口观察（B）** | 每请求；跟随 d 字段 | 外壳 A（`verify_sig954.py --structure` 三窗口）；ctr 关系 B（反例已记） | vd 头 `00 24 00 00 00 01`（raw 62B）；register body 键含 `vd`；probe5 `capture/xhs954_probe5_20261107.jsonl` |
| `body.d`（prb） | **① 纯算** | **32B 高熵值**（每次上报变化，非 TLV、非 AES 块倍数）；body 另有额外键 `x:"2"`、`e.uid` | 每次 prb 请求（值随窗口变化） | **A（h2 明文，zero/probe5 两组值不同）**；语义待定（候选随机 nonce/DeviceCheck 材料，D21） | h2 明文 `artifacts/asrnote_bodies_20261107.jsonl`（prb 536B body）；body 由上层传入（包装 `0x1035cc100`（0x1035cc1c0=函数内 +0xc0）→引擎 `0x10359e310` descriptor 0x111b94ce0） |
| `body.d`（dvf/gch，非加密 TLV） | **① 纯算** | 92B 明文 TLV =`u32 标志 + (u32 len + bytes)*`，含两段：32B **mua.k 全值** + 48B（疑 X25519 公钥 32B+16B 随机/attest 材料）。零态序：`[1][0x30][48B][0x20][mua.k]`；probe5 序：`[0][0x20][mua.k][0x30][48B]`（顺序/首标志随上下文变，B） | 每次 dvf 请求 | **A（h2 明文 608B body，零态+probe5 字节级）**；48B 段语义待定 | dvf/gch 包装（引擎 descriptor 0x111b94400 / 调用点 0x10359c828）；k 值 = 同请求 `k` 字段 = mua.k |
| `body.deviceParamsJson` / `/api/sns/v1/system_service/device/regist` | **① 打包** | 设备注册参数 JSON（内容=env 字段集） | 注册/激活期 | B（字符串） | VA 0x115d41fe0 簇；`/api/push/system_service/device/regist/v3` |

---

## 4. 设备注册 env（env97 / TI env 31 键）

> 9.54 大改：注册/配置走 **tihalo** `POST /api/v1/{register,cfg,profile,prb,dvf}/ios`（旧 9.45 是 `/api/sns/v1/system_service/device/regist`）；env 字段键名在 9.54 由 `@"x%ld"` 动态生成，静态只有部分字面量（x106/x107/x109/x110/x111/x297 + x300/x321/x322/x331–x336）。

| 字段组 | 代表键 | 来源 | 语义/算法 | 绑定与生命周期 | 验证 | 锚点 |
|---|---|---|---|---|---|---|
| 硬件容量 | x24/x25 | ② 设备指纹 | 磁盘容量池（9.54 新增 `1T/512G/256G/128G`，旧 32/128/256）与 memsize | 装机定值 | B（串池）| `str_ti_env_new.txt` |
| 网卡/网络 | x35/x20/x21 | ② | 网卡全列表（含 IPv6）、wifi 状态、请求 ms | 每次注册采集 | B | `forge97.py` 语义延用 |
| 内存/进程 | x40/x41/x44/x45 | ② | 可用内存≈memsize*0.6–0.9、pid、ncpu | 每次 | B | 同上 |
| 运行时模块/ASLR | x47 | ② | 模块+函数地址表 | 每次（ASLR） | B | 同上 |
| 语言/区域 | x49 + `isoCountryCode/carrierName/mobileCountryCode/simCardCount` | ② | 语言池、SIM/国家码 | 每次 | B（9.54 新增 SIM 组） | `str_ti_env_new.txt` (0x115cf6400–0x115cf6700) |
| preboot/盘符 | x51/x52/x53/x72 | ② | preboot 卷路径/hash、disk0s1s1；越狱隐藏为空 | 装机 | B | 同上 |
| 反 hook 采样 | x73 | ② | stat/open 采样函数首指令（合法 ARM64 开头：`502A80D2…` / `FF8300D1FD7B01A9…`） | 每次（实时） | B | 同上 + `[JFTD]` 规则引擎（`rule_frida_gadget`/`rule_mshook_core`/`rule_libhooker`/`rule_substitute`/`rule_cycript`/`rule_flex`/`rule_reveal`） |
| 动态库反注入 | x108 | ② | 已加载 dylib 列表（34 个系统库基线） | 每次 | B | 同上 |
| 环境变量 dump | x92 | ② | `CFFIXED_USER_HOME/HOME/TMPDIR/USER=mobile/XPC_SERVICE_NAME=…/__CF_USER_TEXT_ENCODING` | 每次 | B | 同上 |
| 传感器校准 | x97 | ② | `{steady,sampleSec,accBias,gyroBias,magBias,gyro,nearZeroRatio,biasHash,magSuppressed}`（9.54 扩为结构化对象）+ `bias_zero_like/bias_quasi_zero/steady_flag` | 每次采集，稳态缓存 | B（9.54 结构升级） | `str_ti_env_new.txt` |
| gid 回填 | x80/x81 | ②/③ | `{bundle:gid}`、gid | 注册返回后回填 | B | 同上 |
| attest 结果 | x106/x107/x297 | ③ | App Attest keyId / assertion / 新字段 x297（dvf 区） | 注册时 | B（API A） | tihalo dvf 区 VA 0x115cf5651–0x115cf57ac：`x297.x106`；`tiny_app_attest_key_id`、`verifyRequestHeader` |
| DeviceCheck | x105 | ③ | DeviceCheck v2 结果（旧 0） | 注册时 | B | `DCDevice`/`DCAppAttestService` |
| TI 31 键 env | x0/x6–x16/x20/x21/x30/x46/x50/x81–x83/x87–x89/x97/x98/x99/x115/x131/x296(→x297) | ②+①混合 | 内核版本/机型/分辨率/电量/亮度/启动计数/上次注册 ms/序列号/sensor 11 键 JSON | 每次注册/心跳 | B（类型纪律 str/int/float32） | `ti_env.py` 语义延用；9.54 新增 x131/x296→x297 |
| tihalo Lua 证据 | x300/x321/x322/x331–x336 + `__ti_collect__`/`__ti_evidence__` | ① Lua 5.4 内嵌脚本 | Lua 函数收集后 JSON 回传（`TILuaEvidenceV1`、`TI_X300_HISTORY`） | 每会话/触发式 | B/C（脚本未解） | 静态链接 Lua 5.4（`\x1bLua` @VA 0x116106953）；`str_x300.txt`、`str_blob_region.txt`（base64 大串 VA 0x115cf9800–0x115cfa2a0 待解） |
| 设备指纹文件 | MobileGestalt CacheUUID / lsd iconscache MCMMetadataUUID / geod 容器 metadata | ② | 文件级 UUID 采集 | 装机 | B | tihalo 字符串簇 |

---

## 5. 身份材料（did / gid / sid / launch_id / u / oneid）

| 字段 | 来源 | 生成算法 | 生命周期与绑定 | 验证 | 锚点 |
|---|---|---|---|---|---|
| `did`（**两个不同物，勿混用**） | **② 本地生成 / ③ 下发（多来源）** | **（a）tihalo body `did` = uniform_id = mua.u**（40hex）：probe5 cfg `did=00000000b53ffcddfb0212512188680ce94705e7` 与同窗口 mua.u 逐字节相同；spawn 窗口 `did=u=0000000093e64a2c5db3026092088615d4028fd3` → **三个窗口一致（A）**。生成/更新：profile 响应 `data.u` 下发后写 `ti.store.uniform_id`，下一启 cfg 即带新 did；零态首启无 did（尚未取得 u）。**（b）XYOneIDManager 的 did**（32hex，keychain `{source:1,did:"357aecdc…"}`）是另一体系，来源枚举 `LOCAL_GEN`/`LONG_LINK_SDK`/`update interface`/`cache`，MMKV+Keychain(`cur`/`last`) 双写，受 `ios_oneid_did_enable`/`is_turn_on_did`/`ios_growth_refine_update_did_switch` 控制 | (a) 安装级、随 u 重铸；(b) 设备级长周期 | **A（三窗口现场）**：(a) did==u 逐字节；A（keychain 现场）：(b) 值 `357aecdc8843fb092488e212eea6d41a` | (a) mua payload `u`、cfg/register body `did`、UDS `ti.store.uniform_id`、profile 响应 `data.u`；(b) `com.xywareinfo.cur.xyoneidentity.keychain.servicename`（VA 0x1164a6800–0x1164a7300）、`generate_local_did`/`LOCAL_GEN`/`LONG_LINK_SDK`/`hit mmkv`/`hit keychian`（原文拼写） |
| `gid` | **③ 服务端下发** | 56 hex；注册/cfg 返回后落 UDS `ti.store.gid`；**probe5 实测：cfg/register body `g=7f74bb16…679`，register 响应后同会话 profile/prb body 立刻变 `g=7f74bc32a3705758212485ca8601bf4f54cfd748473599ec770b33b2` → 服务端重铸后客户端立即换用（A）；零态 register 响应 `data.g` 亦为新值** | 持久；重启保持；重注册/会话内可更新 | **A（现场）：抹态前 `7f74bb5449e25758212482398601bf4f54cf9f2847359f7f77c7f5a6` == x-mini-gid == body.g == growthInfo.gid** | `TITiny +getGid` 0x103591e54；`ti.store` VA 0x1156b88b4；UDS `ti.store.gid` |
| `sid` | **③ 服务端下发**（shield v4） | SID 是字符串，与 SSK 成对存 `xy_sc_sh_sid_ssk_v3`；本机 pair=null（尚未进入 v4）；旧 xy-common-params 的 `sid='session.'+ms` 是**客户端会话串**（register body `e.sid`=`session.1790089477626406567929`，ms 为 13 位），与 shield v4 SID 不同物（A：零态现场） | 与 SSK 绑定；v3 JSON；`e.sid` 每会话 | A（API/现场 null） | §2 |
| `u`（mua.u / uniform_id） | **② 本地生成→③注册后持久化** | install id/uniform id；**现场 = UDS `ti.store.uniform_id` = `0000000093e64a2c5db3026092088615d4028fd3`（40hex）；零态 profile 响应 `data.u` 下发新值 `00000000b53ffcddfb0212512188680ce94705e7` → ③可重铸** | 安装级；重装/重注册变化 | **A（现场值 + 服务端更新）** | 现场 mua payload；register body `u`；UDS `ti.store.uniform_id`；profile 响应 `data.u` |
| `local_id` | **② 本地生成** | 32 hex；**现场 = `d23d4ff58ee0241b509b0f3be96dc7c6`** | 安装级 | **A（现场值）** | UDS `ti.store.local_id`；tihalo 键 `local_id` |
| `first_launch_time` / `launch_count` | **② 本地生成** | 首启时间戳 / 启动计数（`launch_count` 亦进 TI env x30）；**现场 1788441586695 / 110**（last_launch_time 1794050174387） | 安装级单调 | **A（现场值）** | UDS `ti.store.first_launch_time`/`last_launch_time`/`launch_count` |
| `launch_id` | **未解（C）** | 旧：随 xy-common-params 补 `launch_id`；9.54 只找到实验开关名（`iOS_app_launch_idle_*`），未见协议字段形态 | 每启动 | C | 待从 xy-common-params 组装点（xref 0x103a6913c/0x103a6a738/0x103a6c640）反查（D15） |
| `oneid` | **②/③ 混合**（keychain `{source,create_time,did}`） | 由 XYOneID 体系派生/落盘；`com.xywareinfo.cur.xyoneidentity...` 与 did 同源 | 账号/设备间迁移 | B（旧 404B 结构） | `str_oneid.txt`；`com.XYAuthFlowKit.recover.keychain.servicename` |
| `fid` / `xy-common-params` 其它 | ①/② 混合 | 旧：kv 按 key 排序、quote(safe="/")，补 `t/gid/launch_id/sid('session.'+ms)/fid/SUE=1` | 每请求 | B（9.54 未抓到实值） | `xy-common-params` 串 VA 0x115d0f7f0 / 0x115d2b4e0 / 0x116359b47 / 0x116385140；`xy-direction` VA 0x1163861c9（`addXyDirection`）；`xy-platform-info` VA 0x115d25fd0 |

---

## 6. App Attest / DeviceCheck

| 字段 | 来源 | 生成算法 | 生命周期与绑定 | 验证 | 锚点 |
|---|---|---|---|---|---|
| App Attest keyId | **③ 服务端/系统绑定** | `DCAppAttestService.attestKey:clientDataHash:completionHandler:` → keyId（落 `tiny_app_attest_key_id`）；attestation 对象为 CBOR/COSE，由 SEP 生成 | key 设备级；attest 一次，assertion 每请求 | **A（现场）：UDS `com.apple.DC.AppAttestAppUUID`=`3362E962-362D-4536-BF49-DB5A9846DC45`；`com.tinysdk.store.tiny_app_attest_key_id`=32B b64 `/9PAPXoOPeYs94TmQDxgvHySAtz9djrxZbBzpx4G/IY=`；keychain cls=key `atag=com.tiny.keys.6a990d6c0000000013031000`、`tkid=com.apple.setoken`（SEP 密钥）** | `attestKey:clientDataHash:completionHandler:` @0x116b16287（methname 引用处）；`generateAssertion:clientDataHash:completionHandler:` @0x116c91b50；`DCAppAttestService`、`tiny_app_attest_key_id`、`tiny_public_key_JF`、`verifyRequestHeader`、`sharedService`/`isSupported`（tihalo 区 VA 0x115cf5585 簇） |
| DeviceCheck token | **③ 苹果签发** | `DCDevice generateTokenWithCompletionHandler` → b64 | 每设备/短期 | B | `DCDevice` 串；旧 `device_check.py` 结论仅作方法学参考 |
| x106/x107/x297 | **③**（attest/assertion 结果字段） | 注册 env 中回填 attest keyId/assertion/新字段 | 注册时 | B | `x297.x106` 簇 VA 0x115cf5651 |

> 纪律：App Attest 是**硬件/服务端信任**问题，不是纯算问题；本地生成器只能造"同形对象"，服务端 attestation 证书链无法伪造（旧 9.45 已证 `attestKey failed`）。

---

## 7. 遥测（lng / apm）

| 字段/通道 | 来源 | 生成算法 | 生命周期与绑定 | 验证 | 锚点 |
|---|---|---|---|---|---|
| APM 上报 | ① 打包 | protobuf/gzip 帧；`https://apm-native.rnote.com/api/collect`、`…xiaohongshu.com/api/collect`；`com.xiaohongshu.apmlite`/`overseaApmlite`、`ios_apm_lite_tracker_emitter_config` | 启动/周期 | A（动态：`t2.rnote.com` h2 明文 200 `{"code":0,...}`） | 串 0x1160d3be8/0x1160d3c68 |
| analytics emitter（lng/t2） | ① 打包 | 主机族 `t2.rnote.com`/`t2.redbascket.com`/`lng.xiaohongshu.com`/`lng.redbascket.com`/`t2-json.*`/`t3.redbascket.com`；头 `X-XHS-Emitter-Probe`；DSN `com.emitter.dsn`/`com.analysis.emitter.dsn`/`XYAnalysisEmitterDsn`；降级开关 `ios_analytics_degrade_*` | 周期/事件驱动 | B（9.54 未抓到报文） | `str_lng_apm.txt`（VA 0x116356a00–0x116357200） |
| lng 帧格式 | ① 打包 | **旧 `varint + magic 5f4cf2bb + protobuf 五段` 在 9.54 0 命中**（magic/trackertype 均无）→ 帧结构已变；`lng/api/collect` 字面量 0 命中、`/api/collect` 5 命中 | 周期 | C（需新报文） | `str_lng_apm.txt`；旧 `forge_lng.py` 只作方法学参考 |
| 网络 IP 信息 | ① | `{"type":"network_ip_info","host":"%@","IP":"%@"}`；`TraceLog-Track` | 每请求埋点 | B | 同上 |

---

## 8. 未解字段清单与下一步实验

| # | 未解项 | 当前结论 | 下一步实验（可交动态侧） | 判据 |
|---|---|---|---|---|
| 1 | sig/nsig 的 16B lane 与 4 次 HMAC 的输入布局 | 结构 B：4×hex32 + 4×HMAC + epoch-day | hook 核心 0x1035b9f8c 入口/出口；抓 P1/P2 缓冲（hex 0x10358f024、HMAC 0x1035ca544 入参） | 用现场 sig/nsig 复算一致（≥3 组） |
| 2 | s1 `pay56`/ctr 来源 | 外壳 A（62B，ctr=174）；算法未复算 | hook base64 0x10358f0d4 入参 + 连续请求抓 s1.ctr 步进（D13） | b64 解出的 62B 与静态复算逐字节一致 |
| 3 | mua cipher 与 env_json 内容 | 结构 A；密文未解 | hook 0x1035b9f8c 内 AES 段或 PEER_PUB 消费点输出；对 mua 第二段 b64url 解密 | zlib 后 JSON 与 env 采样一致 |
| 4 | `d` 字段 AES 实现点 | 密钥 A；AES 调用点未定 | hook `+securityEncrypt:`（0x103591eb8）/ 0x1035ca904；抓 d 明文 env | 解密 d == 采集 env JSON |
| 5 | `vd` 结构与 ctr 关系 | **外壳 A（62B 同壳），ctr 关系非硬规则（B）**：零态 36/37、54/55、104/105（+1）；**probe5 5/10、61/63、107/108（s1 超前 1~5）→ 两者独立递增** | 仍缺：pay56 的 XVM 复算（与 s1 同一 XVM）；ctr 递增驱动点 | pay56 复算一致；ctr 来源定位 |
| 6 | shield 96B token 铸发主体 | 现场 legacy 模式；来源待定 | D11/D12：hook `+setToken:`/`+setSsk:`/`+createRequestWithError:` | 入参来源在 B 端回调 → ③；在本地白盒 → ① |
| 7 | Xy-Ter-Str 算法 9.54 复算 | 旧 9.38 61/61 | hook `+reqAuthorityWithHeaders:request:bodyData:` 拿 headers/bodyData/返回，用旧 shield_crypto 复算 | 逐字节一致 |
| 8 | env97 实际键名/值池 | 键名动态 `@"x%ld"` | hook tihalo env JSON 序列化点或抓 register body（D7） | 拿到 9.54 全量键集（含 x297/x300/x321/x322/x331–x336） |
| 9 | Lua 证据协议 | 只有 `__ti_collect__`/`TILuaEvidenceV1`，脚本未解 | dump VA 0x115cf9800–0x115cfa2a0 base64 大串并解码；hook luaL_loadfile | 解出可读 Lua 脚本 |
| 10 | lng 新帧/新路径 | magic 消失 | 抓 t2/lng `/api/collect` 报文 | 新帧结构可复现 |
| 11 | launch_id 生产者 | 未定位 | 从 xy-common-params 组装点（0x103a6913c 等）反查 + 动态抓头值 | 头/参中定位 launch_id 值来源 |
| 12 | ~~签名 URL 规范化~~ **已解（A）** | 此前 2 条"失配"是 **capture url 截断在 1200 字符**（query 被切断），非规范化问题；query 规则=**原始百分号编码串原样参与**（不解码）。跳过截断样本后四窗口 **410/410** sig 与 nsig 全命中（与 Lead 独立实现一致） | — | 已关闭 |
| 13 | ~~nsig 后半的 key 派生/P2~~ | **已解（A，四窗口 410/410 全命中）**：ROOT_KEY 未换代，`derive_keys` 链不变，`nsig[32:64]=HMAC(nk,P2)[16:32]`（HMAC 输出 bytes16..32），P2=`P1+"\n"+mua.m+"\n"+mua.n+"\nS2"`（见 `scripts/sig/t_nsig.py`；query 原样、跳过 capture 截断样本） | 剩：sig/nsig **前 16B lane**（GF 白盒，见 19）与 S4 用途 | lane 复算一致（≥3 组） |
| 18 | cfg 响应 `data` 加密 blob | 零态 b64 13952→raw **10464B**，熵 7.98、无 zlib/gzip 头 → 服务端加密配置（AES 类），未解（probe5 同构，见 22） | hook cfg 响应处理链（0x1035b20ec 家族）或落盘前解密点 | 解出 JSON 配置键集 |
| 19 | sig/nsig 前 16B lane | 旧 GF 引擎 0/410、12 类直接候选 0/410；旧 SMC Te0 表未在 9.54 复现（`lane_matrix_9_54.md`） | hook 白盒装载 **0x103607844** 输出/X26 状态；dump SMC 解密后表（D23/D24） | 现场前 16hex 复算一致 |
| 20 | **dvf/gch `d` 的 48B 段语义**（92B TLV） | 结构 A（h2 明文 608B body）：`u32 标志 + (u32 len+bytes)*`，含 32B **mua.k** + 48B（疑 X25519 公钥 32B+16B 随机/attest 材料）；零态序 `[1][0x30][48B][0x20][k]`，probe5 序 `[0][0x20][k][0x30][48B]` | hook dvf 包装（descriptor 0x111b94400 / 调用点 0x10359c828）取 d 构造入参 | 48B 段生成器与用途定位 |
| 21 | **真实 prb `d` = 32B 高熵值** | A（h2 明文 536B body）：zero `cc8334e0…`、probe5 `f27148b8…` 两窗口不同；32B、非块倍数、非 TLV；body 另有 `x:"2"`、`e.uid` | hook prb 包装 0x1035cc100/引擎 0x10359e310 取 body 与调用者 | 32B 值生成算法/用途（nonce？DeviceCheck？） |
| 26 | S4 站点用途（key=tk，msg=nonce+cipher） | msg = 32(nonce ascii) + mua cipher b64，长度随窗口变化（zero 523=32+491；probe6 {566,587,630}）；probe6 独立重算 HMAC(tk,msg)==out 97/97（B+）；输出未匹配 sig/nsig 头/s1 | hook 0x1035baadc 取 msg 全文与 out 去向（D22） | 明确其产出消费点 |
| 14 | **mua 尾密文重建条件** | 同一启动内 cipher b64 出现 555/598/619 三种长度 → 非启动常量 | 抓同一 key 下连续 mua 第二段 + hook 0x1035b9f8c 出口（D17） | 明确 cipher 明文（env_json）差异来源 |
| 15 | **register/profile 响应 `json["data"]` 落地字段** | 解析函数 0x1035b20ec 已定位（200 → NSJSONSerialization → 取 `"data"` → 二级键 0x114726170 → ms 字符串 → `0x1035dc9fc` double→int → **写全局 0x114f0e000+0xdb0 = 时间偏移，非 token（已更正）**）；register 响应 `data.g` 为新 gid、profile 响应 `data.u` 为新 uniform_id（A，现场） | hook 0x1035b20ec：dump 响应 JSON 与写入值（D19） | 得到 data 其它键（若有）与 keychain（tk/tk_k/ssk）同源关系 |
| 16 | **prb/dvf body 语义与 d 来源** | **A（h2 明文）**：真实 prb body 536B（`d`=32B 高熵、含 `x:"2"`、`e.uid`；capture 无独立 sign 事件）；dvf/gch body 608B（`d`=92B TLV 内嵌 mua.k）；register `d` 512/592B、profile `d` 5248/5280B（AES 块倍数）；`+securityEncrypt:` witness 派发静态不可达 | hook 引擎 0x10359e310 按 descriptor dump body（D18）+ `+securityEncrypt:` oracle（D20）+ prb/dvf 包装入口 | body 全键值与 d 明密文对 |
| 17 | **96B currentToken 铸发主体** | 存储层已定位：`+setToken:` Swift 实现 **0x10d779acc** → 写 **0x101b1c078**（v3 存储层）；legacy keychain 层服务构造 **0x101b1e61c**（拼 `com.xinying.kysvc.tk` + kSec 属性字典）、读改写 **0x101b1e34c**（SecItemCopyMatching err -25300 → SecItemUpdate）；register 响应续延 0x1035b20ec 只写**时间偏移**（json["data"][0x114726170]→ms→int→全局 0x114f0e0db0），**不写 token（已证伪）**；setToken: 的 15 个 stub 调用点全是 selector 同名冲突（receiver 非 XYSS 类）→ 外部 ObjC 派发不参与写入 | D11：hook `+setToken:`(0x10006ea7c)/wrapper -setToken:(0x10d79c7d0) 调用栈 + 0x101b1c078 写入点；D26：hook 0x101b1e34c 读改写 | 调用者来自网络回调（406/register data）→ ③；来自本地白盒 → ① |
| 22 | **cfg 响应 `data` 加密 blob 解密** | 零态 raw 10464B（b64 13952），熵 7.98、无 zlib/gzip/deflate 头 | hook cfg 响应处理（0x10359e820 状态机 / 0x1035b298c 后续）或落盘解密点 | 解出 JSON 配置键集 |
| 23 | **`0x114726170`（register/profile 响应二级键）** | 128B 高熵数据块，非 C 字符串；作为 nlohmann `json::operator[]` 的 key 传入（`cannot use operator[] with a string argument with` @0x1164884f5 证实）；写入值是 ms→int 时间偏移 → 疑**运行时解密的字段名** | D25：hook 0x1035b20ec 在 0x1035b22d4 处读运行时 `0x114726170+slide` 前 32B | 得到可读键名（如 "ts"/"server_time"） |
| 24 | **S4 站点（key=tk）产出消费点** | msg = nonce_ascii(32)+mua cipher b64，长度随窗口变化（零态 523=32+491；probe6 {566,587,630}）；probe5 cipher 长度分布 {555:36,534:29,598:41,619:2} → msg 长度随之变；输出 16B 未进 sig/nsig/s1（0/105） | D22：hook 0x1035baadc 取该请求实际 msg 全文与 out 去向（x29-0x90） | 明确产出被哪个头/字段消费 |
| 25 | **did↔uniform_id 与 XYOneID did 的三物关系** | tihalo did==u（40hex，A 三窗口）；XYOneID did（32hex，A keychain）另有来源链 | 动态：hook `+identifierTransform:`/XYDeviceIdentifierUtil（did 变换）；hook XYOneIDManager 更新接口 | 三值生成/更新时序与开关依赖 |

---

## 9. 变化总览（9.45.2 → 9.54，一句话版）

1. **签名算法族未换壳（最重要，A 级已复算）**：sig/nsig 64hex、s1 62B 外壳、mua JSON 键集、PEER_PUB 常量、**ROOT_KEY 与 `derive_keys` 链（EPOC/NONC/TOKN）全部一致**；`nsig[32:64]=HMAC(nk,P2)[16:32]` **四窗口 410/410 命中**（P2 末行字面 `S2`，ts/day 取 `mua.m`）；版本号 v=2.2.37→**2.2.42**，新增独立 `x-mini-gid` 头；仍开放 = sig/nsig 前 16B lane（GF 白盒，0/410）。
2. **shield 大改**：公开 API 同形，内部新增 SID+SSK(32B) v4 两阶段交换（`ExchangeSecureCtxV4`、`xy_sc_sh_sid_ssk_v3`、`com.xingin.shield.x25519`）；当前设备仍 legacy 模式（96B token + 32B SSK，pair=null）。**抹态实验确认 15 项 keychain 全部删除（含 kysvc 组），零态 device_id/sid 由容器缓存重建。**
3. **注册通道换 SDK**：`/api/sns/v1/system_service/device/regist` → tihalo `/api/v1/{register,cfg,profile,prb,dvf}/ios`；env 字段键名动态化，新增 TI env v2 字段族（SIM/无障碍/时区/传感器结构化/容量池 1T/512G）+ 内嵌 **Lua 5.4 证据采集引擎**；**9.54 新增 body 字段 `vd`（62B 同壳；ctr 与 s1 独立递增，probe5 反例 5/10、61/63、107/108）与 register/profile 的 AES 块加密 `d`（零态 512/5248B，probe5 592/5280B）；真实 prb `d` 是 32B 高熵值（body 含 `x:"2"`），而 **dvf/gch `d` 是 92B 明文 TLV（32B mua.k + 48B 未知段）** —— 归属于此更正。**
4. **did 谱系明确（两个不同物）**：tihalo body `did` **== uniform_id == mua.u**（40hex；三窗口逐字节，A；profile 响应 `data.u` 下发后下一启生效）；XYOneIDManager 的 did（32hex，`357aecdc…`）另有来源链（LOCAL_GEN/LONG_LINK_SDK/update interface）+ MMKV/Keychain 双写 + 三开关。
5. **gid 会话内轮换（A）**：probe5 cfg/register 用 `7f74bb16…`，register 响应后同会话 profile/prb 立刻换 `7f74bc32…` → 服务端重铸即生效，非仅重启时更新。
5. **遥测**：APM 通道确认（t2.rnote.com h2 明文），旧 lng 帧结构（magic 5f4cf2bb）在 9.54 消失。
6. **注册/配置请求实现结构（9.54 新增定位，A/B）**：as.rnote.com 5 端点共用**通用请求引擎 `0x10359e310`**，各端点薄包装 register=`0x1035b1d80`（响应续延 `0x1035b20ec`）、prb=`0x1035cc100`、cfg body builder=`0x1035b2638`；请求体统一 **nlohmann::json**（`0x10324f134`=operator[]）构造；cfg body 现场含 9.54 新字段 `channel/ext/magic`。
7. **设备本地材料（A 级现场）**：**XYOneID did**=`357aecdc8843fb092488e212eea6d41a`（source:1）、**tihalo did=uniform_id=u**=`0000000093e64a2c5db3026092088615d4028fd3`（probe5 为 `00000000b53ffc…`）、`gid=7f74bb54…f77c7f5a6`（probe5 会话内轮换为 `7f74bc32…`）、`local_id=d23d4ff58ee0241b509b0f3be96dc7c6`、`uuid.keychain=0F516E41-…`、IDFV=`2144B83C-…`、shield kid=`99985CD0-…` —— 七者互不相同，不可混用；App Attest UUID=`3362E962-…`。
8. **请求引擎/状态机（static-entry 交叉确认，A 级锚点）**：引擎 **`0x10359e310`**（x1=URL CFString 槽、w3=method 1=GET/2=POST、x2=body、x4=verifyRequestHeader、d0=timeout、x5=completion）8 调用点 = dvf/gch 0x10359c828、dvf/vas 0x10359f73c、dvf/vat 0x10359fd6c、dvf/vac 0x1035b198c、register 0x1035b1f0c、cfg 0x1035b298c、profile 0x1035b3894、prb 0x1035cc27c；**body ctx builder `0x10359cc74`**（a/d/e/g/k/p/s/u/v/vd 键在此组装）；**响应状态机 `0x10359e820`**（200→JSON；402→dvf/vas 0x10359f2d0、405→dvf/vat 0x10359f928、406→GID 子流程 0x10359ff58、407→Profile 子流程 0x1035a3b8c）；dvf body 键集 = `x297/x106`（gch）、`x106/x107/x109/x110/x111`（vas）。注意：0x103595b70–0x1035d7e34 同时含 TIDylibCheck/TIDeviceMonitor，**静态引用地址可作结论，但不要建议在该区间下 hook**。
