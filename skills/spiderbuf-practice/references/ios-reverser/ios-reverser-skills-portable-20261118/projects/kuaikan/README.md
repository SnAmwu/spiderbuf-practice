# 快看漫画 (Kuaikan) — iOS 数据接口逆向

## 目标
抓取并分析快看漫画 iOS 端的数据接口(URL / 参数 / 签名 / 响应结构),为协议还原打基础。

## 目标画像
| 项 | 值 |
|---|---|
| Bundle ID | `com.kuaikan.comic` |
| 名称 / 可执行 | Kuaikan |
| Bundle 路径 | `/var/containers/Bundle/Application/368D1D0F-D82E-4D4E-9CAF-958525997B84/Kuaikan.app` |
| 加密 (cryptid) | **1（FairPlay 加密）** → 静态分析需砸壳;抓包不需要 |
| 网络栈 | **BoringSSL 自带 TLS 栈**(`boringssl.framework` + `crypto.framework`)+ **腾讯 TQUIC**(`Tquic.framework`,QUIC/HTTP3 over UDP) |
| 其它框架 | MMKV(本地 KV,疑存 token)、Realm(DB)、GDTMobSDK/KSAdSDK(广告)、TTFFmpeg/libvcn(多媒体) |

## 抓包方案（已定：frida hook BoringSSL）
传统 HTTP 代理对本 App 有两大坑:① BoringSSL 层 SSL pinning;② TQUIC 走 UDP,HTTP 代理抓不到。
因此走 **frida hook `SSL_read`/`SSL_write`**(纯原生 Interceptor,天然绕 pinning、免证书免代理),配合**禁 QUIC** 让流量回落 TCP HTTPS。

## 现状 / 进度
- [x] 定位 App、确认 cryptid、识别网络栈(boringssl + TQUIC)
- [x] 探测 boringssl `SSL_read`/`SSL_write` 符号(未 strip,export 520 / symbol 6470)
- [x] SSL 收发 hook(App boringssl + 系统 libboringssl)+ TQUIC 请求侧 hook + 常驻驱动
- [x] 抓包 + HTTP/2 / HPACK 解析 → 90 接口清单(见 `docs/api_inventory.md`)
- [x] 定位签名/加密载体(app-info.app_secret_sign / visitor_sign / cipher-key,见 `docs/signature_notes.md`)
- [ ] 砸壳 + 反编译 + 查加固(子 agent 进行中 → `docs/hardening_analysis.md`)
- [ ] 还原 app_secret_sign 算法(→ ios-protocol-signature)

### 关键结论(抓包阶段)

- 业务域名: **api.kkmh.com**(核心 48 接口)/ pay.kkmh.com / social.kkmh.com / init.kkmh.com / ipv4·ipv6.kkmh.com
- 主签名: `app-info`(base64 JSON)里的 **app_secret_sign**(32hex MD5,随时间戳 `kk_c_t` 变)
- 设备签名: **visitor_sign**(相对固定,基于 idfv/visitor_id)
- 敏感接口(device/did/create、cloud_config)带 **cipher-key**(疑 RSA 加密的请求体密钥)
- 传输分栈: 业务走系统 NSURLSession **h2**(kkmh.com);广告走 App 内 **TQUIC**(gdt.qq.com/穿山甲/快手)
- 运行时防护弱: spawn frida 注入全程无阻、无秒退

## 入口
- 符号探测: `python scripts/probe.py`(按 UDID spawn,产物 `artifacts/probe_result.json`)
- Hook 脚本: `hooks/`
- 抓包产物: `capture/`
- 分析笔记: `docs/`

## 连接基线
真机 iPhone 7 Plus / iOS 15.7.2 / rootless 越狱 / frida-server 17.15.3。UDID `RETIRED_DEVICE_UDID`。
> ⚠️ 主机同时接了 Pixel 6,frida `get_usb_device()` 会选错设备 → 所有脚本一律 `frida.get_device(UDID)` 按 UDID 精确选 iPhone。

## 2026-10-28 瘦身

删除 `binary_analysis/Kuaikan.decrypted.i64`(1.7G，与 `ipa/` 下同库重复)；项目 3.7G→2.1G。`ipa/Kuaikan.decrypted.i64`、encrypted/decrypted 二进制全部保留。
明细：`artifacts/_cleanup_20261028/manifest.tsv`；重建方式：`artifacts/_cleanup_20261028/README.md`。
