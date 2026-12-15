# 快手 iOS 14.8.10 冷启动 · 埋点上报 + 设备注册全链路报告

> 2026-09-06 · iPhone 7 Plus / iOS 15.8.8 / Dopamine 3.0.4 rootless / 魔改 frida :27045
> 目标: com.jiangjia.gif（原 com.smile.gifmaker，快手主端 v14.8.10 build 9976，重签包）
> 方法: spawn 注入 lite 全链路钩（DNS/BSD socket/nw/libboringssl SSL/NSJSONSerialization 双向）+ 离线重组
> 采集样本: `capture/kwai_20260906_224759.jsonl`（#6，App 全程存活 75s）

---

## 0. 一句话结论

快手 iOS 冷启动的「设备注册」不是单个接口，而是**一条本地身份生成 → 环境上报 → 配置拉取 → 埋点管道激活**的流水线：本地生成双 did + seckey，经 `gdfpsec.ksapisrv.com/rest/infra/gdfp/report/iOS/environment`（~6.4KB 加密环境载荷 + xfalcon token + sig3 族签名）完成设备环境注册，随后 EVE 埋点 SDK 以 `gdfp.gifshow.com/k/a`（AES 加密批次 + URL 签名四件套）持续上报。传输层为自研 Aegon 栈（cronet 系）：TCP h2/http1.1 走 libboringssl，业务大流量走 QUIC(:8443)，旁路心跳/探测走私有 UDP。

---

## 1. 设备身份体系（本地生成的"注册底座"）

| 标识 | 值（本机样本） | 生成/来源 | 出现位置 |
|---|---|---|---|
| **did**（API 层设备 ID） | `262217FD-F5F1-C04A-53C1-A7A57DE22F95` | 本地持久化（gdfp/kste SDK 域） | gdfpsec Cookie `did=`、environment 表单 `outDd=`、zt 接口表单 `did=`、push bind |
| **odid / randomDid** | `F05DF5F0-834E-4F7C-AC98-BA7FF2BDDB05` | 本地（"cloud_did" 事件载体，did_tag=-1/0/2 多标记） | zt 表单 `odid=`/`randomDid=`、EVE 事件 |
| **seckey** | `fadd2a26dd01672bb691f818b1142908` | 本地首次启动生成（t+3.1 事件 `{"privacy":false,"seckey":...,"appkey":"50000"}`） | gdfp URL `secretkey=` 参数 |
| **appkey** | `50000`（gdfp 埋点域） / `d7b7d042-d4f2-4012-be60-d97ff2429c17`（APM 设备信息域） | 常量 | URL/Cookie/事件 |
| **globalId / userId** | `none`（未登录、未发 gid） | 服务器之后下发 | gdfp Cookie |
| **app_session_id** | 每 session 新 UUID | 本地 | EVE 生命周期事件 |

关键事件序列（#1 采集，t=0 为注入点）：
```
t+1.45  {"model_Info":"iPhone9,4","cloud_did":"F05DF5F0-...","did_tag":"-1","action":0}
t+3.11  {"reserved":"0;","privacy":false,"seckey":"fadd2a26...","appkey":"50000","kpn":"KUAISHOU"}
t+3.29  {"puid":"","guestId":"","privacy":"1","stage":"Result","state":"3"}   ← 隐私判定流
t+3.64  KXGSZTCore.bundle seg_res 加载 (bc_md5/isLoadVM:false)              ← 安全SDK(VM保护线索)
t+3.69  {"sdk":"EVER_SDK_START_INIT"}                                        ← EVE埋点SDK启动
t+3.92  {"status":"INITIALIZATION","app_session_id":"..."}                   ← 会话生命周期
t+4.05  {"appver":"14.8.10.9976","uid":"(null)","did":"F05DF5F0-...","appkey":"d7b7d042-...","kpn":"KUAISHOU","abi":"arm64-v8a","interpreter_ver":"1.7.3","shell_ver":"1.3.2.153.3e775f51"}  ← APM设备信息上报载荷
```

