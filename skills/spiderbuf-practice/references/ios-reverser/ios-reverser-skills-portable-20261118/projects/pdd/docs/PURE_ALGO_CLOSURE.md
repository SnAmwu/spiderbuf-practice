# PDD 8.28.0 未还原部分纯算化收口（PURE_ALGO_CLOSURE）

- 目标：把纯协议客户端里 replay/冻结的部分升级为**离线可复算**，并逐字节验证。
- 证据门：`ios-protocol-signature` ①②③ + 强弱 + 未验证；禁止 replay/常量冒充纯算。
- 本轮基线：纯协议 e2e（hub+cells）已于 2026-10-21 验证 PASS（`docs/E2E_DELIVERY.md` §0）。

## 1. 收口总表

| 项 | 判定 | 验证 | 交付 |
|---|---|---|---|
| **rctk/rctk-sign** | ①（此前已结案） | 真机抓包 105/105 请求、210 header 逐字节；trace hash 43/43；unicorn 90/90 | `tools/proto_client/sign_rctk.py` |
| **anti-token（1ac…67 字符）** | **① 纯算**（本轮新结案；`ALGO_RISK §2` 冻结已 SUPERSEDED） | 公式：`"1ac"+b64(AES-128-CBC(key=b"_pdd_anti_token_", IV=0, PKCS7)(34B))`；34B=`08F0‖pdd_id(8)‖server_time_ms(LE64)‖random(LE64/饱和)‖device_hash(8)`；**35/35 wire 解密+重加密逐字节、57/57 历史复核、纯算复现首条 wire 逐字符相等** | `docs/ALGO_ANTITOKEN.md`、`tools/proto_client/risk_antitoken.py`（`--selftest PASS`）、`scripts/verify_antitoken.py` |
| **TMPddId data** | ①（此前已结案） | 两次真机 trace：解密==plain、重加密逐字节；`build_data()` | `tools/proto_client/risk_meta_cipher.py` |
| **TMPddId key_src 128B** | **① 纯算**（本轮新结案） | 算法：`t1=time();srand;rand32→mat32(scale255)`；`K=mat32[0:16]`；`data=AES-CBC(K,0,PKCS7)`；`t2≈t1`、`srand;rand93→ps93(1..254非零)`；`EM=00 02‖ps93‖00‖mat32[32]`；`key_src=RSA-1024(EM)`（内联 bignum，e=65537，n=RVA 0x275dd98）；**11/11 全 PASS**：2 全量 oracle + 5 key-only（含 1 组跨秒 `(t1,t2)=(t,t+1)`）+ arm64 unicorn 2/2 + selftest | `docs/ALGO_KEYSRC.md`、`tools/proto_client/key_src.py`、`scripts/verify_key_src.py` |
| **APM pmm protobuf** | **① 纯算**（本轮） | 自实现 wire 编解码；**58/58 组 decode→re-encode 逐字节相等**；schema 化生成新画像（pid/did/uid/m/internalNo/时间戳）+ gzip；`rctk-sign` 用 wire gzip 现算 | `docs/ALGO_TELEMETRY.md`、`tools/proto_client/pmm_proto.py`、`scripts/verify_telemetry_pure.py` |
| **te.gif 事件 form** | **① 纯算**（本轮） | 29 字段固定集合/顺序；**55/55 解密、55/55 form 重建逐字节、55/55 同 iv 重加密逐字节**；schema 化生成新画像事件；AES-128-GCM 现算 | `tools/proto_client/telemetry_pure.py`（`te_generate`） |
| **t.gif body/事件块** | **① 纯算**（本轮） | body=事件 form 串拼接；**21/21 body 重建逐字节、480/480 事件块、48 种模板**；`tgif_generate` 现生成、`tk-ext=_ch=0&raw_host=<host>` | `tools/proto_client/telemetry_pure.py`（`tgif_generate`） |
| **t.gif sctk 拼装公式** | **① 纯算 + 真机逐字符验证** | 链：`PDDAnalyseImplementation signatureWithParams: 0x7662c0 → PDDSignatureGenerator 0x1ab9388 → PddSignature 0x102b94 → 0x102c3c`；`sig=b64(SHA256(utf8(st‖post‖ver‖ts‖nonce)))`；格式 `sig43 + flag + UUIDhex32 + "00#" + st[:45] + ["$"k=v]* + [#e1[#e2]]`；**v3 真机 trace：38 次调用 37/38 full_match（125/125 字符逐字符相等，st 69 chars、ver=8.28.0、ts/nonce 现算）**；1 例 sig_mismatch 待复核（配对/分支） | `ALGO_TELEMETRY.md §2.5`、`sctk_trace_fit.py`（Lead 修 tail 组名+ver 兜底） |
| **t.gif sctk 输入 st** | **③ 复用 token（不画像）** | `st=PDDAnalyseTokenManager.getToken`，真机实取 **69 字符**（前缀 `00G476…`，内置默认 `005C2sy1…`）；同安装/会话可复用，像 install_token 一样作为材料 | v3 trace `risk_trace_20261021_184109.jsonl` |
| **t.gif sctk dfp（设备态输入）** | **① 纯算** | `dfp=base64(TEA-like_32round(0x21‖flags‖000000))`（8B→12 字符）；flags=越狱/插件/残留/注入 4 位；**unicorn 16/16、Python vs unicorn 16/16、真机 v3 39/39 逐字节**；干净设备 flags=0x08 → `GP9MJNBibIU=` | `docs/ALGO_ST_DFP.md`、`tools/proto_client/tm_signinfo.py`、`scripts/verify_st_dfp.py` |
| **t.gif sctk st（协议 token）** | **③ 服务端下发，纯协议获取链已还原** | `st=PDDAnalyseTokenManager.getToken` 缓存 ← `POST http://risk-data-clean-api.risk.ft.srv.pdd.net/api/rctk/token/public`（body uid/pddId/deviceId/appVersion / 响应 result；写 AMKVStorage['analyse_token'] + App Group risk_token）；真机 38/38 与 App Group `risk_token` 逐字节相等（69 字符）；实现 `analyse_token_fetch.py` 已按协议发起，但**本机 DNS 不可达（ft 内网域名）**→ 显式回退内置 token（`is_builtin=true`，③ 兜底，不伪装 live） | `docs/ALGO_ST_DFP.md`、`tools/proto_client/analyse_token.py`、`analyse_token_fetch.py` |
| **anti-token device_hash** | **① 纯算** | `device_hash = CFStringHash64(uuid)` 8B 小端；uuid=客户端生成持久化的 `__DEVICE_ID__`（AMDevice deviceID 0x1b630，NSUUID/IDFA 文本，随注册 payload 上报）；**35/35 wire + 57/57 历史逐字节**；32/64-bit 口径 + IDFV/install_token 区分性验证；`device_hash.py --selftest PASS` | `docs/ALGO_DEVICEHASH.md`、`tools/proto_client/device_hash.py`、`scripts/verify_device_hash.py` |
| **白盒/Proxima** | 不需要（对上述链） | builder 全 native + 标准 S-box；trace 0 相关命中；白盒只在 Almighty 插件资产解密（不在本客户端链） | STATIC_DEEP_DIVE / ALGO_RISK |
| **模板 replay 清除（无中间态）** | **完成** | te.gif 11 个模板字段→纯算/显式；t.gif 125 字段名全部纯算/显式；pmm 样本只取 schema、leaf 全重算；**断言：同结构不同模板值→字节完全相同；产物扫描真机标识零命中** | `docs/ALGO_TELEMETRY_PURE_AUDIT.md`、`verify_telemetry_pure.py` |

