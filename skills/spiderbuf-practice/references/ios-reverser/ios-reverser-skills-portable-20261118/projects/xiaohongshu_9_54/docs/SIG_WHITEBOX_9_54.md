# 小红书 9.54 iOS — 签名 / 白盒 / 设备注册字段静态拆解（v1）

> 版本锚点：`com.xingin.discover` **9.54 / build 9540813**，安装 2026-11-06 23:27 PST
> 主二进制：[`discover.954.bin`](../binary_analysis/discover.954.bin)（自 `ipa/discover.app/discover` 同哈希副本）
> size=397,177,536B；sha256=`d50f4fe6ac6d4f5b26e4bc686cfad124799d8ff3e22bb75e9424528083cf1f89`；
> thin arm64；UUID=`6c42053d5acc3f17bb0ccab9d7b71c92`；preferred base=0x100000000；
> `LC_ENCRYPTION_INFO` cryptoff=0x38000 / cryptsize=0x1000 / cryptid=1（**仅 4KB 一页加密，其余全部可静态分析**，本文件所有 VA 均按"文件内 VA = 0x100000000 + file_off"换算）。
> 设备：iPhone 7 Plus / iOS 15.8.8（palera1n rootless）；动态值来自 dynamic-hook，落 `../capture/`。

**证据分级**：A = 反汇编+字符串/元数据双重锚定，或静态锚点+动态现场交叉（可复现）；B = 单一静态锚点或由方法名/字符串推断的调用链，未逐指令验证；C = 候选/待证假设。
**结论纪律**：本文不含"已还原"判定。9.54 的签名核心 `0x1035b9f8c` 已定位但控制流平坦化未完全展开，字段级谱系见 [`LINEAGE_9_54.md`](LINEAGE_9_54.md)。

---

## 1. 结论速览（TL;DR）

| 项 | 9.54 判定 | 置信度 | 与 9.45.2 差异 |
|---|---|---|---|
| x-mini 签名头生产者 | **`TITiny +signWithMethod:url:payload:` imp=0x103591bc0** → 核心 `0x1035b9f8c` | A（入口）/B（内部） | 9.45.2 同构入口未静态留证；9.54 首次拿到完整调用点 |
| 签名核心内部 | 4× `hex32`（0x10358f024）+ 4× `HMAC-SHA256`（0x1035ca544）+ 白盒引擎（0x103606c3c/…/0x103607844）+ epoch-day 计算 | B | 旧结论（GF 引擎 + HMAC 派生）结构同型，仍待逐指令确认 |
| **签名算法离线对拍** | **P1 布局 + nsig 尾段公式均被 9.54 现场数据证实（A）**：`sha256(P1)[32:64] == sig[32:64]`、`HMAC(nk,P2)[16:32] == nsig[32:64]`（`P2=P1+"\n"+mua.m+"\n"+mua.n+"\nS2"`，`day=mua.m//86400000`），105 条现场事件命中 **103 条**；唯二失配为百分号编码 query（D15）。**前 16B lane 旧 GF 引擎 0/105**（§3.6，B 级负结果） | **A（P1/sig/nsig 尾段）**/B（lane） | 旧 `xhs_sign.py` 的 `build_P1`/`build_P2`/`derive_keys` **全部可迁移**（ROOT_KEY 未换代，仅时间源须取 `mua.m`）；lane 需 9.54 白盒表或 D23 现场抓取 |
| `x-mini-mua` | 结构未变：`base64url(JSON{a,c,i,k,m,n,o,p,s,u,v}).base64url(cipher).`，**动态样本 v=2.2.42、c=333** | A | 旧 2.2.37/2.2.27；键集完全一致，**生产者就在 TITiny 签名核心内**（§3.2/§5.3） |
| 请求 `d` 字段（X25519+AES） | **PEER_PUB 未更换**（VA 0x1156b89f0，全文唯一一份），消费/注册链 0x1035cab4c–0x1035cacec；**现场结构：register d=512B、profile d=5248B（均 16 的倍数、熵 7.6/7.96），prb d=92B 明文 TLV（`[u32 ver=1][u32 48][48B][u32 32][32B=mua.k]`）** | A（密钥）/B（加密函数） | 旧 9.45.2 有 2 份 PEER_PUB，9.54 收敛为 1 份；`vd` 为 9.54 新增 body 字段（62B，`ctr = s1.ctr-1`） |
| shield token | **公开 API 未变（XYSSHandle 同一组 `+setup:build:key:` / `+reqAuthorityWithHeaders:request:bodyData:`），内部新增 SID+SSK v4 交换**；**现场实测 currentToken=96B、storedSsk=32B、storedSidSskPair=null** → 当前设备走「legacy SSK + 96B 主 token」老路径，v3 pair 未建立 | A（API/现场值）/B（时序） | 旧：96B 主 key + 44B 副 key（=32B SSK）+ 406 响应头铸发；9.54 新增 `xy_sc_sh_sid_ssk_v3`/`ExchangeSecureCtxV4`，但**旧 96B/32B 形态仍在用**（§4） |
| `x-mini-s1` | **旧外壳被现场证实**：b64 84 字符 → **62B raw = `00 ae 00 00 00 01` + 56B 载荷**（=旧 `LE_u16(ctr*256)+\x00\x00\x00\x01+pay56`，此处 ctr=0xAE=174） | A（动态样本）/B（生产点） | 旧 s1 外壳结论**可迁移**；生产点待 hook 对拍 |
| `x-mini-gid` | `TITiny +getGid` 返回 56 hex，与现场 `x-mini-gid` 完全相等 → gid 是会话/存储材料，不是每次现算 | A（现场） | 一致（旧 UDS `ti.store.gid` 56hex） |
| 注册入口 | tihalo `POST /api/v1/register/ios`（+ `/cfg/ios`、`/profile/ios`、`/prb/ios`、`/dvf/{gch,vas,vat,vac}/ios`）；`XYSessionManager` 注册/登录/authority 方法已定位 | A（端点/类） | 9.54 新增 dvf 4 端点、check_code、passkey |
| App Attest | `DCAppAttestService` + `attestKey:clientDataHash:completionHandler:` / `generateAssertion:clientDataHash:completionHandler:`；`tiny_app_attest_key_id`、`tiny_public_key_JF`、`verifyRequestHeader`；env `x297`（9.54 新） | A（符号）/B（数据流） | 9.54 把 attest 明确接入 tihalo env（x106/x107/x297） |
| did / oneid | `XYOneIDManager`：存储 MMKV+Keychain(`cur`/`last`) 双写；来源四支 = cache / update interface（服务端）/ `LOCAL_GEN` / `LONG_LINK_SDK`；受 `ios_oneid_did_enable`、`is_turn_on_did` 开关 | A（类/串）/B（分支） | 9.54 新增 `last` 槽与 OneIDManager 独立化 |
| 内嵌 Lua 5.4 | **9.54 新增**：tihalo 用 Lua 脚本做证据采集（`__ti_collect__`/`__ti_evidence__`/`TILuaEvidenceV1`），env `x300/x321/x322/x331–x336` | A（引擎/串）/B（脚本内容） | 9.45.2 无 |
| 遥测 lng/apm | 主机收敛为 `t2*/lng*/apm-native*` 双域名族（rnote.com / xiaohongshu.com / redbascket.com）；头 `X-XHS-Emitter-Probe`；旧 magic `5f4cf2bb` 与 `trackertype` **0 命中** | A（串）/C（协议） | lng 帧格式需重验；`lng/api/collect` 字面量消失，`/api/collect` 保留 |

---

## 2. 复用与前提（旧 9.45.2 → 9.54）

### 2.1 可迁移（算法/结构层，A 级，只需 9.54 侧锚点确认）

1. **加密层自外向内顺序**（旧 REGISTER_WHITEBOX 结论）：
   `xy-common-params` 明文 k=v → `x-mini-sig`/`x-mini-nsig`/`x-mini-s1` → `x-mini-mua`（会话握手声明）→ `body.d`（AES-128-CBC + X25519 + zlib）→ `body.vd` → `Xy-Ter-Str` shield token（旧为 406 响应头铸发）。
   9.54 证据：头白名单簇 VA 0x11633b9f4（`...referer...x-mini-sig.x-mini-mua.x-mini-gid...x-legacy-fid...x-xray-traceid...`，见 `../binary_analysis/anchor_hits_9_54.txt`）；**协议层顺序无新证据推翻，继续沿用为工作假设**。
2. **`xhs_sign.py` 的 sig/nsig 输出形态**（64 hex；前 16 hex 来自 16B 混合 lane，后 48 hex 来自 SHA256/HMAC 的 32 hex）：9.54 签名核心内 **4 次 `hex32`（0x10358f024，32B 入参 → 64 hex）** + **4 次 HMAC-SHA256（0x1035ca544）**，形态同构（B 级）。
3. **`mua` JSON 键集与序列化**：动态样本（m00434）payload = `{"a":"ECFA..","c":333,"i":2,"k":"78c9fa70…","m":"1794048842547","n":"9f5b70fe…","o":"23XD8oRX…","p":"i","s":"a3701437…","u":"0000000093e6…","v":"2.2.42"}` — **键集与旧 `xhs_sign.py` 完全一致**（`sort_keys=True,separators=(',',':')` 序列化假设可延用），仅 `v` 版本号 2.2.37→**2.2.42**、`c` 计数器继续 +2 递增（现场 333 为奇数，旧"真机全偶"结论**被推翻**，改为"每次 +2，奇偶取决于起点"，B 级）。
4. **PEER_PUB（X25519 对端公钥）未更换**：`c9b68adc9a607bd108c7b7bba0dd6b5a9eba716fb6027b52c861b838cae63637` @ VA 0x1156b89f0（file 0x14f3c9f0），9.54 全文唯一 1 份 → `mua_crypto.py` 的 `PEER_PUB` 常量可直接复用（A 级）。
5. **shield 签名串组成顺序**（旧 `shield_crypto.py`：`path+query+xy-common-params+xy-direction+xy-platform-info+xy-scene+body`，iOS path/query 间无 '?'）+ iOS `XYData` 头 + `app_id=ECFAAF02` + `(build_id+device_id)` 参与白盒：算法本体大概率保留（旧 9.38 抓包 61/61 逐字节 matched），但**入口与 key 生命周期已换**（§4）。
6. **97 字段 env 语义**（`forge97.py` 的 x24/x25/x35/x41/x47/x49/x73/x80/x92/x97/x106/x107…）：字段语义（硬件容量/内存/网卡/ASLR 模块表/语言/preboot/反 hook 采样/env dump/传感器校准/attest 结果）在 9.54 字符串面继续成立（`str_ti_env_new.txt`），且 **9.54 新增 env v2 字段族**（§6）。
7. **TI 31 键 env** 的存在性与"类型纪律"（str/int/float32 必须对齐）可延用；9.54 侧字段池扩展（容量池新增 1T/512G，见 §6）。
8. **lng/apm 双通道架构**（analytics emitter 走 t2/lng 域名族、APM 单独走 apm-native）：9.54 字符串面确认（§8），主机与开关名可复用做 hook 锚点。
9. **Keychain 服务族**：旧 `com.xinying.kysvc.tk` / `com.xin ying.kysvc` / `xy_sc_sh_*` 命名空间在 9.54 继续存在（`com.xinying.kysvc.tk.v16`），但**具体槽位换代为 v3**（§4），取证时必须按 9.54 新服务名重抓。
10. **4KB 加密页 = 静态盲区**：9.54 的加密页 VA 0x100038000–0x100039000 内 IMP 清单（static-entry A 级）：`AppDelegate -init 0x10003891c`、`XYAppDelegateURLRouteHandler -initWithContext: 0x100038990`、`XYSessionManager -user 0x100038d48` / `-exp_user 0x100038e8c`。**这是 9.54 唯一静态不可读区间**，归入"未解/待补"，等 dynamic-hook dump，不做静态硬啃。
11. **`P1` 拼接公式（旧 `xhs_sign.build_P1`）——已由 9.54 现场数据证实（A 级，103/105，§3.5）**：`f"{METHOD}\n{path}\n{query}\n{sha256(body).hex()}\n{mua_full}"`，sig 后半 = `sha256(P1)[16:32]`。可**直接**移植到 9.54 复算器（sig 后半）。s1 外壳、mua 键集/序列化、PEER_PUB 同属 A 级可迁移项。

### 2.2 需重验（旧结论只作假设，9.54 无锚点或已变化）

