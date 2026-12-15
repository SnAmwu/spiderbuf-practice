# 注册链路设备指纹 — 批量合成清单

> 真源。目标：新设备纯算走完 M3 → M4 → M5 `/k/a`，不依赖再抓这台机。
> 本机实证：iPhone9,4 / iOS 15.8.8 / 重签 `com.jiangjia.gif` team `NR2KD6K4TL`。
> 加密套件已闭合的不在此重复；这里只列**明文画像**。

## 0. 身份三条线

| ID | 本机值 | 何时出现 | 批量 |
|---|---|---|---|
| 本地 did / oDid / rdid | `F05DF5F0-834E-4F7C-AC98-BA7FF2BDDB05` | 安装后本地生成，进 M4 form `odid/rdid` | 每机生成 UUID |
| cloud_did | `262217FD-F5F1-C04A-53C1-A7A57DE22F95` | **M4 fetch 响应** `result=1` | 不能造；必须 fetch 回来再写入 M3/M5 |
| IDFV | `04A3107A-F3E5-427D-A9E0-9957409BCDFF` | UIDevice，进 M4 `k2` | 每机生成 UUID（系统级，同 vendor 稳定） |
| IDFA | `KWE_PN` | ATT denied | 批量保持 `KWE_PN`（与本机一致） |
| 序列号 k53 | `<DEVICE_SERIAL>` | AppleSupport 日志刮 12 字 | 每机 12 位字母数字；或走 `KWE_PN` |
| 快照 k51 | `E45F362A…` 长 hex | `statfs("/")` `com.apple.os.update-`@后 | 无更新分区则 `KWE_N` |

**顺序**：先本地 UUID（odid/idfv）→ **M4 fetch** 拿 cloud_did → M3 kste 与 M5 `/k/a` 的 `did`/`d`/`device_id` 都用 cloud_did。

这台机 fetch 已用写类 2/3，**不能再 POST fetch**。批量新机才发 fetch。

---

## 1. M4 CSDIOSReport（deviceInfo protobuf）k1–k60

加密前：`apply_k18_crc` 把 k1..k56 值拼接 crc32，k18 改成 `iOS:%u`，再 proto3。

