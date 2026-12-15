# 真机零态首启动全链与参数穿刺（2026-11-12）

状态：**已完成一次“手动同意隐私弹窗后的真机零态首启动”全链抓取、TLS 明文还原、参数谱系与字节级对拍；纯协议按真机顺序重跑已 200 全绿。**
样本：`capture/xhs954_zero_manual_20261112_2142.jsonl`（App 9.54 / build 9540813，iPhone 7 Plus / iOS 15.8.8，zero-state）
判官：服务端业务语义（`result=0/success=true`、`code=0` 且返回真源字段），不是 HTTP 200 本身。

## 0. 先看结论

1. **真机零态实际顺序**：
   `cfg → update_device → register ∥ activate → dvf/gch → profile →（long-link 改 did）→ device_params_info/prb…`
   `register` 与 `activate` 是**并发**发出的：activate 在 21:44:49.127 发出，register 响应 21:44:49.168 才到；因此 activate 不依赖 register 的 gid。旧纯协议文档里的
   `cfg → register → profile → update_device → activate` **不是真机顺序**，已更正。
2. **同一 App 有两套请求头家族**：
   - `as.xiaohongshu.com/api/v1/*`（本样本为 TLS/h2 明文）：极简头，`User-Agent: discover/9540813 CFNetwork/1335.0.3.4 Darwin/21.6.0`，**没有 shield**。
   - `www.xiaohongshu.com` 的 `update_device`、`edith.xiaohongshu.com` 的 `activate`（Cronet/QUIC）：富头，`User-Agent: discover/9.54 (iPhone; iOS 15.8.8; Scale/3.00) Resolution/1080*1920 Version/9.54 Build/9540813 Device/(Apple Inc.;iPhone9,4) NetType/WiFi`，并带 `shield`、`x-legacy-did`、`x-legacy-fid`、`xy-platform-info`、`xy-scene`、`xy-business-params`、`X-Net-Core: crn`、`Mode: rawIp`、`X-raw-ptr: 0` 等。
   **把 as 的极简头用到 update_device 上，服务端会返回 HTTP 200 + `result=-7`“版本过低”**（本轮 1208 实测），这是业务失败，不是 200 成功。
3. **两套密钥，不能混**：
   - `x-mini-mua.k` / `s` / 私钥 = 每次 launch 的 MUA X25519 会话密钥（本样本 `k=16221a…597177`，`s=0cb866…3305d`）。
   - `activate.client_public_key_base64` = **install 级另一把 X25519 公钥**（本样本 `d6e974…8930`），与 `k` 不相等。旧纯协议把 `mua.k` 直接当 activate 公钥发出，语义错误（服务端仍可能 200，但设备密钥绑定不真实）。
4. **服务端字段真源**（本样本实测）：
   - `register` 响应 → `data.g`（gid，56 hex）。
   - `activate` 响应 → `session`（十进制）、`secure_session`、`userid`（uid）、`user_token`、`ssk`、`did_cur_value`、`did_history_list_json`。
   - `profile` 响应 → `data.u`（40 hex，install/uniform id）。
   - 之后的 `x-mini-mua` JSON 才出现 `u`；`did` 在 `xy-common-params` 里，先为空，activate 后可为 `did_cur_value`，再被 long-link 改写。
5. **字节级对拍（A 级）**：
   - `x-mini-sig` / `x-mini-nsig`：5/5 与真机逐字节一致（`pure.lane16`）。
   - `x-mini-s1`：5/5 与真机逐字节一致（本地 S1 引擎，seed=`mua.m//1000`，ctr 从 62B 头解析）。
   - `vd`：register / dvf-gch / profile 3/3 逐字节一致（ctr=16/28/35，seed=1089/1090/1090）。
   - `cfg` 响应 `data`：AES-128-CBC 静态 key 解密成功，raw 10,464B → plain 10,454B，sha256 与 2026-11-08 已知样本一致；三次零态抓包同一密文。