| 旧结论 | 9.54 状态 | 处置 |
|---|---|---|
| `xhs_sign.py` 的 `derive_keys`：`ek=HMAC(ROOT_KEY,'EPOC'+LE_u32(day))`，`nk/tk` 派生 | **`EPOC`/`TOKN` 在 9.54 与 9.45.2 主二进制均 0 命中**（从来不是静态字面量）；`NONC` 24 命中均为 "NONCE" 子串。签名核心内确有 epoch-day 除法序列（site 0x1035ba17c–0x1035ba218，`smulh 0x20c49ba5e353f7cf>7` 除 1000、`umulh 0x31b5d4…>6` 除 1e6）与 HMAC init 0x1035ca06c（key label 0x114726233）。**现场对拍：旧派生 105 条 0 命中（§3.5）** | 结构同型（B），但**派生链已变**：需 hook 0x1035ca544 dump key/msg 后重推；旧脚本的 `derive_keys` 暂不可用 |
| `ROOT_KEY` = `029e212a…c60f`（32B） | 9.54 直接字节搜索：hex ascii / 原始 32B / 大写 hex / INJ_MAP 字节序列 **全部 0 命中** | 旧 9.38 即判定非静态；9.54 需从白盒装载链（0x103607844）或 SMC 解密后表重推 |
| GF 引擎 X26 4096B 状态 + INJ_MAP/lane bases | 9.54 白盒装载函数 0x103607844（bfi/lsl/orr 位域展开 32B）、表 0x1156b89c0（16B 置换 `1d04150e051a0b1c07180d1e01101114`）与 0x1156b89d0（`09`+31×0）；PEER_PUB 注册链 0x1035cab4c–0x1035cacec | 表内容未与旧 9.38 白盒表比对；列为下一步 |
| shield 96B 主 key + 44B 副 key（`xy_sc_sh_tk`/`xy_sc_sh_ssk`） | 9.54 **公开 API 未变**（`XYSSHandle` 同一组类方法，§4.2），但新增 `xy_sc_sh_sid_ssk_v3`/`com.xingin.shield.account-ssk`/`com.xingin.shield.x25519`/`ExchangeSecureCtxV4`；**现场实测 currentToken=96B、storedSsk=32B、storedSidSskPair=null** → 当前设备仍走 legacy 96B+32B 老槽，v3 pair 未建立 | 旧 96B/32B **形态与派生目标仍可复用**；"406 响应头铸发"需按 9.54 现场重验（§4.3） |
| `x-mini-s1` 外壳 `b64(LE_u16(ctr*256)+\x00\x00\x00\x01+pay56)` | **动态样本解码证实外壳不变**：raw 62B = `00 ae 00 00 00 01`+56B（ctr=0xAE=174） | 外壳 A 级可复用；仅 pay56 算法与 ctr 来源需在 9.54 重定位（§5.2） |
| lng 分帧 `varint + magic 5f4cf2bb + protobuf 五段` | `5f4cf2bb`、`trackertype` 在 9.54 **均 0 命中**；`lng/api/collect` 字面量 0，`/api/collect` 5 命中 | lng 协议需重验（§8） |
| env97 的 x24 容量池 [32,128,256] | 9.54 字符串池出现 `1T`/`512G`/`256G`/`128G` | 字段池更新，需动态抓实际值 |
| `x296` 为 env 尾部 | 9.54 出现 **x297**（tihalo dvf 区 0x115cf5651），且 x297 在 9.45.2 也有 2 命中 → 旧"x296 结尾"是样例偏差 | LINEAGE 表按 x297 重列 |

### 2.3 已证伪 / 勿重复的实验

1. **字符串搜索找 x-mini 头名/短常量**：9.54 与 9.45.2 主二进制都对 `x-mini-nsig`/`x-mini-s1`/`Xy-Ter-Str`/`xy-scene`/`ROOT_KEY` 0 命中；9.54 仅 3 处 `x-mini-*` 均在 header 白名单簇。头名是 Swift small-string 内联或配置驱动 → **改用 ADRP+ADD xref / ObjC 元数据 / 动态 hook**（本仓库 `scripts/sig/xref.py`、`objc.py` 即为此建）。
2. **盲试 VFC 跳转表偏移**：9.45.2 的 vfc 链 16 帧（0x6C6C78/0x65BF58/0x62AD94…）**全部是 9.45 模块内偏移，9.54 必须重定位**；在没有 9.54 新锚点前不做符号猜测式 hook。
3. **`apiSnsV1*` selector / NSURLRequest / NSJSONSerialization**：9.45 已证明运行时零存在（API 全 Swift 化 + cronet 不走 CFNetwork），9.54 字符串面进一步支持（Swift 元数据极重）。
4. **把 `att.st` 伪造当"墙"**：旧结论（09-03）是 forge97(97 字段)+真 SEP attest+新 did 才发码成功 → attest 是发码必要条件、env97 是风控关联维度；这仍是 9.54 的**待验证假设**，不是已证结论，也不该反向解读为"算法不可纯算"。
5. **CommonCrypto 字面量当证据**：`AES-128-CBC` 等 OpenSSL/CSP 名称串来自系统库词条（`str_ti_const_region.txt`），不是业务调用点。9.54 业务签名用的是 **tihalo 自研 HMAC/白盒**（§3），CommonCrypto 的 `_CCCrypt` 真实调用点只在 0x10a7a6274 / 0x10b3b5240 两处（其余都是 veneer 表 `0x107d9b1xx`/`0x10fa13xxx`），与 x-mini 签名器无交集。
6. **"路由表 32B 条目"误读（旧 VFC 文档结论证伪）**：旧项目 VFC 白皮书把 `__DATA_CONST` 里 32B 项 `{char* 字符串,u64 长度,void* isa,u64 0x7c8}` 解读为"dyld rebase 消费的静态路由表"，并据此认为 "端点字符串运行时无代码访问属正常"。9.54 逐字节核对：该项实为 **CFString 常量结构** `{isa→___CFConstantStringClassReference（chained-fixup 编码 0x8020_0000_0000_02e1）, flags=1992=0x7C8, cstr ptr（fixup 0x0020_xxxx_xxxx_xxxx）, len}`，全表约 7.4 万条、含大量无关类名/词条。→ **不能枚举成路由表**；端点定位流程应改为「字符串 VA → fixup delta 找 CFString 槽 → xref 槽起点 → 反汇编引用函数」（`docs/ENDPOINT_MAP_9_54.md` §2.1 同结论）。旧 VFC 文档"路由表无代码访问"的推断随之作废，不再作为"找不到调用者"的解释。

---

## 3. x-mini sig / nsig / s1 / mua 生产者与依赖链

### 3.1 入口（A 级）

- 类 `TITiny` cls=0x113680da0（`../binary_analysis/classes_9_54.txt`）。
- 方法（`__objc_methtype` 实测 + Lead 交叉确认）：
  - **`+signWithMethod:url:payload:` imp=0x103591bc0**（file_off 0x3591bc0）← x-mini 签名头生产者入口
  - `+securityEncrypt:` imp=0x103591eb8（payload 加密 helper）
  - `+getGid` imp=0x103591e54（gid 读取，非内嵌常量）
  - `+TinyDeviceChallenge:WithMsg:WithSouce:WithSync:` imp=0x103591f78（→ tail-branch 0x10359c224，tihalo env/challenge 区）
- `+signWithMethod:` 反汇编（`../binary_analysis/dis_titiny.txt`）流程：method/url/payload 三个 ObjC 对象 → Swift `(ptr,len)`（0x107d9ccd8 / 0x107c8ca10 / 0x107d9d108）→ **`bl 0x1035b9f8c`**（核心，入参 x0..x3=method/url ptr+len，x4=payload 结构指针，x8=返回树）→ 遍历返回树（节点 +0x20/+0x38 为 key/value Swift String）用 0x107ce4f28+0x107cd7ae4 组装 NSDictionary。

### 3.2 核心 `0x1035b9f8c`（B 级：已定位、未完全展开）

- 栈帧 ≈0x2c70B；stack canary 全局 `0x111f28000+0x7b8`。
- **控制流平坦化**：`br x8` 跳转表（表基 0x11472a000+0xf00 与 +0x1b00；目标 = 表项 + 负掩码常量），顺序反汇编不可读 → 需要跳转表还原（下一步实验）。
- 已确认的 helper 与调用点（`../binary_analysis/dis_signcore.txt`、`callmap.py`）：
  | helper | 作用 | sign core 内 site |
  |---|---|---|
  | 0x10358f024 | **hex 编码器**（表 VA 0x115cf5013 = `0123456789abcdef`；函数体 0x10358f024–0x10358f0a4；入参 bytes/len，返回 String） | ×4：0x1035ba148 / 0x1035ba23c / 0x1035bac7c / 0x1035bad44 |
  | 0x10358f0d4 | **base64 编码器候选**（表 0x114725498 经 blr 动态派发；`(len+2)/3*4` 取整序列） | 紧随 hex 之后 |
  | 0x1035ca544 | **HMAC-SHA256**（64B key 上 `movi v0,#0x36` / `movi v1,#0x5c` XOR = ipad/opad） | ×4：0x1035ba2a4 / 0x1035ba3a0 / 0x1035ba494 / 0x1035baadc |
  | 0x1035ca06c | HMAC/哈希初始化（`bl 0x1032517ec`×2 + `bl 0x1019f7fd8`，再用数据指针 **0x114726233** 作 key label 调 0x1035cd684） | 0x1035ba170 |
  | 0x1035cd684 | HMAC update（key label 0x114726233） | 0x1035ba5fc |
  | 0x1035cc790 | 同族（哈希/白盒） | 0x1035ba9a4 |
  | 0x103606c3c / 0x103606c64 / 0x10360764c | 白盒/定点引擎族（与 0x103607844 同区） | 0x1035ba0c8 / 0x1035ba0fc / 0x1035ba11c |
  | 0x103607844 | **白盒密钥装载**（读 32B 做 bfi/lsl/orr 位域展开） | PEER_PUB 注册链 0x1035cab4c–0x1035cacec |
  | 0x1035ca904 | **加密 helper**（`+securityEncrypt:` 直接调用；同为平坦化 br x8） | +securityEncrypt: 内 0x103591efc |
  | 0x107d9be2c（veneer） | **`_SecRandomCopyBytes`** | 0x1035ba1b8（x0=全局 0x111f2e000+0x2d0 解引用，w1=0x10 → 取 16B 随机） |
  | 0x107d9c404（veneer） | **`_arc4random_buf`** | 0x1035ba1f0（x0=刚生成的 16B 缓冲，w1=0x10） |
  | 0x107d9c1f8（veneer） | **`std::__1::chrono::system_clock::now()`** | 0x1035ba174（时间源） |
  | 0x107d9c280（veneer） | **`std::__1::to_string(unsigned long long)`** | 0x1035ba224（时间戳转字符串 → 对应 `mua.m`） |
  | 0x10324f134 / 0x1032517b4 / 0x1032517ec / 0x10325697c / 0x103258c34 | C++ std::map/容器操作（**不是 GF 引擎**，0x10324f134 分配 0x18 节点做树插入） | 多处 |
- **epoch-day 计算**（与旧 `derive_keys` 的 day 输入吻合）：site 0x1035ba17c–0x1035ba218：`smulh`×`0x20c49ba5e353f7cf`、`asr #7`（除 1000），再 `umulh`×`0x31b5d4…`、`lsr #6`（除 1e6）→ 结果分别存 sp+0xcf8/0xd08/0xd14（B 级，具体哪一路进 HMAC key 未证）。
- 输出形态：返回"header 名 → 值"的树/字典；header 名不从代码内联常量出（Swift small-string 或配置驱动），故静态不可见。
- **`+securityEncrypt:`**：payload 先 NSString→cstr（`_strlen`）→ `bl 0x1035ca904(ptr,len,&out)` → 结果转 NSString 返回。`0x1035ca904` 与 HMAC 同区（0x1035caxxx）、同样平坦化 → 判定为 **TITiny 自有 payload/字段加密器**（候选：body 加密、env 加密、或 s1 载荷），B 级。

### 3.3 头名事实

- `x-mini-sig`/`x-mini-mua`/`x-mini-gid` 仅出现在 header 白名单簇 VA 0x11633b9f4（Sentry/日志 header 名单）。
- `x-mini-nsig`/`x-mini-s1` 无静态字面量（两代都无）→ 结论：**头名是运行时配置或 Swift small-string**，静态只做"证明仍在用"，具体头名字符串来源交给动态 hook（见 §10 待验证清单）。

### 3.4 动态现场样本（A 级，dynamic-hook / m00434 + m00494）

`GET https://mediacloud.rnote.com/api/httpdns/prefetch`，payload=null，`+signWithMethod:url:payload:` 产出：
```
x-mini-sig  = 7387863bf1f0bdfc578662c400e08e22502ae8cb187cf1286a31ee0bb202f611  (64 hex)
x-mini-nsig = d3424d9d146c86aa68e5e9906c4be29ab1366e29d4716024903f667b936cbb32  (64 hex)
x-mini-gid  = 7f74b98f6af3575821248f058601bf4f54cfe6284735904077b65b0a  (56 hex) = TITiny +getGid 同值
x-mini-s1   = AK4AAAABhFFOUE25XMOBuQHignEAxJ3iZTuPk9wtVTO15RWxW9biSWxcgA8DB7IYdXHtAO8HNHfICJXoY7s=
x-mini-mua  = JWT 形态，payload {"a":"ECFA..","c":333,"i":2,"k":"78c9fa70…","m":"1794048842547","n":"9f5b70fe…","o":"23XD8oRX…","p":"i","s":"a3701437…","u":"0000000093e6…","v":"2.2.42"}
```
**s1 已解码（A 级，本轮）**：b64 84 字符 → **raw 62B**，`00ae00000001` + 56B 载荷：
```
raw = 00 ae 00 00 00 01 | 84514e504db95cc381b901e2827100c49de2653b8f93dc2d5533b5e515b15bd6e2496c5c800f0307b2187571ed00ef073477c80895e863bb
      └ LE_u16=0xAE00 (ctr*256 → ctr=174) ┘ └ 4B magic 00 00 00 01 ┘ └────────────── pay56 ──────────────┘
```
→ **旧 9.45.2 `xhs_sign.py` 的 s1 外壳 `LE_u16(ctr*256) + b"\x00\x00\x00\x01" + pay56` 被现场逐字节证实**（旧代码壳注释，9.54 不变）。

