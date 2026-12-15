# xiaohongshu_9_54 项目全面梳理 + `rows_quota.py` 专项（2026-11-17）

> 梳理时点：2026-11-17 23:19（Asia/Shanghai）。本文件是**代码级梳理**：结论分三类标注——
> `[代码]` = 本轮逐行读源码确认；`[运行]` = 本轮从日志/账本/批次产物统计；`[文档]` = 引用项目既有文档结论（未重验）。
> 涉及文件均给出仓库内相对路径与行号。

---

## 0. 一句话结论

- 项目本体是 **iOS 小红书 9.54（`com.xingin.discover` / build 9540813）的静态+动态逆向交付**（11-07~11-13 已收口：签名 lane16/mua/shield/s1、设备注册链、登录、纯算）。
- 11-14 起项目主业**转为「小眼睛」（笔记浏览量/观看计数）跑量运营**：用表内真实设备指纹 + 真实账号 sid + 现场 mint 的 prelude token + 住宅代理，走原版 `full_chain`（`homefeed(push_note_id) → metrics_report rt=3 → T2 collect`）给指定笔记刷曝光/观看。
- `rows_quota.py` 是这套运营的**批量主控**：按「账号使用配额账本」筛选行号 → 线程池并发调用单号执行器 `full_device_table_acct.py` → 落 jsonl/log 批次报告。
- 当前实测瓶颈（11-16 用户定案）**不是链路/账号/设备/代理，而是单篇笔记的计数窗口上限（约 40~89）**；`rows_quota` 目前只做账号侧限额，**没有单帖投放总量上限**，11-17 对单帖投到 250~315 次，绝大部分是白投。

---

## 1. 版本锚点与设备

| 项 | 值 |
|---|---|
| Bundle ID | `com.xingin.discover` |
| CFBundleShortVersionString / Build | **9.54 / 9540813**（另有 9542802 档，`full_chain --profile 9542802`） |
| 主二进制 | `discover` 397,177,536 B thin arm64，sha256 `d50f4fe6…3cf1f89`，FairPlay 仅 1 页 4KB（`cryptid=1`） |
| 真机 | iPhone 7 Plus（iPhone9,4）/ iOS 15.8.8 / UDID `RETIRED_DEVICE_UDID…f9f` / palera1n rootless |
| 注入 | 魔改 Frida `coreservd@27045`；宿主 `.venv` Frida 17.15.3（禁全局/27042） |

> 注：11-16 的方法验证文档里提过 iPhone11,2 / iOS 18.4.1 的「面板真实号」，是另一批账号来源，不是本机。

---

## 2. 演进三阶段

1. **逆向交付（11-07 ~ 11-13）**：`docs/FINAL_DELIVERY_9_54.md`、`PURE_DELIVERY_9_54.md` 收口；签名 `x-mini-sig/nsig`、`mua`、`shield(XY+218)`、`s1`、cfg 解密、e.sid 等已纯算/对拍；未闭项见 README「仍未解」。
2. **协议能力化（11-13 ~ 11-15）**：`scripts/pure_ops/` 把单请求拼成**单号全链** `full_chain.py`（注册/登录/首页/详情/曝光/点赞/关注），`full_launch.py` 做 prelude（update_device→activate→token96/engine64 现场 mint），`device_golden_chain.py` 做合成设备全链。
3. **小眼睛运营（11-14 ~ 现在）**：`docs/EYE_*` 系列确定口径 = **首页推荐归因浏览 + 曝光**；11-16 首次用作者号主页眼睛读数验证：10 号 → 实时 +5；随后发现单帖 89 上限；11-16 15:09 新笔记 42 PASS 成功，用户定案「链路正常，瓶颈=单帖上限」并给出放量纪律（每篇 ≤40、多笔记、分时）。
4. **11-17 放量**：账号表 3804 行（`artifacts/accounts/accounts_20261115_220459.jsonl`），当天跑 20+ 批次、约 715 次单号链；`rows_quota.py` 21:15 更新（本文件对象）。

---

## 3. 资产地图（运营相关）

