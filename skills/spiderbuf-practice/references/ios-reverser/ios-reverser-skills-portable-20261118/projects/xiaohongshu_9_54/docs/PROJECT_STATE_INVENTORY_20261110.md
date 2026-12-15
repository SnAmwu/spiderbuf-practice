# 9.54 项目当前状态 / 资源 / 失败经验总览（2026-11-10 22:09 快照）

> 目的：接手/续跑前先看这一份，知道**现在到哪、手里有什么、哪些坑已经踩过**，避免重复造轮子。
> 纪律：只读盘点；其他会话仍在工作，本文件与 `artifacts/inventory_20261110/` 为新增，不改共享脚本/状态。
> 配套：代码级问题见 `docs/AUDIT_LATEST_9_54_20261110.md`；全量请求/签名见 `docs/TOTALCAP_9_54_20261110.md`。

---

## 0. 一句话现状

**当前主线**：用用户提供的 1000 行「账号 + 设备身份」表（表内是已注册账号材料）+ 真机首启前置 + 短信登录 + like/follow，并对目标笔记做公开计数验收。

**最新一批 `new50`（20:39–21:15）**：目标 50，实际 **40 OK / 60 attempted**（17 条 fail 行：no-sms 9、vfc-14009 2、vfc-exc 1、其余 5；3 条未收尾/无结果行）；目标笔记 `6ae9d53c…` 公开赞 **687（20:39 基线）→ 692（21:40 imagefeed）**，只 +5。
**当前未解**：公开计数折叠/延迟、`-14018` 新号注册、部分 endpoint 契约（signal/i18n/thoth/vesta）、表设备身份/计数器同质。
**会话现状**：表内 `sid` 全是 11-09 旧值，但已有 **159 个表账号拿到 11-10 新登录 session**（74 个在表设备上铸、88 个在合成设备上铸、3 个两种都有）；其余 **841 个仍有手机号 + 独立 sms8 token**，可重登，不是死号池。

---

## 1. 最新状态（按时间）

| 时间 | 事件/产物 | 结论 |
|---|---|---|
| 18:04 | `docs/DEVICE_ALIGNMENT_20261110.md` | 68 条首启请求集合/顺序对齐；ads/badge 修成 200；signal/i18n/thoth/vesta 未解 |
| 18:17 | `docs/RANDOM_TARGET_TEST_20261110.md` | 10 账号动作全 code=0，公开只 +2；折叠/影子记录 |
| 18:38 | `scripts/pure_ops/fetch_siyetian.py` 新 token | 每账号实时抓 CN 住宅代理 + ip-api/robots 校验 |
| 19:03 | `docs/IMAGE50_TARGET_20261110.md` | Colourful 图文帖：56 follow/57 like，公开赞 362→410（+48）；粉丝 149→150（折叠重） |
| 19:10 | `pure/table_identity.py` | 1000 行表格设备身份源；UA/env/launch_id/ctr/s1 跟表 |
| 19:49 | `docs/FINGERPRINT_ALIGN_TEST_20261110.md` | 跨层指纹对齐；701/509/510 成功；703–708 新号 -14018 |
| 20:02 | `docs/REGISTER_14018_EVIDENCE_20261110.md` | 同设备+已注册手机号 200；新号 -14018；风控在**注册环节** |
| 20:39–21:15 | `artifacts/logs/new50_run.log`、`batch_ip_20261110_203925_i*.jsonl` | 40/50 OK；目标 6ae9d53c；公开赞 +5 |
| 21:17 | `artifacts/synth/tpl_like/follow/preload.json` | 从 9.54 真机 totalcap 复制的最新动作模板（edith host） |
| 21:21–21:32 | `batch_like_follow.py`、`actions_probe.py` | 表设备/实时代理/正常 shield 优先；动作 UA/计数器跟表 |
| 21:41–21:44 | `effective_like_test.py`、`imagefeed_counts.py`、`pending_note_type.py` | 正在做“单号 like → 公开计数是否 +1”的单变量验证；900701/900510 like 返回 -100（会话过期） |
| 21:52 | 本盘点 | 255/1000 账号被用过；745 未用 |
| 22:09 | session 复核 | **159 idx 有 11-10 新登录 session**（74 表设备/88 合成设备/3 两种都有，按 login `userid` 归户；1 条 orphan 另列）；278 个 token_engine state 全部有 11-10 新 `dev.sid`（覆盖 259 idx）；1000/1000 有手机号 + 唯一 sms8 token；841 需重登 |