6. **纯协议重跑**：`scripts/pure_ops/device_golden_chain.py` 按真机顺序 + 两套头家族 + install 密钥 + 早期/档案 MUA env 重跑，`artifacts/synth/device_golden_2026111214.json` 的 cfg/update_device/register/activate/gch/profile/prb **全部业务 200**（update 406 probe → 200 result=0；activate 直接用 update 的 engine shield → 200；gch x=2 200；profile u 下发；prb `data:null` 200），gid/uid/sid/did/u 全部服务端下发。
7. **补充活体 env 快照（2026-11-12 晚）**：对已注册的 App spawn + attach 只读 hook，读到 MUA globals（salt/priv/k/shared）并抓到 4 个 envelope 明文；用 `pure.mua` 重加密 **4/4 字节一致**。101 键 profile env 额外带 `x80={"com.xingin.discover": gid}`，31 键环境 = register 模板 + x80/x81；纯协议已把 x80 加进 profile env，1214 profile 仍 200。产物 `artifacts/live_mua_20261112/`。
8. **第 1、2 项已闭环（2026-11-13）**：新的真机首启用 `_mua_globals_only + _reqhdr_writes + _shield_hook` 捕获到 MUA/body env 明文（13/34、29/99 键，逐字节重加密回原密文），以及 update_device/activate 的 25 个 wire 头（含 122 字符 shield）。详见 `docs/FIRST_LAUNCH_PLAINTEXT_20261113.md`。仍未解：golden 2142 的 priv 无法追溯；`did` 复用锚点；gch `c` 非空/vat 分支。

## 1. 样本与传输

| 项 | 值 |
|---|---|
| capture | `capture/xhs954_zero_manual_20261112_2142.jsonl`（20.5MB，3866 events） |
| as.xiaohongshu TLS/h2 | 1 条连接，24 个 SSL 事件，ALPN h2；完整请求头/体 + 响应头/体已还原 |
| 其他域 | edith/www/rec 主要走 Cronet/QUIC（1849 个 UDP 事件）；CRN 层能拿到响应体，但拿不到 TLS 明文请求头 |
| as 请求 | cfg ×1、register ×1、dvf/gch ×1、profile ×1（另有 update_device ×1、activate ×1 走 QUIC） |
| TLS 明文解码产物 | `artifacts/firstlaunch_20261112/golden_zero_chain_2142/`（cfg/register/dvf_gch/profile/all_streams） |
| 汇总产物 | `artifacts/firstlaunch_20261112/golden_zero_chain_2142.json` |
| cfg 解密 | `artifacts/firstlaunch_20261112/golden_zero_chain_2142/cfg_plain.json` |
| 设备本地状态 | `artifacts/firstlaunch_20261112/device_state/`（Current_XYAUUser、plist、KV、keychain DB） |

时间线（Asia/Shanghai）：

| 时间 | 请求 | HTTP | 关键结果 |
|---|---|---|---|
| 21:44:48.967 | `POST as.xiaohongshu.com/api/v1/cfg/ios` | 200 | `result=0`；`data` 为静态加密配置；**body 无 did/g**；`magic=-989781912`（每次随机 int32） |
| 21:44:48.995 | `POST www.xiaohongshu.com/.../update_device` | 200 | `{"result":0,"success":true,"msg":""}`；body `idfa=000…&idfv=96D94815…` |
| 21:44:48.997 | `POST as.xiaohongshu.com/api/v1/register/ios` | 200 | `{"result":0,...,"data":{"g":"7f72e0d0…4b03","v":false}}`；`e={"device_id":"0DAAC7DE-…"}` |
| 21:44:49.127 | `POST edith.xiaohongshu.com/api/sns/v1/user/activate` | 200 | `session=1794491089865036833491`、`userid=6af5c2d1…5404`、`did_cur_value=87c4…13bad`、`ssk=…`、`secure_session=Xa9c7bsession.…`、`user_token=3e4ac…` |
| 21:44:49.762 | `POST as.xiaohongshu.com/api/v1/dvf/gch/ios` | 200 | `{"c":"","d":"","s":"0","k":"1","r":"b9895304-…","t":"-1"}`；body `x:"2"`、`d` 32B |
| 21:44:50.079 | `POST as.xiaohongshu.com/api/v1/profile/ios` | 200 | `{"result":0,...,"data":{"u":"0000000080d0f505023463df0290d07a2fd8ae1a","v":false}}`；`e={device_id,sid,uid}`、`g` 已带 |
| 21:44:50.929 | long-link 写 did | — | KV：`source=3, did=be0943146005d8b0c35ba44998690bbb` |
| 21:44:51.612 | device_params_info 上报 | — | `did_cur_value=be094314…`，`did_cur_source=LONG_LINK_SDK`，history 含 `05cb5b… / 578aecdc… / 87c4… / be094314…` |
| 21:44:54.6 | App crash | — | `EXC_BAD_ACCESS` / `UIResponder doesNotRecognizeSelector`；注册链已完成，崩溃发生在后续业务初始化 |