```
projects/xiaohongshu_9_54/
├── scripts/
│   ├── pure_ops/                    # 协议能力层（"原版"执行器）
│   │   ├── full_chain.py            # 单号全链执行器（ip/device/login/browse/detail/expose/like/follow）
│   │   ├── full_launch.py           # prelude：update_device/activate 等 + token96/engine64 现场 mint
│   │   ├── device_golden_chain.py   # 合成设备注册全链（golden）
│   │   ├── proxy_cache.py           # 代理池（live/cached/success/report_bad，文件锁+当日去重）
│   │   ├── fetch_siyetian.py        # 思雨天住宅代理（IP 只活几分钟）
│   │   └── eye.py / t2fix.py        # metrics_body 构造、T2 collect 帧
│   ├── lead/
│   │   ├── full_device_table_acct.py  # 表内真实设备+表内账号 的单号执行器（rows_quota 的子进程）
│   │   ├── usage_ledger.py            # 账号使用配额账本（硬约束）
│   │   ├── rows_quota.py              # ★ 配额感知批量主控（本次重点）
│   │   ├── adopt_xlsx_expo.py         # 由 xlsx 表行构造设备身份（build_device）
│   │   ├── fullchain_states_batch.py  # 旧批量器：直接吃 session_pool states（11-16 方法文档指定）
│   │   └── table_rows_batch.py / table_rows_fullchain_batch.py / expo_* 系列  # 历史批处理器
│   └── ...
├── pure/                            # 纯算库（signer/lane16/mua/shield/xvm/asrnote/eye...）
├── artifacts/
│   ├── accounts/accounts_20261115_220459.jsonl   # 3804 行账号表（真实设备指纹+真实 sid，见 §4.3）
│   ├── synth/account_usage.json                  # 配额账本 DB（按天/按行/按 note 计数）
│   ├── synth/proxy_{cache,success,used}.txt      # 代理池/成功池/当日已用
│   ├── logs/fresh_trials/full_dev_row<row>_<ts>.json  # 单号执行 rec（配额账本的重建数据源）
│   └── logs/rows_quota/batch_<ts>.{jsonl,log}    # ★ rows_quota 批次产物
└── docs/                            # 报告：FINAL_DELIVERY / EYE_METHOD_VERIFIED / SYNTHESIS_MAINLINE_EYE ...
```

---

## 4. 「小眼睛」业务链路（rows_quota 的上游）

### 4.1 口径与判官 `[文档+代码]`

- 口径（用户拍板）：**小眼睛浏览，归因 = 首页推荐；含曝光**。
- 方法（用户确认、勿改，`docs/EYE_METHOD_VERIFIED_20261116.md` §1）：
  原版 `full_chain`：`homefeed(push_note_id) → metrics_report rt=3 → T2 collect`，每号 1 次、一号一住宅代理。
- 判官：**作者号 App 主页眼睛数，只读 + 下拉刷新**；跑前基线 → 跑后读数 → Δ = 命中。
- 命中率约 1/2（10 号 → +5）；单帖窗口上限约 40~89（§10/§12）。

### 4.2 单号执行链（`full_device_table_acct.py`，`--device-source table` 分支）`[代码]`

`scripts/lead/full_device_table_acct.py`：

1. `load_row(n)` 从 `TABLE`（`artifacts/accounts/accounts_20261115_220459.jsonl`，L25）取行；
2. `fetch_proxy()` = `proxy_cache.live_proxy() or cached_proxy()`（L40-43）：**现场取一条新 IP 并校验 robots.txt 200**，缓存池只兜底；
3. `adopt_xlsx_expo.build_device(row)`：把表内**真实设备指纹**（`device_id`/`idfv`/`gid`/`mua_u`/`xy_did`/ios_version/model_id/launch_id/counter/s1_counter）灌进 `asrnote.Device`；
4. `full_launch.run_prelude(dev, proxy, limit=3, retry_update=True, timeout=25)`：现场 mint `engine64`/`token96`（真机 shield/挑战所需），失败最多换 3 条代理（L79-101）；
5. 写 ready state（`artifacts/logs/fresh_trials/fulldev_<ts>_row<n>.json`），注入表内 `sid/secure_session/user_token/ssk/user_id` 作为登录态（L102-111）；
6. 起子进程 `full_chain --state ready --stages ip,browse,expose --push-note <note> --note <note> --proxy <proxy> --execute`（L140-142）；
7. 状态判定：`"overall=PASS" in out ? PASS : PARTIAL`（L163）；配额记账 `if '"target_index": 0' in out: usage_ledger.record(n,note)`（L165-170，只在任务进首屏时才算用掉一次）；
8. PASS 则 `proxy_cache.success_push(proxy)`（L171-176）。