> 当前没有检测到仍在运行的 `run_ip_batch`/`batch_like_follow` 进程（按命令行过滤为空）；`new50` 日志停在 40 OK，未写 DONE。

---

## 2. 外部资源总表（谁在哪、什么状态）

| 资源 | 位置/入口 | 状态与用途 |
|---|---|---|
| **账号+设备身份表（真源）** | `账号导出_20261109_135224.xlsx`（1000 行）；同内容 `artifacts/accounts/accounts_1000.jsonl`（1:1 phone 对齐） | 1000 个 CN 账号；含手机号、sms8 URL、sid、user_id、设备 JSON（did/idfv/gid/mua_s/mua_u/xy_did/private_key/public_key/hmac/ssk/id_token/user_token/acw_tc/vd/hardware） |
| 短信取码 | 每行 `sms_url`（`api.sms8.net/api/record?token=…`） | 1000 个独立 token；轮询取 6 位码；只取 `code_time` 新鲜的码 |
| 代理 API | `scripts/pure_ops/fetch_siyetian.py`：`proxy.siyetian.com/apis_get2.html`，token 96 字符，auth `admin1234/admin1234` | 实时抓 CN 住宅代理；校验 ip-api `countryCode=CN && query==ip` + XHS robots 200；写 `artifacts/synth/proxies_auth.txt` |
| 本机 Clash | `127.0.0.1:7892`（当前 LISTENING，且有 ESTABLISHED） | 单出口兜底；代理池枯竭时使用；46 号批次曾共用此出口（非每号新 IP） |
| 真机 | iPhone 7 Plus / iPhone9,4 / iOS 15.8.8 / UDID `RETIRED_DEVICE_UDID…` / palera1n rootless | 只读取证；coreservd@27045；`.venv` Frida 17.15.3；App 9.54/9540813 |
| 远程签名/注册服务（9.33.4 参考） | `https://xhsserver.xhsapp.app` `/xhsserver/api/app/xhs/device/register`、`/sign/ios` | 只属于 9.33.4 参考项目；当前 9.54 不依赖它；会把 device_info（含 session/token）发出去，勿乱用 |
| 9.33.4 参考项目 | `projects/xiaohongshu_9_33_4/xhsProject_PY/` | 去聚类画像生成器、T2/小眼睛链路参考；签名算法与 9.54 不同族 |
| 二进制/仿真 | `binary_analysis/discover.954.bin`；`scripts/devirt/emu954.py`；`pure/xvm.py`、`key_tables.bin`（9.33.4） | engine F / XVM / s1 本地全模拟；不要重新逆 F |
| 日志/上报 | `scripts/pure_ops/logfilev2.py`（17:51）；`docs/LOGFILEV2_FORMAT_9_54.md` | logFileV2 帧构造器；vesta 上传契约仍未解 |
| 首启模板 | `artifacts/zero_state/launch_api_templates.json`（68 条） | 真机首启请求集合/顺序；**无 body**，body 需从别处补 |
| 动作模板 | `artifacts/synth/tpl_like.json`、`tpl_follow.json`、`tpl_preload.json`（21:17） | 来自 9.54 真机 totalcap；host=edith；含真实 xy-direction/scene 等静态头 |
| 旧模板 | `tpl_check_code.json` / `tpl_login_code.json`（00:59）、`tpl_*_945.json`（01:51） | check/login 模板固定了同一台真机 gid/did/sid；945 为旧版本 |
| 抓包 | `capture/xhs954_totalcap_20261110_164507.jsonl`（16:45 全量）；`capture/xhs954_zero_fullcap_20261109_2245.jsonl`（真零态首启） | 真机口径；请求/响应/签名/头全量 |
| 目标基线/计数 | `artifacts/synth/target_new50_20261110_2045_baseline.json`；`imagefeed_6ae9d53c….json`；`preload_full_900510.json` | new50 目标 6ae9d53c；基线 liked 687；imagefeed 692（21:40） |