## 2. 真机 as.xiaohongshu 请求的完整头/体（不截断）

### 2.1 cfg

请求头（原样，除 cookie/长度随请求变化）：

```
content-type: application/json
accept: */*
x-mini-mua: <JWT 三段，JSON+blob+.>
accept-language: zh-CN,zh-Hans;q=0.9
accept-encoding: gzip, deflate, br
content-length: 125
x-mini-sig: beddaf6886aaf646a4c04f2a1b03fc41e964db6491d53e00be8f055bf8b2a755
user-agent: discover/9540813 CFNetwork/1335.0.3.4 Darwin/21.6.0
x-mini-s1: AA4AAAABsw4nXdKG7SEApvJLT3fBT/L/lq4wUrPsZk1Y8P+pyJq6EYWLHJyf5e+Qbt+A8HD73RhpE6tKO9o=
x-mini-nsig: e99d75d19baab90e94ba5c9d8027f53a7c861533d3a476288ff59f4a4d05049a
xy-common-params: SUE=1&app_id=ECFAAF02&auto_trans=0&build=9540813&channel=AppStore&data_ctry=CN&deviceId=0DAAC7DE-42CA-410F-AE99-0399FEA49FB1&device_model=phone&dlang=zh&fid=&gid=&holder_ctry=CN&identifier_flag=0&ios_fold_type=0&is_mac=0&lang=zh-Hans&launch_id=816183057&mlanguage=zh_cn&overseas_channel=0&platform=iOS&project_id=ECFAAF&t=1794491089&teenager=0&tz=US/Pacific&uis=light&version=9.54
```

请求体：

```json
{"appid":"ECFAAF02","channel":"","ext":"1","kernel_os_version":"19H422","magic":-989781912,"os":"ios","sdk_version":"2.2.42"}
```

`cfg` 响应：

```json
{"result":0,"success":true,"data":"<13,952 b64 / 10,464 raw>"}
```

`data` 用 `pure.cfg` 的静态 AES key 解密为 10,454B JSON，keys=`version,blocklist,tr,x97,vw,c8.c,c8.d`；`sha256` 与 2026-11-08 样本一致。**cfg 与 did/gid/u 无关，是 App 级静态配置。**

### 2.2 register

请求体（986B）：

```json
{"a":"ECFAAF02","d":"<683 b64>","e":{"device_id":"0DAAC7DE-42CA-410F-AE99-0399FEA49FB1"},"k":"16221a263767ef5b7e7aa8ff7af89395780da6b70a3fad313e896de163597177","p":"i","s":"0cb866a589d17989cb7004892373305d","v":"2.2.42","vd":"<84 b64>"}
```

请求头要点：
- `x-mini-gid` **不存在**；`xy-common-params` 的 `gid=`、`did` 均空；
- `x-mini-mua` blob 长 236，JSON `c=31`；
- `x-mini-sig=5cb2b6ad…260d`、`x-mini-nsig=c4794e78…9e43`、`x-mini-s1=ABEAAAAB…`；
- `d` 683 b64 → raw 512；`vd` 84 b64，raw62 头 `001000000001…`（ctr=16）。

响应（109B，gzip 解压后）：

```json
{"result":0,"success":true,"data":{"g":"7f72e0d052155758212487d68601bf4f54cfded847359f4777794b03","v":false}}
```

### 2.3 dvf/gch

请求体（489B）：

