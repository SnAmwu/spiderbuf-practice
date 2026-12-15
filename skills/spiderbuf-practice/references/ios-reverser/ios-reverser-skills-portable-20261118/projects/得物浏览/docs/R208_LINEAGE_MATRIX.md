# R208 得物 iOS 6.1.5.510「设备注册 → 风控 → 签名 → 白盒」材料全谱系离线汇总

- 日期：2026-10-18（Asia/Shanghai）
- 手段边界：**纯离线只读**。未联网、未连设备、未运行任何会发请求的脚本、未修改 `pure_client/` 代码或既有报告。本文只新建本文件。
- 路径约定：除特别标注 `artifacts/...`、`docs/...`、`CURRENT_DEVELOPMENT_HANDOFF.md`、根 `CLAUDE.md` 外，所有路径相对 `projects/得物浏览/`。行号指向本次实际读取到的行。
- 证据纪律：文档里的"通过/已闭合/已还原"**不作为证据**。每一行"已闭合"必须能落到 `artifacts/` 下的原始 blob、JSONL、固定向量表，或 `pure_client/` 里可对拍的实现常量；只有 Markdown 叙述的写"仅文档"。

## 0. 证据分级定义（本文唯一口径）

| 代号 | 含义 | 可接受证据形态 |
|---|---|---|
| **L1** | 真机原始材料 ↔ 实现逐字节/逐字段一致 | `artifacts/*/capture_*/...` 原始 body/JSONL/事件日志 + 实现常量或 vector 表 |
| **L1-结构** | 真机侧只有结构/长度/生命周期证据，公式本身未逐字节对拍 | 运行期观察日志（长度、前缀形态、跨冷启动稳定性、位置集合） |
| **L2** | 纯客户端线上即时语义（HTTP/code/计数），**无**真机逐字节向量 | 运行记录 JSON + 服务端回包 code/计数 |
| **仅文档** | 只有 MD 叙述或二次转述，本地无原始文件可复核 | 无（本文只用来标注"不可当证据"） |
| **未知** | 无任何生成证据，只有候选猜测 | 无 |

判官三层（沿用 `docs/PROJECT_REVIEW_20261018.md:49-56`）：L1 固定向量、L2 线上即时、L3 次日留存。**L1/L2 充分 ≠ L3 成立**。

---

## 1. 材料谱系矩阵（31 行）

列说明：**生产者**用 Skill 的 ①②③ 分类（①客户端计算／②设备或安装态／③服务端下发／派生）。"派生"表示由已列字段经确定性变换得到，本身不是独立材料。

### 1.1 矩阵主表