**shield 现场值（A 级，m00494，运行进程只读）**：
- `XYSSHandle.currentToken` = b64 128 字符 → **raw 96B** `e23e9910…747d47`（与旧 `xy_sc_sh_tk` 96B 主 key 同族）
- `XYSSAccountSskClient.storedSsk` = b64 44 字符 → **raw 32B** `bbf5431e…73cec6`（与旧 `xy_sc_sh_ssk` 同族）；`hasStoredSsk=YES`；**`storedSidSskPair=null`**（v3 pair 未建立 → 当前设备仍在 legacy SSK 模式）
- `TITiny.getGid` = 56 hex 与 `x-mini-gid` 完全相等（gid 是会话/存储材料，非每次现算）

用途：① 对拍 9.54 复算器（sig/nsig 64hex 形态、s1 62B 外壳、mua JSON 序列化、gid 复用）；② 96B/32B 两值为 shield 链输入对拍样本（§4）。

### 3.5 离线对拍：P1 布局证实 + nsig 尾段公式破解（A 级，2026-11-07；D16 现场值回填后升级）

样本源：`../capture/xhs954_spawn_20261107_190018.jsonl`（dynamic-hook 冷启动全程，**105 条 `tag=sign` 事件**，每条含 method / 完整 url / payload 明文 / 5 个头全值）。对拍脚本：`../scripts/sig/verify_sig954.py`（只读 capture，可复跑）。

**(1) P1 布局 —— 证实（A 级，103/105）**
```
P1 = f"{METHOD}\n{path}\n{query}\n{sha256(body).hexdigest()}\n{mua_full}"   # body: payload 字符串 UTF-8；GET/payload=null → b''
判定: x-mini-sig[32:64] == sha256(P1).hexdigest()[32:64]
```
- 105 条中 103 条命中 → **9.38 的 P1 公式在 9.54 原样成立**（含 `mua_full` 全长，末尾点号保留）。
- 唯二失配：`rec.rnote.com/api/sns/v6/homefeed`、`edith.rnote.com/api/push/get_server_racing_result` —— **已查明不是 URL 规范化问题，而是 capture 对 url 字段截断在恰好 1200 字符**（两条 url 长度都正好 1200，query 被切断，P1 自然算不出）。**D15 关闭：query 以原始百分号编码串原样参与**（`%22/%7B/%5B` 不解码）；`verify_sig954.py` 已改为跳过 `len(url)>=1200` 的截断样本，跳过后的复核见 §3.5(7)。

**(2) `x-mini-sig` 结构 —— 后半证实（A 级），前半=`nsig` 同族 lane**
- `sig[32:64] = sha256(P1)[32:64]` 已由 (1) 证明；`sig[0:32]`/`nsig[0:32]` 为 16B lane 的 hex（两条 lane 互不相同，来源见 §3.6）：
  - `sig[0:32]` 的 lane 与 `sha256(P1)`/`hmac_out`/`tk` 等**无直接关系**；
  - `nsig[0:32]` 的 lane 与 `HMAC(nk,P2)` 无关。
- 旧 GF 引擎在这批材料上 **0/105**（§3.6），lane 需还原 9.54 白盒表或用 D23 直接把 32B 原始 lane 抓出来。

**(3) `x-mini-nsig` 后半 —— 已破解（A 级，103/105；早前 0/105 负结果被 D16 现场值推翻）**
D16 hook（`0x1035ca544` 自研 HMAC 入口，5 站点实值）给出关键事实：**ROOT_KEY 未换代**、时间源是 `mua.m`（非 `mua.c`/非本地时钟）：
```
day = mua.m // 86400000                      # 零态样本 mua.m=1794049799509 → day=20764 (0x511c)
ek  = HMAC(ROOT_KEY, "EPOC" + LE32(day))     # 与 dump 的 S1 out 逐字节一致（A 级）
nk  = HMAC(ek, "NONC" + nonce_hex_ascii)     # 与 dump 的 S5 key 一致（A 级）
tk  = HMAC(ek, "TOKN" + nonce_hex_ascii)     # 与 dump 的 S3 out 一致（A 级）
P2  = P1 + "\n" + mua.m + "\n" + mua.n + "\nS2"
判定: x-mini-nsig[32:64] == HMAC(nk, P2)[16:32].hex()       # 105 条 103 条命中（A 级）
```
- **旧 `xhs_sign.build_P2` 原样成立**（末行字面量就是 `S2`）；此前 0/105 的唯一原因是时间源取错（用了本地时钟/mua.c 而非 `mua.m`）与 day 取整方式。
- 唯二失配仍是 §3.5(1) 那两条**被 capture 截断到 1200 字符**的 url（非规范化问题，D15 已关闭），sig/nsig 同时"失配"恰因 query 不完整，互相印证。

**(7) 四窗口 410 条独立复核（A 级，Lead 交叉验证 + 本机复跑一致）**
- 本机 `verify_sig954.py --check` 复跑 probe5/probe6/zero/second_plain 四窗口：四窗口 `[sign]` 事件共 **420 条**，其中 **10 条** URL 被落盘上限截到 1200 字符（probe5 2 / probe6 2 / zero 4 / second 2）不可验，排除后 **有效样本 410 条，sig 尾段 410/410、nsig 尾段 410/410（100%）**；与 Lead 独立实现结果逐字节一致。（分母口径：410=420−10 截断样本，不是"全量 sign 事件"。）
- Lead 另用 probe6（95 条）复算 **S4 站点（key=tk，msg=nonce+cipher，587B）97/97 命中** → 五站点链 S1→S2→S3→S4→nsig 与 SHA256(P1) 两条链**均闭环到"输入 lane 未知"为止**（lane 仍 0/410，§3.6）。
- `nsig` 表述统一：`nsig[32:64] == HMAC(nk, P2)[16:32].hex()` —— 是 **HMAC 输出的 bytes16..32**，不是 full digest；`sig[32:64]` 才是 SHA256 的 bytes16..32。
- `nk` 与 S5 站点（`0x1035bbaf0`）dump 的 key **一致**，但 **S5 语义未闭合**（Lead QA C5）：仅采到 key=`aa1954c9…`（probe6）与 msg（2857B，形如 `METHOD.path.query.` 的规范化签名原像），**out 未捕获**，无法判定其产出对应 nsig 尾段 / mua 第二段 / s1 原料中的哪一个；候选语义并列，待 D22b（hook 该站点取 out）做单变量判定。S2/S3 为 nk/tk 派生站点；S4（key=tk，msg=nonce+cipher，长度随窗口变化）用途未定（D22）。
- 仍开放：**前 16B lane**（sig/nsig[:32]）不是任何直接材料派生，见 §3.6 失败矩阵与 D23/D25。

**(4) `mua` 现场统计（A 级，同一次启动 105 条）**
- `k` / `s` / `u` / `v` 在本次启动内**全部恒定**：`k=3fbd25ab5a987a80d91a3f303ff9b57dc5d3ed3dc6f144b71b04ffe787af6270`（X25519 会话公钥，per-launch）、`s=5fcc6d5db1e2f0252dc4283425972020`（16B salt hex，per-launch）、`u=0000000093e64a2c5db3026092088615d4028fd3`（uniform id）、`v=2.2.42`。
- `c`：基本按 +2 递增（1,3,5,…,139 顺序出现），但多线程并发导致记录乱序、并出现个别偶数（76/164）→ 旧"全偶"结论按"起点+并发"解释（B 级，低风险）。
- `mua` 第一段 b64 长度 392/394/395（随 o/n 随机串变），**第二段 cipher b64 长度 555/598/619 三种** → mua 尾密文**不是启动期一次生成**，随请求重建（env 载荷长度/内容随请求变化，D17）。
- `s1`：本批每条都有 s1，ctr 从 1 起（首个 cfg 事件 raw=`00 01 00 00 00 01`+56B），与 mua.c 各自独立计数（旧结论一致）。

**(5) `POST /api/v1/cfg/ios` 现场 body（A 级，印证静态构造器 0x1035b2638）**
```json
{"appid":"ECFAAF02","channel":"","did":"0000000093e64a2c5db3026092088615d4028fd3","ext":"1",
 "g":"7f74b98f…b0a","kernel_os_version":"19H422","magic":-1881735837,"os":"ios","sdk_version":"2.2.42"}
```
→ `magic` 为 **4B arc4random_buf 随机 int**（静态 site 0x1035b2638 内 `bl 0x107d9c404`，§6.1），是与 9.45.2 的**新增字段差异**；`channel`/`ext` 同为新字段；`did`=uniform id（非 UUID 设备号），`g`=gid。

**(6) probe5 窗口独立复核（A 级，2026-11-07；`../capture/xhs954_probe5_20261107.jsonl`，108 条 sign 事件）**
- **sig 尾段 106/108、nsig 尾段 106/108、二者同时 106/108**（另 2 条为 url 截断样本，跳过不计）；同时失配的两条正是 url 长 1200 的截断事件（`rec.rnote.com/api/sns/v6/homefeed`、`edith.rnote.com/api/push/get_server_racing_result`）→ 跳过截断后 **106/106 全命中**；四窗口合计 410/410（§3.5(7)）。
- probe5 mua 会话材料：`k=3d6008ed…fef78`、`s=dd7cbaea…e6e5b`、`u=00000000b53ffcddfb0212512188680ce94705e7`、`v=2.2.42`；cipher 第二段 b64 长度分布 `{555:36, 534:29, 598:41, 619:2}`（新增 534，再次证明随请求重建，D17）。
- **S4 组成获新证据（B+）**：S4 站点 msg = `nonce_hex_ascii(32B) + mua_cipher_b64`；**msg 长度随窗口/请求变化**：zero 523（=32+491）；probe6 实测分布 **{566:8, 587:39, 630:50}**（对应 cipher b64 400/416/448B，即 32+534/555/598 的旧估计不适用于 probe6）。S4 输出的 16B/32B 既不是 sig/nsig 头段，也不在 s1 raw 内 → 消费点仍未定（D22/D24）。
- probe5 as.rnote.com 四请求全明文已落 `../binary_analysis/asrnote_probe5_payloads.txt`（cfg / register d 592B / profile d 5280B / prb d 92B TLV）。**vd.ctr 与同请求 s1.ctr 无硬关系**：register 5→10、profile 61→63、prb 107→108（零态曾全 +1）→ 两者为独立递增计数器（§5.3 已同步更正）。

### 3.6 sig/nsig 前 16B lane 失败矩阵（B 级负结果，2026-11-07）

产物：`../binary_analysis/lane_matrix_9_54.md`（脚本 `../scripts/sig/t_lane_matrix.py`，只读 capture）。

| 引擎 | 命中 | 说明 |
|---|---|---|
| 旧 `gf_sig_engine.sig_first_half_from_materials(hmac_out, sha_p1)` | 0/105 | 9.38 B-lane（X26 GF 引擎） |
| 旧 `gf_sig_engine.nsig_first_half_from_materials(hmac_out, body)` | 0/105 | 9.38 A-lane |
| 12 类直接候选（`hmac_out[:16]/[16:]`、`sha256(P1)[:16]`、`sha256(body)[:16]`、`hmac(nk,P1)`、`hmac(tk,nonce+cipher)`、`hmac(ek,P1)` 等） | 各 0/105 | 无任何简单派生命中 |

解释（B 级）：旧引擎依赖 **SMC 解密的 Te0 白盒表**（9.38: 8×1KB）与固定的 INJ_MAP 49B 布局；9.54 若换表或换 SMC 密钥，即使公式相同 lane 也必然不同 → **lane 失败 ≠ 公式错，而是表/材料差异**。区分实验：
- **D23（最高优先）**：hook 签名核心 `0x1035b9f8c` 的 hex 编码器 `0x10358f024` 入参（或 sign core 返回结构），直接取 32B 原始 lane 前 16B，与候选材料对拍 —— 若等于某候选则 lane 可纯算，否则需还原 9.54 白盒表。
- **D25**：hook 白盒密钥装载 `0x103607844`/X26 4096B 状态首 16B，用旧 `lane16_from_x26` 对拍判断表是否换代。
- **D22**：hook S4 站点 `0x1035baadc`（key=tk，msg=nonce+cipher，长度随窗口 523/566/587/630B）取 out 32B，判定其是 lane 种子还是 mua/s1 材料。