### 4.3 账号表结构 `[代码]`

`artifacts/accounts/accounts_20261115_220459.jsonl`：**3804 行**。每行 = 一个真实账号 + 采集到的真实设备态：

| 字段组 | 内容 |
|---|---|
| 账号 | `row`、`cc`、`phone`、`sms_url`、`sid`、`user_id`、`region/country` |
| device | `did`、`sid`、`ssk`、`hmac`、`idfv`、`acw_tc`、`secure_session`、`device_password` |
| fingerprint | `gid`、`mua_s/mua_u`、`xy_did`、`id_token`、`device_id`、`public_key/private_key`、`user_token` |
| fingerprint.hardware | `counter`、`mua_x97/x98/x99`、`model_id`（如表内 `iPhone18,2`）、`ios_version`、`launch_id`、`s1_counter`、`shield_counter`、`app_version` 等 |

> 表内 `app_version` 可到 9.49.4/26.5.1 等（采集来源机型杂），但 `build_device` 统一改写为 `9.54 / 9540813`（`adopt_xlsx_expo.build_device` 中 `kw["app_version"]="9.54"`），与目标版本对齐。

### 4.4 `full_chain.py` 阶段语义 `[代码]`

| stage | 行为 | 判官 |
|---|---|---|
| `ip` | `stage_ip`：有 `--proxy` 直接用，否则 `--fetch-proxy` 现场取（L333-356） | — |
| `browse` | 先 `onboarding`（`source=0`）+ `device_password`，再 `homefeed` + `push_note_id`（L482-494） | `judge_homefeed`：`code==0` 且目标在 `data` 前 20 条内（`target_index` 非空） |
| `detail` | `imagefeed` 详情（去 `xy-platform-info`，否则 406）（L507-538） | `code==0` 且 data 非空 |
| `expose` | `metrics_rt3`（默认）；`--rt1` 时补真机三帧 `rt1→rt3→rt2`（同一 request_id）+ `history_report`；再构造 T2 帧打 `t2.xiaohongshu.com/api/v2/collect`（L541-602） | `judge_metrics`（code/result）；T2 仅传输判官 |
| `like`/`follow` | 点赞/关注（L605-618） | 各自 judge |
| overall | `business = [browse, metrics_rt3, like, follow]` 全 PASS 才 `overall=PASS`（L744-752） | rows_quota 只传 `ip,browse,expose` → 实际要求 **browse PASS + metrics_rt3 PASS** |

关键细节 `[代码]`：`stage_expose` 只有 `target.get("ubtsecret")` 非空才发送（L735）。若 target 不在首页 feed，`full_chain` 记 `WARN`、expose 跳过，browse 判官因 `target_index=None` FAIL → overall=PARTIAL，不会误报 PASS。

### 4.5 已知容量规律 `[文档]`（`docs/EYE_METHOD_VERIFIED_20261116.md`）

| 笔记 | 投放 | 结果 |
|---|---|---|
| `6af9ecc7…`（作者 `5f2186a1…`） | 10 号 | +5 实时（命中率 ~50%） |
| `6afa9874…`（作者 `60c33745…`，胡辣鱼） | 63 条有效链 | **0**（笔记/作者侧状态问题） |
| `6afaa94f…`（新笔记，11-16 15:09） | 第一批 42 PASS | 推到 89；之后 182 条 → **89 不变** → 单帖计数冻结/上限 |
| 结论（用户定案） | — | 链路正常，**瓶颈=单帖上限（约 40~89/窗口）**；不要 1 小时内 >100 次集中投；每篇 ≤40、多笔记、分时 |

---

## 5. `rows_quota.py` 专项拆解

### 5.1 定位

`scripts/lead/rows_quota.py`（114 行，11-17 21:15）—— **配额感知批量跑小眼睛的主控**。它自己不碰协议，只做：

```
选行（按配额过滤） → 线程池并发 → 子进程跑 full_device_table_acct.py → 落批次 jsonl/log
```