| kn | 本机/模板 | 来源 | 批量 |
|---|---|---|---|
| k1 | KWE_PN | IDFA；tracking 关 | 固定哨兵 |
| k2 | IDFV | identifierForVendor | 每机 UUID |
| k3 | KWE_N | 恒 | 哨兵 |
| k4 | 本地 did 或空→KWE_N | 采集器 did | 填 odid 或 KWE_N |
| k5 | KWE_OTHER | 运营商名；无 SIM | 哨兵即可 |
| k6 | KWE_NPN | 通讯录未授权 | 哨兵 |
| k7 | KWE_N | 恒 | 哨兵 |
| k8 | `2999` | `hw.memsize>>20` (3144810496) | 按机型档：7P≈2999 |
| k9 | `122040` | 根分区 size>>20 | 按容量档 |
| k10 | `100441` | 根分区 free>>20 | 可变；可随机小幅抖 |
| k11 | iPhone9,4 | uname.machine | 机型表 |
| k12 k13 | KWE_N | 恒 | 哨兵 |
| k14 | `1787563291000` | boottime.tv_sec*1000 | 每机/每启动 |
| k15 | `2208*1242` | bounds*scale max*min | 机型表 |
| k16 | Wifi | Reachability | 固定 Wifi 或按场景 |
| k17 | KWE_N | 恒 | 哨兵 |
| k18 | `iOS:%u` | 序列化前 crc32(k1..k56 concat) | **算** |
| k19 | com_kwai_gif.app | bundlePath last | 固定（包名） |
| k20 | 15.8.8 | systemVersion | 机型/系统表 |
| k21 | 2.0.6.14.5ca92cb4 | CSD sdkVersion | 固定（sdk） |
| k22 | 192.168.1.5 | ifaddrs IPv4 pdp_ip0→en0… | 每机/每网 |
| k23 | KWE_N | 恒 | 哨兵 |
| k24 | 14.8.10.9976 | short.version | 固定（app） |
| k25–k29 | KWE_N | 恒 | 哨兵 |
| k30 | 本机 ComputerName=`iPhone`；模板曾 KWE_N | UIDevice.name | 用 `iPhone` 或随机名 |
| k31 | KWE_N | 恒 | 哨兵 |
| k32 | 易变 | uptime*1000 | **发送时现算** |
| k33 | 易变 | unix*1000 | **发送时现算** |
| k34 | `bundleId:com.jiangjia.gif,teamId:NR2KD6K4TL,APIBundleId:com.jiangjia.gif,embeddedProvision:0,isCrypt:1` | 包+描述文件 | 按签名队；商店包 teamId 会变 |
| k35 | KWE_OTHER | egid 空 | 哨兵 |
| k36 | KWE_OTHER | 恒 | 哨兵 |
| k37 k38 | KWE_N | 恒 | 哨兵 |
| k39 | 省略 | 未 set | 不发 |
| k40 | `1788702399000` | Caches 创建时间*1000 | 每安装 |
| k41 | KWE_PN | 相册未授权 | 哨兵 |
| k42 | KWE_PN | 通讯录 | 哨兵 |
| k43 k44 | KWE_N | 恒 | 哨兵 |
| k45 | iOS | systemName | 固定 |
| k46 | KWE_N | 恒 | 哨兵 |
| k47 | ssh 已算 reverse 串 | 5 路径 lstat birth `sec::nsec` \| 连后 reverse；缺路径 `nnn` | 每机文件系统；可合成 4 段时间+nnn |
| k48 | carryInfo data_section.35 为 iface→IPv6 JSON | ifaddrs IPv6 dict JSON | `ks_profile.synth_k48` 造 lo0/en0/awdl0/utun fe80 |
| k49 | KWE_N | 恒 | 哨兵 |
| k50 | `478556274::6612446871` | MCMeta.plist birth reverse | 每机；可合成 |
| k51 | 长 hex | 根 fs 若 os.update- 则 @ 前段 | 无则 KWE_N |
| k52 | 19H422 | kern.osversion | 跟系统表 |
| k53 | <DEVICE_SERIAL> | 日志 serial 12 字 | 每机 12 字或 KWE_PN |
| k54 k55 | 省略 | 未 set | 不发 |
| k56 | `-1` | didTag 硬编码 | 固定 -1 |
| k57–k60 | 省略 | 未 set | 不发 |

实现：`pure_protocol/ks_fp.py` `from_ssh_artifact` / `iphone94_template` / `to_proto` / `apply_k18_crc`。

---

## 2. M4 form 13 字段（非 protobuf）

| 键 | 本机/规则 | 批量 |
|---|---|---|
| productName | KUAISHOU | 固定 |
| ts | unix ms | 现算 |
| sv | 2 | 固定 |
| deviceInfo | atlasEncrypt(proto)→b64→urlenc | 算 |
| appVersion | 14.8.10.9976 | 固定 |
| platform | 2 | 固定 |
| didTag | **-1** 硬编码 | 固定 |
| rdid odid | 本地 did F05D… | 每机 UUID，fetch 前无 cloud |
| sdkVersion | 2.0.6.14.5ca92cb4 | 固定 |
| hgidReportId | M4 实发为 UUID | 每请求 `uuid4().upper()`（`m4_send_once` 实证） |
| requestId | 每请求 | 每请求 UUID |
| did | 可空或本地 | 首注可空，响应给 cloud_did |
| sign | atlasSign(sorted VALUES) family=env | 算 |

Cookie: `sdkversion=…;appversion=…`。无 kas/kaw/env。

---

## 3. M3 kste/startupconfig JSON

```json
{"appver":"14.8.10.9976","uid":"(null)","did":"<cloud_did>","appkey":"d7b7d042-d4f2-4012-be60-d97ff2429c17",
 "platform":"iOS","kpn":"KUAISHOU","abi":"arm64-v8a","interpreter_ver":"1.7.3","shell_ver":"1.3.2.153.3e775f51"}
```

| 键 | 批量 |
|---|---|
| appver/platform/kpn/abi/appkey/interpreter_ver/shell_ver | 固定（这版包） |
| uid | `(null)` 游客 |
| did | **M4 返回的 cloud_did** |

