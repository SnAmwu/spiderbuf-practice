# EVIDENCE_LEDGER — blued 项目"文档宣称 vs 磁盘证据"对账

- 审计人：evidence-auditor（Team Lead 派出，task-2）
- 审计时间：2026-11-06 16:41–17:00（Asia/Shanghai），只读，不联网、不连真机
- 快照口径：以本审计在磁盘上实际读到的文件字节/时间戳为准；文内所有路径均相对 `F:\ProBlemObjectSet\ios_reverser_opus\projects\blued\`
- 判据：本项目最高纲领是 `docs/GOAL_PROMPT.md`（判官 = 服务端业务成功 + 账号存活，HTTP 200/code 0 不算）
- 判定词：**硬证据**＝磁盘工件可直接复核；**弱证据**＝间接/单点/需推断；**DOC-ONLY**＝只有文档文字、无工件；**被推翻**＝有工件与宣称相反
- 免责：审计期间发现其他协作者在同一目录并行写入（见附录 B），不影响本账本对"审计时点已落盘证据"的判定；我不修改任何实现代码与工件

---

## 0. 30 秒版

项目真实状态**远低于** `README_DELIVERY.md` 宣称的"交付"，也**好于**"登录被锁、一无所获"的悲观读法：

1. **真的跑通过**：11/5 21:47–23:56 有 3 个账号的注册请求序列落盘，`name/reg-pre/binding/confirm` 全 200、服务端返回 81 字段档案（硬证据）。
2. **但判官从未被执行**：全项目磁盘上**没有一次 login verify 的响应工件**；"2/2 已锁定 4036501"只有文档转述（DOC-ONLY）；所有账号注册至今最多 ≈17 小时，GOAL 要求的"存活 ≥48h"物理上尚未到期。
3. **"iOS 纯算注册"名不副实**：账号的设备体是 Android 画像 + iOS 头/版本混合；boxid 本质上仍是服务端下发值；当前最稳路径是 R43 的"iOS 身份 + android boxid"，而 README_DELIVERY 推荐的 `--ios --boxid-ios` 已被 R43 实测 4036224 推翻。
4. **11/6 全天（00:00–16:40）没有产生任何新的注册/存活证据**：全部是离线白盒拆解、回归门与烟测；39KB 的 `SM_WHITEBOX_LOG.md` 记录的是**支线**（数美 v4 取 boxid）的进展，不是主线进度。

---

## 1. 账本表

### A. 业务链路（判官侧）

| # | 能力 / 结论 | 文档宣称（出处+时间） | 磁盘证据（路径+时间+关键字段） | 判定 |
|---|---|---|---|---|
| A1 | 注册请求序列被服务端接受（verify→name→reg-pre→binding→confirm） | `docs/E2E_RESULT_20261106.md`（11/5 23:09）"7/8 步返回 200"；`README_DELIVERY.md`（11/6 5:59）"完成注册全流程"；`docs/LINEAGE_TABLE.md`（11/5 21:49）H 段 10 行实测链 | `artifacts/e2e_account_120189551.json`（11/5 23:31）codes={verify:4036300,name:200,reg_pre:200,binding:200,confirm:200,users_http:404}，device=samsung SM-S9110；`artifacts/e2e_account_120184365.json`（11/5 23:56）同形 codes，device=HONOR BVL-AN16，server_profile 81 字段、verified_bindings.mobile；`artifacts/e2e_account_120188642.json`（11/5 23:09）同形 | **硬证据**（仅限"服务端接受注册请求"，≠账号可用） |
| A2 | `/users/{uid}?http_method_override=PUT` 资料写入成功（交付表第 8 步） | `README_DELIVERY.md` 8 步表第 8 步写"明文 JSON"；`docs/ANDROID_PORT_MAP.md`（11/5 18:46）称参数正确；`docs/PROJECT_AUDIT_20261106.md`（11/5 21:28）P0 曾把该端点列为"应做" | 三个账号 JSON 的 `users_http` 均为 **404**；120187693 另有 users_body `code404 未找到`；`artifacts/align_report.json`（11/6 15:36）14 项对齐中**不含 users/ 端点** → 从未有一次 200 落盘 | **硬证据：未通** → 文档把未通端点写进"完成"表，属**失真** |
| A3 | 账号可用（能登录、未被风控） | `docs/E2E_RESULT_20261106.md`"账号存活可验证"；`zhuce成功文件夹/README.md`（11/6 0:03）自我更正"2/2 已验证者均被锁（4036501）" | 唯一登录探测工件 `artifacts/login_verify_120188642.json`（11/5 23:46，35B）=`{"inner": null, "http": 403}`，**没有 code 字段**；`artifacts/status_120184365_1793894612.json`（11/6 0:03）`verdict: "unknown(未做登录验证)"`；全项目 JSON 无 `4036501` 字样（只出现在文档 3 处与代码常量 `vendor/bluedproto/login.py:377`、`scripts/account_status.py:38`） | **DOC-ONLY**（"锁号"只有转述，无 API 响应工件；`4036501` 全靠文档+代码常量自证） |
| A4 | 账号存活 ≥48h（GOAL_PROMPT 硬判官） | `docs/GOAL_PROMPT.md`（11/5 12:34）交付标准 P"注册后存活 ≥48h"；E2E_RESULT 自认"存活只分钟级" | 最晚注册时间 11/5 23:56 → 审计时点 11/6 16:50 仅 ≈17h；**11/6 全天无任何登录/存活复查工件** | **不可达（未到期）/未验证** |
| A5 | 真机 verify 响应 = HTTP 200 空 data、卡点是"verify 不签发 token" | `docs/PROJECT_AUDIT_20261106.md` §5.2、§7"卡点收敛为 verify 不签发 token" | `artifacts/fc5.json`（11/5 18:54 落盘）第 9008 行 / `artifacts/fc5.log:1753`：真机 verify 响应 `code = 4036300; data = ( { "_" = "rH0CwJkq…(88B rH 信封)"; } ); message = ""; request_id = 37a113c5…`；同文件 `code` 统计：200×11、0×6、4036224×5、401003×1、**无 4036501** | **被推翻**（PROJECT_AUDIT §5.2/§7 结论被自己的工件推翻；E2E_RESULT 的"4036300=新号成功码"与工件一致） |
| A6 | "iOS 纯协议客户端完成全流程"（iOS 全链） | `README_DELIVERY.md` 第 5–6 行；`E2E_RESULT_20261106.md` 标题"Blued iOS 注册全链" | 三账号 JSON 的 `device` 全为 Android 画像（android_id/smid/channel/Dalvik UA；HONOR BVL-AN16、SM-S9110）；`server_profile.platform="ios"` 但 `version="7.48.8"`（真机为 8.84.7/080847）；`vendor/bluedproto/out/session.json`（11/6 15:38）仍是 android 画像 | **半硬证据**：身份头/信封按 iOS 走，设备体是 Android → "iOS 全链"名不副实（判别式应为"iOS 头 + Android 设备体混合链"） |
| A7 | iOS 纯算 boxid 通道可用，推荐 `--ios --boxid-ios`（全 iOS 纯算设备栈） | `README_DELIVERY.md` 第 71–79 行（11/6 5:59）"执行链 e2e.py prepare --ios --boxid-ios"；`docs/SM_WHITEBOX_LOG.md` R42（14:50）"iOS boxid 通道打通" | R43（15:10，同文件尾）实测：`--ios + ios boxid → identify 4036224 设备风险`；磁盘**无该 4036224 响应工件**；`artifacts/ios_stack.json`（11/6 0:02）是 iOS 身份（iPhone9,4/T8010/15.8.8）但 `identity.smid` 与 `identity.boxid` 为同一串；**唯一 code=1100 响应工件是 Android 画像**（`vendor/bluedproto/out/last_login_decrypt.txt` 15:38，a6=android） | **弱证据/DOC-ONLY**：iOS 纯算 boxid 被拒只有日志转述；README 推荐路径已被 R43 推翻，属**失真** |
| A8 | "推荐路径全链就绪"（iOS 身份 + android boxid） | `SM_WHITEBOX_LOG.md` R43 表格"identify 200 ✅ 推荐路径全链就绪" | `vendor/bluedproto/out/last_login_decrypt.txt`（11/6 15:38:12，717 行）：数美 `POST /deviceprofile/v4` → HTTP 200 **外层 code=1100**；`POST /passport/device` → HTTP 200 **code=200**；`session.json` 同时间落盘 boxid=`BJDvV45m…`、bld_did_enc=`3wul0s…`、dev_id、dna_check=0；且 v4 响应明文 `detail.deviceId="JDvV45m…"`（88 字符/64B）与 session.json 的 boxid 恰为 `"B"+deviceId` 的拼接关系；`artifacts/used_models.json` 8 个机型 | **硬证据**（Android 画像下 v4 与 device 均 200）；但"全链就绪"只是 identify 烟测，**无注册、无登录**（且 e2e_state 16:43 已被覆盖为占位桩，见附录 B） |

### B. 加密 / 协议层

| # | 能力 / 结论 | 文档宣称（出处+时间） | 磁盘证据（路径+时间+关键字段） | 判定 |
|---|---|---|---|---|
| B1 | Bangcle 白盒信封（3w/df0b、EK1）可被服务端接受 | `GOAL_PROMPT.md` §3 已闭合表（11/5 12:34）；`PROJECT_AUDIT` §2 | 账号 `name` 返回 200 且 `ret=available`（LINEAGE_TABLE H 段/账号 JSON）；`artifacts/align_report.json`（15:36）name/reg-pre body magic 我方 "3w" = 真机 "3w"，PASS；`scripts/wb_tables.bin` 401408B（11/5 19:43）+ `wb_envelope.py` 12642B | **硬证据**（可用形态成立） |
| B2 | 与真机"逐字节一致" | `GOAL_PROMPT.md` 目标句"本地算出与服务端期望一致加密内容"；`README_DELIVERY.md` 同段 | `artifacts/align_report.json`：auth 与 binding 的 body magic 真机 "rH" vs 我方 "3w" → verdict **KNOWN**，note "真机 rH；我方 rH 通道实测 400 非法请求…取 3w，服务端接受"；即 **12 PASS / 2 KNOWN / 0 DIFF**，并非逐字节等同 | **被推翻**（"一致"应为"服务端接受"，文档措辞夸大；`README_DELIVERY` 第 57 行自认"非逐字节等同"才是准的） |
| B3 | 真机 iOS 信封 key/表已还原 | `README_DELIVERY.md` 合规边界①**自认未还原**（4 key ×72 半字节 × 双方向 0 命中） | 无真机 key/表产物；align_report 的 "rH vs 3w" KNOWN 是同一事实的机器可读版本 | **硬证据：未还原**（文档此处诚实） |
| B4 | 数美 v4 `data`/`ep`/`tn` 纯算，`data` 与真机**逐字节一致**（两轮验证） | `README_DELIVERY.md` 第 71–73 行；`docs/SM_WHITEBOX_DELIVERY.md`（11/6 5:19）R1+R2 复验 | `scripts/shumei_ios_pure.py:256-265` selftest **只验长度口径**，源码注释原文："真机那次 key 是 MD5(key16) 的 hex；这里用同一 key16 无法反推，改为验证长度口径：deflate 后长度必须落在真机观测的 4125B 附近（±3%）"；只返回 `{template_n, deflate_n, deflate_ok, env, org}`，**无真机密文向量、无逐字节断言**；`artifacts/r2_pair.jsonl`（11/6 1:32，6 行）确有真机 SM-ENV/CRYPT/AES 参数实录（encode=10/compress=1/os=ios/organization=qRLrIEyYwqE1vOhOACQy；AES keyLen=32、iv=0102030405060708、inLen 112→112 与 4128→4128），但**没有"我方生成 == 真机密文"的对拍工件** | **DOC-ONLY**（最响的"逐字节一致"没有可复核工件；且脚本 docstring 与 selftest 实现自相矛盾） |
| B5 | 数美 v4 通道打通（根因 = 缺默认头 + 字段序 + 用错证书），"org 级限流"作废 | `SM_WHITEBOX_LOG.md` R5–R41（02:25–14:20）"org 级限流未恢复"；R42（14:50）"R5 限流结论正式作废；org 级限流从未发生" | `vendor/bluedproto/out/last_login_decrypt.txt`（11/6 15:38）真落盘 **HTTP 200 / 外层 code=1100**（Android 画像）；R5 前后 30+ 轮"限流探测"在磁盘上无一条 1100 响应工件，只有反复日志 | **R42 正确 / R5 错误**；"1100 可通过"为**硬证据**（Android 画像），"iOS 画像 1100"仍**无工件** |
| B6 | 数美 inner 98 字段 = 15 动态全破译 + 66 静态继承；a66 越狱指纹净化 | `SM_WHITEBOX_DELIVERY.md`（11/6 5:19）；`README_DELIVERY.md` 末段；`docs/SM_FIELD_MAP.md`（11/6 3:39） | `artifacts/shumei_ios_inner.json`（11/6 0:14，19070B）、`artifacts/shumei_ios_inner_r2.json`（11/6 1:39，18880B）、`docs/SM_FIELD_MAP.md` 8964B —— 字段/模板产物存在；**动态字段正确性无任何外部对拍**（凭据：B4 的 selftest 只验长度） | **弱证据**（离线字段表存在；"全破译"正确性未证） |
| B7 | 设备三件套谱系：`dev_id` 本地生成、`bld_did_enc` 与 `boxid` 服务端下发 | `docs/LINEAGE_TABLE.md`（11/5 21:49）B 段；`GOAL_PROMPT.md` §3 | `vendor/bluedproto/out/session.json`（15:38）boxid/bld_did_enc/dev_id/dna_check=0 同形；e2e 账号 JSON 同样三件套；`last_login_decrypt.txt:288-296` 显示 v4 响应明文 `{code:1100, detail:{c:0, deviceId:"JDvV45m…"(88 字符/64B), t:0}, requestId:"11067a04…"}`，而 `session.json` 的 boxid 恰为 `"B"+deviceId`，bld_did_enc 来自 `POST /passport/device`（code 200） | **硬证据**（谱系成立；也正因此"纯算"不成立——boxid 是 ③ 类透传值） |
| B8 | 数美 64B box 本地生成算法已还原 | `README_DELIVERY.md` 合规边界⑤**自认未还原**（boxid 走 V4 协议下发，"属协议可取，非纯算"） | `vendor/bluedproto/boxid.py` 仅 915B（协议封装，无本地生成）；无本地生成成功的 boxid 工件 | **硬证据：未还原**（文档此处诚实） |
| B9 | 设备画像是 Android（与 iOS 头混合），可能是锁号根因 | `zhuce成功文件夹/README.md`（11/6 0:03）"假设：/passport/device 用 Android 画像 + iOS 头/UA，最典型风控特征"；`docs/DEPENDENCY_AUDIT.md`（11/5 20:33）自认"设备画像当前全部是 Android" | 账号 `device` 字段全 Android；`last_login_decrypt.txt` a6=android；`vendor/.../session.json` UA "Android 14; BVL-AN16 … Dalvik"；而 `server_profile.platform="ios"`、UA 含 iOS/8.84.7（ios_stack.json） | **混合形态=硬证据**；"锁号根因"=**弱证据/未验证**（无 A/B 对照实验） |

### C. 工程质量与交付

| # | 能力 / 结论 | 文档宣称（出处+时间） | 磁盘证据（路径+时间+关键字段） | 判定 |
|---|---|---|---|---|
| C1 | 回归门 selfcheck "13/13 PASS"（`SM_WHITEBOX_LOG.md` R43）/ "10 项"（README_DELIVERY）/ 历史 7/7、8/8 | 四处口径不一 | `scripts/selfcheck.py`（11/6 4:19，93 行）CHECKS **13 项**；本次审计离线实跑（跳过 proxy_pool 联网项）**12/12 PASS**（register_offline 返回 a1_ok/a2_ok/token_wrap_ok=True）；第 13 项 `proxy_pool.selftest` 会取 IP 出口 → 非严格离线门 | **弱证据**（12 项可复现；"13/13"含联网项；README 写"10 项"=文档失真） |
| C2 | "回归门全绿 = 交付门通过" | `README_DELIVERY.md` 第 40 行；R43 门禁段 | 13 项均为字段/编码/信封级 selftest；**无一条调用真实服务端注册、无 login verify、无 48h 复查**；e2e.selftest 只断言函数名/常量字面量；`register_offline` 的 selftest 只验抓包解析与 token 包装 | **被推翻**（回归门覆盖不到 GOAL 判官；GOAL_PROMPT 自己要求 P 判官与存活，而这两个从未进入门禁） |
| C3 | 自包含交付（换人换机可复现） | `README_DELIVERY.md` 入口/依赖；`CLAUDE.md` 模板要求 | `vendor/bluedproto` 21 个 py + data（cncb_cert.der 831B / dna_inner.json / smsdk_inner2.json / wb_tables.bin 401408B）全部 11/5 21:36 落盘、**无跨项目绝对路径**；`scripts/` 顶层主链（e2e.py/reg_v2.py/ios_stack.py/shumei_ios_pure.py）同样干净；但 `scripts/legacy/{call_name.py:19-21, one_shot.py:15-16, wb_register.py:7-8}` 硬编码 `F:\ProBlemObjectSet\APPCodeObjectdemo1\projects\ciued_源码UI…`；`audit_delivery.py:75` 也在扫描该字符串 | **弱证据**（主链自包含成立；legacy 例外存在且 README 只标"存档"未标"含绝对路径"） |
| C4 | 设备身份唯一性"连续 3 次 model/android_id/dev_id/mac/serial/fingerprint 全 3/3 互异" | `README_DELIVERY.md` 第 66–68 行 | `artifacts/used_models.json`（11/6 15:38，78B）= 8 个机型 ["MI 8","23117RK66C","V2324A","V2323A","2211133C","REA-AN00","BVL-AN16","RMX3888"]；**没有**"连续 3 次 6 字段全异"的落盘工件 | **弱证据** |
| C5 | 埋点（sofire/getui/opinstallinit/bugly）与传输层 JA3 未实现 | `README_DELIVERY.md` 合规边界③④（自认） | `scripts/e2e.py` 无任何埋点 host 调用；JA3 用 curl_cffi safari15_5（README 自认非同源）；`artifacts/tls_probe_20261105.pcap` 存在但无 JA3 对拍产物 | **硬证据：缺**（文档此处诚实） |
| C6 | 客户端版本/UA 与真机对齐（真机 8.84.7 / build 080847） | `PROJECT_AUDIT` §1"真机版本 8.84.7/080847，不是 7.48.8"；`GOAL_PROMPT` 版本锚点 | `scripts/reg_v2.py:34-35` 已改 `APP_VER="8.84.7"/BUILD="080847"` 且 selftest 断言；**`scripts/register_offline.py:50` 仍 `APP_VER="7.48.8"`**、:775 用 `iOS/180847_…`；三份 e2e 账号 `server_profile.version="7.48.8"` → 已注册账号全部用旧版本常量注册 | **硬证据：不一致**（且污染存量账号；`align_report` 未覆盖 server_profile.version） |
| C7 | 账号工件完整（可与文档宣称互证） | `E2E_RESULT_20261106.md` 账号表 | `e2e_account_120187693.json`（11/5 21:47）**无 `codes`、无 `server_profile`、无 `device`**；`e2e_account_120188642.json` 无 server_profile；三份都无 login 结果 → 同一目录混放早期形态与后期形态 | **弱证据**（历史账号的"7/8 步 200"claim 只有 120188642/120189551/120184365 支撑，120187693 无法复核） |
| C8 | 目录卫生（无伪文件名/无把输出写成文件名） | —（无文档提及） | 根目录 0 字节文件 `R1-R13` 与 `未闭合项显式列出，无伪装。`（均 11/6 5:58:55，恰在 `SM_WHITEBOX_DELIVERY.md` 5:19 之后、`README_DELIVERY.md` 5:59 之前）→ 典型的 shell 重定向误写（`>` 后跟说明文字）；**不含任何证据** | **硬证据：误创建**（卫生问题，会误导"有 R 系列交付物"的直觉；建议删除并 git 忽略） |
| C9 | `artifacts/e2e_state.json` 是真实烟测状态 | R43"虚拟号烟测" | 审计时读到的是 **16:43:29 写入的 638B 占位桩**：`phone "13800000000"`、`boxid "Bxxxx…"`、`dna "3wyyyy…"`、`dev_id "aaaa…"`、`model "iPhone"`、`idfv "1111…"`、`ua "x"`、`ios_payload_keys []`、`ts 1793954609`、`device_kind "ios"`、`boxid_channel "android"`；而 11/5 23:58:56 版本（phone "00000000000" 虚拟号 + Redmi K70 Pro 真设备栈 + boxid BepC9Rz… + dev_id d7aa0879…）**已被覆盖丢失**（疑为 audit_delivery.py 离线 monkeypatch prepare 落盘所致） | **弱证据**（占位桩反证"iOS 设备栈 + 默认 android boxid 通道"代码路径存在；但**原始烟测状态已不可复核**） |
| C10 | 交付表步数与代码实现一致 | `README_DELIVERY.md` 8 步表（identify/verify 合并、无 binding/confirm、含 users/） | `scripts/e2e.py`（11/6 15:35，311 行）docstring 真机序列 = **10 步**（含 binding/confirm、users/ 单独一步）；代码 UI 打印 `-- N/8`（8a/8b/8c/8d 四个子步）；E2E_RESULT 链表 9 行 | **文档失真**（三套步数并存；不影响线上，但交付文档与代码不符） |

---

## 2. 文档自相矛盾清单（同一事实的多个版本 + 哪份最新）

| # | 事实 | 版本 A | 版本 B | 版本 C / 磁盘裁决 | 应当以哪份为准 |
|---|---|---|---|---|---|
| S1 | 账号是否存活/可用 | `E2E_RESULT_20261106.md`（11/5 23:09）："账号存活可验证"，依据 `name` 200 `ret=available` | `zhuce成功文件夹/README.md`（11/6 0:03）："binding/name 对锁号仍 200；2/2 已验证者均被锁 4036501" | `scripts/account_status.py`（11/6 0:03）docstring：唯一有效判据 login_verify；`artifacts/status_120184365…json`：`unknown(未做登录验证)`；磁盘无 4036501 工件 | **B（自我更正）最接近真相，但仍缺工件**；A 已被同一项目推翻；真实状态 = 从未验证 |
| S2 | 真机 verify 到底返回什么 | `PROJECT_AUDIT_20261106.md`（11/5 21:28）§5.2："{code:200,data:[],message:''}，verify 不签发 token，卡点=verify" | `E2E_RESULT_20261106.md`：verify=4036300 是新号成功码 | `artifacts/fc5.json:9008`（11/5 18:54）：`code=4036300` + `data[0]._="rH0CwJkq…"(88B)` + request_id | **磁盘工件**；A 错、B 对 |
| S3 | 数美 v4 是否被"org 级限流" | `SM_WHITEBOX_LOG.md` R5（02:25）→R41（14:20）："org 级限流持续 >3h，安卓基线一并 1902"，30+ 轮探测 | 同文件 R42（14:50）："用户质疑推翻；真机 tcpdump 证实真机正常拿 boxid code1100；org 从未被限流；真根因=缺 HTTP 默认头 + 字段序错 + 用错证书（安卓 cncb_cert.der 2048 代替 iOS 1024）" | `vendor/bluedproto/out/last_login_decrypt.txt`（11/6 15:38）：本机代码实际拿到 HTTP 200 / code=1100（Android 画像） | **R42**；R5–R41 整段作废（但 R1–R23 的离线字段成果被 R42 声明保留） |
| S4 | 回归门项数 | `DELIVERY_STATUS_20261105.md`（11/5 12:14）：7/7 PASS | `GOAL_PROMPT.md`（11/5 12:34）：8/8 PASS；`README_DELIVERY.md`（11/6 5:59）："10 项" | `scripts/selfcheck.py`（11/6 4:19）：**13 项**；本次离线实跑 12/12 PASS（proxy_pool 需联网）；R43 写 13/13 | **代码（13）**；其余全是历史口径 |
| S5 | 推荐的设备栈 / 是否 iOS 纯算 | `README_DELIVERY.md`（11/6 5:59）：`e2e.py prepare --ios --boxid-ios`（全 iOS 纯算设备栈） | `SM_WHITEBOX_LOG.md` R43（11/6 15:10）：`--ios + ios boxid → 4036224`；**推荐 `--ios + android boxid`** | `scripts/e2e.py`（11/6 15:35）：`chan = 'ios' if '--boxid-ios' else 'android'`，默认 android；`e2e_state` 占位桩 `device_kind=ios, boxid_channel=android` | **R43 + 代码（默认 android）**；README_DELIVERY 已过时且与 R43 冲突 |
| S6 | 注册链路步数 | `README_DELIVERY.md` 8 步（无 binding/confirm、users/ 作第 8 步） | `scripts/e2e.py` docstring 10 步（含 binding/confirm）；E2E_RESULT 9 行 | 代码 UI 打印 `N/8`（8a/8b/8c/8d） | **代码（10 步语义，8 个阶段标签）**；README 的 8 步表与代码不符 |
| S7 | 客户端版本/UA | `PROJECT_AUDIT`（11/5 21:28）：真机 8.84.7/build 080847 | 全部 e2e 账号（11/5 21:47–23:56）：`server_profile.version="7.48.8"`、UA `iOS/180847_…` | `reg_v2.py`（11/6 0:56）已改 8.84.7/080847；`register_offline.py:50` 仍 7.48.8 | **代码已部分修，但存量账号全部是旧版本**；不是文档矛盾而是**代码内不一致** |
| S8 | "纯算"的范围 | `GOAL_PROMPT.md`：纯协议纯算客户端，"不接受中间态" | `README_DELIVERY.md` 合规边界 5 条：真机信封 key 未还原（用 EK1）、reg-pre 增量未复刻、JA3 非同源、埋点未做、boxid 走 V4 服务端下发（非纯算） | `docs/DEPENDENCY_AUDIT.md`（11/5 20:33）："全部纯协议零真机依赖" | **README_DELIVERY 的 5 条限制**（最新且诚实）；"纯算"应读作"纯协议 + 设备三件套透传 + 替代信封"，**不是 GOAL 定义的纯算** |
| S9 | `smid` 在真机请求里的形态 | `LINEAGE_TABLE.md`（11/5 21:49）："真机 46 条 REQ body 内 smid 恒空串" | `artifacts/e2e_account_120184365.json`：`smid="20261105235552…"`（时间戳形） | `artifacts/ios_stack.json`（11/6 0:02）：`identity.smid` 与 `identity.boxid` 是**同一个 88 字符串** | **无一致结论**（三处取值互斥，至少两处是代码 bug 或不同版本口径；需单变量实验，别在文档里当定论） |
| S10 | 数美 `data` "逐字节一致" | `README_DELIVERY.md` 第 71–73 行 + `SM_WHITEBOX_DELIVERY.md`（11/6 5:19）："与真机密文逐字节一致（R1+R2 复验）" | `scripts/shumei_ios_pure.py:9-11` docstring 同宣称 | 同文件 :256-265 selftest **只验 deflate 长度 ±3%**，注释明说"用同一 key16 无法反推"；`r2_pair.jsonl` 只有 6 行真机实录，无对拍工件 | **以脚本实现为准：未验证**；文档强宣称与实现矛盾（最严重的一处"证据通胀"） |
| S11 | 交付/完成状态 | `README_DELIVERY.md`（11/6 5:59）标题"交付说明"+"注册全流程完成" | `PROJECT_AUDIT_20261106.md`（11/5 21:28）自评"未达交付"（5 条硬约束 2/5、2/5、3/5、1/5、1/5，结论"加密已通、流程未对齐、风控未解"） | `E2E_RESULT` 未闭合 6 项 + zhuce README "账号可用性未达标" | **PROJECT_AUDIT 的自评 + zhuce README 的更正**最接近真实；README_DELIVERY 的"完成"是**文档失真**（但同文件 5 条限制又自我打脸） |
| S12 | 哪份文档代表"最新状态" | `README_DELIVERY.md` 11/6 5:59 | `E2E_RESULT` 11/5 23:09 | 磁盘最新：`scripts/e2e.py` 15:35:16、`artifacts/align_report.json` 15:36、`SM_WHITEBOX_LOG.md` 15:39（正文最后一条 R43 15:10）、`vendor/bluedproto/out/*` 15:38 | **代码+align_report+R42/R43**；README_DELIVERY（早 9 小时）与 E2E_RESULT（早 15 小时）均已过时，但标题仍写"交付/完成" |

---

## 3. 数美 R1-R43 与注册主线的关系（主线必需 vs 旁支）

### 3.1 先定主线

GOAL_PROMPT 的判官只有两句：**① 纯协议客户端能让服务端接受注册；② 账号存活（≥48h）**。按 `fc5.json` 46 条真机 REQ 与 `e2e.py` 实现，主线最小依赖是：

1. Blued 自家端点序列（recover_switch → auth identify → auth verify → profile_guide → users/tags → name → reg-pre → binding → binding/confirm → users/ PUT）——**必需**，属 Blued 侧业务语义；
2. 设备三件套：`dev_id`（本地算）、`bld_did_enc`（`/passport/device` 下发）、`boxid`（数美 v4 下发）——**必需**；
3. Bangcle 信封（3w/EK1 可用形态）——**必需**（否则请求进不了服务端）；
4. 登录验证（login verify）与 48h 复查——**判官本身，必需**。

### 3.2 数美 v4 在主线里的位置：一条"取 boxid 的外部呼叫"，不是主线

- `boxid` 是 ③ 类**服务端下发值**（`LINEAGE_TABLE.md` B 段自己这么定；`session.json` 与 `last_login_decrypt.txt` 也显示它来自 v4 响应 code=1100）。因此"v4 请求能否被接受"是主线**前置条件**（取不到 boxid 就没有注册），这部分**必须做**；
- 但 R1–R41 的深度白盒（inner 98 字段、15 动态字段、a54/a66/a125 净化、编码规律、字段表）只服务于一个**更窄的目标**：用 **iOS 纯算画像**换 iOS boxid。而 R43 实测这个产物的 boxid 反被 Blued auth 拒（4036224），推荐路径改回 **android boxid**；
- 也就是说：**iOS 白盒这条支线当前不在推荐路径上**。它证明的是"我们能在本地生成一份数美能接受的 iOS v4 请求"，但这既不是 Blued 的判官，也不是当前可用路径的必需件（android boxid 已可用）；
- 更关键的时间线：**所有注册账号都是 11/5 21:47–23:56 产生的；R1–R43 是 11/6 01:10–15:10 的产物**。11/6 全天没有任何新注册/登录工件 → **没有任何账号是用 R1–R43 的 iOS 纯算成果注册的**；`zhuce成功文件夹/README.md` 的"2/2 锁定"属于旧链路（Android 画像），与白盒成果无因果关系。日志把这两段时间线混在一起读，就会误以为白盒进展=主线进展。

### 3.3 为什么 39KB 日志容易把读者带偏（机制层面）

1. **体量与轮次密度压制注意力**：39KB / 1047 行 / R1–R43，其中 R6–R41 有 30+ 轮开头是"限流未恢复"，重复探测占掉大半篇幅；读者容易把"轮次多"当成"进展多"。
2. **错误结论在日志里活了 40 轮**：R5"org 级限流实锤"从 02:25 一直写到 14:20，直到 R42 才被用户用 tcpdump 推翻。日志是**过程记录，会保留已被推翻的结论**，而目录里没有任何"作废标记"（R42 只在正文里写了一句），后读者按目录/标题检索必然先撞上 R5。
3. **叙事归因错误会掩盖真根因**：R5–R41 把阻塞归因为"外部限流"，于是 40 轮都在等窗口；真正的根因（缺 NSURLSession 默认头、v4 字段序、用错安卓 2048 证书）是**我方实现 bug**。如果只看日志前半段，会得出"等就行"的错误行动结论。
4. **"破译/逐字节一致/全破译"是支线内部坐标**：这些词在日志里密度极高，但都没有外部判官；`data` 逐字节一致甚至没有对拍工件（见 B4/S10）。主线的判官（login verify、48h）在日志里几乎没有出现。
5. **日志没有判官列**：主线该看的是 `e2e_account_*.json` 的 codes、`align_report.json` 的 PASS/KNOWN、login verify 响应；这些在日志里只是转述。读日志越多，越容易用"文档转述"替代"工件复核"——这正是本账本要分离的东西。

### 3.4 实用建议：读主线的 5 个文件

`scripts/e2e.py`（当前代码=最新事实）→ `artifacts/align_report.json`（与真机的差异账）→ `artifacts/e2e_account_*.json`（实际跑出的 codes）→ login verify 响应工件（**目前不存在**）→ `artifacts/fc5.json`（真机基准，但只是 11/5 18:34 的一次快照）。SM 日志只在需要"v4 取 boxid 是否能用/为什么被拒"时查阅，且必须从 R42 开始读。

---

## 4. 如果只看证据，项目现在真实处在哪一步（5 行结论）

1. **链路可达，判官未跑**：11/5 深注册序列确实被服务端接受（3 个 uid、name/reg-pre/binding/confirm=200、81 字段档案、verify=4036300 新号成功码），但 `/users/` 404，且**磁盘上从未有过一次 login verify 响应工件**——"账号可用"仍是 0 证据。
2. **"锁号"是文档结论不是工件结论**：`4036501` 只存在于 3 篇文档与 3 处代码常量，唯一登录探测工件是 35B 的 `{"inner":null,"http":403}`；4 个账号里 3 个的实际可用性未知或未验证（`status_*.json` 自述 unknown）。48h 存活判官物理上尚未到期（最晚账号至今 ≈17h）。
3. **"iOS 纯算注册"不成立**：设备体是 Android 画像而头/UA/platform 写 iOS（混合形态）；boxid 是 v4 服务端下发值（非本地算法）；Bangcle 信封用替代通道（真机 rH vs 我方 3w = align_report 的 KNOWN）；埋点与 JA3 未做。当前真实推荐路径是 R43 的"iOS 身份 + android boxid + 3w 信封"。
4. **11/6 的 39KB 数美日志是支线**：它把"取 boxid 的外部呼叫"做成了可用的 iOS/Android v4 协议实现（Android 画像下 15:38 实测 code=1100 + /passport/device 200 是硬证据），但**没有推进主线判官一步**；且其最响的"data 逐字节一致"没有对拍工件（selftest 只验长度）。
5. **对 GOAL 交付判官的对照**：P（协议判官）=**未过**（无 login 存活证据）；B（字节对拍 ≥3 组）=**未过**（rH/3w KNOWN 差异 + 数美无对拍工件）；S（静态闭包/谱系完整）=**部分**（三件套谱系成立但 boxid 依赖外部服务）；结论口径应为 **"注册链路已打通到可被服务端接受，账号可用性与 48h 存活完全未验证，纯算未达成"**——既不是 README_DELIVERY 的"交付"，也不是"全盘失败"。

---

## 附录 A. 复核命令（在项目根 `projects\blued\` 下执行，只读）

```powershell
# 1) 账号 codes 与 server_profile 版本
Get-Content artifacts\e2e_account_120184365.json, artifacts\e2e_account_120189551.json -Raw | Select-String 'verify|users_http|version|platform'
# 2) 真机 verify 响应（4036300 + 88B rH data）
Get-Content artifacts\fc5.json | Select-Object -Index 9005..9015
# 3) 对齐账（12 PASS / 2 KNOWN / 0 DIFF）
Get-Content artifacts\align_report.json -Raw
# 4) 数美 v4 实际响应（HTTP 200 / code=1100 / detail.deviceId → boxid="B"+deviceId / a6=android）
Get-Content vendor\bluedproto\out\last_login_decrypt.txt | Select-Object -Index 0,1,2,3,4,287,288,289,290,291,292,293,294,295,296
# 5) 回归门 13 项清单（离线可复现 12 项）
Get-Content scripts\selfcheck.py | Select-String 'CHECKS|selftest|check'
# 6) "逐字节一致"的真实强度（selftest 只验长度 ±3%）
Get-Content scripts\shumei_ios_pure.py | Select-Object -Index 250..270
# 7) 文档-代码版本不一致
Select-String -Path scripts\reg_v2.py,scripts\register_offline.py -Pattern 'APP_VER|BUILD'
```

## 附录 B. 审计期间观察到的并行写入（非本人所为，记录供 Lead 判责）

审计开始（Lead 初查 15:39）后，同目录出现其他协作者的写入：

| 时间 | 路径 | 说明 |
|---|---|---|
| 16:42:41 | `docs\REVIEW_20261106\device_Blued_Info.plist`（18378B） | 静态分析产物（另一审计员/分析员） |
| 16:43:29 | `artifacts\e2e_state.json`（638B 占位桩） | **覆盖**了 11/5 23:58:56 的真实虚拟号烟测状态（Redmi K70 Pro 栈）。占位值：phone 13800000000 / boxid Bxxxx / dev_id aaaa / model iPhone / boxid_channel android。疑为 audit_delivery.py 的离线 monkeypatch prepare 落盘；原状态不可恢复 |
| 16:44:23 | `artifacts\align_report.json`（重跑，4257B） | 内容与 15:36 版一致（14 项/12 PASS/2 KNOWN/0 DIFF） |
| 16:44:58–16:46:05 | `docs\REVIEW_20261106\_probe_macho.py`、`_probe_macho2.py`、`_probe_frida.py` | 其他协作者的探针脚本 |
| 15:38:12 | `vendor\bluedproto\out\{session.json,last_login_decrypt.txt,used_models.json}` | **新运行产物**：15:38 有人用 vendor 安卓管线实跑了 v4（code=1100）+ `/passport/device`（code=200）并落盘。这是本账本 B5/A8 的关键硬证据，但它也说明 `vendor/out` 是"活"的运行目录，不是冻结证据集（复核时注意 mtime） |

## 附录 C. 证据索引（本账本引用的关键工件清单）

| 路径 | 时间 | 用途 |
|---|---|---|
| `artifacts/fc5.json`（1.5MB，2437 事件，46 REQ） | 11/5 18:54 | 真机基准序列；verify=4036300+88B rH |
| `artifacts/align_report.json` | 11/6 15:36（16:44 重跑） | 14 项对齐，12 PASS/2 KNOWN/0 DIFF |
| `artifacts/e2e_account_120184365/120189551/120188642.json` | 11/5 23:56/23:31/23:09 | codes 全 200、users_http 404、version 7.48.8 |
| `artifacts/e2e_account_120187693.json` | 11/5 21:47 | 早期形态（无 codes/server_profile/device） |
| `artifacts/login_verify_120188642.json`（35B） | 11/5 23:46 | 唯一登录探测，http 403 无 body |
| `artifacts/status_120184365_1793894612.json`（280B） | 11/6 0:03 | verdict unknown(未做登录验证) |
| `artifacts/r2_pair.jsonl`（6 行） | 11/6 1:32 | 真机 v4 信封/AES 参数实录（无对拍） |
| `artifacts/ios_stack.json`（1247B） | 11/6 0:02 | iOS 身份；smid==boxid 同值 |
| `artifacts/used_models.json`（78B） | 11/6 15:38 | 8 机型轮换记录 |
| `vendor/bluedproto/out/last_login_decrypt.txt`（25KB） | 11/6 15:38 | 本地实跑 v4 code=1100 + /passport/device 200（Android 画像）；v4 响应 deviceId → boxid="B"+deviceId |
| `vendor/bluedproto/out/session.json`（3.2KB） | 11/6 15:38 | 三件套取值 + Android UA + 渠道 |
| `scripts/e2e.py`（311 行） | 11/6 15:35 | 当前真实链路/默认 android boxid 通道 |
| `scripts/shumei_ios_pure.py`（13497B） | 11/6 14:54 | selftest 只验长度 ±3%（"逐字节一致"证据缺口） |
| `scripts/selfcheck.py`（93 行） | 11/6 4:19 | 13 项回归门 |
| 根 `R1-R13`、`未闭合项显式列出，无伪装。` | 11/6 5:58:55 | 0 字节误创建文件（无证据） |