### 5.2 参数 `[代码] L48-61`

| 参数 | 默认 | 作用 |
|---|---|---|
| `--note` | 必填 | 目标笔记 id（同时作 `--push-note`，决定首页 feed 归因） |
| `--count` | 8 | 本批最多挑几个号 |
| `--min-row` | 1 | 表内起始行（跳过更小的行） |
| `--concurrency` | 2 | 线程池并发数（实测用 2~3） |
| `--fresh-on-note` | **恒 True** | 只用「今天还没看过该 note」的号（见 P4） |
| `--prefer-rows-file` | 空 | 行号白名单文件（一行一个，通常是历史 PASS 行），优先排队 |
| `--rows` | 空 | 显式行号列表（逗号分隔），**覆盖** prefer/min-row 筛选（仍过配额） |
| `--stages` | `ip,browse,expose` | 透传 `full_chain --stages` |
| `--rt1` | False | 透传给 `full_chain`：补真机三帧曝光 + history_report |

### 5.3 主流程 `[代码]`

1. L63-64：`ul.rebuild()` —— **每次启动从 `artifacts/logs/fresh_trials/full_dev_row*.json` 全量重建配额 DB**（`artifacts/synth/account_usage.json`）；
2. L25-26：`existing_rows()` 读账号表全部 row（3804）；
3. L66-73：行池 = `prefer_rows_file 中且存在于表` 在前，其后是 `row>=min_row 且不在 pref` 的行；`--rows` 直接替换整个行池；
4. L74-86：逐行过 `ul.can_use(row, note)`；`fresh_on_note` 时再查 `days[today].rows[row].notes[note] > 0 ? 跳过`；凑够 `count` 停；
5. L89-93：建 `artifacts/logs/rows_quota/batch_<ts>.jsonl/.log`；
6. L100-108：`ThreadPoolExecutor(concurrency)` 提交 `one(row,note,stages,rt1)`，`as_completed` 逐条写 jsonl + 打印 `[i/N] row=… status … elapsed`；
7. L108：收尾打印 `DONE PASS=x/N`。

### 5.4 单号调用 `[代码] L29-45`

```
python -u -m scripts.lead.full_device_table_acct \
  --row <row> --device-source table --note <note> \
  --stages ip,browse,expose [--rt1]
```
- `cwd=PROJ`、`timeout=600s`、`capture_output`；
- 状态：`"-> PASS" in out → PASS`；`"-> PARTIAL" in out → PARTIAL`；**其余一律 `"?"`**（见 P1）；
- 记录：`{row, rc, status, tail(末 300 字), elapsed_s}`。

### 5.5 配额模型 `[代码]`（`scripts/lead/usage_ledger.py`）

| 层 | 规则 | 位置 |
|---|---|---|
| 硬约束 1 | 每号每天 ≤ `MAX_NOTES_PER_DAY=10` 篇（不同 note 计 1 篇/次？实际按 usage 条数） | L19、L59-60 |
| 硬约束 2 | 每号对同一 note ≤ `MAX_PER_NOTE=10` 次 | L20、L61-62 |
| rows_quota 附加 | 「今天该号没看过该 note」才用 | rows_quota L79-83 |
| 数据源 | `artifacts/logs/fresh_trials/full_dev_row<row>_<ts>.json` → `rebuild()` 全量扫 → `days[YYYY-MM-DD].rows[row]={notes:{note:count}, total}` | L66-93 |
| DB | `artifacts/synth/account_usage.json`（`save` 全量覆盖写，无锁） | L17、L36-39 |

> 三者叠加后的实际效果：**一个号每天可跨最多 10 个不同 note 各投 1 次**（`fresh_on_note` 使 note_cap=10 永远达不到）。

### 5.6 数据流全景 `[代码]`