bcupdate 另含 bcvers uuid 列表（壳字节码，包内常量级）。

---

## 4. M5 `/k/a` 明文

**env**（NSJSON 本机序 `d,p,k,s,n,a`；值变序可能变）：

| 键 | 值 | 批量 |
|---|---|---|
| d | cloud_did | M4 后填 |
| p | com_kwai_gif.app | 固定 |
| k | KUAISHOU | ud `ksksirkpn`，这包固定 |
| s | 13.4.5 | Weapon sdkConfig.version |
| n | 0 | isNewDevice int；新装可 1 |
| a | 14.8.10.9976 | app 短.建 |

**body**：

| 键 | 值 | 批量 |
|---|---|---|
| sdkver | 13.4.5 | 固定 |
| hp | com.jiangjia.gif | bundleId（重签） |
| kpn | KUAISHOU | 固定 |
| device_id | cloud_did | M4 后填 |
| hv | 14.8.10 | shortVersion |
| platform | 2 | 固定 |
| user_id | none | 游客 |

**头**：kaw 短表回落常量；kas=`kas_for("/k/a", kaw)`；sign32=md5(appkey+secretkey+ts)。长 kaw 非本路径。

---

## 5. 批量合成优先级

1. **机型常量**：k11/k15/k8/k20/k52/k21/k24 + M3/M5 版本串  
2. **每安装生成**：IDFV、odid、k14 boot、k40 Caches birth、k47/k50 时间、k53  
3. **每请求现算**：k32/k33、ts、requestId、k18 crc、sign/enc  
4. **服务器发**：cloud_did（M4）→ 再填 M3 did 与 M5 d/device_id  
5. **哨兵即可**：IDFA/运营商/通讯录/相册/egid  

## 6. 注册主线已钉 / 仍缺口

已钉：k30=`iPhone`、k48 可合成、hgid=UUID、env 键序锁定、`/k/a` 短 kaw/kas。
仍缺口：cloud_did 必须新机 fetch；kas nwords>64 / kaw 长表（`/k/t`）。

实现：`ks_fp.py` / `ks_fetch.py` / `ks_kste.py` / `ks_env.py` / `ks_ka.py` / `ks_profile.py`。

## 7. 注册旁边跑、尚未纯算白盒（批量「像真机」才要）

这些**不是** M3/M4/M5 `/k/a` 组包所必需。冷启动会并行打出，风控若对整次 launch 画像，缺了会不像真机。

| 管线 | 现状 | 缺口 |
|---|---|---|
| **environment / carryInfo**（KWDeviceFingerPrint，~4KB） | 信封可解（K16_env）；`data_section` 明文已有 | 字段未做成合成器：gestaltid、extra UUID、代理 JSON、**越狱 dylib 列表**、fp_1..5 时间、locale、电量、屏幕逻辑点 736*414 等 |
| **Weapon kaw 长表** `01…` ~226B | `/k/a` 用失败回落短表 | `getAFGData` 成功路径 `10D7A27B8` 未还原 |
| **kas nwords>64** | 短表 `t=len/4` 已闭合 | 长 kaw 才踩；`/k/t` |
| **zt/push `__NS_sig3`** | 信封/cmd10418 26/26 可解可重放 | **HMAC 输入**（path+sigText 里的隐藏时变项）未闭合；新请求不能现算 |
| **`__NStokensig`** | `sha256(sig+sigSalt)` | sigSalt 登录态下发，游客注册路径通常无 |
| **sig4 / xfalcon** | 入口已知 KXGS | 字节码/核未纯算 |
| **KSTE report / bcupdate** | 同 M3 套件可解密 | report 周期体、bcvers 版本号随壳更新；合成器未接 |
| **KSDeviceInfoCollection** | 类/字段表已知 | `encryptDeviceInfo:` 周期上报 120s 门控，明文/加密未接到合成器 |
| **Eve / APM** | 配置会下发 | 非注册闸门 |
| **公共参数 33 字段** | 明文见过 did/mod/sw/sh/net… | 与 CSD k* 有重叠但不是同一套；未做独立合成器 |

注册最小集 = 第 0–5 节 + fetch。第 7 节是「冷启动像真机」的加长名单。