| # | 字段/材料 | 生产者 | 生成公式或位置 | 存储与生命周期 | 消费者（请求/头/字段） | 证据等级 + 原始证据路径:行 | 缺口 |
|---|---|---|---|---|---|---|---|
| 1 | `device_uuid`／线上 `fcuuid`（`UUID`+32hex） | ② 安装态（PC 侧由 seed 派生） | 原生=首装由 App 生成并持久化；PC=`"UUID"+_uuid(seed,"device_uuid").hex`，`pure_client/device_profile.py:332-334` | 安装级；PC 存 `artifacts/identities/<uuid>.json` 全生命周期；重装换新 | 头 `fcuuid`、`client/init?uuid`（签名后换成 duid）、`/o.b`、`/call.diud/iaid/idv?`、`/r.idv/iaid`、遥测 `device_uuid` | **L1**：`artifacts/r145_observer_diagnostics/R145_PROTOCOL_REPORT.json:873`（fcuuid）+ `:851-881`（头集合）；JWT 内 `uuid` 与之一致 `artifacts/r171_pure_pc_registration/r171_registration.json:250-255` | 原生侧"首装生成即持久化"这一步只有 R142/R150 运行期观察；无 Keychain/容器原始读取证据（见 §3.2） |
| 2 | IDFV／`idv`（遥测 anonymous_id） | ② 设备态 | 原生=IDFV；PC=`_uuid_upper(seed,"idv")`，`device_profile.py:337-338`（R150 文档称其 = IDFV，属二次陈述） | 安装级（PC：随 seed 固定） | `/call.idv/idv2/oidv`、`/r.idv`、`/sa` 的 `anonymous_id`；`pure_client/post_client.py:79` | **仅文档**（"iOS profile 的 IDFV 与 fcuuid"，`artifacts/r195_ios_page_telemetry/R195_ANALYSIS_REPORT.md:70`）；数值本身见 L1 头集合 `R145_PROTOCOL_REPORT.json:851-881`（但未证其为系统 IDFV） | **未证原生 IDFV 取值来源**（`identifierForVendor` 调用点、卸载重装是否变化均无原始证据） |
| 3 | `duid`（96 hex） | 派生（①） | AES-128-ECB(`1caa95fd37965d114f842804b2d6fa5e`, PKCS7(`device_uuid`)) → hex，`pure_client/ios_duid.py:9,12-20` | 计算值，不单独持久化；随 fcuuid 重算 | `trend-detail`/回复列表/页面接口 query 的 `duid`（替换签名字典里的 `uuid`），`pure_client/du_client.py:460-467` | **L1**：R150 真机同轮 `fcuuid→edk/duid` 逐字节，`artifacts/r150_skc_frida/R150_DEVICE_CONSTELLATION.md:36-41`；线上 query 值 `R145_PROTOCOL_REPORT.json:90-92` | 原生入口 RVA 与 key 掩码（r77/r78/r79）本地只有实现与 dylib，**没有固定向量表落盘**；key 常量仅 `ios_duid.py:9` 一处 |
| 4 | `edk`（头） | 派生（①） | 每字节 XOR 0x08 后的 `ascii("uuid="+device_uuid)` hex，`pure_client/ios_edk.py:6-8` | 计算值 | 请求头 `edk`（detail/read/页面/Sanwa 全链），`du_client.py:205` | **L1**：R150 真机逐字节 `R150_DEVICE_CONSTELLATION.md:36-41`；线上头值 `R145_PROTOCOL_REPORT.json:857`（detail）与 `:892`（read） | 无（公式 trivial，且两点独立一致） |
| 5 | `adi`（32B b64url，头） | ② 运行态（半数派生前缀）+ 逐请求 | PC=`adi_session_prefix(16B, runtime)` + `SHA256(runtime_seed+标签+ts)[:16]`，`device_profile.py:423-424,449-454` | 请求级；前 16B 运行期稳定，后 16B 逐请求轮换 | 头 `adi`（**非 Sanwa 专属**：r148 的 plain 版 related-rec 与 R145 的 plain detail 都带 adi）；同时是 key16 的 szski 来源 | **L1**（生命周期）：`R150_DEVICE_CONSTELLATION.md:154-155`「前 16 解码字节 runtime-stable，末 16 逐请求轮换」；真机 `adi` 值 `R145_PROTOCOL_REPORT.json:865`、`r148_protocol_report.json:189,255,572` | 原生 32B 的生成算法本身（拼接方式/哈希）无逐字节向量；只有"前 16B=szski"与生命周期 |
| 6 | `szski`（16B，标准 Base64 24 字符） | 派生 | `base64(adi 解码前 16 字节)`，`pure_client/ios_sanwa_key.py:14-26` | 进程级；随冷启动轮换（每个 process 稳定） | 不进线上；喂 key16 | **L1**：R194 固定向量 `adi uBQdiW…OQE=` → `szski uBQdiWBbYLH/lKlRcXF3Zg==`，`pure_client/test_ios_sanwa_key.py:31-34`；4 个进程级样本 `artifacts/r194_native_sanwa_key/R194_PROGRESS.md:70-80` | 无（与 #5 同一缺口的下游，公式已对拍） |
| 7 | `ltk`（52 字符 base64url） | ① 客户端计算 | 前置：`base62(session_hex,11)+base62(epoch,7)+base62(md5(model+epoch)[16:],11)+base62(uuid,22)=51`；再 `transform_preimage`（RVA 0x930c6c0：base=26 累加、反转、9 位混）+ 尾字符，`pure_client/ios_ltk_transform.py:14-31,45-60` | 请求级；5 分钟窗口校验，`pure_client/visitor_materials.py:13,33-38` | 头 `ltk`（detail/read 独有变化、Sanwa 全链） | **L1**：4 组 native 向量 `pure_client/test_ios_ltk_transform.py:7-24`；3 组 material 向量 `:40-50`（真机 r107/r109 trace，原始日志 `artifacts/r149_skc_lineage/capture_01/r107_ltk_fulltrace.log`、`r106_ltk_preimage.log`）；线上值 `R145_PROTOCOL_REPORT.json:874,906` | `session_hex`（16 hex）的原生来源只到"同一 runtime 稳定、冷启动轮换"（`R150_ORI_SKC_LIFECYCLE.md:24-37`），未证其与 `oriSkc` 输入是同一变量 |
| 8 | `dhw`（52 hex = 26B） | ①/② 混合 | PC：4 个固定 nibble（位置 8/12/19/25 = `0/0/0/6`）+ 7 个运行期 nibble（位置 37/42/43/45/48/50/51）+ 其余随机，`visitor_materials.py:61-70` | 请求级；7 个 nibble 运行期内稳定、重载后轮换 | 头 `dhw`+`dhwapp=dewu`（detail/read 值变化） | **L1-结构**：7 nibble 生命周期 `R150_DEVICE_CONSTELLATION.md:152-153`；线上值 `R145_PROTOCOL_REPORT.json:878,909` | **41 个 nibble 无生成证据**，PC 侧用密码学随机填充=只保形状；无原生公式 |
| 9 | `oriSkc`（18 hex） | ① 客户端计算 | `payload=MD5(input UTF-8)[16:]`；`checksum=alphabet[sum(value(c))%16]`；`"4"+payload+checksum`（RVA 0x9311490），`pure_client/r150_skc.py:12-17` | 进程级；输入分两态：StoneSync 空→16 hex 运行期 fallback；有 SK→92 字节 SK | 不直接上送；喂 `skc1`（也会进 ltk 前置） | **L1**：6 组 native 向量 `artifacts/r150_skc_frida/R150_ORI_SKC_LIFECYCLE.md:46-53`；同轮 `SK→oriSkc→skc1` 链 `:55-63` | 无 |
| 10 | `skc1`（21 字符，普通头） | ① 客户端计算 | `build_skc(ori_skc, runtime_start_ms)`：base62 组合（MD5(ts_base62) 首字符参与）+ 8 轮加减 + 两次 `out[j]=(key+Σprefix)`（key=5,10）+ 校验位 + 固定 `4`，`r150_skc.py:38-83` | 安装级持久 + 运行级重生：重载时若已存 `SK` 则用 SK 重建（`identity_state.py:260-267`），否则用 fallback | 头 `skc`（`sks=0,idw2` 普通链）；也是 skc36 的 skc1 输入 | **L1**：6 组 native 向量（3 组后生成对照）`R150_ORDINARY_SKC.md:51-66`；持久化/轮换 `R150_ORDINARY_SKC.md:85-87`、`R150_ORI_SKC_LIFECYCLE.md:65-71` | 无 |
| 11 | `skc36`（36 字符，Sanwa 头） | ① 客户端计算 | 33 字符 preimage=`skc1(21)+base62(counter).rjust(3)+base62(ts_ms)(7)+"10"`；逐位 `i%random_1==0 ? -random_2 : +random_2 (mod62)`；尾 `alphabet[random_1]+alphabet[random_2]+"4"`；`pure_client/ios_sanwa_skc.py:31-74` | 每 Sanwa 请求重算；counter 进程生命周期（`ios_sanwa_skc.py:92-104`） | 头 `skc`（Sanwa 链 `sks=1,idwx`），`du_client.py:255-279` | **L1**：`arc4random()%10+1` / `%36+1` 归约 + 23/23 逐字节 `artifacts/r188_ios_sanwa_skc36/R188_PROGRESS.md:30-47,49-70`（原始 `capture_01/03/04/events_*.jsonl`，哈希 `:78-83`） | 随机源在 PC 用 `secrets.SystemRandom().randint` 替代 arc4random（`ios_sanwa_skc.py:89,96-97`）：分布等价、不复现具体位；无其他缺口 |
| 12 | `key16`（16 字节，信封尾 key） | ① 客户端计算 | `material=ASCII(szski[12:16]) + BYTE(min(counter,255)) + calendar3B + ASCII(szski[0:4])`（`calendar[0]=0xF0\|month`、`[1]=(day<<3)\|(hour>>2)`、`[2]=((hour&3)<<6)\|minute`，UTC+8）；`r=minute%6`，`key16=material+[m[r+2],m[r+4],m[r+3],m[r+1]]`；`pure_client/ios_sanwa_key.py:40-70` | 每请求重算；counter 进程级递增并饱和 0xFF | `<data=>` 信封尾 16B + IDEA 密钥 | **L1**：R190 3 组 + R142 2 组固定向量 `artifacts/r194_native_sanwa_key/R194_PROGRESS.md:52-68`、`pure_client/test_ios_sanwa_key.py:16-43`；日历绑定 `:56-67` | 无 |
| 13 | `data=` 信封（整包） | ① 客户端计算 | 明文 8B PKCS7 → 偶块 IDEA-ECB、奇块 XOR `key[:8]` → `PREFIX32 + "." + b64(metadata) + "." + ciphertext + key16`，全包 base64url；metadata 固定 `param/version/platform/ec`；`pure_client/ios_detail_envelope.py:97-137,188-225` | 每请求全新 metadata UUID + 新 key16 | detail/回复列表/Sanwa read POST：`?data=`、`data=` 表单、`{"data":...}` | **L1**：R142 detail+reply 固定向量逐字节重建 `artifacts/r142_ios_page_diff/R142_PAGE_CHAIN_EVIDENCE.json:6-24`（含 prefix/metadata UUID/key/ciphertext 长度/padding）；R189 结论 `R189_PROGRESS.md:11-29` | 见 §2.3：信封"是否使用"的路由条件已闭合，但**前缀材料来源**与 `/cad` 的 YEJ 族密钥链是两条不同链（R172 已证伪混用） |
| 14 | `SK`（92 字符，头/`/r.sk`） | ③ 服务端下发 | `/call` 回包字段 `k` = base64url(SK 明文)；实现 `server_materials.py:161-176` 解码 | 身份级；随身份 JSON 持久（`identity_headers.SK`） | 头 `SK`、`/call.stone`、`/r.sk`、`dsn.sk` | **L1**（映射）：真机 `/r.sk` 长 92 `R145_PROTOCOL_REPORT.json:978-997`；`k`→SK 的 base64 关系见 `artifacts/identities/UUIDe8f9a27a2d771ae2f0b2ca0280816e23.json:92,111`（同值）；L2 注册链 `r171_registration.json:256-268` | 无（属下发值）；注意 `dsn.sk` 在注册早期用 PC 自造 `bootstrap_sk`（`birth_client.py:229-233`），与真机"首装即已有 92 字节 sk"的时序差异见 §5.6 |
| 15 | `stoken` **家族 A**（`03`+32+32，65B，87 字符） | ② 安装态+运行态（结构 L1；填充公式未证） | 原生：`03`+32B 稳定区+32B 运行区（三次冷启动 0..32 相同、33..64 轮换）；PC：`b"\x03"+seed稳定32B+runtime32B`，`pure_client/device_profile.py:439-447` | 身份级 + 运行期旋转（`identity_state.py:260-269`、`session.py` 重载路径） | 头 `stoken`（示例：r148 里 **Sanwa envelope 版** trend-detail）；PC 全链统一用它 | **L1**：`artifacts/r148_target_request_trace/capture_01/r148_protocol_report.json:188,254`（同身份 `fcuuid=UUID5987feb9…`，envelope 请求头）；`artifacts/frida/capture_dewu_reg/http_dump.txt:270`（09-28 feed 头）；结构/生命周期 `R150_DEVICE_CONSTELLATION.md:56-65`（L1-结构） | 32B+32B 填充算法无 RVA/hook 证据（PC 用域分隔 SHA 造形）；**与家族 B 的分配规则未闭合**（§5.12） |
| 16 | `stoken` **家族 B**（`05 00`…，67B，90 字符） | ③ 服务端下发（`/call` 回包） | `/call` 回包 `stoken`；同值亦作 `/r.stoken`、`dsn.ltoken`，`pure_client/birth_client.py:424-429,490-540` | DAV 请求级；每次 `/call` 更新 | `/clean`、`/o`、`/n`、`/r` 明文与 `dsn.ltoken`；**同时出现在业务普通请求头**（R145 detail、r148 related-rec） | **L1**：`R145_PROTOCOL_REPORT.json:862`（真机 detail 头 90 字符，解码头 `05 00`）；`r148_protocol_report.json:571`（related-rec 头）；`artifacts/identities/UUIDe8f9a27a2d771ae2f0b2ca0280816e23.json:112`（`server_materials.values.stoken`） | 无（下发值）；但 **PC 默认链把业务头统一写成家族 A**（`birth_client.py:552`、`registration.py:77`），与 R145/r148 真机业务头的家族 B 不一致（§5.12） |
| 17 | `shumeiid`＝`smid`（62 字符） | ①/② 派生 | 原生：`yyyyMMddHHmmss`(UTC+8) + 48 hex；PC 同式，`device_profile.py:353-357`；`/call` 回包 `sm` 可**覆盖**（`identity_state.py:174-189,260-269`） | 安装级；PC 持久在 profile+`identity_headers.shumeiid` | query `shumeiid`（detail/read/页面）、`/call.smid/bssm`、`/sa.shumei_id` | **L1-结构**：前缀=本地 UTC+8、`app_install_ts` 对照 `R150_DEVICE_CONSTELLATION.md:95-107`；线上值 62 字符 `R145_PROTOCOL_REPORT.json:863,896` | 48 hex 的算法未证（PC 用 seed 派生）；`/call.sm` 覆盖后与 `profile.smid` 的等价性只在 PC 侧成立 |
| 18 | `sm`（`/call` 回包 → `bssm`/shumeiid 回填） | ③ 服务端下发 | `server_materials.r_field("bssm")=values["sm"]`，`server_materials.py:176-177` | 身份级 | `/call.bssm`、`/r.bssm`、头 `shumeiid` 的后备 | **L1**：真机 `/r.bssm` 长 62 `R145_PROTOCOL_REPORT.json:991`；PC 取值路径 `server_materials.py:176-177` | 原生是否真的把 `sm` 回填头部 `shumeiid`（而不是两值恒等）**未证**：真机头 `shumeiid`=62 与 `/r.bssm`=62 只证明等长同格式 |
| 19 | `sks`（头，`0,idw2` / `1,idwx`） | ① 客户端选择 | 普通链 `0,idw2`；Sanwa 链 `1,idwx`；常量 `du_client.py:87-88`，选择 `du_client.py:266-279` | 每请求 | 头 `sks`（与 skc 21/36 严格配对） | **L1**：R150 真机 21/36 分流 `R150_PROGRESS.md:21-30`；R188 表 `R188_PROGRESS.md:53-58`「pre 0,idw2；post 1,idwx」 | 无 |
| 20 | `et`（176 字符 challenge） | ③ 服务端下发 | `/call` 回包 `s.achl`，`server_materials.py:178-182` | 单次注册内有效 | `/r(att)` 的 `et`；`clientDataHash=SHA256(et ASCII)` | **L1**：真机 `et` 长 176 `R145_PROTOCOL_REPORT.json:1066`；R173 长度+SHA256 + 用于真机 attest `artifacts/r173_pc_profile_real_attestation/result.json:54-57` | 有效期/一次性未测（不猜 TTL） |
| 21 | `dct`/`dcdt` | ② 设备硬件（DeviceCheck） | `DCDevice.generateTokenWithCompletionHandler:` → 2321B opaque → **仅**标准 Base64 → `/r.dcdt`（3096 字符）；`server_materials.py:107-124` | 单次注册报告；无持久化定义 | `/r(dct)` 的 `dcdt` | **L1**：真机 `dcdt` 长 3096 `R145_PROTOCOL_REPORT.json:1004-1039`；token 2321B→Base64 逐字节 `artifacts/r150_skc_frida/R150_DEVICECHECK_APPATTEST_DEPENDENCY.md:61-74`；原始取证 `artifacts/r51_birth_live/dcdt_lineage_findings.md` | PC 只能 `PurePcAttestationProvider` 造结构（`ios_attestation_provider.py:167-305`，`source="pure-pc:seed-derived-protocol-candidate"`），**伪造链不可服务端验证**；R173 真机材料只是一次性 oracle |
| 22 | `att`＝`ext`+`keyId`（+`et`） | ② 设备硬件（App Attest） | `generateKey`→44 字符 keyId；`attestKey(clientDataHash)`→CBOR `fmt=apple-appattest` 对象；长度真机 5381/7176 | 单次注册报告 | `/r(att)` 的 `ext`/`keyId`/`et` | **L1**：真机 `ext` 长 7176、`keyId` 长 44 `R145_PROTOCOL_REPORT.json:1061-1083`；真机实生成 5381B + 结构自检 `r173…/result.json:58-82` | Apple 证书链不可离线铸造；PC 侧本地 CA（`ios_attestation_provider.py:187-261`）仅结构等价 |
| 23 | JWT（`X-Auth-Token`） | ③ 服务端下发 | `client/init`（或 `getVisitorUserId`）响应头/JSON；claims：`iss/sub/uuid`=自身 UUID、`userId`、`isGuest`、`iat`、`exp` | 身份级；PC 存 `identity_headers["X-Auth-Token"]` | 全部业务请求头 `X-Auth-Token: Bearer …` | **L1**：真机头 `R145_PROTOCOL_REPORT.json:866`（detail）与 `:898`（read）；claims 结构 `artifacts/identities/UUIDe8f9a27a2d771ae2f0b2ca0280816e23.json:75`；PC 新身份签发 `r171_registration.json:250-255` | 签名算法/密钥在服务端，客户端只持票；过期行为与刷新接口未证（PC 侧仅 `session.py`/`birth_client.py:649-656` 取票） |
| 24 | `session`：运行期 `sid`（36 字符 UUID 大写） | ② 运行态 | 原生=每次冷启动新运行期 ID；PC=`_uuid_upper(runtime_seed,"sid")`，`device_profile.py:340-342` | 运行级；`begin_new_runtime()` 轮换（`identity_state.py:260-262`） | `/call.sid`、`/r.sid`、遥测 `launch_id`；`post_client.py:82` | **L1-结构**：`/r.sid` 长 36 且与 runtime 关联 `R145_PROTOCOL_REPORT.json:988`；遥测 lifecycle `R195_ANALYSIS_REPORT.md:70-71` | 原生 `sid` 的生成算法（是否 UUID v4、是否与 `fcuuid+runtime_start_ms` 组合）仅文档式描述，无逐字节向量 |
| 25 | `session`：`ltoken`（90 字符） | ③ 服务端下发 | `/call` 回包 `stoken` 即 `/r.ltoken` 来源，`birth_client.py:424-428`；真机 `dsn.ltoken` 每次 `/r` 轮换 | DAV 请求级 | `dsn.ltoken`、`/r.ltoken`、`/call.ltoken` | **L1**：`/r.ltoken` 长 90 `R145_PROTOCOL_REPORT.json:990`；真机 "ltoken 每次 /r 轮换" 仅文档 `artifacts/frida/capture_dewu_reg/REPORT.md:51,83` + R150 | `/r` 的 4 发语义（R142 说"至少 4 个语义不同 `/r`"、N1 实捕 4 发）与 ltoken 每次轮换的对应关系未逐发对拍 |
| 26 | `session`：`dw_edge_er_cookie` | ③ 服务端下发（边缘网关注入） | 首请求后下发，后续自动携带（tls-client cookie jar） | 连接/边缘会话级；真机观察"首次请求后下发" | Cookie 头（`cold2` 等 `app.dewu.com` 请求） | **L1**：`artifacts/frida/capture_dewu_reg/http_dump.txt:202,226`（原始 `Cookie: dw_edge_er_cookie=8d04d8a1-…`）+ 归因 `capture_dewu_reg/REPORT.md:40,84` | PC 侧未把 cookie 纳入字段谱系（`ios_transport.py` 用 tls-client 自带 jar）；cookie 是否参与风控未证 |
| 27 | `hk`（`/call` dsn 参数，64hex） | ① 客户端计算/② 设备态 | PC=`_hex(seed,"hk",26)`，`device_profile.py:431-432`；仅 `/call` 带（`birth_client.py:244-245`） | 安装级 | `dsn.hk`（仅 `/call`） | **L1-结构**：N1 明文实捕 dsn 含 `hk=<64hex>&sbep=2&po=19H422&bid=…` `artifacts/r205_7plus_repack/N1_ANALYSIS.md:19,27-28` | `hk` 语义（"硬件/指纹哈希"是早期推测 `capture_dewu_reg/REPORT.md:58`）**未证**；PC 用 seed 造形 |
| 28 | 环境声明字段（`mode`/`emu`/`isRoot`/`isProxy`/`ipvx`/`token`/`webua`/`dhwapp`） | ① 常量 + ② 画像是非 | `mode=0,emu=0,isRoot=0`、`isProxy` 由网络画像、`ipvx`=出口 IP、`token`=APP_TOKEN 常量、`webua`=UA；`du_client.py:187-214`、`device_profile.py:277-299` | 请求级 | 头（detail/read/页面）与 query 同名参数 | **L1**（存在与取值）：`R145_PROTOCOL_REPORT.json:851-881`；**L2**（`ipvx`=真实出口）：`R206_ANALYSIS.md:33-36` + `r145` `ipvx` 空/有值差异 `R145_PROTOCOL_REPORT.json:867,899` | `token`（`JLIjsd…`）是 App 内常量还是随包版本更新，无版本对比证据；`isProxy=0` 与真实代理出口并存是否符合原生未知（见 §3.6/§5.7） |
| 29 | `/n` 明文设备画像（15 字段 JSON） | ① 客户端计算 | 明文顺序固定（`N_FIELD_ORDER`，`device_profile.py:51-55,481-505`），再 AES-128-ECB(`YOxYrVaBzJrhg3or`) + PKCS7 → base64url，`r49_dav_bodies.py:20-27` | 每请求 | `/n` POST body | **L1-结构**：wire 600B 与真机一致 `R164_AUDIT.md:29-31`；AES 常量在 `r49_dav_bodies.py:22` | `/n` 明文的**15 个值**只与真机做长度级对照（R164），无逐字节对拍（R164 `:57` 明确"仍要做字段值级对拍"） |
| 30 | `/call` 回包 `cd`/`cdi`/`cdu`/`adk` | ③ 服务端下发（用途未知） | 原样收下，`server_materials.py:23-24`（`cd`/`cdi`/`cdu` 不在 `ROTATING_MATERIAL_KEYS`）；`r171_registration.json:256-268` | 身份级（随身份 JSON 持久） | **当前无消费者**（`birth_client.py` 只消费 `k/stoken/sm/s.achl`） | **未知**：值存在有 L1 依据（`artifacts/identities/UUIDe8f9…json:114-117`），但**生成/消费关系全无** | **最大语义空洞之一**：大体积 `cd`/`cdi`（数十 KB）+ `cdu` 下载 URL + `adk` 未解释；是否与 `/cad`/DeviceCheck/后续上报相关未证 |
| 31 | `/sa` 遥测批次（crc+gzip+data_list） | ① 客户端计算 | `crc = ios 32位有符号 hashCode(base64 串)`（非 CRC32）、gzip mtime=0/OS byte=19、`_track_id` 32 位随机、`_event_trace_id_` UUID、`_session_increment_id_` 单调；`pure_client/ios_page_telemetry.py`（模块 1.3 万行级） | 每批次（进入/滚动/退出） | `/sa` POST body（`crc=…&gzip=1&data_list=…`） | **L1**：3 组原生 body 逐字节往返 `R195_ANALYSIS_REPORT.md:51-79`；生命周期修正 + 3 组生成侧向量 `R198_ANALYSIS_REPORT.md:9-30`（`native_semantic_vectors.json`） | 同 `R198` 自述边界：推荐卡 `community_content_click` 未接入（因果顺序问题）、`time_offset_ms` 无服务端时间来源、评论项曝光依赖未来映射 |