```json
{"a":"ECFAAF02","d":"O4Br2iyxG0pRLmMfVd0RUlfBFezw-uH_NqIqeyzu1EI","e":{"device_id":"0DAAC7DE-42CA-410F-AE99-0399FEA49FB1","sid":"session.1794491089865036833491","uid":"6af5c2d10000000005005404"},"g":"7f72e0d052155758212487d68601bf4f54cfded847359f4777794b03","k":"16221a263767ef5b7e7aa8ff7af89395780da6b70a3fad313e896de163597177","p":"i","s":"0cb866a589d17989cb7004892373305d","v":"2.2.42","vd":"<84 b64>","x":"2"}
```

响应（118B）：

```json
{"result":0,"success":true,"data":{"c":"","d":"","s":"0","k":"1","r":"b9895304-875e-4334-af6f-2f387c332000","t":"-1"}}
```

该请求的 `xy-common-params` 已带 `did=87c4d05aac60f0e5ccb13b6448813bad`、`gid`、`sid`；`x-mini-gid` 已出现。`d` 不是 register/profile 的环境密文，而是 32B 设备校验材料；`x` 在 09-09 样本中还出现过 `1`，并伴随 `dvf/vat`，本样本只有 `x:"2"` 一条。

### 2.4 profile

请求体（7521B，`d` 7083 b64 → raw 5312）：

```json
{"a":"ECFAAF02","d":"<7083 b64>","e":{"device_id":"0DAAC7DE-42CA-410F-AE99-0399FEA49FB1","sid":"session.1794491089865036833491","uid":"6af5c2d10000000005005404"},"g":"7f72e0d052155758212487d68601bf4f54cfded847359f4777794b03","k":"16221a263767ef5b7e7aa8ff7af89395780da6b70a3fad313e896de163597177","p":"i","s":"0cb866a589d17989cb7004892373305d","v":"2.2.42","vd":"<84 b64>"}
```

请求头要点：
- `x-mini-gid: 7f72e0d0…4b03`；
- `xy-common-params` 带 `did=be0943146005d8b0c35ba44998690bbb`（long-link 已改）、`gid`、`sid`；
- `cookie: acw_tc=0a5174fb17944910895401870e6e148434e2c937fb2d8981d5c38099febe94`；
- `x-mini-mua` blob 长 599，JSON `c=66`。

响应（93B）：

```json
{"result":0,"success":true,"data":{"u":"0000000080d0f505023463df0290d07a2fd8ae1a","v":false}}
```

`u` 随即出现在后续 `device_params_info` 的 `x-mini-mua.u` 和本地 plist `ti.store.uniform_id`。

## 3. 参数谱系表（字段级）

来源分类：①客户端纯算 / ②设备/安装材料 / ③服务端下发或透传。验证列只写本轮实测。