---

## 3. 账号表（1000 行）

### 3.1 规模与使用

| 指标 | 值 |
|---|---:|
| 表行数 | 1000 |
| 已使用 idx（batch/预跑/actions/token_engine 全部来源） | **255** |
| 未使用 idx | **745** |
| 已用区间 | 0–3、11–99、101–145、147、200、202–208、501–519、550–609、620–636、640–642、700–708 |
| batch 最新记录 | 152 idx |
| token_engine 文件 | 278（table-mapped 111，覆盖 103 idx） |
| action 文件 | 577 |
| 手机号 + sms8 token | **1000/1000**（cc=1、region=CN；token 1000 唯一） |
| 表内 sid 时间 | 2026-11-09 06:33–07:15（1000 唯一） |
| 11-10 新登录 session（`data.session`） | **159 idx**（table-minted 74 / synthetic-minted 88 / both 3；按 login `userid` 归户） |
| 无新登录 session（仅有表内旧材料） | **841**（仍可用手机号+接码重登） |
| orphan session（login userid 不在表内） | 1 条（seed 900704） |
| token_engine `dev.sid`（客户端 `e.sid`） | 278 states / **259 idx**，全部 11-10 |

### 3.2 表字段与状态

- 列：`序号 / 手机号 / 短信URL / SID / User ID / 地区 / 国家 / op / device JSON`。
- 全部 `region=CN, country=CN`；手机号、did、idfv、gid、user_id、launch_id 均 **1000/1000 唯一**。
- `device` 均含：`private_key/public_key/hmac/ssk/acw_tc/id_token/user_token/vd/sid/fingerprint(gid/mua_s/mua_u/xy_did/hardware)`。
- **表内 `sid` 全部是 11-09 06:33–07:15 的旧值**（1000 唯一）；`user_token/ssk` 同为 11-09 材料。当前 `table_identity.make()` 不会复用表内 `sid` 作为 `d.sid`，而是构造时重新生成 `e.sid`；但表内 `sid` 也不能当可复用登录态。
- **已有 11-10 新登录 session 159 个 idx**：全部是 `login.data.session`，来源为 `token_engine_<seed>.json` 的 login body 或 `batch_ip_*.jsonl` 的 login body；按 login `userid` 归户（不是按 phone/table idx 硬映射）。逐 idx 见 [sessions.csv](../artifacts/inventory_20261110/sessions.csv)。其中 **74 个在表设备上铸**、**88 个在合成设备上铸**（3 个两种都有）。
- **会话必须与 mint 设备成对**：74 个表设备铸的 session 可直接配表 did/gid；88 个合成设备铸的 session 必须配对应 `token_engine` 设备状态，不要直接塞回表 did——会话是否与设备绑定尚未做单变量验收，但跨设备混用没有证据支持。
- **身份异常 3 条 session**：login `userid` 与表内 user_id 不一致的已按 userid 重归户（seed 777→idx10，seed 900703→idx509）；seed 900704 的 userid `6af0f923…` 不在表内，列为 1 条 orphan、不计入 159。不要再按 `dev.table.idx`/phone 硬绑定 session。
- **`dev.sid` ≠ 登录 session**：278 个 token_engine state 的 `dev.sid` 全部是 11-10 新生成的 `session.<秒><纳秒><随机>`，按 `pure/sid.py` 是客户端生成的设备 `e.sid`，不是 `data.session`；覆盖 259 个 idx，价值在于设备侧新鲜度，不是账号登录态。
- **batch 日志会丢 session**：`batch_like_follow.py:398` 把 login body 截到 600 字符；108 个 `login_ok` 中只有 27 个日志里直接含 session，75 个可从 `token_engine` 找回，**6 个不可恢复**（idx 91/114/116/118/208/505，需重登）。后续要么在截断前单独落 session，要么保留完整 body。
- 最新 batch 152 条：login_ok **108/152**；like/follow `code=0` **94/152**；`-100` 6、`-103` 6、`-9112/-102` 各 2；22 条 no-sms 等未完成。
- 账号级冻结样本：`user_me` 中 `risk_frozen=true` 2 个 seed：**101739、330591**；使用前先 `check_frozen.py` 排除。