---

### 3.7 dispatcher 平坦化 DOM 化（B 级，2026-11-07 最后一轮补挖）

产物：`../binary_analysis/dispatcher_cfg_9_54.txt`（978 个 block / 396 个 dispatch 站点 / 962 个解码状态）；脚本 `../scripts/sig/t_dispatch.py`、`../scripts/sig/t_cfg.py`（均只读二进制）。

**调度器形状（A 级，逐指令）**：sign core `0x1035b9f8c` 的 `br x8` 不是普通间接跳转，而是状态机：

```
x24 = adrp 0x11472a000 + 0xf00        ; 状态表基址（另有 TBL1 0x11472bb00 共用 x24 索引）
ldr x9, [x24, wIdx, uxtw #3]          ; 取 8B 表项
mov  x8, #-0x9880; movk x8, #0xf246, lsl #16   ; MASK = 0xFFFFFFFFF2469880
add  x9, x9, x8
br   x9
```

**表项解码（A 级，手验 6 项）**：磁盘条目形如 `0x10000011153dac`，非明文 VA；`target = ((entry + MASK) & 0xFFFFFFFFF) + 0x100000000`。手验：idx `0x5d`→`0x1035bd10c`、`0x31b`→`0x1035bd62c`、`0x108`→`0x1035bd194`、`0x2d8`→`0x1035ca82c`、TBL1 `0x5d`→`0x1035ca778`；坏条目（如 `0x8b6a09c8ecabbc7f`）为未用状态槽。入口状态由 `[0x114728000+0x2a0]` 解引用后 `ldrb`（偏移 `0xFFFFFFFFF1EE43D0`）选 `0x31b`/`0x5d`。

**规模（A 级）**：dispatch 站点 **396**、函数内合法目标 **962**、CFG 节点 **978**；sign core 实际范围 ≥ `0x1035b9f8c`–`0x1035c9000`（约 126KB，含内联 lane/XVM 代码，远大于早期估计的 0x2f00）。

**主干块序列（B 级，已解析的确定性前缀）**：

| block | dispatch@ | idx 常量 | successors | 关键调用 |
|---|---|---|---|---|
| `0x1035b9f8c` | `0x1035ba008` | `[93, 795]` | `0x1035bd10c`, `0x1035bd62c` | — |
| `0x1035ba00c` | `0x1035ba048` | `[264, 1104]` | `0x1035c56d8`, `0x1035bd14c` | — |
| `0x1035ba04c` | `0x1035ba090` | `[706, 728]` | `0x1035c6c50`, `0x1035c82e0` | — |
| `0x1035ba094` | `0x1035ba0f0` | `[258, 1005]` | `0x1035c151c`, `0x1035bd1f4` | — |
| `0x1035ba0f4` | `0x1035ba11c` | — | `0x1035c7100`, `0x1035c8ecc` | hex@0x1035ba148, hinit@0x1035ba170 |
| **`0x1035ba1e4`** | `0x1035ba2xx` | — | `0x1035c60e0`, `0x1035c1f08` | hex@0x1035ba23c, prepkey@0x1035ba258, **HMAC@0x1035ba2a4 = S1(ek)** |
| `0x1035ba35c` | — | — | `0x1035bd550`, `0x1035c7558` | HMAC@0x1035ba3a0 = S2(nk) |
| `0x1035ba450` | — | — | `0x1035bff38`, `0x1035c8b20` | HMAC@0x1035ba494 = S3(tk) |
| `0x1035ba9e0` | — | — | `0x1035c6c7c`, `0x1035bdca4` | HMAC@0x1035baadc = S4, take16@0x1035baaf0 |
| `0x1035bbaac` | — | — | — | HMAC@0x1035bbaf0 = S5（语义未闭合，见 §3.5） |

**未闭合（如实标注）**：396 个站点中约 2/3 的索引寄存器由 `wN = wM + imm` / 多级 csel 算术构造，当前解析器只覆盖 `mov/movz/csel` 二常量形态，故 CFG 边仅部分解析（可达子图 20 节点）；**S1→S5 的完整状态→block 路径尚未拉直**。下一步：扩展 t_cfg.py 的算术索引解析（add/sub/csel 链 + 全局标志分支）即可补齐；不影响已确认的四站点定位与 §3.5 的离线命中结论。



## 4. shield token / XYSS key 链（9.54 重构，A 级类+串 / B 级时序）

### 4.1 新 keychain 服务与命名空间（`../binary_analysis/str_shield_v4.txt`，VA 0x1160ac200–0x1160aca80）

| 名称 | 含义（推断） | 证据 |
|---|---|---|
| `xy_sc_sh_sid_ssk_v3` | 新 keychain 服务：SID+SSK 成对存储（v3 schema） | 字符串簇 0x1160ac46c 起 |
| `com.xingin.sd.kc` / `com.xinying.kysvc.tk` / `com.xinying.kysvc.tk.v16` | keychain 封装组件；block 签名 `v16@?0^{Context=i@@^{ExchangeSecureCtxV4}@}8` | 0x1160ac511 起 |
| `com.xingin.shield.account-ssk[.pending]` | 账号级 SSK 交换进行态标记 | 0x1160ac79e / 0x1160ac94a |
| `com.xingin.shield.x25519` | shield X25519 密钥对（客户端） | 同上 |
| 子键 `ss_handle` / `sec.ctx.str` / `sec.ctx.ky` / `sec.ctx.info` / `sec.pkg.payload` | ExchangeSecureCtx 的分片（handle/str/key/info/payload） | 0x1160ac46c |
| `ExchangeSecureCtxV4` | 新安全上下文类（v4） | block 签名/cast |

### 4.2 两阶段交换（方法名 + 现场值联合还原，A 级 API / B 级时序）

1. `XYSSAccountSskClient +createRequestWithError:`（imp 0x101b2221c，types `@24@0:8^@16`）→ 产出**客户端 X25519 公钥**（`clientPublicKeyBase64`；私钥存 `com.xingin.shield.x25519`，状态串 `com.xingin.shield.account-ssk.pending`、`client public key is unknown, completed, cancelled, or lost after restart`）；
2. 服务端返回 `encryptedSskBase64`（+ `sid`）→ 两个接收入口：
   - `+acceptResponseAndStoreWithClientPublicKeyBase64:encryptedSskBase64:completion:`（imp **0x101b22598**，3 参）
   - `+acceptResponseAndStoreWithClientPublicKeyBase64:encryptedSskBase64:sid:completion:`（imp **0x101b226a4**，4 参，types `v48@0:8@16@24@32@?40`）
   - `+xy_acceptResponseAndStoreWithClientPublicKeyBase64:encryptedSskBase64:sid:completion:`（imp 0x101b226b0，多一个 `B` 布尔）
   - 取消：`+cancelRequestWithClientPublicKeyBase64:` 0x101b22bc8
3. `XYSSX25519KeyExchange +sharedSecretWithServer:error:`（imp 0x101b2370c）+ `+decryptSskWithPrivateKey:encryptedSsk:error:`（imp **0x101b237bc**）→ 共享密钥 + **AES-GCM** 解出 **SSK = 32B**（串 `ssk must be 32 bytes`、`initialize AES-GCM failed`、`encryptedSsk authentication failed`、`X25519 shared secret is all zero`）；
4. `XYSSSidSskPair`（cls 0x1140eec90，`-initWithSid:ssk:` 0x101b1ba68、`-sid` 0x101b1bb48、`-ssk` 0x101b1bb50）→ JSON 存 `xy_sc_sh_sid_ssk_v3`（串 `SID and SSK must be stored together`、`stored SID/SSK pair has ... unsupported version`、`contains an invalid value`）；无 sid 走 legacy SSK 存储（`stored legacy SSK is empty / is not valid UTF-8` 是迁移读取路径）；
5. 之后请求头 `Xy-Ter-Str` 由 `XYSSHandle +reqAuthorityWithHeaders:request:bodyData:`（imp **0x10006eacc**，types `@40@0:8@16@24@32`）生产；`XYSSHandleWrapper -reqAuthorityWithHeaders:request:bodyData:`（imp **0x1000d03d0**）是实例封装（内部 thunk 链 `0x107cc6c60→0x10f9e26bc→0x10ff1e0c0` 跳到真实实现）。

**`XYSSHandle` 类方法全表（A 级，9.54，cls 0x1140eec68；实例方法为 0）**：
`+identifier` 0x10006ea5c、`+setErrorHandlingEnabled:` 0x10006ea68、`+addErrorHandler:` 0x10006ea70、`+currentToken` 0x10006ea78、`+setToken:` 0x10006ea7c、`+setTimeOffsetProvider:` 0x10006ea84、`+setTimeOffsetMillis:` 0x10006ea8c、`+setSsk:` 0x10006ea94、`+setSsk:completion:` 0x10006ea9c、`+setup:build:key:` **0x10006eaa8**（types `v40@0:8@16@24@32`）、`+setup:build:key:storageProvider:` 0x10006eab8（types `v48@0:8@16@24@32@40`）、`+reqAuthorityWithHeaders:request:bodyData:` **0x10006eacc**、`+flushCache` 0x10006eadc、`+ctxFromError:` 0x10006eae0、`+ctxKeyFromError:` 0x10006eb34、`+pkgPayloadFromError:` 0x10006eb88、`+ctxInfoFromError:` 0x10006ebdc。

→ **公开 API 与旧 9.45.2 完全同形**（`+setup:build:key:` / `+setSsk:` / `+currentToken` / `+reqAuthorityWithHeaders:request:bodyData:` / ctx 错误访问器），**旧 `shield_crypto.py` 的调用契约可迁移**；内部新增 SID+SSK v4 交换与 `ExchangeSecureCtxV4` 分片（`sec.ctx.ky`/`sec.ctx.info`/`sec.pkg.payload`/`ss_handle`）与 `XYSSHandleWrapper` 包装。

### 4.3 现场值判读（A 级）：当前设备仍是 legacy SSK 模式

| 现场值 | 长度 | 判读 | 依据 |
|---|---|---|---|
| `XYSSHandle.currentToken` | b64 128 → **96B** `e23e9910…747d47` | **shield 主 token/主 key**，与旧 `xy_sc_sh_tk`(96B) 同族；不是 SID（SID 必须是字符串：`stored SID must be a non-empty string`） | m00494 动态只读 + 旧 reg_chain_lineage |
| `XYSSAccountSskClient.storedSsk` | b64 44 → **32B** `bbf5431e…73cec6` | **legacy SSK**（旧 `xy_sc_sh_ssk` 同族 32B 密钥） | 同上 |
| `storedSidSskPair` | **null** | **v3 SID+SSK 成对存储尚未建立** → 本机走旧存储路径，v4 握手仅作为 fallback/新装/迁移路径存在 | 同上 |
| `xy_sc_sh*` 静态字符串 | `xy_sc_sh_sid_ssk_v3` 仅 1 处；`sh_tk` 0 处 | keychain 账号名在 9.54 已改由 `XYAccountSskStorageProvider` 动态拼；`+storeSid:ssk:forKey:error:` 0x10d7c53b8 / `+readSidSskPairForKey:error:` 0x10d7c5778 | objc.py |

推论（B 级）：96B 主 token 很可能是「SSK(32B) + 设备材料 → 白盒派生」或服务端铸发后按 legacy 槽持久化；旧结论"406 响应头铸发 96B token"在 9.54 究竟是否仍成立，需要 hook `+reqAuthority…` 的返回与 406 响应头对拍（§10 已列 D11）。

### 4.4 待动态侧确认（B→A 的关键）

- `+createRequestWithError:` 返回结构（公钥 base64/字段名）；`+acceptResponse…` 入参（sid/encryptedSsk 的字节长度与编码）；v4 触发条件（是否仅新装/迁移或特定实验开关）。
- 96B `currentToken` 与 SSK 的静态派生关系：hook `+setToken:` / `+setSsk:`（0x10006ea7c / 0x10006ea94）看入参长度与调用者，判断 token 来自 B 端还是本地由 SSK 派生。
- `+reqAuthorityWithHeaders:` 的入参 headers dict 键集（哪些头进签名）与返回值形态（base64/原始字节）。

---

## 5. 请求 `d` 字段（AES-128-CBC + X25519）与 s1

### 5.1 `d` 字段（置信度 A 密钥 / B 算法实现）