### 1.1 身份持久化位置（prefs_after_run6.plist 实证，276 键）
| 标识 | NSUserDefaults 键名 |
|---|---|
| API 层 did (262217FD-…) | `KLink_Persistent_klink.device_id`（KLink 网络库持久化） |
| seckey | `sk`（明文键名） |
| 隐私弹窗确认态 | `kKSUnloginPrivacyAlertHasConfirmed = 1`（**已确认为 1** —— 设备级流程不被弹窗拦截的直接原因；早前"弹窗可能阻塞"的判断据此修正） |
| Weapon 安全组件 | `WeaponUUIDKey` / `WeaponTokenKey`(64ch token) / `WeaponPublicTokenIncrementTimeKey` / `WeaponTokenUserCountKey` |
| SSL Pinning 材料 | `weapon_all_sec_key`(=*.kuaishou.com, GlobalSign RSA OV SSL CA 2018) + `weapon_sec_data_key`(整证 b64) + `weapon_sec_publickey_key` + `weapon_sec_serialnumber_key`(=BAAAAAABIVhTCKI=) |
| 签名材料 | `ks.rubas.sha.256.hex.key` = bc6312c5e062b5a068dfa7819a1fe12983b13997d921b9099aadac8700d4e694（rubas=签名内部名） |
| 其它安全 | `weapon_sec_name_key`/`weapon_sec_summary_key`(=GlobalSign b64)、`kSupportedDangerousHookSystemVersion`='26.4.1'（反钩子配置）、`com.amap.adiu.desencrypt` |
| EVE 持久化 | `EveLastLaunchTime_` / `EveLastLogLocalTaskFileTime_` |

---

## 2. 传输层（Transport）

### 2.1 TCP
- **业务 TLS**：IPv4/IPv6 :443（`240e:...:443` 电信 v6 直连 ksapisrv 系），SNI 见 §4。
- **localhost 探针（实证全清单，#6 全量）**：`127.0.0.1:27042 ×8`（原版 frida 端口，高频反Frida 探测；未监听=探测负）；**`27045` 零探测**（魔改端口隐身实证）；`8100-8109`/`18100`/`31000`/`47164-47179` 各×1（本地端口扫描，具体目的未实证，疑似本地缓存代理/服务发现）；unix socket IPC。
- fd 层结论：大量业务 TCP **不走可钩的 socket/connect 符号**（D-17），由 nw_connection/内嵌 cronet 建立 —— 本次以 `nw_connection_start`+endpoint 拿逻辑目的地（D-18 修复后正常）。

### 2.2 UDP（载荷级实证）
| 流量 | 实证依据 | 判定 |
|---|---|---|
| **:8443 + '?' 大数据报（1232/1350B W；16384B R ×30）** | 载荷含 ASCII `Q043` 版本串 + `CHLO`/`PAD`/`SNO` 握手 tag | **gQUIC Q043**（老 Google QUIC，非 IETF QUIC v1）——Aegon 内嵌 gQUIC 栈；`Alt-Svc: quic=":8443"` 吻合 |
| **'?' 72/74/76/79B W + 55-88B R** | 载荷内嵌**明文域名**：`cn.pool.ntp.org`、`az4-api-js.gifshow.com`、`multi-az-cdn-hy302.v6.inkuai.com`、`net-detect.v4v6.kwd.inkuai.com`、`httpdnsjs-cs-scd.yximgs.com`、`apijsv6-cs-scd.benber-tech.com`、`opencdnksimgbdv6.jomodns.com`、`hdns.k-dyn.com` | **多 provider HTTPDNS**（自家 kwd.inkuai/k-dyn + benber-tech + jomodns + yximgs），头格式 `00000001/03` + 域名 + 类型/回源字段 |
| **:30200/:61385/:13501 等 R 1399-1400B** | 头 `04 000003 0008`，内嵌 `080a 09c9ed8f 2f9880d1` 类 TCP-timestamp 结构字段 | **未识别私有传输**（大数据报通道，Aegon 数据面候选；语义待静态） |
| NTP :123（48B） | W 首 `23 00 04fa`(VN4/Mode3-client) → R `24 03`(Mode4-server) | 标准 NTP ✓ |
| mDNS 192.168.1.13:5353（43B） | `0000` 起 DNS query 格式 | 标准 mDNS ✓ |
| '?' 28B W（00000001×2…）×186 / 4B R（00000000）×104 | 全 0/1 结构，186 个全不同 | HTTPDNS/探测通道的请求-ACK 对（与上同通道） |
| '?' 36B W（`02000000…1002 01bb 71f07b13`） | `01bb`=443 端口内嵌 | 网络质量探测（目标端口编码 443） |
| '?' R 56B（内嵌 `c0a8010d`=192.168.1.13） | 本机 IP 入载荷 | 本机网卡/出口探测 |

---

## 3. TLS 层