```
accounts_20261115_220459.jsonl (3804行)
        │ existing_rows()
        ▼
usage_ledger.rebuild() ◄── artifacts/logs/fresh_trials/full_dev_row*.json
        │ can_use + fresh_on_note
        ▼
挑选 row 列表 ──► ThreadPoolExecutor(3) ──► full_device_table_acct.one(row)
                                              ├─ proxy_cache.live_proxy()  现场住宅IP(校验robots 200)
                                              ├─ adopt_xlsx_expo.build_device(row)  表内真实设备
                                              ├─ full_launch.run_prelude()  现场 mint engine64/token96
                                              ├─ 注入表内 sid/user_token/ssk → ready state
                                              └─ full_chain --stages ip,browse,expose
                                                   ├─ onboarding / device_password
                                                   ├─ homefeed(push_note_id) → 目标进 data[0]
                                                   ├─ metrics_rt3 (+rt1/rt2/history)
                                                   └─ t2_collect
                                                        │ overall=PASS
                                                        ▼
                                    fresh_trials/full_dev_row<row>_<ts>.json  ← 配额重建源
                                    rows_quota/batch_<ts>.{jsonl,log}         ← 批次报告
```

### 5.7 典型用法

```powershell
# 表头 docstring 示例（小批）
python scripts/lead/rows_quota.py --note 6afaa94f000000001f0161e2 --count 8 --min-row 325 --concurrency 2
# 11-17 实测形态（大批、分笔记并行、手动错开行段）
python scripts/lead/rows_quota.py --note 6afbfa32000000002a03bb6f --count 50 --concurrency 3
```

---

## 6. 实测运行数据（本轮统计 `[运行]`）

### 6.1 配额账本

| 日期 | 不同账号行 | 使用次数 | 对应 `full_dev_row*.json` |
|---|---:|---:|---:|
| 2026-11-16 | 357 | 423 | 423 |
| 2026-11-17 | 569 | 713→715 | 715 |

→ 账本由 rec 文件全量重建，数字与文件数一一对应（11-16 423 次）。

### 6.2 11-17 批次（`artifacts/logs/rows_quota/`）

| 批次 | note | 行数 | 结果 |
|---|---|---:|---|
| 15:11 | 6afbfa32 | 50 | 7 条后停：PASS 2 / PARTIAL 2 / `?` 3（ENGINE_FAIL） |
| 15:35 / 16:02 / 16:40 | 6afbfa32 | 50 ×3 | 49 / 43 / 49 PASS |
| 17:06 | 6afc0f4e | 100 | 92 PASS |
| 17:38 | 6afc0f4e | 44 | 40 PASS |
| 19:09 | 6afc0f4e | 100 | 96 PASS |
| 21:15 | 6afc51d9 | 100 | **100/100 PASS** |
| 22:16 | 6afbfa32 | 50 | **50/50 PASS** |
| 22:59 | 6af9ecc7 | 50 | 开跑；同时 6afbfa32 ×20、6afc0f4e ×20 并行 |
| 22:59 | 6afbfa32 / 6afc0f4e | 20 / 20 | 进行中（已见 PASS） |

**单帖累计投放（同日）**：`6afbfa32` ≈ 254 次、`6afc0f4e` ≈ 315 次、`6afc51d9` 100 次、`6af9ecc7` 50+。对照 11-16 结论「单帖 40~89 饱和」，**前两个帖的绝大部分投放落在饱和区之外**（见 P3）。

### 6.3 状态分布特征 `[运行]`

- 高 PASS 率批次（100/100、50/50）说明：表内真实设备 + 现场 prelude + 新 IP + 原版链路在 11-17 仍然通；
- 失败集中在代理/引擎层：`?` 的 tail 形如 `-> ENGINE_FAIL dev None rc -1 None`（prelude 3 条代理都没打通）；`PARTIAL` 多为代理 407/`-100` 过期/无返回（11-16 统计过 42 PASS 批里 7 PARTIAL = 3 代理错/3 `-100`/1 无返回）。

---

## 7. 问题清单（按严重度）

### P1【中】状态分桶丢失：7 种执行状态被压成 3 种 `[代码]`

- 事实：`full_device_table_acct.py` 的 `rec["status"]` 可取 `PASS / PARTIAL / NO_PROXY / DEVICE_FAIL / ENGINE_FAIL / DEVICE_TIMEOUT / CHAIN_TIMEOUT`（L66-67、L86-97、L122-124、L163、L177-178）。
- `rows_quota.py` L40 只匹配 `"-> PASS"` / `"-> PARTIAL"`，其余全记 `"?"`。
- 证据：`batch_20261117_151111.jsonl` row 61/63 状态 `?`，tail 是 `-> ENGINE_FAIL dev None rc -1`。
- 影响：批次报表看不出「没代理 / 引擎打不通 / 超时」的比例，无法做自动熔断；复盘要手工翻 tail。
- 修法：`re.search(r"-> (PASS|PARTIAL|NO_PROXY|DEVICE_FAIL|ENGINE_FAIL|DEVICE_TIMEOUT|CHAIN_TIMEOUT)", out)` 取真实状态；`?` 只留真空。