- **PEER_PUB 未换**（A）：0x1156b89f0，32B hex 文本，唯一的 X25519 对端公钥。
- 消费/注册链（A）：`0x1035cab4c–0x1035cacec`：从 0x1156b89d0 加载 32B（`09`+31×0）→ 存入全局 0x114f0e000+0xcb8（`bl 0x107d9c404` 即 `_arc4random_buf` 先填随机，w1=0x20）→ `bl 0x103607844(global, stackbuf, 0x11472671e)`；随后用 **0x1156b89f0(PEER_PUB)** 再注册一次（0x1035cabec，label 0x114726747）。随后 `strb` once 标志（0x114f0e000+0xc40），走 `std::call_once` 风格分支。
- 对照旧 `mua_crypto.py`：`session_priv=arc4random(32)`、`mua.k=X25519(priv,9)`、`mua.s=arc4random(16).hex()`、`key||iv=X25519(priv,PEER_PUB)`、AES-128-CBC(PKCS7(zlib(env))) → 9.54 签名核心同时出现 **`_SecRandomCopyBytes`(16B site 0x1035ba1b8) + `_arc4random_buf`(16B site 0x1035ba1f0)**，与旧"两处随机、16B salt/32B 私钥"结构吻合（B 级）。
- 未知：9.54 里 AES-128-CBC 的**调用点**未直接命中 CommonCrypto（业务 `_CCCrypt` 真实调用点只有 0x10a7a6274 / 0x10b3b5240）；候选是 tihalo 自有加密器 `0x1035ca904`（+securityEncrypt:）或白盒引擎。列为下一步（hook 0x1035ca904 观察输出与 d 字段关系）。

### 5.2 `s1`（外壳 A 级已证，生产点定位推进到"容器外"B 级）

- `x-mini-s1` 字面量 0 命中；旧 s1 XVM 解释器（`s1_xvm_interp.py` dig_to_pay56）**在 9.54 无静态锚点**，s1 生产函数未直接定位。
- **动态样本已解码（A 级）**：b64 84 字符 → raw **62B** = `00 ae | 00 00 00 01 | pay56`，即 `LE_u16(ctr*256) + b"\x00\x00\x00\x01" + pay56`，ctr=0xAE=174 → **旧 s1 外壳逐字节成立**（旧 `xhs_sign.py` 的 `s1_blob`/`vd_blob` 结构可直接复用，仅 ctr 来源与 pay56 算法需在 9.54 重定位）。
- **生产点收敛（B 级，2026-11-07 补挖，`t_s1prod.py`）**：sign core `0x1035b9f8c` 内 `bl` 目标统计 = hex32 `0x10358f024` ×4（`0x1035ba148/0x1035ba23c/0x1035bac7c/0x1035bad44`）、HMAC `0x1035ca544` ×5、take16 `0x1035b9df8` ×1；**base64 编码器 `0x10358f0d4` 在 sign core 内 0 个直接调用点** → s1 的 base64/外壳拼装**不在 sign core 内完成**。候选只剩两处：①TITiny 包装 `+signWithMethod:` `0x103591bc0` 在拿到 core 返回的头字典后补 s1/vd 项；②`0x10358f0d4` 函数体内的 `adrp 0x114725000; add #0x498; ldr x8; … blr x8` 间接派发表（`0x114725498`），即调用点是动态的，静态 xref 不可见。→ **下一步唯一判定实验**：hook `0x103591bc0` 返回点（x0=头字典）与 `0x10358f0d4` 入口，取 s1 raw 62B 的入参（56B pay + ctr），再对拍旧 `SHA256(P1||LE_u32(ctr)) → XVM` 候选链（D13b）。
- 关联计数器：现场 mua.c=333 与 s1.ctr=174 不是简单邻接（mua.c 每请求 +2 的独立计数器）；`vd.ctr` 与 `s1.ctr` 的关系**不是硬规则**：zero 窗口恰为 +1（register 36/37、profile 54/55、prb 104/105），但 probe5 反例为 register 5→10、profile 61→63、prb 107→108 → 两者是**独立递增计数器**，只在串行窗口下偶然接近；该观察已降为 B 级（§9 第 5 项同步）。

### 5.3 请求体 `d`/`vd` 现场结构（A 级，2026-11-07 零态样本）

| 端点 | `d` raw 长度 | 特征 | `vd` | 判读 |
|---|---|---|---|---|
| `POST /api/v1/register/ios` | **512 B**（零态）/ **592 B**（probe5） | AES 块倍数（16×32 / 16×37）、熵 7.61/7.77、头 `10dd6200…`/`1a7a6287…` | 62B，ctr=36（零态）/ 5（probe5） | 旧 `AES-128-CBC(PKCS7(zlib(env97)))` 模型**成立**（长度随 env 内容变，始终 16 倍数）；密钥链=PEER_PUB 未换（§5.1） |
| `POST /api/v1/profile/ios` | **5248 B**（零态）/ **5280 B**（probe5） | 16×328 / 16×330、熵 7.96、头 `f47427326a56df…`/`c998196e…` | 62B，ctr=54 / 61 | 同一加密器，明文更大（资料/env 扩展） |
| `POST /api/v1/prb/ios`（**真实 prb body**，来自 h2 明文） | **32 B** | 高熵 32B 值（zero `cc8334e0a3295bf10f7b267820bdb46b…`；probe5 `f27148b8085c0cbdef367d915eebb680…`） | 62B，ctr=86（zero）/ 80（probe5） | body 键 `a/d/e(device_id,sid,uid)/g/k/p/s/u/v/vd` + **额外键 `x="2"`**；`d` 每次上报为 32B nonce/摘要类随机值（两窗口不同）→ prb 是「probe 上报」，d 非 TLV、非密文块 |
| `POST /api/v1/dvf/{gch}/ios`（**注意：capture 里 tag=sign 的第 4 条 as.rnote 事件 url 标成 prb，payload 与 h2 dvf 请求体逐字节相同 → 实为 dvf**） | **92 B** | 非块倍数、熵 5.86；TLV=`u32 标志 + (u32 len + bytes)*`，含 32B **mua.k** + 48B 未知段 | 62B，ctr=104（zero）/ 107（probe5） | 零态序 `[1][0x30][48B][0x20][mua.k]`；probe5 序 `[0][0x20][mua.k][0x30][48B]`（顺序/首标志随上下文变）→ dvf 才会内嵌 mua.k，48B 段疑 X25519 公钥(32)+16B 随机/attest 材料 |
| `POST /api/v1/cfg/ios` | 无 `d` | body 为明文 JSON | — | 仅配置拉取 |

- 脚本：`../scripts/sig/verify_sig954.py --structure <capture>`（自动输出 d 长度/熵/TLV/vd/s1 ctr 与 `ctr_rule`）。
- `d` 加密实现点仍未静态闭合：`+securityEncrypt:`→`0x1035ca904` 是 **Swift protocol witness 动态派发**（`x3=[witness+0x10]; br x3`，静态不可达）→ 需 D18 hook 取明密文对。

> **端点归属校正（A 级，2026-11-07；依据 `../artifacts/asrnote_bodies_20261107.jsonl` 的 h2 明文逐字节比对）**：每个窗口 as.rnote.com 实发 **5 个请求**（cfg→register→profile→prb→dvf，h2 stream sid 1/3/5/7/9），但 `tag=sign` 事件只有 4 条；其中标注 `prb` 的那条 payload（608B）与 h2 **dvf** 请求体逐字节相同 → **sign 事件的 url 标注偏移一位：实际 4 条 = cfg/register/profile/dvf，真实 prb 无独立 sign 事件**。`register d` 长度：zero 512B / probe5 592B（均 16 倍数）；`profile d`：zero 5248B（h2 截断 6000 前的原始 sign payload 实测）/ probe5 5280B（h2 同样截断，sign payload 完整 7040 字符 b64 实测）——**profile d 长度以 sign payload 全量解码为准**。

---

## 6. 设备注册入口与 env 字段

### 6.1 注册/配置入口（A 级字符串 + 类方法）

tihalo SDK（VA 0x115cf5000 页，`../binary_analysis/str_tihalo.txt`）：
- `POST /api/v1/register/ios`（设备注册）、`/api/v1/cfg/ios`（配置）、`/api/v1/profile/ios`（资料）、`/api/v1/prb/ios`（预注册）
- **9.54 新增 dvf 族**：`/api/v1/dvf/gch/ios`、`/api/v1/dvf/vas/ios`、`/api/v1/dvf/vat/ios`、`/api/v1/dvf/vac/ios`（DeviceCheck/Attest 校验通道，见 §7）
- app_id 表：`ECFAAF02`（小红书主）、`2263C712`、`55D73002`、`3E9571E3`、`F98AF402`、`GANU7T2`、`4BFEF600`、`4488626C`
- 服务端状态码串：`402/405/406/407`（与发码/挑战档位对应，旧 9.45 错误码表可作参照）
- 其它注册入口：`/api/sns/v1/system_service/device/regist` + `deviceParamsJson`、`/api/push/system_service/device/regist/v3`（0x115d41fe0 簇）
- `XYSessionManager`（cls 0x1140f4278）：`-registerWithQuery:completion:` 0x10d7e0394、`-new_registerWithQuery:` 0x10d7e906c、`-loginWithQuery:` 0x10d7dc734、`-authority` 0x100259e38、`-fetchAuthoritySource:complete:` 0x1002499cc、`-fetchUserRiskStatusWithCompletion:` 0x10d7e1abc；`XYAuthFlowKit` 的 passkey 链路另在（`+passkeyRegisterFinishWithAttestationJson:entrance:` 0x1009505e4）。
- **动态事实（A 级）**：注册态前台 idle 100s **未发** register/system/activate（与旧 9.45.2 结论一致：注册态不发注册请求，注册只在首启/重装后发生）。→ 首启注册链路的现场抓取需"新装/清数据"场景，当前不主动制造。

#### 6.1.1 tihalo 请求引擎与各端点包装函数（9.54 新增定位，B/A 混合）

as.rnote.com 的 5 个端点不是独立实现，而是**共用一个通用请求引擎**，每个端点一个薄包装：

- **通用引擎 `0x10359e310`**（8 个调用者，全在 TITiny 静态库区 0x103595xxx–0x1035dxxxx）：
  调用形状 `x0=ctx?`、`x1=CFString 槽起点`（端点路径结构体）、`x2=body 结构体指针`、`w3=2`（请求类别，固定 2）、`x4=额外参数`、`x5=回调上下文 {续延函数, 描述符, ...}`。
- 端点包装与续延（全部 9.54 VA）：
  | 端点 | 请求包装 | 响应续延 | 说明 |
  |---|---|---|---|
  | `/api/v1/register/ios` | `0x1035b1d80`（frame 0x100；末尾 `bl 0x10359e310` @**0x1035b1f0c**） | `0x1035b20ec` | 见下 |
  | `/api/v1/cfg/ios` | body builder `0x1035b2638` → 发出 `0x1035b8fd4`，上层 `0x1035b9020` | — | 见 §6.2 |
  | `/api/v1/profile/ios` | 0x1035b3874 / 0x1035b3e6c（CFString 槽 xref 点） | — | 待反汇编 |
  | `/api/v1/prb/ios` | **`0x1035cc100`**（函数起点；`0x1035cc1c0` = 函数内 +0xc0；`bl 0x10359e310` @0x1035cc27c，续延 0x1035cc404） | 0x1035cc404 | 见下 |
  | `/api/v1/dvf/{gch,vas,vat,vac}/ios` | 0x103595854 / 0x10359c808 / 0x10359ec58（xref 点） | 待定 | 见 §7 |
- **CFString 地址口径（QA C3，全文档统一）**：端点/URL 一律用 **CFString 结构体起点**（register `0x111b944e0`、cfg `0x111b94560`、profile `0x111b94580`、prb `0x111b94ce0`、dvf/gch `0x111b94400`、`https://as.` `0x111b94240`）；结构布局 4×8B = {isa(fixup→___CFConstantStringClassReference), flags=0x7C8, cstr 指针, len}，**cstr 字段 = 结构体 + 0x10**（旧 STATIC/ANCHORS/ENDPOINT_MAP 若写 `0x111b944f0` 等则是 +0x10 的 cstr 字段，两者差 0x10，勿混用）。
- **register 包装 0x1035b1d80**：入参 (x0,x1,x2,x3) 先经 `0x10359cc74(sp, x2, x1, w3=1)` 组包、`0x1035b1fd4(x3,w1=0)`、`0x107cbc614(x3, 0x111b943e0)`（CFString 槽）、`0x1035993ac` 判开关；用 nlohmann json 写 `"r"` 键（`0x10324f134(json, keyptr)` + `0x10325697c` 赋值）；再以 x1=0x111b944e0（register CFString 结构起点）、w3=2 调引擎。
- **register 响应续延 0x1035b20ec（A/B，已更正）**：取 HTTP 状态码 `cmp #0xC8`（200）；非 200 → 错误回调；200 → `NSJSONSerialization`（`0x107cae3e8`）解包 → `0x103599bf4` → **取 `json["data"]`（key `"data"` @0x1162e8828）** → 二级键来自 32B 二进制常量 `0x114726170`（tag==3 即 string）→ `0x10325b3c4` 取值 → `0x1035b1b1c` → **`0x1035dc9fc`（double→int 毫秒换算：`0x107ce70b4` + fadd/fmul + fcvtzs）→ `stlr` 写全局 `0x114f0e000+0xdb0`**。→ **该槽是「服务端时间偏移」，不是 token/SID 材料（旧推测已证伪）**，与 `XYSSHandle +setTimeOffsetMillis:` 语义对应；`0x114726170` 疑为该时间字段的运行时解密键名（D25）。
- **prb 包装 0x1035cc100 区（A/B；0x1035cc1c0=函数内 +0xc0）**：`0x10359cc74(sp-0x30, x1, x2, w3=0)` → `0x1032708d4(..., w1=-1, w2=0x20, w3=0, w4=1)`（疑加密/序列化 wrapper）→ 以 descriptor `0x111b94ce0`（prb）调引擎，x4=0、x5 上下文 {0x1035cc404, 0x1113d4288}。**prb 的 body 原始字节由上层入参直接传入**（x1/x2 即 body 字节），→ `d` blob 不是本函数生成，需向调用者追。
- **JSON 层统一为 nlohmann::json**（C++）：`0x10324f134` = `json::operator[]`（x0=json,x1=key）、`0x10325697c` = 赋值、`0x1032517b4` = `~json`、`0x103258c34` = string 移动。→ **定位任意 body 键写入点的方法 = xref `0x10324f134` 并读 x1 指向的键串**（键名多为 "a"/"d"/"e"/"g"/"k"/"p"/"s"/"u"/"v"/"data"/"r" 等短 small-string，需按串 VA 解出）。

