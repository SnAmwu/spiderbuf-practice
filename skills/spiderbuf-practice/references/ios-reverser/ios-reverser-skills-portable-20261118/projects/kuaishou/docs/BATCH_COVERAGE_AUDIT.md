# 批量合成机 vs 真机冷启动 — 全量覆盖审计（对标防标记）

> 真源。回答：**合成机发出的流量，和一台真机冷启动相比，缺什么？哪些缺失会被风控打标？**
> 基线：真机冷启动 75s 窗口（FULLCHAIN_REPORT §4 + corpus）。
> 代码：`batch_register.py --full`（2026-09-14 深夜重写时序）。

## 一、总判定

`--full` 不再是「先三件套再补发」。时序已改成真机顺序：

`fetch → environment → kste/startupconfig → zt 套件 → /k/a → /k/t → kste report/bcupdate → speed`

这仍**不是**真机 25–40 条 / 9 域名的完整复刻。下面表里 OPEN 的项不要写成已修。

## 二、逐项对照

### A 级（身份/指纹）

| # | 端点 | 算法 | `--full` | 备注 |
|---|---|---|---|---|
| 1 | gdfpsec unifiedId/fetch/ios | ✅ | ✅ 已发 | — |
| 2 | gdfpsec environment | sign ✅；s_xfalcon 不校验；carryInfo=`ks_carryinfo.synth_for` | ✅ 时序在 fetch 后、kste 前 | s_xfalcon 仍是占位，分差不校验 |
| 3 | kste /startupconfig | ✅ | ✅ 已发 | — |
| 4 | /k/a | ✅ 短表 | ✅ 已发 | 长 kaw 合法回落 |
| 5 | zt /configs | sig3 ✅；`__clientSign`=游客 `ks_clientsign` | ✅ 已发 | 不再用随机摘要 |

### B 级（行为面）

| # | 端点 | `--full` | 备注 |
|---|---|---|---|
| 6 | /kuaishou/data/t | ✅ 可发 | URL=`/kuaishou/data/t`（不再误打 `/k/a`）；单层 `{"data":b64}`；`Content-Type: application/json`；明文=WeaponArmy 467 形（事件 2100001），did/idfv/ts 回填。field 11 只对齐 48B，**不是** Weapon token |
| 7 | kste /report + /bcupdate | ✅ 可发 | 同 M3 信封；bcupdate 新机 version=0 |
| 8 | push inpush ios/0 | ✅ | zt 套件内 |
| 9 | zt warmup/list、reco/content/settings、pageConfig/pages、material/briefs、feature_plus_v2/settings + 原 brizo/upgrade/yoda | ✅ | 新机 warmup=`{}`、reco=`contents=[]`；不拷越狱 downloadedResources |
| 10 | /rest/n/* 主 API | 暖机另走 clock/spot | 登录态功能，游客非必需 |
| 11 | realtime/collect + mina/log/collect | **OPEN** | 体是 brotli 字典 / gzip 批次，不是带 `is_jail` 的明文 JSON。不伪造字典体 |
| 12 | /kuaishou/data/video/i | **跳过** | 新机没有视频会话，假曝光更脏 |

`is_jail`：真机 `is_jail:"2"` 在 **log2.cmpassport.com**（一键登录 SDK），不在 realtime/collect。合成机无 SIM，不发这条；设备记录 `is_jail=0`；自检用同形 JSON 保证字段为 0。

### C 级（传输）

| # | 项 | 状态 |
|---|---|---|
| 13 | HTTPDNS | **OPEN**，走系统 DNS |
| 14 | gQUIC Q043 :8443 / gfc 登录栈 | **OPEN**。登录 checker/mobileV2 真机走自研 QUIC；我们仍是 TCP |
| 15 | 一键登录 SDK 日志 | 不发（无 SIM；真机也是 200027） |
| 16 | TLS / HTTP 版本 | 已改：`impersonate=safari172_ios` + 强制 HTTP/1.1 + 关默认头。**不是** CFNetwork / iOS 15.8 JA3（curl_cffi 无该档）。桌面 `safari17_0` 已弃 |

## 三、一致性清单

1. **did 三线**：fetch odid → cloud_did 回填 environment / kste / /k/a / zt。
2. **时序**：见 §一。默认（无 `--full`）仍是 fetch → kste → /k/a。
3. **n=1 只一次**：每台 `register_one` 只跑一轮。
4. **IP**：同 IP 多台仍是最强打标。gap≥70s；上量要独立出口。
5. **指纹档**：7P / iOS 15.8.8 模板未改。
6. **越狱**：禁止语料 did；日志不发 `is_jail=2`；`synth_for` 默认 `dylib_clean=True`，carryInfo 不带 Dopamine systemhook。

## 四、落地状态（2026-09-14）

| 项 | 状态 |
|---|---|
| 基础 3 件套 | ✅ |
| `--full` 时序 + zt 扩套件 + kste report/bcupdate + speed | ✅ 代码已接；本轮未对新 did 连发（写类 ≤3） |
| `__clientSign` 游客公式 | ✅ `ks_clientsign` |
| iOS JA3 + HTTP/1.1 | ✅ TCP 层；QUIC **OPEN** |
| carryInfo | ✅ `ks_carryinfo.synth_for` 默认 `dylib_clean=True`（不再带 Dopamine systemhook） |
| /k/t | ✅ URL/单层 JSON/WeaponArmy 明文已接线；field 11 未还原 |
| realtime/collect · mina/log · video/i · QUIC · HTTPDNS | **OPEN**，禁止写成已修 |