## 2. 纯生成器集成与线上验收（2026-10-21 18:37–19:04）

`run_homepage_e2e.py --telemetry te,t.gif,apm`（每次新随机画像、游客、无真机/浏览器）：
- **2026-10-21 19:04:50（纯算集成版）**：hub 200 `success:true`；cells 200 `goods_count=5`、首条 `994355881560`（硬验收 PASS，`artifacts/e2e/runs/20261021_190450/`）；te.gif 200（TLS1.2，29 字段无模板值 + sctk 现算 + AES-GCM 新 iv）、t.gif 200（TLS1.3+h2，37 事件/37 sctk 现算、dfp 纯算、模板仅结构）、apm pmm 200（schema 结构、leaf 全重算 + gzip + rctk 现算）；三 builder 的 `replay_fields=[]`；fetch st 因 ft 内网 DNS 不可达回退内置 token（显式标注）；**纯审计观测值命中 te=[] tgif=[] pmm=[]**
- 2026-10-21 18:37:28：hub/cells PASS、te 200、t.gif 200、apm 200（第一版纯生成器接入）
- 2026-10-21 18:50:09：t.gif 纯算 sctk 复验 200
- 证据 sha256 见 `docs/E2E_DELIVERY.md` §7.3（judge `e2fada95…`；telemetry results `6571d148…`；fetch `2435a7a6…`）

## 3. 复跑与验证命令

```powershell
$root='E:\PythonCodeObject1\ios_reverser_opus'
$env:PYTHONIOENCODING='utf-8'
# 纯算法 selftest/离线验证
& "$root\.venv\Scripts\python.exe" projects\pdd\tools\proto_client\sign_rctk.py --selftest
& "$root\.venv\Scripts\python.exe" projects\pdd\tools\proto_client\key_src.py --selftest
& "$root\.venv\Scripts\python.exe" projects\pdd\tools\proto_client\risk_antitoken.py --selftest
& "$root\.venv\Scripts\python.exe" projects\pdd\tools\proto_client\device_hash.py --selftest
& "$root\.venv\Scripts\python.exe" projects\pdd\tools\proto_client\tm_signinfo.py --selftest
& "$root\.venv\Scripts\python.exe" projects\pdd\scripts\verify_device_hash.py
& "$root\.venv\Scripts\python.exe" projects\pdd\scripts\verify_st_dfp.py
& "$root\.venv\Scripts\python.exe" projects\pdd\scripts\verify_telemetry_pure.py
& "$root\.venv\Scripts\python.exe" projects\pdd\scripts\verify_key_src.py
# 纯协议 e2e（主链 + 纯算埋点；st 优先纯协议获取，不可达时显式 ③ 兜底）
& "$root\.venv\Scripts\python.exe" projects\pdd\tools\proto_client\run_homepage_e2e.py --profile new --count 20 --telemetry te,t.gif,apm
```