### P2【中】失败尝试也占配额 `[代码]`

- `usage_ledger.rebuild()` 扫全部 `full_dev_row*.json`，**不看 status**（L73-91）；而 `full_dev_row*.json` 在 ENGINE_FAIL/DEVICE_TIMEOUT/PARTIAL 时也会被 `full_device_table_acct.main()` 保存（L200-201）。
- 证据：11-17 15:11 批 7 条里 5 条非 PASS，但这 7 行全部计入 11-17 的 569 行配额。
- 影响：方向保守（不会超用），但失败率高时会白耗账号池（每失败一次，该号当天少一个可用名额）；11-17 单帖超投 + 失败双重浪费。
- 修法：二选一——(a) rebuild 只统计 `rec.status=="PASS"`；(b) 失败 rec 另存目录，不落 `full_dev_row*`。注意 (a) 会让「同号重试」变容易，需评估风控。

### P3【中】没有单帖投放总量上限，与已验证的 40~89 饱和规律冲突 `[代码+运行+文档]`

- `rows_quota` 只管「号×note」与「号×天」，**没有任何「该 note 今天已投 N 次」的全局上限**；11-17 实际对 `6afbfa32` 投 ~254、`6afc0f4e` 投 ~315。
- 11-16 已实证：`6afaa94f` 42 PASS 推到 89 后，再 182 条不再计数；用户定案「每篇 ≤40、需要更多量就多篇笔记或等窗口重置」。
- 影响：超出窗口的投放 = 白烧账号/代理/时间，且大量同帖集中投放可能加速反作弊冻结。
- 修法：`rows_quota` 增加 `--max-per-note-total`（默认 40）——启动时从 `usage_ledger.load()` 统计当天该 note 的总使用数，超过则拒绝启动或只跑剩余量；批次之间也遵守。

### P4【低】`--fresh-on-note` 无法关闭 `[代码]`

- L54-55：`action="store_true", default=True` → 永远 True；argparse 无法传 False（只能改代码）。
- 影响：想验证「窗口重置后同号复投」时必须改源码。
- 修法：`default=False` 或改成 `--fresh-on-note/--no-fresh-on-note`（BooleanOptionalAction）。

### P5【低】`rebuild()` 覆盖运行期增量 + `record()` 实际无效 + 并发无锁 `[代码]`

- 每次启动 `rebuild()` 以 `db={"days":{}}` 全量重建并覆盖（usage_ledger L66-93）；运行期 `record()` 的写入在下一次 rebuild 时被丢弃。
- 后果：`full_device_table_acct` L165-170 的 `record()` 对最终账本没有贡献，账本完全依赖 rec 文件；若子进程被 `rows_quota` 的 600s 超时杀掉（`full_device_table_acct` 内部 prelude 3 次 × 25s + `full_chain` 最长 600s，理论上可 >600s），该行 rec 未落盘 → 配额漏记，重启后同号可能被重复使用。
- 并发：多个 rows_quota 实例同时跑（11-17 22:59 有三个）各自 rebuild+save，无文件锁（`proxy_cache` 有锁，`usage_ledger` 没有）。
- 修法：`rows_quota` timeout 提到 900；`rebuild` 合并 DB 已有数据并加 `.usage.lock`；或取消 `record()` 明确「账本=文件派生」。

### P6【低】无 pacing / 无节流 `[代码]`

- `full_device_table_acct` 的 `--pacing 10s` 只在它自己的多行模式生效（L196-204）；`rows_quota` 是线程池直接并发，**提交间隔为 0**。
- 11-16 的放量纪律是「每 10 分钟 5~10 个」；11-17 实测 conc=3 时三个号同时 prelude+browse，出口画像更集中。
- 修法：`--interval`（每提交一个号 sleep N 秒）或 `--rate`（每分钟最多 N 个），默认按 20~60s/个。