### 1.2 需要单独说明的几处"看起来闭合、其实分层"的地方

1. **`fcuuid` 与 `device_uuid` 是同一物**：头部只出现 `fcuuid`（`R145_PROTOCOL_REPORT.json:873`）；`duid` 是签名字典里的 `uuid` 被 interceptor 换成 AES 结果（`du_client.py:460-467`）。真机 read 上报两层 body 正好展示这一替换：第一层 field_order 含 `uuid`（`R145_PROTOCOL_REPORT.json:726`），第二层同位置变成 `duid`（`:756`）。同一槽位的两次替换，不是两个独立材料。
2. **两个 `stoken` 家族真实并存，且 PC 只实现了其中一个**：族 A `03`+32B+32B（65B/87 字符）与族 B `05 00`…（67B/90 字符）。同一 build 的真机原始头里：`r148` 的 Sanwa envelope trend-detail 用**族 A**（`r148_protocol_report.json:188,254`），同一文件的 related-rec 用**族 B**（`:571`）；`R145` 的 ordinary trend-detail 用**族 B**（`R145_PROTOCOL_REPORT.json:862`）；09-28 feed 用**族 A**（`http_dump.txt:270`）。PC 的 `birth_client._identity_headers` 一律填族 A 的 bootstrap 值（`birth_client.py:552`）+ `registration.py:77` setdefault。→ 两族都真实、分配规则未闭合；"业务头 = 族 A、DAV 头 = 族 B"这一 R150 表述（`R150_DEVICE_CONSTELLATION.md:67-74`）被 R145/r148 的业务请求族 B 头反证。
3. **`shumeiid` vs `smid` vs `sm`**：PC 侧三者是三个来源（profile 计算 / 持久快照 / `/call` 回包），代码里以 `smid_value` 优先（`device_profile.py:353-355`），并在 `identity_state.py:174-189` 兼容旧身份用 `identity_headers.shumeiid` 回填。原生是否也是这样回填，**无原始证据**。
4. **`adi` 的双重身份**：它既是请求头，又是 key16 的种子（前 16B）。这意味着"每请求轮换的 adi 后半段"不影响 key16，只有运行期稳定的前半段进 key。此点由 `ios_sanwa_key.szski_from_adi`（`:14-26`）与 R194 向量共同固定。
5. **`key16` 的 counter 与 `skc36` 的 counter 不是同一个计数器**：前者随 key 生成递增（`ios_sanwa_key.py:89-97`），后者是 Sanwa 请求计数器（`ios_sanwa_skc.py:92-97`）；R194 `:98-100` 明确"按 ADI 前缀隔离"。二者数值落在同一请求里但无整数关系证据。