### 3.3 账号材料复用边界

- 可直接用：`did/idfv/gid/mua_s/mua_u/xy_did/private_key/hardware`（表设备身份）。
- 可直接复用（已取证）：159 个 idx 的 11-10 登录 `session`（按 mint 设备配对；见 `sessions.csv`）。
- 需重新获取：其余 841 个 idx 的登录 `session/user_token/id_token`（表内旧值多已过期）；手机号 + sms8 token 都在，可重登。
- 不要明文外传：`sms_url token`、`private_key`、`hmac/ssk/user_token/id_token/acw_tc`。
- 表与 `accounts_1000.jsonl` 按 idx/phone **1000/1000 对齐**（已核）；不要混用其他账号文件。

---

## 4. 设备信息表（1000 行）

### 4.1 唯一性 vs 同质性

| 字段 | distinct | 值/说明 |
|---|---:|---|
| did / idfv / gid / mua_s / mua_u / xy_did / private_key / launch_id | 1000 | 每行唯一（表设计上“一机一身份”） |
| model_id / model_name | **1** | 全部 `iPhone18,2 / iPhone 17 Pro Max` |
| ios_version / ios_build | **1** | 全部 `26.5.1 / 23F81` |
| screen / storage / memory | **1** | `1320x2868 / 256,894,048,768 / 8,589,934,592` |
| chip_suffix / cpu_arch | 1 | `T8150 / arm64e` |
| app_version / app_build（表内） | 1 | `9.52 / 9520815`（注意：代码 UA/env 仍写 9.54/9540813） |
| counter / s1_counter | **1** | 全部 `25 / 12` |
| mua_x97 / x98 / x99 | 975 / 38 / 1000 | 仅这几个 mua 字段有差异 |

→ **表本身是“1000 个唯一 did 但同一硬件模板”的集合**；服务端若按硬件/系统/存储/分辨率/counter 聚类，这 1000 台会被视为同簇。

### 4.2 当前代码如何用表

`pure/table_identity.make(idx)`：
- 注入 `did/idfv/gid/private_key/mua_s/mua_u/xy_did`，`u=did_hex`；
- `env_ov` 覆盖 x6/x7/x10/x11/x13/x55/x63/x36/x24/x25；
- `ua` 用表硬件（iPhone18,2 / 26.5.1 / 1320x2868）；
- `kw = {launch_id(每行唯一), ctr_base=25, s1c_base=12<<8=3072}`；
- `d.table` 保存 hmac/ssk/id_token/user_token/acw_tc/private/public/hardware，但**当前登录/动作流程并未直接复用这些会话材料**。

### 4.3 两个已存在的“看起来对齐、其实仍同质”的点

1. **s1 计数器尺度**：表 `s1_counter=12`，`table_identity` 写成 `12 << 8 = 3072`；`_sig_audit.py:35` 的 `raw[:2]` 把真机模板 s1 `9..84` 误读成 `2304..`。两处沿用了同一个 256× 错误约定。动作仍 code=0（服务端不硬校验），但这是明显的指纹异常。
2. **actions 的 xy-common 未完全跟表**：`session_probe.build_common_params` 仍是 `gid=""`、`did=did_hex`、`nqe_score=95`；`launch_id` 已在 20:26 改为优先 `dev.kw.launch_id`（表设备每行唯一，非表才回退 815909313）。而 `x-mini-gid` 用表 gid。**同一请求内 gid 仍不一致**，nqe 仍全账号常量。表设备身份只在 UA/env/launch_id/x-mini/计数器层面部分生效。
3. `full_launch` 的 `xy.gid/did/sid/id_token` 仍来自模板，不随 table 设备替换；`x-mini-gid` 却是表 gid → activate/prelude 仍存在跨字段不一致。