- 全部业务 TLS 经 **系统 libboringssl.dylib**（SSL_write/SSL_read 可钩，本机 base 0x19a08d000）。
- **ALPN**：`http/1.1` ×168 / `h2` ×61。h2 用于静态 CDN（h66.static.yximgs.com、s1-11953.kwimgs.com）；**API 走 http/1.1**（keep-alive）。
- SNI 计数 top：api.kuaishouzt.com(52)、gdfp.gifshow.com(54)、h66.static.yximgs.com(45)、log2.cmpassport.com(30)、s1-11953.kwimgs.com(16)、kste.ksapisrv.com(9)、gdfpsec.ksapisrv.com(3)、push.gifshow.com、api.kwaizt.com、az4-*（API 多活测速组）。

---

## 4. HTTP 层 · 冷启动端点矩阵（#6 实测，全部 200）

### 4.1 设备注册/环境上报（本次任务核心）
| 端点 | 作用 | 载荷/信封 |
|---|---|---|
| `POST gdfpsec.ksapisrv.com/rest/infra/gdfp/report/iOS/environment` | **设备环境注册上报**（6395B 表单） | `s_xfalcon=HUDR_...$TE_<hex>`（xfalcon 安全 token）+ `outDd=<did>` + `ts` + `sv=3` + `sign=<64hex, 5a54 族>` + `carryInfo=<~4KB base64 加密环境包>`；Cookie: `did=<did>;sdkversion=7.2.5.24.6ce1b61a;appversion=14.8.10.9976` |
| `POST push.gifshow.com/rest/zt/inpush/content/ks/ios/0` | 推送配置拉取（uid=0 态） | `did=<did>&sdk_ver=3.9.25&conf_ver=200&uid=0` + `__NS_sig3` + `__clientSign` |

> 注：推送 token **绑定**路径 `/rest/infra/push/token/ks/bind/ios` 仅见于配置下发（receiveUrlPath 族），本次 75s 窗口内**未观测到实际调用**（无 APNs token 上报动作），后续登录态窗口需复核。
| `POST kste.ksapisrv.com/rest/kste/startupconfig`(510B) / `report`(2616B) / `bcupdate`(824B) | KSTE 启动配置/上报/BC 更新（bc_md5 对应 KXGSZTCore seg_res） | 全线同一加密信封：`encData=<b64>&sign=<64hex>`，encData 固定前缀 `WlTu3cw5/3+Q…`，响应 `{"code":1,"data":"<同前缀 b64>"}` —— 对称加密通道 |

### 4.2 埋点上报（EVE SDK 数据面）
| 端点 | 信封 |
|---|---|
| `POST gdfp.gifshow.com/k/a?sign=<32hex>&timestamp=<unix秒>&appkey=50000&secretkey=<seckey>` | 头: `kaw: MDAgOG...`（b64 二进制 token, 21B, 00 00 前缀）+ `env: kRIAMFud...`（b64 加密环境 blob, 请求间恒定）+ `kas: 0044d323...`（34hex, 逐请求变化）+ Cookie 设备画像（`userId=none; platform=IPHONE; channel=a; mod=iPhone9%2C4; sysver=15.8.8; globalId=none; cdid_tag=2; did_tag=0`）；体: **裸 b64 密文**（216B）或 `{"data":"<b64>"}`（489B）—— AES 加密的事件批次 |
| `POST gdfp.gifshow.com/kuaishou/data/t?sign=...&timestamp=...&appkey=50000&secretkey=...` | 同信封；/k/a 与 /k/t 为不同事件类（语义命名未实证，仅观测到 result 码不同：/k/a→200、/k/t→1） |
| `POST gdfp.gifshow.com/kuaishou/data/video/i` | 视频/曝光类 |

> 明文侧已由 NSJSONSerialization 层全量捕获（jsonU=400 条）：事件含 `sequence_id`、`pipe_type`（low_frequent/realtime/cover_show/real_show/instant/click2/high_frequent/mini_program 八桶）、`customEvent`/`taskEvent` 计数、Launch 阶段耗时（Launch/QUEUE/INITIALIZATION/START/AUTHORIZED）、`is_first_start` 等。**密文批次 = 这些明文的批量加密打包**。

**响应侧（chunk 感知解码后）**：
- `/k/a` → `{"result":200,"data":"tF876LhuwZYUY4iz9HwPNGUCZCBOIaaklaMqPD5AP48="}` —— 服务器回 32 字节加密 blob（ack/票据/下轮密钥材料，待静态定位用途）
- environment → `{"result":1,"error_msg":""}`（收讫）
- 测速 `/rest/n/system/speed` → `dataRsp=eyJpcHY0I...`（b64 解 = `{"ipv4":"113.247.18.79","ipv6":""}`，服务器回显客户端 IP）
- 全程响应头**无 Set-Cookie**：did/seckey 均为客户端自产自持，非服务器下发
- 响应头 `Alt-Svc: quic=":8443"` + `X-KSLOGID`（服务端日志追踪 ID）