---

## 2. 白盒 / 加密谱系专节

标记口径：**已闭合**=有真机/原生固定向量逐字节对拍且有可复核路径；**部分闭合**=算法/结构已对拍但某一环节（随机源、密钥来源、未跑路径）缺证；**未闭合**=只有候选或只有形状。

### 2.1 Sanwa `key16`（`+[DuStoneOptions getNewLocalTimestamp]` → `DUApp+0x92e3070`）

| 环节 | 状态 | 证据 / 原始向量 |
|---|---|---|
| 包装函数与命名误导（名字像时间戳，实为密钥 wrapper） | 已闭合 | `R194_PROGRESS.md:12-14`；实现注释 `pure_client/ios_sanwa_key.py:40-45` |
| `szski` = `base64(adi 前 16B 解码)` | 已闭合 | 固定对 `uBQdiWBbYLH_lKlRcXF3Zjl4nRTDQ-HukFWAy6NboQE=`→`uBQdiWBbYLH/lKlRcXF3Zg==`，`test_ios_sanwa_key.py:31-34`；R142 双请求复现 `R194_PROGRESS.md:45-48` |
| counter 递增 + 饱和 255 | 已闭合 | 3 组 counter 12/13/14 向量 `R194_PROGRESS.md:54-60`；饱和测试 `test_ios_sanwa_key.py:45-54` |
| 日历 3 字节打包（`0xF0\|month` / `(day<<3)\|(hour>>2)` / `((hour&3)<<6)\|minute`） | 已闭合 | 同上 3 组向量；时区固定 UTC+8 `test_ios_sanwa_key.py:56-67` |
| `minute % 6` 置换（取 material 的 4 字节并按 `+2,+4,+3,+1` 重排） | 已闭合 | 同上；`ios_sanwa_key.py:62-69` |
| 进程级生命周期（跨冷启动轮换、进程内稳定） | 已闭合（L1-结构） | 4 个进程样本 `R194_PROGRESS.md:70-80` |
| **未闭合**：`adi` 前 16B 的原生生成算法 | **未闭合** | 只有生命周期证据（`R150_DEVICE_CONSTELLATION.md:154-155`），无 RVA/固定向量 |

### 2.2 Sanwa `skc36`（`DUApp+0x922494c → 0x925cae4 → 0x925d49c`）

| 环节 | 状态 | 证据 / 原始向量 |
|---|---|---|
| 输入集合（skc1 + 进程请求 counter + ts_ms + 两个随机归约） | 已闭合 | `artifacts/r188_ios_sanwa_skc36/R188_PROGRESS.md:5-9,16-28` |
| 33 字符 preimage 拼接（含固定 `"10"` 完整性标记） | 已闭合 | `R188_PROGRESS.md:33-43` |
| `random_1=arc4random()%10+1`、`random_2=arc4random()%36+1` | 已闭合（归约公式）/ 部分闭合（随机源实现） | `R188_PROGRESS.md:45-47`；PC 用 `secrets.SystemRandom()`（`ios_sanwa_skc.py:89`），分布等价、不复现位 |
| 逐位加减 + 尾部 `alphabet[r1]+alphabet[r2]+"4"` | 已闭合 | 23/23 逐字节 `R188_PROGRESS.md:65-74` |
| 57→36 父变换（`0x925cae4` 去 skc1 interleave） | 已闭合 | 同上；实现 `r150_skc.py`+`ios_sanwa_skc.py` 组合 |
| 头落位（GET `0x925dca4` / POST `0x925f768` 第二参数） | 已闭合 | `R188_PROGRESS.md:11-14`；R150 静态 `R150_PROGRESS.md:114-127` |
| 与普通 21 字符链的**路由**选择 | 已闭合 | 五来源约束 `pure_client/ios_route_context.py:100-113`；R188 表 `:53-58` |

### 2.3 `data=` 请求信封（IDEA-ECB + 隔块 XOR + MD5 前缀）

| 环节 | 状态 | 证据 / 原始向量 |
|---|---|---|
| 帧结构 `PREFIX32.b64(metadata).ciphertext.key16` + 8B 对齐 | 已闭合 | R142 `R142_PAGE_CHAIN_REPORT.md:38-44`；解析器 `ios_detail_envelope.py:140-185` |
| metadata 字段与顺序（`param/version/platform/ec`，分隔 `\x1e`/`\x1f`） | 已闭合 | `ios_detail_envelope.py:77-84`；`r168_cad_vectors.json:18-24`（/cad 同族 metadata） |
| 隔块密码：偶块 IDEA-ECB、奇块 XOR `key[:8]` | 已闭合 | R142 两向量逐字节 `R142_PAGE_CHAIN_EVIDENCE.json:6-24`；`ios_detail_envelope.py:119-137` |
| PREFIX32 = `MD5(cipher+key16+interleave(MD5(uuid),reverse(uuid16)))` | 已闭合（公式）/ 部分闭合（原生入口） | `ios_detail_envelope.py:97-116`；R189 复述 `R189_PROGRESS.md:20-26`；R142 报告当时写"prefix/key 生成入口未闭合"（`R142_PAGE_CHAIN_REPORT.md:96`），后被 R189/R194 补齐 |
| 请求密钥 = key16（同 §2.1） | 已闭合 | R194 5 组向量（`R194_PROGRESS.md:52-68`） |
| 响应侧：`data=` 两种形态（32B 头 + IDEA 派生 / Sanwa tail IDEA+XOR） | 已闭合 | `pure_client/ios_response.py:25-31,48-69,101-112,137-154`；向量 `pure_client/testdata/ios_response_vectors.json:2-4` |
| **未闭合**：R142/R189 时代实现里响应头掩码与派生表存在**两份不同的 32 字节常量**（`ios_response.py:29-31` 的 `_DERIVATION_BYTES` = `b69bb2af…` vs `r48_envelope_tables.json:4` 的 `salt32` = `b69aacb4…`），两处路径注释不同（响应头 vs /call 信封） | **未闭合（一致性）** | `ios_response.py:25-31`、`pure_client/r48_envelope_tables.json:4`；本次未找到二者同源/同表的原始说明 |