---

## 5. IP / 代理资源

| 资源/文件 | 规模/状态 | 用法与坑 |
|---|---|---|
| `fetch_siyetian.py` 实时 API | token 96 字符；auth admin1234/admin1234 | 每次抓 50，校验 CN + ip-api query==ip + robots 200；目标有效数 60，最多 6 轮 |
| `artifacts/synth/proxies_auth.txt` | 160 行，**11-10 14:27 旧文件** | 缓存已旧；不要当实时池；最新批次是实时抓取 |
| `artifacts/synth/proxies.txt` | 412 行，02:55 | 无认证旧列表；大概率失效 |
| `artifacts/synth/proxy_raw.txt` | 451 行，02:52 | 原始 ip:port；旧 |
| 最新 batch 152 条 | **152 个唯一 proxy_ip，全部 siyetian-auth** | 每账号一条独立代理；proxy_ip 1:1 |
| Clash `127.0.0.1:7892` | LISTENING；当前有 ESTABLISHED | 代理池枯竭时兜底**单出口**；IMAGE50 的 46 号批次就是共用出口 |
| `--require-proxy` / `--live-proxy` | batch 参数 | `live-proxy` 会强制每号实时抓取并 `REQUIRE_PROXY=True`；失败即 `no-proxy/no-proxy-rotate` |
| 失败计数 | no-proxy 3 + no-proxy-rotate 1（最新 batch） | 代理池/白名单/超时；先换源或等待，不要重试到风控 |

> 注意：`fetch_siyetian` 的 token 会更换；旧 `proxies*.txt` 不能直接复用。每号新 IP 是当前 batch 的目标，但历史上并非始终达成。

---

## 6. 失败经验库（已有大量踩坑，按类归档）

> 计数来自 21:52 的本地文件聚合（batch 取每个 idx 最新一条；token_engine/actions 全量），只作量级参考。

### A. 注册 / 短信 / 登录

| 现象/码 | 计数（本地） | 已证实/当前解释 | 处置规则（不要再重复） |
|---|---|---|---|
| `-14018 登录异常，请稍后再试` | token 26、batch 19 | **新号 `user_exists=false` 的注册环节风控**；同设备+已注册手机号 200（REGISTER_14018 决定性实验）；换独立代理仍拒 | 用**已注册号/表账号**；不要继续换设备/换 IP 证明；新号注册另找干净号/真实行为前置 |
| `-14009 操作太频繁` | token 8、batch 4 | vfc/短信频控 | 等待 120–480s 重试；批量节流 |
| `-13002 验证码发送失败` | token 5 | 号码/区号/配额/通道；历史上曾误判为 IP/设备 | 长等待、换号码；不要用同一号硬刷 |
| `no-sms` | batch 20、new50 9 | 短信通道延迟/队列；不是协议失败 | 轮询只取新 `code_time`；timeout 240–300s；换号补跑 |
| `check_code -14005` | token 3 | 码错/旧码/已被失败提交烧掉；码一次性 | 重新 vfc 取新码；不要把旧码再交 |
| `login -14998` | token 3 | `mobile_token` 空提交（少前缀/未回传） | 必须原样回传 `mobile_token:...` |
| `login-failed` / login 200 `data:{}` | batch 19 | 账号侧多绑定/无权限/空 data；不是协议 | 检查 `login_ok` 要有 `user_token`；换号 |
| `-100 登录已过期` | batch 6+6；actions 65 | 旧 session/表内 sid 过期；未登录请求 | 先 login；不要改 shield 硬修 |
| `-103 违规情形` | batch 6+6；actions 22 | 账号维度风险（新号无历史/打标） | 换号；不要重复试 |
| `-102` / `-9112` | `-102` 3；`-9112` 5 | 账号风险/点赞太频繁 | 查 risk_frozen；停手/换号/降频 |
| `461` + verifyType 290 | follow 10；idx999 6af0… | 账号级异常/挑战；账号 `淋姐姐` 被限，不是整机封 | 换账号；不要把它当设备问题 |