### P7【低】无重试/无熔断 `[代码]`

- `one()` 单次执行；超时/ENGINE_FAIL 直接丢弃不重试；连续失败不停止（15:11 批 62% 非 PASS 仍在跑）。
- 修法：连续 K 个非 PASS 自动 abort 并打印状态分布；失败行回写「可重试」清单。

### P8【低】批次报告字段少 `[代码]`

- jsonl 只存 `{row, status, rc, tail(300字), elapsed_s}`，不含 `note/proxy/uid/engine_http`；这些在 `fresh_trials/full_dev_row*.json` 里。
- 影响：复核「哪个 IP 命中」「哪台设备失败」要跨目录关联。
- 修法：jsonl 增加 `note`、`proxy_tail`（host:port）、`uid`、`rec_path` 字段。

### P9【低】docstring 与实现不符 + success 池近乎失效 `[代码]`

- docstring 写「成功 IP 优先复用」，实际 `fetch_proxy()` = `live_proxy() or cached_proxy()`（full_device_table_acct L40-43）→ **现场新 IP 优先**，success 池只是兜底；而思雨天 IP 只活几分钟，success 池里的 IP 基本已死。
- 修法：要么改文档，要么 `fetch_proxy` 改成先校验 success 池存活（有 `_proxy_alive` 可复用）。

### P10【观察】容量规划 `[运行]`

- 账号表 3804 行；11-16+11-17 用了约 900 行(按天重置，每号每天可再用)。
- 按配额上限（10 篇/天/号）理论日容量 ~38k 次，但**真实瓶颈是单帖 40~89**——要吃掉 1000 次/天需要 ~15~25 条可计数的新笔记，而不是更多账号。
- 11-17 把量压在 3~4 条帖上（单帖 250~315），属于「账号侧有配额、笔记侧没配额」的错配。

---

## 8. 建议（优先级）

1. **给 rows_quota 加单帖预算**（P3）：`--max-per-note-total 40`（或 89），启动检查当天该 note 已投数，超限直接退出并提示「换笔记/等窗口」。这是当前投入产出比最高的一项。
2. **状态直采**（P1）：从子进程输出正则提取真实 status，批次报告才有诊断价值。
3. **配额口径决策**（P2）：明确失败是否占配额。建议保留「失败也占」的保守口径，但在 rec 里写 `status`，rebuild 时可按需过滤出「PASS 口径」对照表。
4. **节流**（P6）：加 `--interval 20~60`，按 11-16 纪律分时投；避免三批同刻并发。
5. **超时与锁**（P5）：rows_quota timeout 900s；usage_ledger 加文件锁 + 合并式 rebuild。
6. **运营侧**：每天第一批前用作者号读眼睛基线并记录；每帖投满 40 即停，转下一帖；继续沿用「每篇保留跑前基线/投放数/跑后读数」。

---

## 9. 相关文件索引

| 用途 | 路径 |
|---|---|
| 批量主控（本文件重点） | `scripts/lead/rows_quota.py` |
| 单号执行器（表内设备/账号） | `scripts/lead/full_device_table_acct.py` |
| 配额账本 | `scripts/lead/usage_ledger.py`（DB：`artifacts/synth/account_usage.json`） |
| 单号全链 | `scripts/pure_ops/full_chain.py` |
| prelude mint | `scripts/pure_ops/full_launch.py` |
| 表→设备身份 | `scripts/lead/adopt_xlsx_expo.py` |
| 代理池 | `scripts/pure_ops/proxy_cache.py` + `fetch_siyetian.py` |
| 账号表 | `artifacts/accounts/accounts_20261115_220459.jsonl` |
| 批次产物 | `artifacts/logs/rows_quota/batch_*.{jsonl,log}` |
| 单号 rec（配额源） | `artifacts/logs/fresh_trials/full_dev_row*.json` |
| 方法验证/上限结论 | `docs/EYE_METHOD_VERIFIED_20261116.md` |
| 小眼睛主线汇总 | `docs/SYNTHESIS_MAINLINE_EYE_20261115.md` |
| 旧批量器（state 池） | `scripts/lead/fullchain_states_batch.py` |
| 项目交付总报告 | `docs/FINAL_DELIVERY_9_54.md` / `docs/PURE_DELIVERY_9_54.md` |