### 6.2 env 字段清单（9.54）

- **`/api/v1/cfg/ios` 现场 body（A 级，冷启动 105 条 sign 事件）**：
  `{"appid":"ECFAAF02","channel":"","did":"0000000093e64a2c5db3026092088615d4028fd3","ext":"1","g":"7f74b98f…b0a","kernel_os_version":"19H422","magic":-1881735837,"os":"ios","sdk_version":"2.2.42"}`
  → 与静态 builder `0x1035b2638` 的键序完全吻合（`channel/appid/os/did/ext/sdk_version/kernel_os_version/magic`）；**`channel`、`ext`、`magic` 为 9.54 新字段**（旧 9.45 cfg 无）；`magic` = 4B 随机 int（静态 `arc4random_buf(sp+0x5c,4)` 已证）；`did` 此处 = uniform id（40hex，非 UUID）；`g` = gid（56hex）。
- **静态字面量可见**（`tokens_9_54.txt` 甄别后）：`x106 x107 x109 x110 x111 x297`（tihalo dvf 区 VA 0x115cf5651–0x115cf57ac）；`x300 x321 x322 x331–x336`（Lua 区 VA 0x115cfa0a2–0x115cfa0ca）。
  - 甄别排除：`x0..x28` = Ragnarok 崩溃寄存器名（VA 0x1163b173e）；`x86` = CPU 类型名；`x264/x265` = 视频解码器名；`x931` = RSA padding 选项。
- **动态生成键名**：旧 97 字段（x24/x25/x35/x41/x47/x49/x73/x80/x92/x97 等）在 9.54 仍由 `@"x%ld"` / `%s.%s` 格式化生成（无静态字面量）→ 必须动态抓 key 名或 hook JSON 组装点。
- **TI env v2 新字段族**（`../binary_analysis/str_ti_env_new.txt`，VA 0x115cf6400–0x115cf6700）：
  - 设备/运营商：`isoCountryCode`、`carrierName`、`mobileCountryCode`、`simCardCount`、`urlSchemePlist`、`TIAccessoriesV2`（JSON `{"AccessoriesAttached":"0","numberAttachedAccessories":"0","nameAttachedAccessories":""}`）、`ti_wifi_cache_ssid|bssid|ts`、`TI_X300_HISTORY`
  - 无障碍/显示：`voiceOver reduceMotion boldText invertColors monoAudio guidedAccess accessBits enabledCount nativeSize nativeScale contentSizeCategory uiStyle uiSig`
  - 时区：`tz` + `America/`、`Asia/Tokyo`、`Asia/Seoul`、`Europe/London`
  - 一致性/文件系统：`localeSig consistencyFlags kbSigOrdered uniq top1 fsType sysver inode nlink sysverSig`
  - 传感器校准：`sensor{steady,sampleSec,accBias,gyroBias,magBias,gyro,nearZeroRatio,biasHash,magSuppressed}`、`kbTop1`、`kbUniq`、`riskScoreBase`、`steady_flag`、`bias_zero_like`、`bias_quasi_zero`
  - 容量池：`1T/512G/256G/128G`（旧 x24 池仅 32/128/256）
  - 文件：`/var/mobile/Library/Logs/AppleSupport/general.log`
- 9.54 中 **内嵌 Lua 5.4 证据引擎**（§7/§8）为 env 提供证据字段：`__ti_collect__`/`__ti_evidence__`/`TILuaEvidenceV1`/`blockSize`，绑定 Crypto 函数 `encode_public_key/decrypt/rsa_make_key/generate_key/aes_decrypt/base64_encode/decode/hex_encode` — 说明 9.54 把部分 env/证据采集逻辑搬进 Lua 脚本（脚本内容待解，见 §9）。

---

## 7. App Attest / DeviceCheck（A 符号 / B 数据流）

- 系统 API：`DCAppAttestService`、selector **`attestKey:clientDataHash:completionHandler:`**（methname VA 0x116b16287）、**`generateAssertion:clientDataHash:completionHandler:`**（VA 0x116c91b50）、`DCDevice`。
- tihalo 侧串（VA 0x115cf5000 页）：`tiny_app_attest_key_id`、`tiny_public_key_JF`、`verifyRequestHeader`、`sharedService`、`isSupported`、`3: NSError(domain=%@ code=%ld desc=%@ userInfo=%@)`、`0_timeout`、`0_BA`、`3_%ld`、`4_%ld`、`DVMP`。
- env 耦合：`x297`（9.54 新）与 `x106` 在字符串面紧邻（VA 0x115cf55e5 簇 `x297.x106`）；`x107` 在 0x115cf57ac；`x109/x110/x111` 在 0x115cf5651 区。→ 工作假设：**x297 = 9.54 新 attest/assertion 字段或 DeviceCheck 通道标记**，x106/x107 = keyId/attestation 结果（旧结论 x106=keyId、x105=attest 结果，9.54 需重验）。
- `/api/v1/dvf/{gch,vas,vat,vac}/ios` 4 端点 = 设备校验通道（DeviceCheck/Attest 上传与校验）。
- 旧 `app_attest.py`/`device_check.py` 的生成器结构可作参考（CBOR/COSE/authData 与 Apple P-256/HKDF/AES-GCM 壳），但**服务端是否过闸在 9.54 仍未知**（旧结论：本地自检过、服务端未过）→ 不重复盲目提交，先做字段级对照。

---

## 8. 身份材料（did / gid / sid / launch_id / oneid）与遥测

### 8.1 did（**两个不同物**：tihalo body did == uniform_id；XYOneID did 32hex）

**（a）tihalo/注册链的 `did` = uniform_id = mua.u（A 级，三窗口逐字节）**：
- probe5 cfg body `did=00000000b53ffcddfb0212512188680ce94705e7`，与同窗口 mua payload `u` **逐字节相同**；spawn 窗口 `did=u=0000000093e64a2c5db3026092088615d4028fd3`；second_plain 窗口同样成立。
- 取值路径：`u` 首启本地生成/注册后由 profile 响应 `data.u` 下发 → 写 UDS `ti.store.uniform_id` → 下一启 cfg body 的 `did` 即取该值（零态首启无 did，因为 UDS/keychain 抹除后尚未取得 u）。
- 旧 9.45.2 侧：`projects/xiaohongshu/capture/reg_chain_20260922_*.jsonl` 记录 `uniform_id = 0000000093e64a2c5db3026092088615d4028fd3`（与 9.54 spawn 完全同值，设备跨版本延续）；但旧 9.45.2 未取到 as.rnote.com cfg body 样本，**"9.45 的 did 字段也等于 u" 未直接取样（B）**；两版本都含 `/api/v1/register/ios` 字符串，语义大概率相同。

**（b）XYOneIDManager 的 did（32hex，另一体系）**：
`XYOneIDManager`（`../binary_analysis/str_oneid.txt`，VA 0x1164a6800–0x1164a7300）：
- 存储：`com.xywareinfo.cur.xyoneidentity.keychain.servicename`（当前）+ **9.54 新增** `com.xywareinfo.last.xyoneidentity.keychain.servicename`（上一份）；**MMKV 与 Keychain 双写**（`hit mmkv: %@`、`hit keychian: %@`（原文拼写）、`query_did_from_storage`、`insert_did_to_storage`）。
- 来源四分支（串）：`[XYOneIDManager] update did - from cache %@` / `... - from update interface %@ source %@ last did %@`（服务端）/ `... - from local: source=%@, generate=%@` + `generate_local_did` + **`LOCAL_GEN`** / **`LONG_LINK_SDK`**（长连接下发）。
- 开关：`com.xingin.XYOneIDManager`、`ios_oneid_did_enable`、`is_turn_on_did`、`ios_growth_refine_update_did_switch`。
- **9.54 现场值（A 级）**：`com.xywareinfo.cur.xyoneidentity.keychain.servicename` = `{source:1, create_time:<date>, did:"357aecdc8843fb092488e212eea6d41a"}` → 本机 did = 32hex，source=1（枚举语义待动态确认）。注意：**XYOneID did（32hex）≠ tihalo did/uniform_id（40hex）≠ device_id UUID（99985CD0-…）≠ uuid.keychain（0F516E41-…）≠ IDFV（2144B83C-…）**，五者互不相同，不可混用。

### 8.2 gid / sid / launch_id / u(install id)

- `gid`：动态样本 `x-mini-gid` = 56 hex（旧 UDS `ti.store.gid` 也是 56hex）；`TITiny +getGid`（0x103591e54）从全局 0x1135a000+0x458 读 → **非内嵌常量，从会话/存储取**；tihalo 键 `launch_count/first_launch_time/last_launch_time/local_id/uniform_id` 与 `com.xiaohongshu.tihalo` 存储。**现场值（A）**：gid=`7f74bb5449e25758212482398601bf4f54cf9f2847359f7f77c7f5a6`（=UDS ti.store.gid=body `g`=x-mini-gid=growthInfo `gid`），且 `com.tiny.info` 值为 `"8"+gid` → gid 是 tihalo 主设备标识、tiny 指纹是派生。**会话内轮换（A，probe5）**：cfg/register body `g=7f74bb16…679`，register 响应后同会话 profile/dvf body 立刻变 `g=7f74bc32a3705758212485ca8601bf4f54cfd748473599ec770b33b2` → 服务端重铸即生效（不限于重启）。
- `u`（mua 与 register body 的 `u`）：**现场值（A）** = UDS `ti.store.uniform_id` = `0000000093e64a2c5db3026092088615d4028fd3`（40hex，前 8 位 "00000000" + 32hex）→ 不是随机串，是 tihalo 首启生成/注册下发后持久化（来源③/②混合，待动态确认生成时刻）。
- 其它 UDS 身份材料（A）：`ti.store.local_id`=`d23d4ff58ee0241b509b0f3be96dc7c6`（32hex）；`launch_count`=110、`first_launch_time`=1788441586695、`last_launch_time`=1794050174387。→ **launch_id 的另一候选**：`local_id` 是 32hex 本地 id，与 `launch_id`（协议头）关系待动态比对。
- `sid`：9.54 由 shield v4 的 **SID+SSK 对**给出（§4），来源=服务端下发（③），生命周期绑定 SSK/设备；旧 `sid='session.'+ms` 的 xy-common-params 生成式需重验（可能仅客户端会话串，与 shield SID 不同物）。
- `launch_id`：9.54 未找到协议字段形态（"launch_id" 命中多为实验开关 `iOS_app_launch_idle_*`）→ 生产者需从 xy-common-params 组装点反查，或动态抓头值（C）。
- `oneid`：`com.xywareinfo.cur.xyoneidentity...` 与 did 同源（旧 404B `{source,create_time,did}`）。

### 8.3 keychain / UDS 现场快照（A 级，抹态实验 `capture/xhs954_wipe_20261107_1930c.jsonl`）

15 条 keychain（agrp 全 `6E5E8VY4L7.app.share`）与 184 条 UDS，可直接作为字段来源证据：