### B. 设备 / 身份 / 协议

| 现象 | 证据 | 解释/边界 |
|---|---|---|
| `activate -18001 登录没有完成` | token 224、batch 129；但 login0 181 | 表账号已注册；activate 不是登录前置的硬门槛；**不要盲目重试**；候选原因：已注册态调用/ gid 双写/ mua.u/计数器 |
| 表设备 s1 计数器 3072 | `table_identity.py:130` `12<<8`；`_sig_audit.py:35` `raw[:2]` | 真机模板 xvm 实际 9..84；当前放大了 256×；动作不硬校验但属于指纹异常 |
| 1000 台同硬件 | 表统计 | 全部 iPhone18,2/26.5.1/同存储内存/counter；服务端可聚类；需去同质（9.33.4 `device_fp.py` 参考） |
| vfc/check 固定模板身份 | `tpl_check_code/tpl_login_code`：gid `7f741af5…`、did `578aecdc…`、sid `session.1794219257…` | `synth_login_flow.build_headers` 只换 deviceId；**所有账号共享同一真机 gid/did/sid**；表 gid/did 没进 common params |
| actions 同请求 gid 矛盾 | `build_common_params` gid=""、did=did_hex；`x-mini-gid`=表 gid | 需要统一 Identity；不要只看动作 code=0 |
| 首启 68 条中部分 400/404 | `DEVICE_ALIGNMENT` | signal_report、i18n、thoth、device-password、vesta 契约未解；不要空 body 硬试（会出现 406/415） |
| preload 404/-100 | actions 2×404、2×-100、2×0 | 已加 `source=main`+xsec 修复部分；仍需按笔记/会话判断 |
| `ok=62` 假成功 | `full_launch.py:461` `http==200 or code==0` | 实际 code0 17；`run_ip_batch` 也用子串判成功；**不要用 ok 数当验收** |

### C. 公开计数（小眼睛/点赞/粉丝）

| 现象 | 证据 | 结论 |
|---|---|---|
| 动作全 code=0 但公开计数不涨 | Tie wu `6abd…` 60+ 账号仍 2；银杏帖 6 账号仍 13；RANDOM 10 账号 +2 | **笔记侧折叠/受限**，不是账号动作无效 |
| 有的笔记正常涨 | Colourful 图文 362→410（+48，56 关注/57 赞）；Caii 198→215；new50 687→692（+5/40） | 帖子类型/分享 token/审核状态决定是否计入；延迟聚合存在 |
| 关注计数折叠最重 | Colourful 149→150（56 关注）；Tie wu 1942→1994 延迟 +52 | 关注计数延迟/折叠；不要用即时粉丝数判失败 |
| 计数 oracle | `imagefeed` 的 `liked_count`、`preload` 的 `data.preload_map`；页面 HTML `interactInfo.likedCount` | 统一用 imagefeed/preload；不要用 like 接口的 `likes` 当公开计数（会滞后/不同） |

### D. 资源/运行环境

| 现象 | 计数 | 处置 |
|---|---|---|
| `MemoryError()` | 1（top） | emu954/XVM 每进程累积；每 10–14 号分片、子进程隔离（run_ip_batch 已用） |
| `no-proxy`/`no-proxy-rotate` | 3+1 | 代理池枯竭/白名单；实时抓取或换源；`--require-proxy` |
| 旧 proxies 文件失效 | 412/160/451 行均为旧快照 | 不要复用缓存池 |
| 表内旧 session 直接动作 | actions -100 大量 | 必须重新登录；不要假设表内 sid/user_token 有效 |
| 账号冻结 | 101739、330591 `risk_frozen=true` | 使用前排除 |
| `login 200 data:{}` | batch 19 | 账号侧；`login_ok` 必须检查 user_token |
| 进程残留/卡死 | 之前有 attach 僵尸/自旋教训 | 不要全局 kill；按 PID/身份定位；新会话不要再造 |