### 4.3 中台配置/升级（api.kuaishouzt.com / api.kwaizt.com）
`/rest/zt/appsupport/ios/brizo/check`(+check2) / `configs` / `checkupgrade` / `reco/content/settings` / `yoda/biz/info` / `resource/warmup/list` / `material/briefs`
- 公共参数全量（660B 表单）：`__NS_sig3` + `__clientSign` + `did/odid/randomDid` + `client_key=56c3713c` + `cdidTag=2` + `didTag=0` + `countryCode=us` + `kpf=IPHONE&kpn=KUAISHOU&ver=14.8&mod=iPhone9,4&sys=iOS_15.8.8&net=WIFI&lat/lon=0&token=&userId=`（未登录态全空）。

### 4.4 其它
- `GET /rest/n/system/speed` ×6（az4-api/live/upload × js/idc 网络测速选路）。
- `log2.cmpassport.com:9443` 中国移动一键登录 SDK 日志（`quick_login_iOS_9.6.11`，**`is_jail:"2"` 上报越狱态**，resultCode 200027=无SIM 不可用）。
- 配置下发 reveals：`/rest/infra/push/ack/ks/arrive|click|status`、`/rest/n/live/contentLabel`、`/rest/n/live/stayInfo/v2` 等（后置业务面）。

---

## 5. 签名/加密信封清单（全部经多样本实证，算法定位→静态合并）

### 5.1 64hex 签名字头分类学（n 样本实证）
| 子系统 | 恒定子前缀 | 样本数 | 出现 |
|---|---|---|---|
| `__NS_sig3`（zt/push 表单） | `5a54eddda64b4df4` | 6 | zt 全接口 + push bind |
| kste `sign` | `5a54eeddcc39ff7f` | 3 | startupconfig/bcupdate/report |
| gdfpsec `sign` | `5a54ecdd594b0dae` | 1 | environment |
| URL `sign`（32hex，md5 形态） | 无（全变） | 2 | gdfp /k/a、/k/t |

→ 同属 `5a54e` 家族（签名输出自带 4-5 字节版本/密钥指纹头），各子系统子前缀不同 = **不同密钥或不同算法分支**。md5(seckey+ts) 等 6 组朴素组合已排除。

### 5.2 载荷绑定结构（重要实证）
- **environment `carryInfo`（双重 URL 编码!）解出 4040 字节，头 16 hex = `5a54ecdd594b0dae` = 本请求 `sign` 的前 16 位** —— 签名前 8 字节直接嵌入加密载荷头做绑定；其余 4024B 高熵非 gzip（加密体）。
- **kste 信封**：请求= `encData=<b64>&sign=<64hex>`；全部 kste 请求 encData 共享固定前缀 `WlTu3cw5/3+Qs8u9VTIESnhsc2RmX3Y3`；响应 `data` 同前缀 → **对称加密通道**（固定 key 头/指纹 + 会话数据）。
- **gdfp 埋点体**：裸 b64（216B）或 `{"data":"<b64>"}`（489B）；`/k/a` 响应回 `{"result":200,"data":"<32B 加密 blob>"}`（服务器下发材料，用途待静态）。

### 5.3 gdfp 头三件套（n=2，raw hex）
| 头 | 原始字节 | 结构观察 |
|---|---|---|
| `kaw` | `30 30 20 38 68 e9 44 b7 ba 09 3e b1 45 db 0c 0b 7d 04 13 80 5a` (21B) | 前 4 字节为 ASCII `"00 8"`，余 17B 二进制；会话内恒定 |
| `env` | `91 12 00 30 5b 9d 04 6c c6 0d 99 40 ef f4 32 e0…` (144B) | b0=0x91（版本?）、b2-b3=0x0030(48，长度场? 144=48×3)；会话内恒定 |
| `kas` | `00 44 d3 23 e6 db b6 8c…` / `00 41 d9 25 e3 82 b4 8e…` (17B) | b0=0x00，b1 变化(0x44/0x41)，后 15B 逐请求变 → 与 body/ts 关联的签名 |

### 5.4 s_xfalcon（environment）
- 结构：`HUDR_<44ch b64(=49B)>` + `$TE_<90 hex>`；TE hex 含重复片段 `0d2220405f7a`×2（结构化非纯随机）。语义待静态。