### 2.4 `/call` 自研分组密码（`DUApp+0x922…` 族，PC 侧 `r48_call_cipher.py`）

| 环节 | 状态 | 证据 / 原始向量 |
|---|---|---|
| 压缩：`zlib.compress(plain, 6)` | 已闭合 | `r48_call_builder.py:53`；`artifacts/r48_call_observe/r48_findings.md:9`（1910B 压缩 ↔ 3218B 解压） |
| 材料：`MD5(uuid) XOR MD5(seed)` + 逆序 uuid 交错 32B | 已闭合 | `r48_envelope_parts.py:7-16`；`r48_findings.md:10-11` |
| 18 个 `arc4random` 抽取：前 2 个扰动 UUID 包头，后 16 个取低 8 位成 IV | 已闭合 | `r48_envelope_parts.py:18-21,37-47`；`r48_findings.md:8,12,43` |
| IV 19 字节编码（`(255-IV)^xor16`、bit3 掩码、Gray、负和） | 已闭合 | `r48_envelope_parts.py:24-30`；`r48_findings.md:13` |
| 密钥预处理（置位奇偶分支：Gray^salt / 盐补码位逆序^v） | 已闭合 | `r48_call_cipher.py:16-21`；`r48_findings.md:14` |
| 核心：AES-256 的 14 轮结构 + 私有 256B S-box + CBC/PKCS7 | 已闭合 | `r48_call_cipher.py:28-72`；S-box/盐 SHA256 `r48_findings.md:73-74` |
| 包头摘要 `upper_hex(MD5(cipher+material32))` 与 36 字母 modified UUID | 已闭合 | `r48_envelope_parts.py:33-34,37-47` |
| 中间包整包 2007B 逐字节 | 已闭合 | `artifacts/r48_call_observe/20261004_204143/offline_verification.json:1-86`（12 组变长输入 key/IV/cipher 全 match） |
| 外层 wire（metadata AES-128-ECB `E2JFCF5MGFucsyYI`、8 位 ASCII 长度按总长偏移插入、urlsafe b64） | 已闭合 | `r48_call_wire.py:10-33`；4 组完整 body 重建 `r48_findings.md:20-29` |
| **未闭合**：`count != 0` 的计数前置处理 | **未闭合** | 代码显式拒绝（`r48_call_builder.py:45-46`、`r48_envelope_parts.py:55-57`） |
| **未闭合**：压缩输入 < 16 字节的短布局 | **未闭合** | `r48_call_builder.py:54-55`、`r48_envelope_parts.py:54-55` |
| **未闭合**：v15/v16/v17 三窗只有 header-recovered（弱）验证 | **部分闭合** | `r48_findings.md:28-29` 自述 |

### 2.5 `/cad` Unicorn 编码器（`DUApp+0x924edc8`）

| 环节 | 状态 | 证据 / 原始向量 |
|---|---|---|
| 定位与调用形态（`swgetDuswYEJswInfos:type:` 内层；上层 `szsanwaDealWithPostRequest:…postEnType:`） | 已闭合 | `artifacts/r171_pure_pc_registration/R171_REPORT.md:24-26` |
| 请求体外形 `{"data": b64u(32HEX . 96B-metadata-b64 . 高熵密文)}` | 已闭合 | `R171_REPORT.md:22-23`；12 向量表 `artifacts/r168_cad_vectors.json:1-206`（wire 963/1231、decoded 714/914） |
| 尾段构成：密文 / 密文+16B key 两种解读 | **未闭合（长度算术歧义）** | r167 抽取脚本把尾 16B 记作 `tail_key`（`archive/pure_client_history/r167_cad_vectors.py:62`，产物 `artifacts/r168_cad_vectors.json:26` 等）；但 `artifacts/R172_DEVICE_BRIDGE_CAD_REPORT.md:36` 明确"编码器输出 tail 长度等于输入长度；旧的**额外追加 16B key** 解释已被长度矩阵推翻"。584B 输入与 568B+16B 在长度上不可区分（714−130=584=73×8） |
| 编码器**可执行**（Unicorn 跑真机 Mach-O 无网络/无设备依赖） | 已闭合（工程） | `pure_client/ios_cad_encoder.py:40-78`；依赖 `artifacts/unpack/DUApp.decrypted`（`r168_yej_oracle`） |
| 内部 8 字节分组密码 = **非教科书 IDEA**（栈上 16B 滑窗对碰 IDEA 零命中） | 已闭合（证伪） | `artifacts/r172_cad_wall/R172_REPORT.md:12-18`；中间产物 `pure_client/r172_cipher72.bin`、`r172_stack_hex.txt` |
| rx 孪生函数（`0x924fae8`/`0x922879c`）不能解 `/cad` 族 | 已闭合（证伪） | `R172_REPORT.md:18-20` |
| 编码器完全确定性（无 arc4random/time 导入；imports 仅 malloc/memcpy/memset/strlen/sprintf） | 已闭合 | `R171_REPORT.md:27-30` |
| 明文 schema 的**首装模式**（584B / 24 字段 / 尾部 PKCS7 `06×6` / 含 `bty=caid` 与 `stoken`） | 已闭合（真机首装明文实捕） | `artifacts/R172_DEVICE_BRIDGE_CAD_REPORT.md:42-43` |
| 同名 784B 模式与 584B 模式的服务器语义差异（784B→`success` 弱语义，584B→`2success` 严格） | 已闭合（判官修正） | `R172_DEVICE_BRIDGE_CAD_REPORT.md:24-28,34-35` |
| 服务端判读矩阵（真体重放 200 `2success`；任一段变异 400 `11001`；自产体 400 `11002`；无 sks 或 `0,idw2` → 200 `failed`） | 已闭合（服务端语义） | `R171_REPORT.md:34-45`；真机 `/cad` 200 记录 `r173…/result.json:22-26` |
| **未闭合**：分组密码的纯 Python 端口 | **未闭合** | `ios_cad_encoder.py:21-23` 自述"未来若替换为纯 Python 端口，wire 契约不变"；当前只能 Unicorn |
| **未闭合**：11002 的内容层 schema（568/768B 明文） | **未闭合** | `R172_REPORT.md:34-39` 定性为"二进制设备证明结构"；三条候选路径未裁决 |
| **未闭合**：与 `data=` 信封共用 key16 假设 | **已证伪** | R172 `:15-17`（IDEA 对碰零命中）；`R189_PROGRESS.md:53-56` SUPERSEDED 标注 |

### 2.6 白盒专节小结

- **已闭合**：key16 全环节（除 adi 前缀生成）、skc36 算法与路由、`data=` 信封三件套（IDEA/XOR/前缀）、`/call` 中间包+wire（count=0 且 ≥16B 路径）、`/cad` 信封外形+首装明文模式+服务端三态判读。
- **部分闭合**：key16 的 adi 前缀、skc36 的随机源实现、`/call` 历史三窗验证、响应头派生表与 `/call` 盐表的同源关系、`/cad` 尾段 16B 归属（"key 尾" vs "密文尾"，见 §2.5 第二行）。
- **未闭合**：`/cad` 内部分组密码与内容 schema、`/call` 非零 count、`/call` 短输入布局、`/cad` 明文 schema 的 784B 变体生成规则。

---

## 3. 设备注册与风控依赖专节

判定词表（严格按证据，不用"影响/可能"）：**已证必要**（缺该项服务端语义即失败且单变量可复现）、**已证参与**（真机确有该调用/上报，但缺它时下游仍成功）、**未证**（无区分实验）、**已证不必要**（缺它时目标下游仍成功且有原始记录）。