---

## 7. 已经建好的资产（不要重复造）

### 7.1 纯算/签名/设备

- `pure/signer.py`、`pure/lane16.py`、`pure/mua.py`、`pure/s1_local.py`、`pure/xvm.py`、`pure/xyter.py`、`pure/shield.py`、`pure/forge.py`：9.54 五头/shield/s1 纯算；真机 totalcap **107/107 sig、312/312 shield x5、3/3 shield 重建、1/1 engine、3/3 s1**（见 TOTALCAP 报告）。
- `scripts/devirt/emu954.py`：`engine64=F(token96,did)` 离线仿真；不要重逆。
- `pure/asrnote.py`：as.rnote cfg/register/profile；**注意它仍有最小头/mua.c=1/cfg 缺 did,g 等旧问题**（见 AUDIT）。
- `pure/table_identity.py`：表设备身份注入（UA/env/launch/ctr/s1）。
- `scripts/pure_ops/token_engine_closure.py`：406→token→engine→slot→update_device 200。
- `scripts/pure_ops/full_launch.py`：68 条首启 + APM/logFileV2 telemetry（部分端点契约未解）。

### 7.2 登录/动作/批量

- `scripts/pure_ops/synth_login_flow.py`：vfc → check_code → login/code；`mobile_token` 前缀规则已固化。
- `pure/secure.py`：vfc/check secure AES 加密（key=md5(did+"a2901f6db8e7").upper(), iv）——已闭合。
- `scripts/pure_ops/actions_probe.py`：like/follow/preload/user_me；最新模板 `tpl_like/follow/preload`（edith host）；normal/anon shield。
- `scripts/pure_ops/run_ip_batch.py`：并发批量（每号子进程、实时代理、输出 JSONL）。
- `scripts/pure_ops/batch_like_follow.py`：单号全链（表设备/实时代理/prelude/登录/动作）。
- `scripts/pure_ops/fetch_siyetian.py`：实时代理抓取+校验。
- `scripts/lead/effective_like_test.py`、`imagefeed_counts.py`、`preload_counts.py`、`find_valid_and_like.py`、`check_frozen.py`、`pending_note_type.py`：计数/冻结/单变量诊断——已存在，不要重写。

### 7.3 文档/证据

- 最新状态：本文件；代码审计：`docs/AUDIT_LATEST_9_54_20261110.md`；真机全量：`docs/TOTALCAP_9_54_20261110.md` + `artifacts/totalcap_20261110/`。
- 纯算/字段谱系：`docs/PURE_DELIVERY_9_54.md`、`docs/FINAL_DELIVERY_9_54.md`、`docs/LINEAGE_9_54.md`、`docs/XYTER_*`、`docs/CFG_BLOB_9_54.md`。
- 最新实验：`DEVICE_ALIGNMENT`、`RANDOM_TARGET_TEST`、`IMAGE50_TARGET`、`FINGERPRINT_ALIGN_TEST`、`REGISTER_14018_EVIDENCE`。
- 9.33.4 参考：`projects/xiaohongshu_9_33_4/xhsProject_PY/`（T2/小眼睛业务链 + 去聚类 profile generator）。

---

## 8. 当前未解 / 下一步（避免重复）