| 存储 | 服务/键 | 值（现场） | 映射字段 |
|---|---|---|---|
| KC | `com.xywareinfo.uuid.keychain.servicename` | 296B NSKeyedArchiver → `0F516E41-7999-4C7B-98FE-4965968D470F` | 设备 UUID 族（与 IDFV、shield kid 均不同） |
| KC | `com.tiny.info`（acct `com.tiny.info`） | `{com.xingin.discover:"87f74bb5449e25758212482398601bf4f54cf9f2847359f7f77c7f5a6"}`（前导 "8"+gid 56hex） | tiny 指纹 ← gid |
| KC | `com.xywareinfo.growthInfo.keychain.servicename` ×7 | `device_id`=99985CD0-…（ts 1788441600967.217）、`gid`=7f74bb54…（ts）、`ip`=fe80::…、`user_id`=6aa8007d0000000001004400、`idfa`=全 0、`idfv`=2144B83C-AF94-482A-BE04-145921A6FBC0 | 设备/账号标识 + 首次观测时间 |
| KC | `com.xinying.kysvc.tk`（pdmn ak） | `xy_sc_sh_tk_k`=36B "99985CD0-…"（shield kid）；`xy_sc_sh_tk`=96B（=currentToken 同值 `e23e9910…747d47`）；`xy_sc_sh_ssk`=44B b64（raw 32B `bbf5431e…`） | **shield legacy 三件套**；`xy_sc_sh_sid_ssk_v3` **未落盘**（与 storedSidSskPair=null 一致） |
| KC | `com.xywareinfo.cur.xyoneidentity.keychain.servicename` | 404B → `{source:1, create_time:<date>, did:"357aecdc8843fb092488e212eea6d41a"}` | **did 现场值**，source=1 |
| KC | `com.XYAuthFlowKit.recover.keychain.servicename` | 621B → `{userId:"6aa8007d…", name:<昵称>, avatarUrl:"https://sns-avatar-qc-ae.rednotecdn.com/…", refreshToken:"1790089477632745074681"}` | 账号恢复/refresh token（③下发） |
| KC | cls=key 1 条 | atag `com.tiny.keys.6a990d6c0000000013031000`、tkid `com.apple.setoken`、pdmn dk | **App Attest 密钥（SEP）** |
| UDS | `com.apple.DC.AppAttestAppUUID` | `3362E962-362D-4536-BF49-DB5A9846DC45` | App Attest 实例 ID |
| UDS | `com.tinysdk.store.tiny_app_attest_key_id` | 32B b64 `/9PAPXoOPeYs94TmQDxgvHySAtz9djrxZbBzpx4G/IY=` | x106 类 keyId 材料（→env，③/②混） |
| UDS | `ti.store.uniform_id` | `0000000093e64a2c5db3026092088615d4028fd3`（40hex） | **mua.u** / register body `u` |
| UDS | `ti.store.gid` | `7f74bb5449e25758212482398601bf4f54cf9f2847359f7f77c7f5a6` | **x-mini-gid** / body `g` |
| UDS | `ti.store.local_id` | `d23d4ff58ee0241b509b0f3be96dc7c6`（32hex） | tihalo 本地 id（mua「u」之外的安装 id 候选） |
| UDS | `ti.store.launch_count` / `first_launch_time` / `last_launch_time` | 110 / 1788441586695 / 1794050174387 | env x30/x46 类字段来源 |
| UDS | `ragnarok.com.user` | `{id:"6aa8007d0000000001004400", device:"99985CD0-…"}`；`ragnarok.com.userid`；`ragnarok.com.environment`="Production" | 账号/设备绑定 |
| UDS | `com.tinysdk.store.urlSchemePlist` | `["mqq","weixin","pddopen","wechat",…]` + ts | env `urlSchemePlist` 现成值 |
| UDS | `NowVersionHasLaunchedOnce` / `XYLastLaunchOSVersionKey` / `AppleLanguagesDidMigrate` | "9.54" / "15.8.8" / "19H422" | 版本/系统迁移标记 |

### 8.4 遥测（lng / apm）

- analytics emitter 主机（`../binary_analysis/str_lng_apm.txt`，VA 0x116356a00–0x116357200）：`t2.rnote.com`、`t2.redbascket.com`、`t2-test.xiaohongshu.com`、`lng.xiaohongshu.com`、`lng.redbascket.com`、`apm-native.xiaohongshu.com`、`apm-native.redbascket.com`、`t2-json.xiaohongshu.com`、`t2-json.redbascket.com`、`t3.redbascket.com`；头 `X-XHS-Emitter-Probe`。
- APM：`https://apm-native.rnote.com/api/collect`、`https://apm-native.xiaohongshu.com/api/collect`；`com.xiaohongshu.apmlite`、`com.xiaohongshu.overseaApmlite`、`ios_apm_lite_tracker_emitter_config`。
- DSN：`com.emitter.dsn`、`com.analysis.emitter.dsn`、`XYAnalysisEmitterDsn`；降级开关族 `ios_analytics_degrade_*`、`ios_analytics_emitter_cronet_wait_max_count`、`ios_analytics_emitter_fix_dsn_leaks_disable`、`ios_analytics_network_log`、`ios_tracker_network_monitor(_enable)`、`apm_lite_fe_json_data_format_switch`、`apm_lite_fe_add_request_param|batch`、`TraceLog-Track`、`{"type":"network_ip_info", "host":"%@", "IP":"%@"}`。
- 9.54 差异：旧 lng 分帧 magic `5f4cf2bb`、`trackertype`、`lng/api/collect` **全部 0 命中** → lng 协议很可能改为统一 `/api/collect`（5 命中）或换帧；**不能复用旧 forge_lng.py 的帧结构**，需动态抓取新报文再定。
- 动态事实（A 级）：前台 idle 抓包里 APM 走 **`t2.rnote.com` h2 明文（系统 libboringssl，SNI=t2.rnote.com，ALPN=h2）**，`CronetNetworkDelegator`/`CRNHTTPProtocolHandlerProxy` 在该窗口 idle 0 调用；Cronet 的 BoringSSL 静态链接在 discover 内不导出 → 明文层观察点是 **libboringssl.dylib 的 SSL_write/SSL_read** 或 C++ `URLRequest::Delegate`，后者需要 C++ 符号/类定位（§10 待办）。

---

## 9. 未解清单（字段级）

| # | 缺口 | 现状 | 下一步实验 |
|---|---|---|---|
| 1 | ~~4KB 加密页~~ **已解（A 级）** | dynamic-hook 已 dump 运行态明文 `../artifacts/xhs954_decrypted_page_0x38000.bin`（sha256 c850ab95…cd3c，entropy 6.35，600/600 指令可解；磁盘页 entropy 7.95 → fairplayd 运行时解密已证）。页内只有 4 个初始化/桥接小函数：AppDelegate -init 0x10003891c、XYAppDelegateURLRouteHandler -initWithContext: 0x100038990、XYSessionManager -user 0x100038d48 / -exp_user 0x100038e8c，**无独立算法逻辑** | 关闭；反汇编见 `../binary_analysis/dis_cryptpage.txt`（`scripts/sig/pag_disasm.py`） |
| 2 | 签名核心 `0x1035b9f8c` 平坦化 | 已定位、调用图已知；`br x8` 跳转表未还原 | 写跳转表还原器（表基 0x11472a000+0xf00/+0x1b00，负掩码常量已知）→ DOM 化 |
| 3 | `sig`/`nsig` 的 16B lane 材料来源 | 旧 GF 引擎 0/105（§3.6 失败矩阵）；12 类直接候选全 0 | D23 直接抓 32B 原始 lane；D24 判断 9.54 白盒表是否换代 |
| 4 | ~~`ROOT_KEY` / `derive_keys` 标签~~ **已解（A 级）** | D16 现场值证明：ROOT_KEY=旧 29e2…c60f 未换代、标签 `EPOC/NONC/TOKN` 与旧完全一致；nsig 尾段 `HMAC(nk,P2)[16:32]` 103/105 命中；时间源必须取 `mua.m`（day=mua.m//86400000） | 关闭（仅 lane 见 §9-3） |
| 5 | `s1` 生产点 | **外壳已证（62B，ctr=174；零态 ctr 1..105 严格 +1）**；pay56 算法与生产函数未定位；**`vd.ctr+1==s1.ctr` 仅零态窗口成立，probe5 反例 5/10、61/63、107/108 → 两者独立递增（B）** | hook 0x1035b9f8c 出口与 base64 编码器 0x10358f0d4 入参对拍（输入应为 `SHA256(P1‖LE_u32(ctr))`） |
| 6 | `d` 字段 AES 实现 | X25519 密钥材料 A 级；AES 调用点未定 | hook 0x1035ca904（+securityEncrypt:）与 d 字段生成点，入参/输出对拍 |
| 7 | SSK 两阶段时序/存储细节 | 类+串 A 级，**现场：legacy SSK 模式**（pair=null）；v4 触发条件未知 | hook createRequest/acceptResponse/decryptSsk + `+setToken:`/`+setSsk:` 入参长度与调用者（判 token 是 B 端下发还是本地派生） |
| 8 | `x297` 语义 | 新字段、attest 区 | 动态抓 env JSON 键值（x297/x106/x107/x109/x110/x111） |
| 9 | env 97 字段键名 | 9.54 无静态字面量（动态 `@"x%ld"`） | hook env JSON 组装点（tihalo 0x10359bxxx–0x1035bxxxx）或抓 register body |
| 10 | TITiny Lua 脚本内容 | Lua 5.4 静态链接、`__ti_collect__` 协议已知；脚本/密文未解 | dump VA 0x115cf9800–0x115cfa200（base64 大串）并解码；找 luaL_loadfile 调用点 |
| 11 | lng 新帧格式 | 旧 magic/trackertype 0命中 | 动态抓 `/api/collect` 请求体（t2/lng 域）→ 重新分帧 |
| 12 | Cronet 明文层观察点 | BoringSSL 静态链接不导出 | 定位 C++ `URLRequest::Delegate`/`CRN*` 类（Swift/C++ 符号）或 hook libboringssl SSL_write |
| 13 | `launch_id` 生产者 | 未定位 | 从 xy-common-params 组装点（0x103a6913c 等）反查 + 动态抓头值 |
| 14 | register/profile 响应 `json["data"]` 的键集与落地字段 | 解析函数 0x1035b20ec 已定位：取 `"data"` → 二级键 0x114726170 → 值为 ms 字符串 → `0x1035dc9fc`(double→int) → **写全局 0x114f0e000+0xdb0 = 时间偏移（非 token，已更正）** | hook 0x1035b20ec 入口打印 status/NSData，出口打印 `json["data"]` 键集；重点找 u/g 等其它键是否另有落地 |
| 15 | **真实 prb body**（h2 层）与 `d` 生成 | A 级：prb body 536B、`d`=32B 高熵（两窗口不同）；body 含额外键 `x="2"`、`e.uid`；capture 无 prb 独立 sign 事件 | hook prb 包装 0x1035cc100/引擎 0x10359e310（descriptor 0x111b94ce0）取 body 原始字节与调用者 |
| 16 | dvf 四端点 body 与语义 | **A 级：dvf/gch body 608B（h2）、`d`=92B TLV 内嵌 mua.k**；dvf/vas/vat/vac 尚待反汇编（xref 0x10359f73c/0x10359fd6c/0x1035b198c） | 反汇编三处引用函数 + hook 引擎按 descriptor dump body |
| 17 | 96B currentToken 的铸发主体 | keychain 现场 96B 存于 `xy_sc_sh_tk`；`+setToken:`/`+setSsk:` imp 已知；谁调用未解 | hook `+setToken:`(0x10006ea7c)/`+setSsk:`(0x10006ea94) 的调用栈与入参来源（网络回调 vs 本地白盒） |
| 18 | register `d` 明文内容（512B 密文 ↔ env 97 键集） | 长度/熵/块对齐已证（§5.3）；加密器为 Swift witness 派发（静态不可达） | D18/D20 取明密文对 → 解出 env JSON，与旧 97 字段逐键 diff |
| 19 | **dvf `d` 的 48B 段语义**（`u32 标志 + (u32 len+bytes)*`；含 32B mua.k + 48B） | 结构 A 级（h2 明文，dvf body 608B）；48B 段疑 X25519 公钥(32)+16B 随机/DeviceCheck 材料 | hook dvf 包装（引擎 descriptor 0x111b94400 / 调用点 0x10359c828 等）取 d 构造入参；与 attest keyId/mua.k 对拍 |
| 20 | cfg 响应 `data`（10.4KB 加密 blob）解密 | 熵 7.98、无 zlib/gzip 头；消费点未定位 | D26 抓明文或定位解密函数（cfg 响应续延/状态机 0x10359e820 路径） |
| 21 | **prb `d` = 32B 高熵值语义**（每次上报变化） | A 级：zero `cc8334e0…`、probe5 `f27148b8…`，32B 非块倍数、非 TLV | hook prb body 构造点（h2 层已取得真实 body，含额外键 `x="2"`）；与请求点/会话材料对拍 |

---

## 10. 动态侧可验证清单（假设 → 观察点 → 期望）