| # | 依赖项 | 判定 | 证据 | 缺口 / 反证 |
|---|---|---|---|---|
| 3.1 | **DeviceCheck / App Attest** | ① 对"即时注册+即时 +1"**已证不必要**；② 对"原生注册链完整性"**已证参与**；③ 对 L3 留存**未证** | 已证参与：真机 `/r(dct)`(dcdt 3096) + `/r(att)`(et 176/ext 7176/keyId 44) `R145_PROTOCOL_REPORT.json:999-1084`；真机实签发 2321B/5381B 且 `/cad` 200 `2success` `r173…/result.json:22-82`。已证不必要：保留的纯 PC 身份在**没有** dct/att 的情况下拿到匹配 JWT + 一次 read POST + 精确 +1 `artifacts/r150_skc_frida/R150_DELAYED_CONSISTENCY_EXPERIMENT.md:16-29` 与 `R150_DEVICECHECK_APPATTEST_DEPENDENCY.md:101-117`；R171 用合成 dct/att 也拿到新 JWT `r171_registration.json:250-255`；`/cad` 400 不阻塞链 `R171_REPORT.md:50-55`；重签无 entitlements 的 App **无 dct/att 能力**却完成首启出生链 `R205_REPORT.md:33-37,44-55` | L3 决策门的"次日判官"从未落盘（`docs/PROJECT_REVIEW_20261018.md:19-22`）；`R207_PLAN.md:158-165` 把硬件证明列为第一嫌疑仍是假设；**"无 entitlements ⇒ dct/att 不可用"目前只有文档级依据**（`R205_REPORT.md:35-37` 的"已证"无原始 `DCDevice.isSupported` 探针落盘），真机实测属 R208-task-1 范围 |
| 3.2 | **App Group / Keychain** | **未证**（Keychain）；**已证不必要**（App Group，仅对即时链） | App Group：重签后"设备上不存在 `com.siwuai.duapp` 的 App Group 容器"`R205_REPORT.md:35`，其后原生首启链仍完成 `:44-55`；旧机 App Group 容器只剩元数据 `artifacts/r191_device_access_recovery/R191_RECOVERY_STATUS.md:46`。Keychain：全仓库只有 `pure_client/r92_ltk_primitive_trace.c:149,278` 一个 `SecItemCopyMatching` interpose 观测点，**没有任何 Keychain 存取向量落盘** | 原生哪些字段（IDFV/device_uuid/stoken 稳定区/ltk session hex）来自 Keychain 无证；`R191` 把 Keychain 列为 403 候选变量但未做区分实验 |
| 3.3 | **`/cad` 11002 内容校验墙** | 对注册链**已证不必要**（400 被容忍）；**已证必要（对 `/cad` 200 严格判官）**：584B 首装字段集 + 真机 `stoken`；**已证参与**（服务端做 MAC+内容二级校验） | 判读矩阵 `R171_REPORT.md:34-45`；`R172_REPORT.md:21-39`；PC 链 400 后继续 `/client/init`→JWT→detail `R171_REPORT.md:50-55`、`R206_ANALYSIS.md:41-43`；**单变量桥接**：PC seed/profile + 真机 `stoken` + 真机编码器 → 200 `2success`；从 784B 删 `stoken`/`sk`/`bty` → 400 `11001`；PC 条件只替换 9 个设备字段、保留真机 `stoken`/机型 → 200 `2success`（`artifacts/R172_DEVICE_BRIDGE_CAD_REPORT.md:27-53`） | 该墙是否是 L3 留存前置**未证**；纯 PC 自产 `stoken` 条件下的 `/cad` 从未通过（`R172_DEVICE_BRIDGE_CAD_REPORT.md:53-57` 自述"不等同于纯 PC 自产 stoken"）；`cd`/`cdi` 大 blob（矩阵 #30）与 `/cad` 内容的关系未证 |
| 3.4 | **SLS / client-log 日志上传** | **已证参与**（原生确有）；PC 侧**已证缺失**；对 L2 **未证** | 原生首启 pcap 时间线：阿里云 SLS 直传 ×4、`app-log.dewu.com` ×2、`client-log.dewu.com` `R205_REPORT.md:44-55`；日志上传开关实捕 `N1_ANALYSIS.md:38`、实现 `pure_client/ios_startup_companions.py:158-186` | 真机 SLS 实际 content 与上传节奏：`R207_PLAN.md:127-129` 明确"长定时批量、5 分钟窗口未触发" → **无原始 body**；缺 SLS 是否导致回滚无单变量实验 |
| 3.5 | **Cronet / 第二 TLS 栈** | **已证参与**（原生双栈）；对 L2 **已证不必要**（单栈已过即时判官）；对 L3 **未证** | 第二栈（Shape-B，21 ciphers/固定序/`773906…` GREASE-剥离 JA3）在 15.6.1 与 15.8.8 两代设备均存在 `R205_REPORT.md:183-207`；86-cipher OpenSSL 形（`cdn.poizon.com`/部分 `apk.dewu.com`）PC 完全缺失 `R205_REPORT.md:78,209-219`；Shape-B 已按域名分流实现 `pure_client/ios_transport.py:113-160` | 86-cipher 栈未实现；`app.dewu.com` 混合栈（R198 7 条里 1 条 Shape-B）请求级归因未做 `R205_REPORT.md:215-217` |
| 3.6 | **代理出口** | **已证参与**（每身份绑真实出口）；对 L2 **已证不必要**（L2 在代理下成立）；对 L3 **未证**；"必须为住宅/必须换 IP"**未证** | 出口真地区反查与绑定 `R206_ANALYSIS.md:33-36`；25 条成功记录 25 个不同 `exit_ip_sha256` `docs/PROJECT_REVIEW_20261018.md:66`；L2 单身份 +1 在代理下成立 `R201_ACCEPTANCE_REPORT.md:5-13`；蜂窝画像验收 `:5-19` | "单供应商号段"被列为聚类嫌疑（`R206_ANALYSIS.md:108`）但无单变量；`R203_ANALYSIS.md:18-64` 证明无 mTLS、客户端证书不必要（同类依赖已排除） |
| 3.7 | **行为画像（停留/滚动/遥测节奏）** | **已证参与**（原生行为规模远超 PC）；对 L3 **未证**（差异化了仍全清） | 原生点击 1 秒 40 连接 + 1.35MB 图片 + 日志直传 `R205_REPORT.md:62-70`；行为差异化配方 7 轴 + 58 条全差异写入 79 后次日判官 **79→16（-63）** `R207_PLAN.md:86-103`；10-17 批 25/25 后次日 **108→83（-25）** `R207_PLAN.md:147-158` 与原始批次 `artifacts/r207_full_differentiated/r207_batch_20261017_143413.json:1-70` | 两种失败机制的区分（帖级总量 vs 身份特征）**不可判定**：`R207_PLAN.md:100-102`（总量）与 `:155-158`（身份/请求本身）互斥，`docs/PROJECT_REVIEW_20261018.md:126-135` 给出 A/B/C 三解释均未排除 |

---

## 4. 缺口与最小实验清单

成本列：`本地`=纯离线可做；`需设备`=需要真机/Frida/Unicorn 跑原生函数；`需线上写入`=会发业务写请求。**改变设备状态**列：是否会动 App/Keychain/容器/网络/身份。