| 字段 | 来源 | 生成算法/取值 | 生命周期与绑定 | 单变量/对拍验证 |
|---|---|---|---|---|
| `deviceId` / `x-legacy-did` | ② | App 首次启动生成的 UUID（本样本 `0DAAC7DE-42CA-410F-AE99-0399FEA49FB1`）；`x-legacy-did` 与它同值 | 安装/Keychain-KV 持久；cfp/register/update/profile 恒定 | 所有本样本请求同值；换安装后变化 |
| `idfv` | ② | iOS `identifierForVendor`（`96D94815-F5F3-44B4-A46C-CF4E27394A4D`） | 设备/vendor；卸载唯一 vendor App 后可变 | update/activate body 逐字节同值 |
| `idfa` | ② | 全零（未授权 ATT） | 设备；本样本 `00000000-…` | update/activate body 同值 |
| `mua.k` | ① | 每次 launch 随机 priv32 → X25519 base；`k=pub hex`（`16221a…597177`） | 本次 launch；跨请求恒定；换 launch 变 | 所有 as 请求 `k` 相同；与 activate 公钥不相等 |
| `mua.salt` / `mua.priv` | ① | 随机 16B salt + 32B priv；`shared=X25519(priv, PEER_PUB c9b68adc…)` | 本次 launch | `s` 跨请求恒定；`d`/MUA blob 均依赖 shared |
| `activate.client_public_key_base64` | ② | install 级另一把 X25519 公钥（`d6e974d29079cb4d3563d557b09fbf6c6141416692da184418a0d91bb90d8930`） | 安装级；私钥应常驻 Keychain；用于后续 secure session/设备密钥绑定 | 与 `mua.k` 不同；本轮纯协议用独立 install key，activate 200 |
| `d`（register） | ① | `urlsafe_b64(AES-128-CBC(shared[:16],shared[16:],PKCS7(zlib(env_register,6))))`；零态 env 29 键 | 每请求；含设备环境明文 | 683 b64 / raw 512；纯协议同构生成，register 200；真机 plaintext 未解密 |
| `d`（profile） | ① | 同上，env_profile 100 键 + x80（101 键） | 每请求 | 7083 b64 / raw 5312；profile 200 |
| `vd` | ① | `raw62 = 00 ∥ LE32(ctr) ∥ 01 ∥ pay56`；`pay56=S1token(ascii(d)∥LE32(ctr), seed=epoch_s)` | 每请求；ctr 全局 token 计数 | **3/3 逐字节一致**：register ctr16/seed1089，gch ctr28/seed1090，profile ctr35/seed1090 |
| `x-mini-s1` | ① | `S1token(P1_bytes∥LE32(ctr), seed=mua.m//1000)`；P1=lane16 p1(method,path,query,body,mua) | 每请求；ctr 14/15/17/20/36 | **5/5 逐字节一致**（cfg/update/register/activate/profile） |
| `x-mini-sig` / `x-mini-nsig` | ① | `pure.lane16` over p1 + `mua.m` + `mua.n` | 每请求 | **5/5 逐字节一致** |
| `x-mini-mua` JSON | ① | `a,c,i,k,m,n,o,p,s,u?,v`；`c` 全局请求计数（本样本 27/29/31/37/66）；`m` ms；`n` 32hex 随机；`o` 16B b64url | 每请求；`u` 仅在 profile 响应后出现 | 结构、c、k、s、u 时序实测；blob 明文未解密 |
| `x-mini-mua` blob | ① | `b64url(AES-128-CBC(shared, PKCS7(zlib(env_mua))))` | 每请求；cfg/update/register/activate 为早期 13 键族（blob 236）；profile 为 34 键族（blob 599） | 真机 blob 长度证明阶段；纯协议修正为 early/profile 后 200 |
| `register.e` | ② | `{"device_id":…}` | 零态 register；不含 sid/u/g | 真机与纯协议 200 一致 |
| `register.data.g` | ③ | 服务端下发 gid 56hex | 设备注册态；后续 `x-mini-gid`/xycp `gid` | 真机 `7f72e0d0…`；纯协议 1212 `7f72e189…` |
| `activate.session` / `sid` | ③ | 服务端十进制 session；`sid="session."+session` | 会话；activate 后所有请求 | 真机 `session.1794491089865036833491`；KV/Current_XYAUUser 同值 |
| `activate.userid` / `uid` | ③ | 服务端 `6af5c2d1…5404` | 账号/设备用户；profile `e.uid`、prb | 真机与纯协议都从 activate 取 |
| `activate.did_cur_value` | ③ | 服务端 did 32hex（本样本 `87c4d05aac60f0e5ccb13b6448813bad`） | 可被 long-link 改写；xycp `did` | activate 响应 + KV source0/1 |
| long-link `did` | ③ | `be0943146005d8b0c35ba44998690bbb`（KV source=3，`LONG_LINK_SDK`） | 本 launch 后续 `did`；profile 已用 | KV 时间 1794491090.929；device_params_info 同值 |
| `profile.data.u` | ③ | 服务端 `0000000080d0f505023463df0290d07a2fd8ae1a`（40hex） | 安装/uniform id；后续 `mua.u`、prb `u` | profile 响应 + plist `ti.store.uniform_id` + 后续 mua 实测 |
| `x-mini-gid` | ③ | register 后回显 gid | cfg/register 无；gch/profile 有 | as 头实测 |
| profile env `x80` | ③ | `{"com.xingin.discover": gid}` | profile body `d` 的 env 内；活体 101 键 env 实测 | 1214 已加入，profile 200 |
| `xy-common-params.launch_id` | ② | 每 launch 的 32bit 值（本样本 `816183057`） | 本 launch 所有请求恒定 | cfg/register/gch/profile 同值 |
| `xy-common-params.t` | ② | 每请求 epoch 秒 | 每请求 | 逐请求递增 |
| `xy-common-params.did/gid/sid` | ③ | 空→服务端值；did 可再被 long-link 改 | 见上 | cfg/register 空；gch did=87c4；profile did=be09 |
| `cookie acw_tc` | ③ | 服务端 `Set-Cookie`，HttpOnly Max-Age 1800 | 域级；同一 host 后续请求可回带 | 真机 as/profile 头实测；纯协议 1212 未回带 as cookie（仅 www retry 有），服务端仍 200 → 非注册门 |
| `cfg.data` | ③ | App 级静态 AES 配置（静态 key/iv） | 可缓存；与设备无关 | 三次抓包同一密文；解密成功 |
| `gch.data.r` | ③ | 服务端 UUID challenge id（`b9895304-…`） | 单次 challenge | 响应实测；`d/c` 语义未解 |
| `ssk` / `secure_session` / `user_token` | ③ | activate 下发；ssk 同步写 KV `xy_sc_sh_sid_ssk_v3` | 会话级 | 响应 + KV + Current_XYAUUser 同值 |

