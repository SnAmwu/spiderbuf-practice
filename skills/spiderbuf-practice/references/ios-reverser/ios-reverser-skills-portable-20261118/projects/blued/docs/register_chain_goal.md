# 任务目标：设备注册全链路画像 + 动态加密参数

日期：2026-08-19  
设备：iPhone 7 Plus / iOS 15.8.8 / `com.danlan.xiaolan` 7.48.8  
约束：魔改 frida 27045、无 ObjC bridge；e2e **不**高频重放自造 `_`（软封红线）。

## 一句话目标（可验证）

冷启动到 `POST /passport/device` 200 为止，**每一条会上报设备/风险/广告 ID 的通道**都列出：明文画像字段 + 每个动态/加密参数的 ①②③ 谱系。  
「找到」= 该参数的明文语义已见、来源已归类、封装算法已对上入口；**离线可造**另标，没有对拍不准写「已还原」。

## 判官

| 档 | 标准 |
|---|---|
| 画像 | hook/抓包明文能指出「上报了什么」；字段表无空洞 |
| 封装 | 入口 IMP + 信封格式 + SK/IV 角色说清 |
| ① 已还原 | ≥3 组任意输入字节级对拍 |
| 纯协议注册 | 合成画像 + 离线封 `_` + 单次 POST 解出 `{check,device_id}`（禁止循环/批量） |
| OPEN | 写清缺哪一步，禁止用「风控了」搪塞 |

止损：不烧号。白盒/自研 AES = 工期，继续啃，不当墙。

## 全链路清单（冷启动 39 flows）

### A. 业务设备注册（主）

| # | 接口 | 动态/密文 | 现状 |
|---|---|---|---|
| A1 | `POST argo.blued.cn/passport/device` | body `_` | **加解密都已还原** 各 3/3。解密表不是加密表的逆，请求密文不能用 SK_REQ+解密表解开 |
| A2 | 同上响应 `data[0]._` | `_` | **外层已还原**：`decrypt_b64(_, SK_DEC)` → `{"check":0\|1,"device_id":"rH…"}`。真机二次 `check==1` 不写 keychain；合成首登 `check==0` 才会 `saveFigerprint:`。内层每次换 = ③ |
| A3 | `_` 明文里的 `device_id` | 嵌套 `rH` | **③** 服务端下发、keychain 缓存。唯一写入=`requestCompleteFilter` 解响应 `data[0]._` 后取 `device_id`；`check==1` 不覆盖。客户端 4 SK / token AES **解不开**（不是本地 ID） |
| A4 | `data.extra.smId` / `duId` | 数美/数盟 ID | **另开无预算目标**：`docs/sm_szlm_sdk_goal.md`。宿主已读；SDK 本体未拆干净 |
| A5 | `POST /blued/device_token` | `_` + 明文 `apple:` | **已还原** `encryptToken:` = AES-128-CBC(`hTFBGbJ1w2kD9W3S9a6QAA==`) + ac7d 信封；401 未登录 |

### B. 冷启动旁路（会上报设备维）

| # | 通道 | 动态/密文 | 现状 |
|---|---|---|---|
| B1 | IUNI `/i/idcc\|idaa/report` | body 二进制；`p`/`r` | **body 已还原** AES-ECB+zlib 5/5；`p`/`r` 公式已对上 |
| B2 | AAID `aaid.uyunad.com/v1/getaaid` | query `sign`；body 基本明文 | 画像已见；`sign` **已还原** 3/3 |
| B3 | 百度 sofire `/ios/6/{m,s,r,ck,cl}` | `skey` + 密文 body | 百度设备指纹，非 Blued 注册 |
| B4 | 个推 `ido.gepush.com/sdk/v2/*` | 自定义密文 | CCCrypt DES 已见部分 JSON |
| B5 | 个验 `sdk-open-phone.getui.com` | `content-type: gexin` | 一键登录 SDK，非注册主路径 |
| B6 | 数美 `fp-it.fengkongcloud.com` | 无 TLS | 只 DNS；`smId` 进 A1 |
| B7 | 数盟 `idfa2.shuzilm.cn` | 无 TLS | 只 DNS；`duId` 进 A1 |

### C. 明确不当事中画像

Bugly 崩溃、QQ Connect 配置、有赞 `security_code`、百度地图 `sdkcs/verify`、`social.irisgw.cn/users/tags`（空 GET）。

## 本轮要追到的极致

1. ~~A2/A3 嵌套 `rH` 当本地算法撕~~ — 已是 ③。
2. ~~B1 IUNI~~ — body/`p`/`r` 已对上。
3. ~~B2 `sign`~~ — 已还原 3/3。
4. B4 个推 — **不当注册块**，不啃。
5. ~~A1 Bangcle~~ — 加解密都已对拍。
6. ~~注册块宿主 / UA / 双 channel / 出网 / `s0``s1` / 字段入口~~ — 2026-08-19 19:54 已闭合。

## 进度（2026-08-19 20:27）

交付：`docs/register_portrait.md` §6 + `scripts/register_offline.py --step first|reuse|token|probe`。

| # | 结果 |
|---|---|
| 画像维表 | **有**：每个 `data.*` 字段对上采集类 + 选择子 |
| A1/A2/A3/A5 | 加解密已还原；A2 内层 / A3 = ③ |
| A4 | 入口闭合；box ② 不对拍 |
| UA | **已还原公式**：`getCustomUaWithAppId:7` + `common` 整串 reverse；`16_5` 写死；`080847`→`180847` 是 packed 末位 0/1 |
| 顶层 channel | `a0001i` = 宿主 `getChannel`（`chinaChannel` 写死同值） |
| extra.channel | `AppStore` = receipt ≠ `sandboxReceipt`（不是 `getChannel`） |
| domain | `bd_httpHost` live `https://argo.blued.cn/` |
| 出网 | `buildUrlRequest` → `NSURLSession dataTask`；头无 sign |
| retry | `retryCount<=4` + 3s；本轮冷启动没走 |
| `s0`/`s1` | MD5(当前系统根/沙盒日) == keychain `com.fingerprint.systeminfo` |
| 启动 | `0x6648` → `getShumeiDeviceId:` block `0x67d5c` → `getDuDeviceId:` block `0x4239c` → `config`。duId 回调晚 ~1.6s |
| UA packed | **已对拍** `getNormalVersionCode` live `748080`/`748081`；`verify_ua.py` 2/2 |
| 响应收尾 | `check==1` 不 `saveFigerprint:`；只走 config completion（crash sdk / cookies） |
| B1/B2 | 已还原 |
| 纯协议首登 | 合成身份 → `200` / **`check=0`** + 稳定 `device_id`（20:21） |
| 纯协议回传 | **同一身份** + `s0=s1=1` → `200` / **`check=1`**；响应内层 `rH` 换新，**不覆盖** session（20:26） |
| A5 e2e | `POST /blued/device_token` 纯协议 = 真机：nginx **401** HTML（空 `Basic Og==`） |
| 业务口 | `GET /blued/city_code` 同样 401。nginx 除 `/passport/device` 外要登录 `Basic uid:token` |
| 下一跳 | 账号登录：`/passport/sms`、`/passport/noauth/login-multi-by-mobile`、`/passport/auth`。**不打短信、不开号。** |