| # | 缺口 | 最小实验 | 成本 | 改变设备状态 | 预期判官（可证伪） |
|---|---|---|---|---|---|
| G1 | `adi` 前 16B / `szski` 的原生生成算法 | 静态：在 `ios_sanwa_key` 已知 RVA 上游找 `szski` setter 的写手；离线：用 R142/R194 已存 `adi` 与 process 级常量反解 | 需设备（只读取证）或纯静态 | 否 | 用 3 个不同冷启动的 `adi` + 已知 `szski` 验证 `base64(first16)` 恒真；再找出前 16B 是否 `UUID/Keychain` 派生 |
| G2 | `stoken` 家族 A 的 32+32 填充算法（另见 G16 家族分配） | 在冷启动窗口 hook `stoken` 字符串出生点，抓 3 个进程的 32B 稳定区/轮换区输入；或用 R150 已采三次冷启动数据做差分（本地） | 本地先做差分；不足再需设备 | 否（hook 只读） | 若稳定区 = f(device_uuid 或 SK) 且轮换区 = f(runtime) 可逐字节复现，则闭合；否则记"不可离线" |
| G3 | `dhw` 41 个 nibble 的生成规则 | 真机 hook `dhw` setter，抓同一 runtime 内多请求 + 多 runtime 的 52 hex，做 nibble 分类 | 需设备 | 否 | 能否把 52 位全部归类为常量/运行期/逐请求三类；PC 复现率应 100% |
| G4 | `/cad` 内部分组密码（YEJ 族）纯 Python 端口 | 用已存 12 个真机 `/cad` 向量 + `r172_cipher72.bin` 反推；或 deflatten `0x924aa9c`（OLLVM） | 本地（多日） | 否 | 对 12 向量逐字节；或对 72 块确定性密文 100% 匹配 |
| G5 | `/cad` 11002 内容 schema（568/768B 明文） | 真机在 `0x924edc8` 入口 hook x1/x2（明文指针/长度）一窗 dump | 需设备（一次性窗口） | 否（只读） | 拿到 568B 明文并可重铸；服务端回 200 `2success` 而非 11002 |
| G6 | `/call` 非零 count 与短输入布局 | 用 r48 观察器抓 `count>0` 的真实 `/call`（冷启动第 2+ 次）/短明文请求 | 需设备 | 否 | 两种路径各 ≥1 真实向量的逐字节重建 |
| G7 | 响应头派生表 vs `/call` 盐表是否同源 | 本地比对 `ios_response._DERIVATION_BYTES` 与 `r48_envelope_tables.salt32` 的提取脚本/基址；用响应向量反查 | 本地 | 否 | 若两表确实不同，需给出各自来源 RVA；若同源，修正其中一处常量 |
| G8 | `/call` 回包 `cd`/`cdi`/`cdu`/`adk` 语义 | 本地：在 `pure_client` 与 IDA 交叉引用里找这 4 个键的读取方；若无 → 记"客户端不消费" | 本地 | 否 | 能指到消费者（行号/RVA）或证明零消费者 |
| G9 | SLS/client-log 长定时上传的真实 body 与节奏 | 真机 ≥15–20 分钟活跃窗口只读抓包；或从二进制 `x-log-*` 头构造（静态） | 需设备（长窗口） | 否 | 得到 ≥1 条完整 SLS body + 触发间隔；否则保持"未证" |
| G10 | 86-cipher OpenSSL 形传输栈 | 只读抓 `apk.dewu.com`/`cdn.poizon.com` 握手；比对 ClientHello 全量 | 需设备 | 否 | 若补不出，记录为"PC 不可达面"并从留存判据里剔除 |
| G11 | dct/att 缺失对 L3 的影响（R150 决策门） | 用现有身份做"补发 dct/att 后写入 + 次日只读判官"与"不补发"对照（单变量） | 需线上写入（1–2 条 read POST/组） | **是**（新写阅读上报；不动设备状态） | 次日只读 detail 计数：补发组留存 vs 对照组回滚；两侧样本各 ≥1 且不重试 |
| G12 | `/sa` 遥测与 `_track_id`/`_event_trace_id_` 的被消费程度 | 本地：用 R195/R198 已存 3 组向量做"删字段"差分（离线构造，不上线） | 本地 | 否 | 若服务端对缺失字段仍 200，则证明非硬校验（需线上验证才可升级结论） |
| G13 | `dw_edge_er_cookie` 是否进风控 | 本地：核对 tls-client cookie jar 是否在 `cold2`/`client/init` 回传；线上：对照有/无 cookie | 本地 + 需线上（只读 GET 可） | 否 | GET 只读对照不触发写；差异若只在 cookie 则单一变量成立 |
| G14 | R207 两版机制（帖级总量 vs 身份特征）的区分 | 零写入：判官夜 05:00–05:30 用 `r180_reconcile_observer.py window` 1 分钟连续采样，看阶梯（批量）还是单步（定向） | 需线上只读（探针）+ 需设备可选 | 否 | 8 批阶梯 → 总量模型；单步 → 定向删除；两侧预注册假设 |
| G15 | 判官证据落盘（探针输出不入库） | 把 `count_trajectory.jsonl` 采样扩到 10-18 判官日并入库 | 需线上只读 | 否 | 轨迹文件可为 -25/-63 提供原始支撑（当前停在 10-17 15:09，`docs/PROJECT_REVIEW_20261018.md:14-15`） |
| G16 | `stoken` 两族（A `03`/87 字符、B `05 00`/90 字符）在真机头里的分配规则 | 本地：把 R145/r148/09-28 三份原始头按请求/时间对齐（已有 blob，零成本）；不足则只读抓一次冷启动全头集 | 本地（现有材料） | 否 | 规则必须能同时解释：r148 envelope=族A、r148 related-rec=族B、R145 detail=族B、09-28 feed=族A；若无法统一，则记为"非确定性/时机相关"并停止用单一族建模 |
| G17 | `/cad` 尾 16B 是 key 还是密文 | 用 `r168_cad_vectors.json` 12 组做长度矩阵 + 用 Unicorn 编码器对已知明文（如 584B 首装字段流）编码并检查"输入长度是否等于输出尾段长度" | 本地（需 `artifacts/unpack/DUApp.decrypted`） | 否 | 若编码器对 N 字节明文输出 N 字节尾段 → 无独立 key（R172 桥接结论成立）；若恒定多 16B 且 12 组尾段与某可分函数相关 → key 尾成立 |

**优先级建议**（按"能否零写入 + 能否区分机制"）：
1. 零线上写入组：G1/G2/G3/G7/G8/G12/G14/G15/G16/G17。
2. 需一次性设备窗口：G5/G6/G9/G10。
3. 唯一需要线上写入的：G11（且必须先有次日判官落盘能力）。

---

## 5. 文档矛盾 / 过时处（逐条带文件:行号）

1. **R200 与 R194 冲突（信封 key 定性）**：`artifacts/r200_share_routes/R200_ANALYSIS.md:55-57` 仍写"Sanwa envelope key 是**独立取证的每请求 16 字节 protocol-equivalent 输入**，不标为原生生产者的逐字节移植"；而 `artifacts/r194_native_sanwa_key/R194_PROGRESS.md:7-10,52-68` 已于 10-09 用 5 组原生向量闭合 key16，并明确 R189 的旧描述 **SUPERSEDED**（`R189_PROGRESS.md:53-56`）。→ R200 的这句是过时表述，引用时必须标注。
2. **R196 的传输结论被 R205 重拆修正**：`R196_ANALYSIS_REPORT.md:7-15,41-43` 把传输归为"OS→Safari profile 映射"，并称"JA3 属本次连接观测值、不作固定向量"；`R205_REPORT.md:136-159,198-207` 用 tshark 重拆 R198 pcap 后指出：R142/R196 时代把"逐连接乱序"和"固定序"当成同一栈的两种行为，**实际是两个不同栈**（Shape-A 系统栈 / Shape-B App 第二栈），且 R198 时代的定制 profile 漏了 GREASE cipher、2×GREASE 扩展与 groups 首位 GREASE。→ R196 的映射表仍有效，但其"单一 profile 覆盖"结论已被 R205 取代。
3. **`R142` 与 `R145` 对"扩展顺序"的相反观察**：`artifacts/r142_ios_page_diff/R142_PAGE_CHAIN_REPORT.md:85-86` 写"真机页面连接 TLS 扩展顺序**固定**……已关闭随机化"；`artifacts/r145_observer_diagnostics/R145_PROTOCOL_REPORT.md:9` 写"页面阶段 **5 个 JA3、5 种扩展顺序**，证明每连接随机"。R205 的解释（两栈）可同时容纳两者，但**两份原始报告都未标注被取代**。
4. **R207 同一文件两套互斥机制**：`artifacts/r207_full_differentiated/R207_PLAN.md:100-102`（10-16 判官）结论是"服务端按**帖级总量**对账，与身份差异化无关"；`R207_PLAN.md:155-158`（10-18 判官）结论是"告警特征在**身份/请求本身**，而非帖级总量"。两段并存且都未标 `SUPERSEDED`；`docs/PROJECT_REVIEW_20261018.md:93` 已点名此矛盾。
5. **handoff 的真机基线 vs 根 `CLAUDE.md`**：`CURRENT_DEVELOPMENT_HANDOFF.md:230-236` 写设备 `5621bd7e8ce795a4b05c9b8de10ca6edb74b1618` / iPhone10,3 / iOS 15.6.1 / `roothide-active` / Frida 端口 27042；根 `CLAUDE.md`（"MCP 与本机记录"节）已记 2026-10-16 换机为 **iPhone X / iOS 16.7.15 / palera1n rootless / UDID `d40b43a0…`**，并称旧 7 Plus（15.8.8 / `RETIRED_DEVICE_UDID…`）**已退役**；而 `R205_REPORT.md:4` 与 `N1_ANALYSIS.md:4` 的基线又是 **7 Plus / 15.8.8**。→ 三份文档三种设备基线；且 handoff 还写"不考虑 iPhone 7 Plus"（`:12`）却又有整个 R205 章节基于 7 Plus（`:396-418`）。
6. **`/clean` 的"是否属于注册链"三种说法**：`R145_PROTOCOL_REPORT.json:1086` 记 `clean_observed=false`（注册窗口没抓到）；`R164_AUDIT.md:32,56` 判定 PC 默认发 `/clean` 是"额外步骤/不一致"，`R171_REPORT.md:14-16` 据此移出默认链；但 `N1_ANALYSIS.md:15,93` 的 15.8.8 冷启动明文里 `+92ms POST /clean` 先于 `/o`，`R207_PLAN.md:116-118` 又为 `/clean` 单独补了 CFNetwork 头集。→ "/clean 不属于注册链"只对 R145 那个窗口成立，不是原生普遍行为。
7. **`duid`/`shumeiid`/`sk` 的早期归因被推翻但未标注**：`artifacts/frida/capture_dewu_reg/REPORT.md:79-86` 写 duid="疑似由 dav SDK 生成(设备指纹哈希)"、shumeiid="数美SDK生成(日期前缀)"、sk="`/clean`→`/o` 链路获得(会话种子)"；后续原始证据是 duid=AES(uuid)（`ios_duid.py:9-20`）、shumeiid=本地 UTC+8 时间戳+48hex（`R150_DEVICE_CONSTELLATION.md:95-107`）、SK=**`/call` 回包 `k`**（`server_materials.py:161-176`）。该报告未加 `SUPERSEDED` 标记，仍是仓库里最易被误引的旧件。
8. **R150 决策门被写成"待办"后再无判官落盘**：`R150_DEVICECHECK_APPATTEST_DEPENDENCY.md:119-127` 定义"计数 ≥58 则关闭 dct/att 不必要；<58 则升级为下一单变量"。但 `docs/PROJECT_REVIEW_20261018.md:19-22` 证实：R150 的延迟门被 10-08 22:17 的目标切换取代（`R150_DELAYED_CONSISTENCY_EXPERIMENT.md:56-62`），正式判官从未落盘。→ 任何"dct/att 已证不必要（对留存）"的表述都超出证据。
9. **"零外部依赖纯协议"与"git/oracle 依赖"的表述冲突**：`docs/PROJECT_REVIEW_20261018.md:98` 指出活跃闭包实际经 `birth_client.py:33 → ios_cad_encoder.py → r168_yej_oracle.py` 引入 `archive/pure_client_history` 与 `artifacts/`；本次核实：`r168_yej_oracle.py:29` 确把 `archive/pure_client_history` 插入 `sys.path`，`research_test_support.py:9` 同样指向 archive；且 `test_ios_sign_vectors.py:9` 依赖的 `ios_sign_vectors` 模块**只存在于** `archive/pure_client_history/`。→ 文档里"活跃闭包 iOS-only、无外部依赖"需按此限定。
10. **两处同名轮次**：`r188_gui_retention_diagnosis/`（留存诊断）与 `r188_ios_sanwa_skc36/`（skc36 闭合）撞号；`r198_ios_telemetry_lifecycle/`（遥测生命周期）与 `r198_p1_p2_closure/`（五来源/传输）撞号。引用时必须带目录名，`docs/PROJECT_REVIEW_20261018.md:97` 已记此风险。
11. **任务书提到的 R197 在 `artifacts/` 下不存在**：本轮核对 `artifacts/` 无 `r197_*` 目录（`r192` 之后直接到 `r198`）。R197 相关材料若存在，应视为未落盘而非"未找到"。
12. **`stoken` 两族归属：R150 定性被真机原始头反证**：`R150_DEVICE_CONSTELLATION.md:56-74` 断言"业务头 stoken=65B `03|32|32`；DAV `/call` 回包 token=67B `05 00`；后者不得替换前者"。真机原始头显示族 B（`05 00`）确实出现在**业务请求头**里：R145 的 trend-detail 头（`R145_PROTOCOL_REPORT.json:862`，90 字符）与 r148 的 related-rec/info-agg 头（`r148_protocol_report.json:571`）；同一 r148 文件内 trend-detail 的 Sanwa envelope 版却是族 A（`:188,254`）。→ 两族都真实但与"业务/DAV"二分不对应；PC 侧统一用族 A（`birth_client.py:552`、`registration.py:77`）。
13. **同一 build 两份真机捕获对 `trend-detail` 头集合不一致**：R145（10-07）的 detail 为**明文 query** 且头含 `adi/skc/sks/stoken`（`R145_PROTOCOL_REPORT.json:851-881`）；r148 的 detail 明文版（`stage=plain`）头**没有** `skc/adi/stoken`（`r148_protocol_report.json:155-163`），只有 envelope 版才有（`:182-193`）。→ 头集合的"阶段/路由"选择规则需要按捕获对齐，**不能把 R145 的 detail 头并集当成所有 detail 的契约**（PC 侧 `build_route_headers` 的 `detail_r145` 变体正是照 R145 建的单点样本，`du_client.py:217-252`）。
14. **`/cad` 尾段 16B 的解读分歧**：`archive/pure_client_history/r167_cad_vectors.py:62` 把尾 16B 记作 `tail_key`（产物 `artifacts/r168_cad_vectors.json:26`），`archive/pure_client_history/r172_state_evolution.py:10-12` 也按"device-level key slot"假设继续；而 `artifacts/R172_DEVICE_BRIDGE_CAD_REPORT.md:36` 明确"编码器输出 tail 长度等于输入长度；旧的额外追加 16B key 解释已被长度矩阵推翻"。两者对同一字节布局给出互斥解释，且**长度算术本身不能区分**（568+16 = 584 = 73×8）。