## 4. 字节级对拍结果

### 4.1 x-mini-sig / x-mini-nsig

对 5 条真机请求，用 `pure.lane16.p1_from_materials` + 真机 `x-mini-mua` 原值复算：

| 请求 | sig | nsig |
|---|---|---|
| cfg | 一致 | 一致 |
| update_device | 一致 | 一致 |
| register | 一致 | 一致 |
| activate | 一致 | 一致 |
| profile | 一致 | 一致 |

### 4.2 x-mini-s1

| 请求 | ctr | seed | 结果 |
|---|---|---|---|
| cfg | 14 | 1794491089 | 逐字节一致 |
| update_device | 15 | 1794491089 | 逐字节一致 |
| register | 17 | 1794491089 | 逐字节一致 |
| activate | 20 | 1794491090 | 逐字节一致 |
| profile | 36 | 1794491090 | 逐字节一致 |

### 4.3 vd

| 请求 | ctr | seed | 结果 |
|---|---|---|---|
| register | 16 | 1794491089 | 逐字节一致 |
| dvf/gch | 28 | 1794491090 | 逐字节一致 |
| profile | 35 | 1794491090 | 逐字节一致 |

### 4.4 cfg 响应

- raw 10,464B sha256 `a01c2a32bf1ad82bba36f0b022fe4558645ea571797f7d1454ad09abdecd8793`
- plain 10,454B sha256 `cc034b1b1df7f5f2d55bfe83e02f68a0680316ac436e61682442d8683e78d698`
- 产物：`cfg_data_raw.bin` / `cfg_plain.json`
- 回归：`python scripts/pure_ops/verify_golden_chain.py` → **20/20 checks byte-exact**（sig/nsig 10 + s1 5 + vd 3 + cfg 2）。

### 4.5 活体 MUA env 快照（2026-11-12 晚）

在已注册的 App 上 spawn 注入 `hooks/_mua_env_attach.js`（只读）后：
- 读到本 launch 的 MUA globals（salt/priv/k/shared），并抓到 `0x1035ca664` 的 4 个 envelope 明文与密文；
- 用 `pure.mua.decrypt_env_blob` 解开 4 个 envelope，明文分别为 1 / 31 / 4 / 101 键；
- 用 `pure.mua.encrypt_env_blob` 对明文重加密，**4/4 与设备输出逐字节一致**；
- 31 键环境 = `register_env_954.json` 29 键 + `x80` + `x81`；
- 101 键环境 = `profile_env_954.json` 100 键 + `x80={"com.xingin.discover": gid}`；这是 profile body `d` 的完整 env，当前 1214 已把 x80 加入纯协议生成器；
- 产物：`artifacts/live_mua_20261112/mua_spawn_events.jsonl`、`artifacts/live_mua_20261112/envs/env_*.json`；
- 可复跑校验：`python scripts/dyn/verify_mua_env.py` → `VERDICT 4/4 envelope round-trips byte-exact`。

边界：这是**已注册 launch** 的 env，不是 2142 首启那一把 MUA priv；golden 2142 的 `d` 无法解密，只能做长度/结构对拍。活体 env 用于验证 envelope 算法与 schema，不外推为 2142 的逐字节明文。

## 5. 当前纯协议实现的更正与实测