## 4. 剩余未验证（诚实边界）

1. **st 为 ③ 服务端下发**：纯协议获取链已还原并实现（`POST /api/rctk/token/public`），但本机到 ft 内网域名 DNS 不可达，未取得 live token；验收 run 显式回退内置 token（`is_builtin=true`）。st 本身不属于"可纯算"材料，与 install_token/api_uid 同属协议交互材料；不可用抓包值/环境值冒充。
2. 三类埋点的**服务端消费/入库**未验证（仅链路 200 + 字节构造正确）；不把批次 ACK 当消费。
3. t.gif sctk 逐字符 37/38 full_match，1 例 mismatch 未复核；`$k=v 注解`/`#e1#e2 扩展段` 选择规则未还原（plain sctk 服务端 200 接受）。
4. 干净设备 dfp（flags=0x08 → `GP9MJNBibIU=`）由算法+显式 profile 推导并经 unicorn 结构验证，无干净真机 oracle。
5. APM pmm protobuf 字段语义（哪些字段被消费）未还原；仅 schema/字节级闭环。
6. `__data` DER RSA 公钥用途、EM 中 mat32[16:32] 服务端用途未解（不影响 key_src/data 字节结论）；TLS1.2 te.gif 通道用通用 OpenSSL 指纹，未对齐 pddOssl（不影响 200）。

## 5. 埋点 replay 清除审计（task-13，2026-10-21）

- **e2e 纯算接入验收（2026-10-21 19:04:50，transport-client）**：`telemetry.py` 透传 `st`
  （`te_generate(..., st=)` / `tgif_generate(..., st=)`，模板仅结构、不读值）、dfp 用 `tm_signinfo`
  纯算（干净 flags=0x08 → `GP9MJNBibIU=`）、anti-token 用 `device_hash(uuid)`；
  st 由新 `analyse_token_fetch.py` 纯协议获取（ft 内部域名本机 DNS 不可达 → 显式回退内置 token ③，
  `is_builtin=true` 标注）；hub 200/cells 200/te 200/t.gif 200/apm 200，纯审计 te/tgif/pmm 观测值命中全空；
  证据 `artifacts/e2e/runs/20261021_190450/`、`20261021_190450/telemetry`（sha256 见 E2E_DELIVERY §7.3）。


- **te.gif**：`te_generate` 29 字段逐项归类（①纯算 / ②profile 显式 / ③config+协议 token）；
  **11 个原本 replay 模板值的字段改为纯算/显式输入**；模板只取字段顺序。
- **t.gif**：`tgif_generate` 48 事件模板 / **125 个字段名全部由 replay 改为纯算或显式输入**
  （结构来自模板，值由 profile/config/时间/rng/`sctk_generate(st)` 重算；事件内容支持 `events=` 显式覆盖）；
  `st` 为显式协议 token（task-12 接口），不再 replay。
- **APM pmm**：`pmm_generate_new` 改为「样本只提供 schema 结构，leaf 值全部重算」（顶层/`#7`/`#8` 事件 map 全覆盖，
  含 `internalNo/channel/releaseOsVersion/custom_*/biz_svr_timestamp/URL/logId` 等）；wire 自解码→重编码相等。
- **验证**：`scripts/verify_telemetry_pure.py` 增补 [4] 审计断言——模板不变性（同结构不同模板值输出完全相同）、
  生成体不含真机观测值（pdd_id/UUID/install_token/device_hash/st/dfp 等扫描）、产物扫描全部干净；**PASS**。
- **剩余显式输入**：② 画像必需 `pdd_id/install_token/idfv/internal_version/model/local_ip`（t.gif 另加
  `uuid/os_version/kern_version/memory_size/disk_size/local_ipv6/install_time_tmp/file_time1-3` 等）；
  ③ 协议 token `st`（69 字符，复用）；③ config 常量（te/t.gif/pmm 各自 `*_CONFIG_DEFAULTS` 可覆盖）。
- **接口变化**：`te_generate(..., st=)`、`tgif_generate(..., st=)` 需显式 token；`telemetry.py` 结构不改、需透传 `st`。
- 详见 `docs/ALGO_TELEMETRY_PURE_AUDIT.md`（三张逐字段表）与 `artifacts/algo_telemetry/pure_audit_counts.json`。
