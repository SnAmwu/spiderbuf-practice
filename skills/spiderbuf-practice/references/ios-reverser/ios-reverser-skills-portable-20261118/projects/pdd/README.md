# PDD（拼多多）8.28.0 iOS 逆向项目

目标：iPhone 7 Plus / iOS 15.8.8（越狱）上的 `com.xunmeng.pinduoduo`（进程 `pinduoduo`，build `202610181455`）。
本轮任务：**连接设备、对 PDD 做传输层 + 网络层 Hook，取证设备注册全链**。

## 目录

| 路径 | 内容 |
|---|---|
| `docs/REGISTRATION_CHAIN.md` | **主交付**：设备注册全链动态取证报告（时间线、字段谱系、证据强度、未解项） |
| `docs/DYNAMIC_HOOKS.md` | 传输层/网络层 Hook 架构、OpenSSL 记录层 RVA、抓包格式、复现命令、踩坑 |
| `docs/static_recon.md` | 静态侦察报告（teammate static-recon）：bundle/容器/签名/注册态材料 |
| `hooks/pdd_full_capture.js` | 当前主 hook：App 自建 OpenSSL 记录层明文 + 系统 libboringssl + BSD/Network 层 + ClientHello SNI |
| `hooks/pdd_net_capture.js` | 旧版 hook：仅系统 libboringssl + 网络层（对照用） |
| `hooks/*probe*.js` | RVA 定位/读函数候选/ObjC 方法枚举/调用栈探针 |
| `scripts/pdd_full_capture_run.py` | 抓包 runner（kill→spawn→attach→resume→落盘 JSONL） |
| `scripts/pdd_cache_clear.py` | **抓注册链前置**：清缓存（保留注册态/Keychain），前后校验 hash，支持 `--dry-run` |
| `scripts/parse_flows.py` | h1/h2/HPACK 离线解析器（含 `test_parse_flows.py` 自测） |
| `scripts/registration_chain_transcript.py` | 按连接/SNI/栈把抓包整理成请求-响应成对 transcript（chain_stage 标注、JSON+MD，26 项自测） |
| `scripts/analyze_registration_flows.py`、`registration_timeline.py`、`cacheclear_registration_details.py`、`flows_list.py` | 注册链字段/时间线/清缓存轮详情抽取 |
| `scripts/find_tls_anchors.py`、`disasm_report.py` | 静态定位 OpenSSL 记录层 RVA |
| `scripts/pdd_*.py` | 设备/模块/符号/ObjC/OpenSSL 探针 runner |
| `capture/` | 明文抓包 JSONL + meta（`pdd_full_20261021_171507.jsonl` 最新整合轮：device_record+meta_info+phantom+指纹单轮全抓；`pdd_full_20261021_165530.jsonl` 清缓存冷启动；`pdd_full_20261021_164945.jsonl` 温启动） |
| `artifacts/` | flows/注册链报告/静态扫描/锚点/日志 |
| `binary_analysis/` | 主二进制（`pinduoduo.1a7428ea6d3d2141.raw`，68MB）、bundle 全量、容器状态文件、静态 facts |

## 依赖与环境

- 主机：Windows，项目 `.venv`（Python 3.13.5，frida **17.15.3**、tidevice 0.12.11、lief、capstone、numpy、hpack、zstandard）。
- 设备：iPhone 7 Plus（UDID `RETIRED_DEVICE_UDID…`），越狱（Dopamine），魔改 frida `coreservd@27045`（`re.coreload.svc2`）。
- 连接：`tidevice -u <UDID> relay 27147 27045`，Frida `add_remote_device('127.0.0.1:27147')`；禁止 `get_usb_device()`/27042。
- 设备当前挂 Shadowrocket（198.18.x fake-IP / 8.8.8.8:20480），解析 connect 目标 IP 时需注意。

## 用法

```powershell
$root='F:\ProBlemObjectSet\ios_reverser_opus'
$env:PYTHONIOENCODING='utf-8'
# 0) 清缓存（抓注册链必做！保留 Preferences/App Group/MMKV/Keychain，仅清缓存层）
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\scripts\pdd_cache_clear.py" --dry-run
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\scripts\pdd_cache_clear.py"
# 1) 冷启动 + 全栈明文抓包（kill 现有进程 → spawn → attach → resume，不重装不清注册态）
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\scripts\pdd_full_capture_run.py" --seconds 240
# 2) 解析 + 注册链抽取
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\scripts\parse_flows.py" projects\pdd\capture\<capture>.jsonl -o projects\pdd\artifacts --tag final
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\scripts\analyze_registration_flows.py" projects\pdd\artifacts\flows_final.json
# 3) 解析器自测
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\scripts\test_parse_flows.py"
```

## 关键结论（详见 docs/REGISTRATION_CHAIN.md）

- PDD 有**两套 TLS 栈**：核心 API（`api.pinduoduo.com`/`meta.pinduoduo.com`/`m.pinduoduo.net` 等）走主二进制内静态链接的 **OpenSSL 1.1.1zg（自研记录层）**；埋点/APM（`th*/xg/apm*`）走系统 `libboringssl`。只 hook 系统 SSL 会漏掉注册链。
- 自研记录层明文点（RVA，仅 build 202610181455）：写 `0x2662c8`（type/buf/len），读 `0x2670b8`（buf/len/&copied）；已用它抓到 61 条完整 flow。
- **抓注册链必须先清缓存再冷启动**（实测验证）：清缓存冷启动必现 **`POST api.pinduoduo.com/api/galen/app_device/record`**，明文上传 `uuid/IDFV(vender_id)/APNs device_token/推送/定位/CT 状态 + pdd_id`；最新整合轮（17:15:07）单轮同时抓到 device_record + meta_info + phantom + 首页 IPv6/时间指纹，70 条请求全部成对（100%）。
- 设备身份材料：服务端下发 `api_uid`（清缓存后每响应 Set-Cookie 刷新，一次启动 12 个值）/`pdd_id`（`etag`+body，服务端回显）/`pdd_vds`，本地 `install_token`(36 字符 UUID，App Group)，每请求 `rctk`+`rctk-sign`+`anti-token`；`device_token` 与静态 `__DEVICE_TOKEN__`、`uuid` 与 APM `did` 三侧互证。
- 深挖静态证据（注册/风控/签名/白盒候选 RVA）见 `docs/STATIC_DEEP_DIVE.md`（teammate static-deep）。
- 未解：`meta_info`/`phantom` 加密体、`rctk/rctk-sign/anti-token` 算法、首装注册序列（需可重置设备）、Keychain 动态存储；清缓存不删注册态（Preferences/App Group/MMKV/Keychain），首装不能由本轮外推。

## 边界与操作约束

- 抓注册链前会清 **App 缓存层**（Caches/Cookies/HTTPStorages/WebKit/SplashBoard/组件缓存/PinduoduoPrivate/legoLibCaches/tmp）；**保留** Preferences、App Group（install_token/risk_token/curPddId）、Documents/mmkv、Keychain，不重装、不换账号、不重置设备。清理前后校验 plist sha256 证明注册态未变。
- 每次抓包为冷启动（kill→spawn），抓包结束保留 App 运行态；不清缓存时抓不到设备注册记录（实测）。
- 只读静态分析（容器/文件）不读 Keychain 明文；Keychain 动态 hook 曾导致目标启动异常，已回退（见 DYNAMIC_HOOKS 踩坑记录）。
- 不做 pinning 绕过、不做反检测清洗；抓包基于进程内明文层，不经过代理。
- 证据与结论按强/中/弱/未知分级；未观察项不写成已完成。