旧 `device_register_closure.py` + `device_activate_closure.py` 的问题（本轮已定位）：

| 旧行为 | 真机事实 | 影响 |
|---|---|---|
| `cfg → register → profile → update_device → activate` | `cfg → update_device → register ∥ activate → gch → profile` | profile 缺 uid/sid，activate 晚于 profile |
| register `e` 带 `sid`，body 带 `u` | register `e` 只有 `device_id`，无 `u/g` | 画像不一致 |
| profile `e` 无 `uid` | profile `e` 有 `sid`+`uid` | 生命周期错位 |
| activate 公钥 = `mua.k` | activate 公钥是 install 级另一把 | 设备密钥绑定语义错误 |
| `dev.did_hex` 同时当 40hex `u` 和 32hex `did` | `did`(32hex) 与 `u`(40hex) 是两类服务端值 | did/u 混淆 |
| as 极简头套到 update/activate | 两套头家族，update/activate 需富头 + shield | update HTTP 200 + `result=-7`“版本过低”（1208 实测） |
| MUA env 一律 profile | cfg/update/register/activate 是早期 13 键族，profile 才是 34 键 | MUA blob 492/577 vs 真机 236/599 |
| 固定 `magic` | 每次随机 int32 | 画像指纹不一致 |

新实现：`scripts/pure_ops/device_golden_chain.py`
- 按真机顺序；register/activate 顺序执行（真机并发，语义等价）；
- as 用极简 CFNetwork 头；update/activate 用 2026-09-09 真机零态富头模板 + `shield`；
- `mua.k` 与 install key 分离；install 公钥单独持久；
- `did32` / `u` / `gid` / `sid` / `uid` 分离；
- MUA env：cfg/update/register/activate/gch=`early`，profile/prb=`profile`；
- update 的 probe 用零槽 anon shield，406 取 `Xy-Ter-Str` → engine → 用**重试头的 D** 算 slot → 200 result=0；
- gch x=2：随机 32B d + vd → 200（c 空）；profile u；prb 92B TLV + u → 200；
- 响应全文保存，不截断。

实测：

| seed | cfg | update | register | activate | gch | profile | prb | 状态 |
|---|---|---|---|---|---|---|---|---|
| 2026111208 | 200 | 200 但 `result=-7`（旧极简头） | 200 | 406→200 | — | 200 | — | 非绿（反例） |
| 2026111210 | 200 | 406→200 result=0 | 200 | 200 | — | 200 | — | 绿（MUA 仍 profile） |
| 2026111212 | 200 | 406→200 result=0 | 200 | 200 | — | 200 | — | 绿（MUA early/profile） |
| 2026111213 | 200 | 406→200 result=0 | 200 | 200 | 200 | 200 | — | 绿（加 gch） |
| 2026111214 | 200 | 406→200 result=0 | 200 | 200 | 200 | 200 | 200 | **最终绿（完整链）** |

1214 真源字段：
- `device_id=5BB817AB-A101-4333-9634-3E91634DC11B`
- `idfv=8CAF655C-44AE-49C9-BA66-D495AACE8F71`
- `gid=7f72e2dc9e6a5747a69095d4e41002e64af034f847359feb775fe050`
- `uid=6af5cb3a000000000c02f003`
- `sid=session.1794493242621483041642`
- `did=c07ecfd3c45f21659995e16d1dd08c97`
- `u=000000009008f7912d5dea5f067f4ac5ef3b3b62`

产物：`artifacts/synth/device_golden_2026111214.json`（含每步完整请求头/体、响应头/体全文）。

## 6. 未解与下一步