### 5.5 签名材料持久化（prefs 实证）
- `WeaponTokenKey`(64ch)、`WeaponUUIDKey`、`WeaponPublicTokenIncrementTimeKey`（Weapon 组件 token 体系）
- `ks.rubas.sha.256.hex.key` = `bc6312c5…e694`（rubas 签名密钥）
- `weapon_all_sec_key` = `*.kuaishou.com` + GlobalSign RSA OV SSL CA 2018 + `weapon_sec_data_key`(整证) + `weapon_sec_publickey_key` + `weapon_sec_serialnumber_key` = **证书 Pinning 材料**

---

## 6. 埋点 SDK 架构（EVE）

- 初始化：`EVER_SDK_START_INIT` → 八桶管道（low_frequent/realtime/cover_show/real_show/instant/click2/high_frequent/mini_program）→ 批量加密上传 `/k/a`。
- 生命周期事件链：INITIALIZATION → START（is_first_start）→ AUTHORIZED（授权态翻转）→ Launch/QUEUE 耗时 → `is_launch_finished`。
- 事件明细（明文样本）：框架页埋点 `{"evt":"pageShow","ea2":"ENTER","p2":"LIVE_WATCH"/"PROFILE"/...}`、配置开关包、feed 上下文（refresh_id/位置授权/adClientInfo）。

---

## 7. 方法学记录（本次踩坑与修复）

1. **D-18 复发（致命）**：moyi 模板 `nw_connection_create` 钩子对 a[1]（parameters）调 `nw_endpoint_get_hostname` → `doesNotRecognizeSelector` ObjC 异常穿透 JS try/catch → `com.apple.CFNetwork.Connection` 线程 SIGABRT（crash 实证栈）。**a0 才是 endpoint**。已修 kuaishou/moyi 两份模板。快速定位法：`.ips` 的 faultingThread 帧 `nw_endpoint_get_hostname +76 ← gum trampoline`。
2. **系统函数重钩 15s 冻结教训重现**：path 隐藏(open/stat/faccessat/fopen)、`_dyld_get_image_name` 假路径、裸 read/write 钩 = 快手上必崩（#1/#2/#3 三连崩）。**零钩对照实验**（spawn+noop，45s 存活）一把定界是钩子问题而非 App/环境问题。lite 版（DNS+socket 收发+nw(修)+SSL+NSJSONSerialization）全程存活。
3. **frida 模块 size 陷阱**：`Process.getModuleByName('com_kwai_gif').size`=7MB 只是 __TEXT；407MB 代码在自定义段 `__KS_TEXT`（KXGSZTCore booting protection，isLoadVM 标志）。全段扫描需自行 parse LC_SEGMENT_64。
4. `com.gif.booting.protection.plist` 有 `ContinuousCrashOnLaunchCounter_` 连续崩溃计数，连续崩后会触发修复路径 —— 实验前 rm 复零。
5. 网络探测面：App 主动连 `127.0.0.1:27042` 探 frida（未监听=负）；CMCC SDK 上报 `is_jail`。魔改 27045 旁挂体系保持隐身。

## 8. 边界与完整性审计（2026-09-06 二次核查后）

### 8.1 已验证成立
- h2 流量**仅静态 CDN**（s1-11953.kwimgs.com / h66.static.yximgs.com），无业务 API 走 h2 → 无需 HPACK 深解
- 全部响应 200，无 Set-Cookie，did/seckey 客户端自持（plist 键名已钉死，见 §1.1）
- 隐私确认态 `kKSUnloginPrivacyAlertHasConfirmed=1` —— 设备级链路完整跑通的原因
- kste 响应为加密 config blob（`data:"WlTu3cw5..."`，服务端→客户端也有加密通道）

### 8.2 明确未覆盖/遗留
1. **jsonU 打满 400 预算**：t+40s 后的明文埋点事件未捕获（稳态上报节奏只见到 `{"timeInterval":60}` 配置，未跑满一个批次周期）——下轮采集把 JSON_MAX_UP 提到 1500+ 即可
2. **QUIC :8443 明文未解**：业务可走 QUIC 升级（Alt-Svc 证实），其载荷加密未破，只到传输层元数据
3. **私有 UDP 心跳协议**（115B → :30200/:13501 等）未识别（Aegon 私有协议，载荷语义未知）
4. **签名/加密算法**（`__NS_sig3`、kas、URL sign、carryInfo/AES key 派生、/k/a 响应 blob 用途）：md5(seckey) 族朴素派生已排除；锚点已交静态（Weapon/rubas 键值已在 §1.1 补充为静态入口线索）
5. **用户级注册**（隐私弹窗后的真实手机号登录/用户注册）不在本次设备注册范围内
6. KSWidgetExtension（独立进程）的网络行为未捕获