| # | 假设 | 观察点 | 期望/判据 |
|---|---|---|---|
| D1 | `+signWithMethod:url:payload:` 一次调用产出全部 x-mini-* 头 | hook imp 0x103591bc0，打印入参(method,url,payload)与返回 NSDictionary 全键值 | 返回字典含 sig/nsig/s1/mua/gid 的键 → 一锤定音（同时拿到 s1/mua 来源） |
| D2 | 同 URL/同 payload 两次调用：sig/nsig 变化只由 ts/nonce 驱动 | 连续 2 次调用（同参数），对比 5 个头 | 值全变；ts 差 ≈ 调用间隔；mua.c 差 2 |
| D3 | mua 明文可由 5 个头以外参数复算 | hook 核心 0x1035b9f8c 或 hex 0x10358f024 / HMAC 0x1035ca544 的入参缓冲 | 取到 P1/P2 原文（method/path/query/body-hash/mua_full）→ 与旧 xhs_sign.py 对拍 |
| D4 | s1 由 signWithMethod 或 shield 链产出 | 同时 hook `XYSSHandle +reqAuthorityWithHeaders:…` 与 TITiny 签名 | 哪一侧返回 56B/84B 的 blob → 定位生产者 |
| D5 | shield SID/SSK 两阶段 | hook `XYSSAccountSskClient +createRequestWithError:`、`+acceptResponseAndStoreWithClientPublicKeyBase64:encryptedSskBase64:completion:`、`XYSSX25519KeyExchange +decryptSskWithPrivateKey:encryptedSsk:error:` | 拿到 clientPublicKeyBase64、encryptedSskBase64 长度/编码、sid 字符串、SSK 是否 32B |
| D6 | `Xy-Ter-Str` 由 `+reqAuthorityWithHeaders:request:bodyData:` 产 | hook imp 0x10006eacc（类方法）/ 0x1000d03d0（实例），打印入参 headers/request/bodyData 与返回 | 返回串 = 请求头 Xy-Ter-Str；入参 headers 键集 = 参与签名的头 |
| D7 | env 97 字段键名/值池 9.54 已变（x297/新字段族） | hook tihalo env JSON 序列化点或 register body（首启场景）；或读 `+TinyDeviceChallenge` 返回 | 拿到 9.54 实际键名清单（含 x297/x300/x321/x322/x331–x336） |
| D8 | did 来源枚举 | hook `XYOneIDManager update_did` 分支 / 读 keychain `cur`/`last` + MMKV | 拿到 source 值（LOCAL_GEN / LONG_LINK_SDK / update interface）与 did 值 |
| D9 | ~~4KB 加密页~~ **已完成** | 动态侧已 dump 明文（`artifacts/xhs954_decrypted_page_0x38000.bin`） | 页内无算法逻辑，仅初始化桥接 → 关闭 |
| D10 | Cronet 明文层 | hook `libboringssl.dylib` SSL_write/SSL_read；或 hook C++ `URLRequest::Delegate` 类 | 拿到 QUIC/h2 明文请求（x-mini 头实值、xy-common-params 实值） |
| D11 | 96B currentToken 是 B 端铸发还是本地由 SSK 派生 | hook `XYSSHandle +setToken:`（0x10006ea7c）与 `+setSsk:`（0x10006ea94）/`+setup:build:key:`（0x10006eaa8）的入参长度与调用栈；继续 hook `+reqAuthorityWithHeaders:request:bodyData:`（0x10006eacc）返回值 | setToken 入参=96B；若其调用者来自网络回调（406/响应头解析）→ B 端铸发；若来自本地白盒（0x1035ca904 等）→ ①纯算 |
| D12 | `storedSidSskPair=null` → v4 仅在特定条件触发 | hook `XYSSAccountSskClient +createRequestWithError:`（0x101b2221c）是否被调用；hook `+hasStoredSsk`/`+storedSidSskPair` 读取点 | 冷启动/登录/换区哪个场景触发 createRequest；触发时抓 clientPublicKeyBase64（32B x25519 公钥 b64 44 字符） |
| D13 | s1.ctr 单调步进与 vd.ctr 关系 | 连续 2–3 个请求抓 s1，解码 ctr；同时抓 body.vd | s1.ctr 递增步长（+1 还是 +N）；旧规律 vd.ctr+1==s1.ctr 是否仍成立 |
| D14 | mua.c 与 s1.ctr 的独立计数关系 | 连续请求记 mua.c（现 333）与 s1 ctr（现 174） | 两者差值是否恒定 → 各自计数器来源 |
| **D15** | **~~签名用 URL 规范化~~ → 已关闭（A）** | 结论：query 以**原始百分号编码串原样参与**；此前 2 条"失配"是 capture 把 url 截断在 1200 字符所致（非规范化）。复核：跳过 `len(url)>=1200` 后四窗口 410/410 全命中（§3.5(7)） | — | 已解，无需再抓 |
| **D16** | **nsig 后半的 key 派生已变**（新） | hook 自研 HMAC `0x1035ca544` 入口：dump key 缓冲（64B，ipad/opad 块）与 msg 指针/长度；同时 hook 0x1035ca06c（init）/0x1035cd684（update） | 得到 nk 与 P2 原像 → 直接判定 ROOT_KEY 是否换代、P2 真实布局；≥3 条请求复算 nsig[32:64] 一致 |
| **D17** | **mua 尾密文随请求重建**（新，§3.5(4)） | 同一启动内连续抓 `x-mini-mua` 第二段长度/内容；hook sign core 0x1035b9f8c 出口或 PEER_PUB 消费点 0x1035cab4c 之后的数据 | 明确 555/598/619 三种长度对应什么请求差异（env 内容 vs 压缩差异） |
| **D18** | **所有 as.rnote.com 请求都过同一引擎 0x10359e310**（新，A 级静态） | hook 0x10359e310 入口：打印 x1（CFString 槽起点，实时换算回字符串）、x2（body 结构体指针→dump）、w3、x4、x5（含续延函数指针）；在 x5 上下文里同时读续延地址 | 各端点 (register/cfg/profile/prb/dvf) 的 body 明文与 x1 端点串一一对应；得到 register/prb body 全键值（含 `d` blob、`e.device_id`、`e.sid`）→ 直接闭合 §9-14/§9-15 的输入侧 |
| **D19** | **register 响应写全局会话槽**（新，A/B 静态 0x1035b20ec） | hook 0x1035b20ec：入参处打印 NSData→JSON 全文；在 `stlr` 写 0x114f0e000+0xdb0 前后读该全局（长度/内容） | 得到 `json["data"]` 键集（候选 token/kid/sid/ssk）+ 落地值；与 keychain（xy_sc_sh_tk/tk_k/ssk）同源关系即可判定 |
| **D20** | **d blob = `+securityEncrypt:` 输出**（新，B 级静态，witness 派发） | hook `+[TITiny securityEncrypt:]` imp 0x103591eb8：打印入参 NSData/NSString（疑似 env JSON）与返回 NSData/NSString | 拿到明密文对 → 若明文=env JSON（含 x297 等）且密文=register body `d`，则 d 生产方式闭合；同时确认 AES 实现属哪个 witness |
| **D21** | **prb body 的 d 由调用者预生成**（新，A/B 静态 0x1035cc100） | hook prb 包装 0x1035cc100 入口（x1/x2 = body 字节）与引擎调用点 0x1035cc27c 前 | 抓 prb body 原文 `{"a":..,"d":..,"e":{..}}`，回溯调用者（xref 0x1035cc100）定位 d 与 e 的构造点 |
| **D22** | **S4 站点（key=tk，msg=nonce+cipher，长度随窗口变化）的用途**（新，A/B 静态） | hook `0x1035baadc`，dump key(32B)/msg(实际长度)/out(32B) | 若 out 参与 mua 尾密文或 s1 → 用途定为 mua/s1 材料；若与前 16B lane 相关 → 与 D23 合并 |
| **D22b** | **S5 语义裁决（QA C5，未闭合）** | hook `0x1035bbaf0`（S5），dump key(32B)/msg(2857B 级)/**out(32B)**；与同请求 `nsig[32:64]`、mua 第二段、s1 pay56 逐字节比对 | out 命中 nsig 尾段 → S5=nsig 站点；命中 mua/s1 材料 → 改判；都不同 → S5 产出另作他用 |
| **D23** | **lane 32B 原始字节可现场抓取**（新，最高优先） | hook `0x1035b9f8c` 内 hex 编码器 `0x10358f024` 的调用（入参 32B）或 sign core 返回结构；同时 hook 0x1035b9df8(取前 16B) | 直接得到 sig/nsig 前 16B 原始 lane → 与 12 类候选材料对拍；若命中某候选则 lane 可纯算，否则需还原 9.54 白盒表 |
| **D24** | **9.54 白盒表是否换代**（新，B 级） | hook 白盒密钥装载 `0x103607844` 输出 / 读 X26 4096B 状态首 16B；或 hook `lane16_from_x26` 等价点 | 与旧 9.38 表/`lane16_from_x26` 对拍：一致 → 表未换代（lane 失败因材料布局）；不一致 → 表换代，走 SMC/表还原 |
| **D25** | **register 响应二级键 0x114726170 是运行时解密字段名**（新，B 级） | hook 0x1035b20ec 在 0x1035b22d4 处（operator[] 调用前）读运行时 `0x114726170+slide` 的 32B | 若为可读 ASCII → 得到 register 响应真实字段名（候选 token/kid/sid）；若仍高熵 → 需继续找解密点（构造函数写 0x114726170） |
| **D26** | **cfg 响应 data 加密 blob 的解密键/算法**（新，A 级观察） | 抓 cfg 响应 `data`（b64→10.4KB、熵 7.98、无压缩头）与本地消费点；hook cfg 响应续延（0x10359e820 状态机路径） | 得到明文配置 JSON → 若含开关/域名/时间偏移字段，可解释 §5.3 的 magic/校验；同时验证是否用 SSK/X25519 派生的会话密钥 |

---

## 11. 产物与复跑

| 产物 | 说明 |
|---|---|
| `../binary_analysis/classes_9_54.txt` | 38,764 类（`objc.py`） |
| `../binary_analysis/imports_9_54.txt` | 4,667 个 __stubs → 符号名（`imports.py dump`） |
| `../binary_analysis/tokens_9_54.txt` | __cstring/__ustring 全 token（`tokens.py`） |
| `../binary_analysis/anchor_hits_9_54.txt`、`cmp_945_954_anchors.md` | 锚点命中/9.45.2 对比（`scan_anchors.py`、`cmp_945_954.py`） |
| `../binary_analysis/dis_titiny.txt` / `dis_signcore.txt` / `dis_xyxx.txt` | TITiny 方法 / 签名核心 / XYSS thunk 反汇编 |
| `../binary_analysis/dis_cryptpage.txt` | 4KB 加密页运行态明文反汇编（900 行；`scripts/sig/pag_disasm.py`，输入 `../artifacts/xhs954_decrypted_page_0x38000.bin`） |
| `../binary_analysis/str_*.txt` | shield v4 / tihalo / OneID / lng-apm / TI env / Lua / b64 blob 字符串簇 |
| `scripts/sig/x54.py` | VA↔文件偏移、段表、mmap 读取 |
| `scripts/sig/xref.py` | numpy 向量化 ADRP+ADD/LDR/ADR xref + capstone 反汇编 |
| `scripts/sig/objc.py` | ObjC class/method/IMP 解析（chained fixups 解码；`methods` 同时打印实例方法 `-` 与类方法 `+`，`sels` 覆盖两类） |
| `scripts/sig/imports.py` | __stubs→符号名；`ann` 反汇编注 import |
| `scripts/sig/stubcallers.py` | 全 __text B/BL → stub 调用点直方图（numpy；可解析 veneer 表） |
| `scripts/sig/callmap.py` | 区间调用图直方图 |
| `scripts/sig/verify_sig954.py` | **离线对拍器 CLI**：`--check`（逐 capture 统计 P1/sig 尾段、nsig 尾段 HMAC(nk,P2)、s1/vd 存在性，打印失配事件）、`--structure`（d/vd/s1 结构与 `vd.ctr+1==s1.ctr` 校验、prb TLV 探测）、`--export-d`（导出解码后 d blob）；只读 capture |
| `scripts/sig/t_lane_matrix.py` | **lane 失败矩阵**：旧 GF 引擎 + 12 类直接候选材料在 105 条现场事件上的命中统计 → `../binary_analysis/lane_matrix_9_54.md` |
| `scripts/sig/t_nsig.py` | nsig 密钥派生验证（ROOT_KEY/EPOC/NONC/TOKN + P2 六形态搜索；D16 现场值对拍；§3.5(3) 由它产出） |
| `scripts/sig/dis_dvf.py`、`find_callers.py`、`dvf_funcs.py` | dvf 引用函数反汇编 / BL 调用者扫描 / 8 个引擎调用点函数窗口反汇编 |
| `scripts/sig/routes.py` | `__DATA_CONST` CFString 常量表扫描（7.4 万项；**不是路由表**，见 §2.3-6）→ `../binary_analysis/routes_9_54.txt` |
| `scripts/sig/pag_disasm.py` | 加密页（dumped 明文）反汇编：VA=0x100038000+页内 offset |
| `scripts/sig/dumpstr.py`、`tokens.py`、`scan_anchors.py`、`cmp_945_954.py` | 字符串/锚点工具 |

复跑示例（工作目录任意）：
```powershell
.\.venv\Scripts\python.exe projects\xiaohongshu_9_54\scripts\sig\objc.py methods TITiny
.\.venv\Scripts\python.exe projects\xiaohongshu_9_54\scripts\sig\objc.py methods XYSSAccountSskClient
.\.venv\Scripts\python.exe projects\xiaohongshu_9_54\scripts\sig\imports.py ann 0x103591bc0 40
.\.venv\Scripts\python.exe projects\xiaohongshu_9_54\scripts\sig\stubcallers.py CC_
```

> 维护：本文所有地址为 9.54 文件内 VA（基址 0x100000000）。任何地址用于设备 hook 时必须换算 runtime = moduleBase + (VA - 0x100000000)，并先核 moduleBase。