1. **第 1 项已在新的真机首启内闭合**：`artifacts/final_full_20261113/` 捕获同 launch MUA globals；`x-mini-mua` c=27/29/31/37 为 13 键、c=66 为 34 键，全部解密并**逐字节重加密回原 blob**；body `d` register 29 键/683 b64、profile 99 键/7104 b64，也全部逐字节重加密一致。详见 `docs/FIRST_LAUNCH_PLAINTEXT_20261113.md`。golden 2142 的 priv 未留存，2142 回溯解密仍物理不可能；本项以同 App 新首启样本闭合。
2. **第 2 项已闭合**：`artifacts/final_full_20261113/headers_by_url/update_device.json` 与 `activate.json` 为同一首启的 25 个 wire 头（含 122 字符 `shield`）+ body；`_shield_hook.js` 从 `XYSSHandle reqAuthorityWithHeaders:request:bodyData:` 返回值直抓。与 fixture 仅差 `Content-Length`（可由 body 补）与 activate 的 `x-mini-gid`（register/activate 并发时序）。详见 `FIRST_LAUNCH_PLAINTEXT_20261113.md`。
3. **did 复用/聚类未解**：`578aecdc…`/`be094314…` 在 2026-09-09 两次独立安装与 2026-11-12 新安装中复用，而本地 keychain app.share 组当前 12 项 cdat 均为本次 launch、无旧 XHS 项；复用更可能来自服务端 one-id/long-link，而非本地残留。纯协议 1212/1213/1214 的 activate 返回**唯一** did（`2157f178…`/`ef04f0d3…`/`c07ecfd3…`），说明新合成设备可以拿到新 did；物理机的复用锚点尚未钉死。另一个时序未解：profile 在 21:44:50.079 已带 `did=be094314…`，而 KV 的 source=3（LONG_LINK_SDK）写入时间是 1794491090.929，**profile 用值早于 KV 落盘**；说明该值可能更早由 long-link 在内存中分配/从别处加载，当前证据不足以定序。下一步：换出口 IP / 换物理机 / 换 P2 画像各做一次零态，比较 did_history；同时抓 long-link 明文。
4. **gch/prb 分支**：gch x=2 的随机 32B `d` 已在 1212 状态单探 / 1213 / 1214 实测 200，`c` 空；**c 非空的 challenge 分支未实现**。09-09 还出现 x=1 与 `dvf/vat`（大 d、响应 data=null）；本轮 1214 的 prb 200 已包含在链内，但 vat 未实现。下一步对 c 非空样本做 `d`/`x` 单变量，确认 challenge 是否被 profile/prb 消费。
5. **崩溃**：真机在 profile 后约 8 秒 `UIResponder doesNotRecognizeSelector` 崩溃；注册链已完成。需排查是本轮 hook/合成触摸副作用还是 App 自身 bug；不影响本轮服务端字段结论。
6. **画像值级自治**：P1 的 13/29/101 键 schema 已对齐到活体 env（§4.5），但 profile env 值仍比真机短：1214 profile `d` 6912 b64 vs golden 7083；MUA blob 215 vs 236、535 vs 599。主要差值在 x35 网络接口（154B）、x53 preboot（128B）、x282 状态（116B）、x73 反 hook（100B）、x101 应用列表（93B）。下一步用活体 env 做键级 diff，按**同结构、同长度、不同值**生成 P1 字段，避免直接复制真机 IP/容器/preboot。
7. **零态重采阻塞**：2026-11-12 晚的 gate bypass/keychain 清零/consent KV 恢复均能执行，`_reqhdr_writes` 也已能抓全 NSMutableURLRequest 头，但首启仍未触发 as.rnote（guest 请求 only）；详见 `docs/ZERO_RECAPTURE_ATTEMPT_20261112.md`。因此第 1、2 项**尚未闭合**，不能把工具链就绪当作样本完成。


## 7. 复现命令

```bash
# 真机抓包产物还原（本地，不连设备）
python scripts/pure_ops/build_golden_zero_artifact.py

# 纯协议 golden 顺序（dry-run 默认）
python -m scripts.pure_ops.device_golden_chain --seed 2026111214
python -m scripts.pure_ops.device_golden_chain --seed 2026111214 --execute

# 活体 MUA env（只读；attach 失败时用 spawn 版）
IOS_DEVICE_UDID=f054... .venv/Scripts/python.exe scripts/dyn/mua_env_attach.py --seconds 25
IOS_DEVICE_UDID=f054... .venv/Scripts/python.exe scripts/dyn/mua_env_spawn.py --seconds 20
```

边界：本链覆盖设备注册/激活/gch/profile/prb；不含手机号登录、短信、账号写操作。`as.rnote.com` 与 `as.xiaohongshu.com` 为同一服务别名，本轮纯协议使用真机域名 `as.xiaohongshu.com`。