1. **公开计数折叠**（优先）：new50 +5/40；RANDOM +2/10；Tie wu/银杏 0。下一步是**单变量有效赞**（effective_like_test）+ imagefeed oracle + 等待/对照；不要重复“再刷 50 号看公开数”同一实验。
2. **-14018 新号注册**：已证明是注册环节（同设备+已注册号 200）；不要继续换设备/IP/UA。要么用已注册号，要么找干净号+真实行为前置。
3. **表身份未完全贯通**：vfc/check 仍用固定模板 gid/did/sid；actions 的 common params 仍 `gid=""`/`did=did_hex`/`nqe=95`（launch_id 已在 20:26 跟表）；full_launch xy.gid 不替换。若继续批量，先统一 Identity 并做请求前断言。
4. **s1/counter**：表 `s1_counter=12` 被 `<<8` 成 3072；`_sig_audit` raw[:2] 2304 是同一错误；真实模板 9..84。不要在“对齐 2304”上继续投入；先确认真实尺度。
5. **表同质**：1000 台同硬件/同 counter；若服务端聚类，需按 9.33.4 `device_fp.py` 生成 x24/x25/x35/x92/x108/x47/x70/x73/x95 等；不要只换 did。
6. **endpoint 契约**：signal_report/i18n/thoth/vesta log upload；已有真实 body（totalcap）和 logFileV2 帧；不要再空 body 反复试（406/415）。
7. **preload**：已支持 `source=main`+xsec；按笔记类型/分享 token 判断；404/-100 不要当协议全坏。
8. **账号池**：745 未用；**159 个 idx 已有 11-10 新登录 session**（74 表设备/88 合成设备/3 两种都有，按 mint 设备配对），其余 **841 个**用手机号 + sms8 重登；表内 sid 旧但当前 `table_identity` 会重生成 `e.sid`。部分冻结（101739/330591）；登录前检查 `risk_frozen`，批量分片 ≤10–14/进程。
9. **new50 目标 50**：目前 40/50；可用未用 idx（610+）补 10 个，但要先决定是否值得在“公开计数 +5”的现状下继续；建议先做有效赞单变量。
10. **账号/设备表漂移**：xlsx 与 accounts_1000 按 idx/phone 1000/1000 对齐；修改任何一方要重跑对齐检查。

---

## 9. 表格产物（本地，含敏感字段，勿外传）

- `artifacts/inventory_20261110/accounts.csv`：1000 行账号（手机号、user_id、sid 尾号、sms host/token 长度）。
- `artifacts/inventory_20261110/devices.csv`：1000 行设备（did/idfv/gid/did_hex/hardware/launch/counter/s1，材料存在性；不含私钥/会话）。
- `artifacts/inventory_20261110/status.csv`：每 idx 最新 batch/token_engine/action 状态 + `fresh_auth/fresh_auth_time/fresh_auth_device/fresh_dev_sid_time`。
- `artifacts/inventory_20261110/sessions.csv`：每 idx 表内 sid 时间、11-10 最新登录 session（掩码尾号）、mint 设备类型、表/合成设备各自最新时间、`dev.sid` 时间；不含完整 session/token。
- `artifacts/inventory_20261110/proxies.csv`：最新 batch 每 idx 的 proxy_ip/kind/登录/错误。
- `artifacts/inventory_20261110/failures.csv`：按 scope/code 聚合的失败计数。
- `artifacts/inventory_20261110/summary.md` / `summary.json`：本盘点的机器可读汇总。
- 生成脚本：`scripts/lead/_inventory_20261110.py`（只读、离线）。

> 敏感：`accounts.csv` 含完整手机号/user_id，`devices.csv` 含设备标识；`sms_url token`、`private_key`、`hmac/ssk/id_token/user_token` 均未导出到表。不要把上述 CSV 发到外部。

---

## 10. 文件/命令速查

```powershell
cd projects/xiaohongshu_9_54
# 单号全链（表设备 + 实时代理）
python -m scripts.pure_ops.batch_like_follow --idx-list 610 --table-device --live-proxy --prelude-limit 12 --note <note> --user <uid>
# 并发批量
python -m scripts.pure_ops.run_ip_batch --target 10 --start 610 --max-accounts 30 --concurrency 3 --prelude-limit 12 --table-device --note <note> --user <uid>
# 计数/单变量
python scripts/lead/imagefeed_counts.py <seed> <note> <xsec>
python scripts/lead/effective_like_test.py <seed> <note> <xsec>
python scripts/lead/check_frozen.py
# 本盘点
python scripts/lead/_inventory_20261110.py
```

> 本文件是 2026-11-10 21:55 的只读快照；其他会话仍在工作，若之后代码/批次变了，重跑 `_inventory_20261110.py` 并复核 §1/§8。