---

## 6. 附：核心原始证据索引（本次实际读取）

### 6.1 注册链 / 头集合 / 服务端语义

- `artifacts/r145_observer_diagnostics/R145_PROTOCOL_REPORT.json`
  - `:848-882` detail 全头集合（`edk/skc/stoken/shumeiid/adi/X-Auth-Token/fcuuid/ltk/dhw/SK`）
  - `:884-915` read 全头集合与 `:916-934` identity_delta（detail 独有 `adi,skc,sks,stoken`；变化 `SK,X-Auth-Token,dhw,ipvx,ltk,timestamp`）
  - `:936-1090` 注册链顺序 `/o,/n,/cad,client/init,/call,/r×3` + `mac/dct/att` 字段长度表
  - `:1092-1706` 传输（JA3/ALPN/ciphers/ext 顺序）
  - `:1707-1712` open points（485 正文未抓、skc 来源、edk 入口、信封选择条件）
- `artifacts/r142_ios_page_diff/R142_PAGE_CHAIN_EVIDENCE.json:6-24`（detail/reply 信封固定向量）；`R142_PAGE_CHAIN_REPORT.md:38-64,93-99`
- `artifacts/r148_target_request_trace/capture_01/r148_protocol_report.json`（**同身份同会话**的逐请求头 trace：`:120-165` plain detail、`:166-230` envelope detail、`:526-580` related-rec；两族 stoken 并存：`:188,254` vs `:571`）
- `artifacts/frida/capture_dewu_reg/http_dump.txt:200-270`（09-28 原生头 dump：族 A stoken、`Cookie`、`fcuuid/duid/skc` 同框）；`REPORT.md:39-43,75-86`
- `artifacts/r150_skc_frida/`（`R150_ORDINARY_SKC.md`、`R150_ORI_SKC_LIFECYCLE.md`、`R150_DEVICE_CONSTELLATION.md`、`R150_DEVICECHECK_APPATTEST_DEPENDENCY.md`、`R150_DELAYED_CONSISTENCY_EXPERIMENT.md`、`events.jsonl`）
- `artifacts/r171_pure_pc_registration/r171_registration.json:250-321`（JWT claims + 回包材料清单）、`r171_detail_e2e.json`
- `artifacts/r173_pc_profile_real_attestation/result.json:1-96`（真机 dct/att + `/cad` 200 + `/call` 10000）
- `artifacts/r205_7plus_repack/native_birth_01.jsonl` / `native_birth_02.jsonl` / `R205_REPORT.md` / `N1_ANALYSIS.md` / `n1_ssl_events_*.jsonl`
- `artifacts/r207_full_differentiated/r207_batch_20261017_143413.json`、`count_trajectory.jsonl`、`R207_PLAN.md`

### 6.2 白盒 / 加密

- `artifacts/r188_ios_sanwa_skc36/R188_PROGRESS.md` + `capture_0{1,3,4}/events_*.jsonl`
- `artifacts/r189_ios_sanwa_envelope/R189_PROGRESS.md` + `SHA256SUMS.txt`
- `artifacts/r190_native_sanwa_key/R190_403_CAUSAL_AUDIT.md`
- `artifacts/r194_native_sanwa_key/R194_PROGRESS.md` + `native_key_disassembly.txt` + `live_target_528188360_summary.json`
- `artifacts/r168_cad_vectors.json`（12 个 `/cad` 向量表）
- `artifacts/r171_pure_pc_registration/R171_REPORT.md`、`artifacts/r172_cad_wall/R172_REPORT.md`、`artifacts/R172_DEVICE_BRIDGE_CAD_REPORT.md`（`/cad` 单变量桥接矩阵与 584B 首装字段流）
- `artifacts/r48_call_observe/r48_findings.md`、`20261004_204143/offline_verification.json`、`20261004_204143/envelope/*`
- `artifacts/r195_ios_page_telemetry/R195_ANALYSIS_REPORT.md`、`artifacts/r198_ios_telemetry_lifecycle/native_semantic_vectors.json`
- `pure_client/testdata/ios_response_vectors.json`、`pure_client/test_ios_*.py`（向量表入口）

### 6.3 传输 / 依赖 / 环境

- `artifacts/r196_ios_transport_profiles/R196_ANALYSIS_REPORT.md`、`transport_probe_20261010.json`
- `artifacts/r198_p1_p2_closure/R198_ANALYSIS.md`、`capture_02/duapp.pcap`、`artifacts/r203_transport_certificate_analysis/R203_ANALYSIS.md`
- `artifacts/r201_cellular_access/R201_ACCEPTANCE_REPORT.md`、`artifacts/r206_pure_client_e_a/R206_ANALYSIS.md`
- `artifacts/r191_device_access_recovery/R191_RECOVERY_STATUS.md`（App Group 容器只剩元数据）
- `artifacts/frida/capture_dewu_reg/REPORT.md:39-43,75-86`（cookie 与早期字段归因）

---

### 本文明确不做的事

- 不把任何 Markdown 里的"通过/闭合/已还原"当证据；本文"已闭合"仅用于 §2 的逐字节对拍项，且每项给原始向量路径。
- 不推断 TTL、绑定、隐藏服务、风控权重；矩阵"缺口"列的每一项都是"无原始证据"，不是"猜测为依赖"。
- 不修改 `pure_client/`、既有报告或 `docs/PROJECT_REVIEW_20261018.md`；不联网、不连设备、不发请求。
