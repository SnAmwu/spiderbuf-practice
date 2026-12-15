# 同盾设备注册 — 完整梳理(2026-08-09)

> 目标:把同盾(Tongdun/FMDevice)设备注册的全流程 + 81 个 collect 字段逐个搞清楚,
> 实现完整脱离真机的纯协议设备伪造。基于 frida 实证 + IDA 反编译 + KAT 验证。

---

## 1. 设备注册全流程

```
App 启动
  → FMDeviceManager.init → collect(采集 81 字段设备指纹)
  → assemble plain(4KB 二进制,字段按写序 XOR keys[i] 编码)
  → encryptDeviceInfo(deflate+FM-XOR) → SM4-CBC → profile body
  → UDP preface + 自定义 TLS(ClientHello 指纹) + POST profile.json
  → 服务端返回 tokenId(blackbox) + Set-Cookie XXID
  → blackbox 用于交易请求的 tongDunReportData
```

**plain 布局(LOCKED,IDA + frida 双证)**:
```
[0:4]    magic = acefbcda
[4:8]    field_count = 81 (u32le)
[8:12]   payload_size = len-16 (u32le)
[12:16]  seed = MurmurHash2(plain[16:], 0) (u32le)
[16:97]  keys[0:81] (blob80=keys[0:80]; head[0]=keys[80]=h0)
[97:421] directory: 81 × [rel u16le | fid u8 | type u8]
[421:]   body(字段 i 在 body[rel_i], XOR key = keys[i])
```

**加密链(字节级锁定)**:
- `encryptDeviceInfo(plain)` = device_zlib(level=6, header 78 01) + 位置相关 FM-XOR
- body = SM4-CBC-PKCS7(enc, key=bC2NK*ozsdrOpsam, iv=1234567812345678)
- ETag = sha256hex(body || ascii(timeMs))
- POST tongdun-fingerprint.walmartmobile.cn/ios3_8/profile.json

---

## 2. 81 字段完整分类(脱离真机的关键)

### 分类定义
| 分类 | 含义 | 脱离真机处理 |
|------|------|-------------|
| **APP_CONST** | App/SDK 版本常量,所有设备相同 | 用正确值(不携带身份) |
| **MODEL_ATTR** | 机型+iOS 属性,同机型相同 | 用机型表正确值(不携带个体身份) |
| **DEVICE_UNIQUE** | 设备唯一标识,每台不同 | **全新随机(必须换)** |
| **RUNTIME** | 每次启动变化(时间/ASLR/状态) | **全新生成(合理值)** |
| **DERIVED** | 其他字段的哈希(MD5/SM3) | **按公式自洽重算** |
| **SERVER_ISSUED** | 服务端下发(③透传) | **首次 collect 获取** |
| **REDUNDANT** | 同值多处存储 | **保持冗余一致** |
| **UNKNOWN** | 来源未还原 | **全新随机(待还原验证)** |
| **CONST** | 固定值(0/1/echo) | 不变 |

### 字段明细表

#### APP_CONST(不变,所有设备相同)
| i | role | 值 |
|---|------|---|
| 0 | app_type | `iOS` |
| 1 | sdk_ver | `3.8.2.1-S` |
| 42 | bundle | `cn.samsclub.iphone_5.0.149` |

#### MODEL_ATTR(机型 iPhone9,4 + iOS 15.7.2 公开属性)
| i | role | 值 | 说明 |
|---|------|---|------|
| 16 | netmask | `255.255.255.0` | 标准子网 |
| 19 | iface | `lo0,en0` | iOS 接口 |
| 33 | locale | `zh-Hans:en` | 地区 |
| 34 | model | `iPhone9,4` | 机型 |
| 35 | osver | `15.7.2` | 系统版本 |
| 41 | country | `CN` | 国家 |
| 55 | darwin | `Darwin Kernel Version 21.6.0: Sun Nov 6 23:04:39 PST 2022; root:xnu-8020.241.14~1/RELEASE_ARM64_T8010` | iOS 15.7.2 内核 |
| 56 | tz | `Asia/Shanghai` | 时区 |
| 59 | arch_hw | `2\|ARM64\|D111AP` | iPhone9,4 主板 |
| 60 | build | `19H218` | iOS build |
| 62 | screen_wh | `414,736` | iPhone7Plus 分辨率 |

> **关键判断**:MODEL_ATTR 是机型公开规格,所有 iPhone9,4+iOS15.7.2 设备相同。
> 它**不携带个体设备身份**(同机型的真机和伪造设备这些值一样)。
> 同盾不能用它们区分"那台被封的真机"和"新设备"。

#### DEVICE_UNIQUE(每台唯一,**必须全新**)
| i | role | 真机值 | 新设备方案 | 状态 |
|---|------|--------|-----------|------|
| 5 | idfv | `BC380FD9-...` | `uuid4()` 随机 | ✅ 已实现 |
| 7 | idfv2 | `758A2A6B-...` | `uuid4()` 随机 | ✅ 已实现 |
| 3/4 | composite | `idfv\|idfv2\|ts\|ts` | 跟随 idfv + 新 ts | ✅ 已实现 |
| 14 | fe80_a | `fe80::...(MAC派生)` | 从新 MAC EUI-64 派生 | ✅ 已实现 |
| 18 | fe80_b | 同上 | 同上 | ✅ 已实现 |
| 70 | uuid_extra | `3496C87A-...` | `uuid4()` 随机 | ✅ 已实现 |
| 76 | iphone_os | `iPhone OS\|sysUUID1\|sysUUID2` | 随机 sys UUID | ✅ 已实现 |

#### DERIVED(派生哈希,**必须自洽**)
| i | role | 公式 | frida 验证 | 状态 |
|---|------|------|-----------|------|
| 48 | md5_a | `MD5(采集时间+boot日期+port序列)` | ✅ preimage 逐字节匹配 | ✅ 已实现 |
| 49 | md5_s1 | `MD5(boot日期+port序列)` | ✅ preimage 结构确认 | ✅ 已实现 |
| 53 | md5_b | `SM3(16B: 00000000\|u32be(device_b_u32)\|0000000000000000)` | ✅ 公式锁定 | ✅ 已实现(新根) |
| 57 | md5_c | `SM3(CodeResources 绝对路径含 app_bundle_uuid)` | ✅ 公式锁定 | ✅ 已实现(新根) |
| 63 | hex64_var | `SM3(boot_sec\|boot_usec\|rest8)` | ✅ 公式锁定 | ✅ 已实现 |

#### REDUNDANT(冗余存储,**必须一致**)
| 字段对 | 关系 | 状态 |
|--------|------|------|
| mem_pair[0] ↔ bin9 | 同值(LE u64 = mem_phys) | ✅ 已同步 |
| mem_pair[1] ↔ bin10 | 同值(LE u64 = mem_foot) | ✅ 已同步 |
| page_stats[1] ↔ bin11 | 同值(LE u64 = pages) | ✅ 已同步 |
| ver2/bin8 ↔ collect_ms | 同时间戳族 | ✅ 已同步 |

#### SERVER_ISSUED(③透传,**首次 collect 获取**)
| i | role | 说明 | 状态 |
|---|------|------|------|
| 65 | b64_var(XXID) | `b64(sticky48\|var32)`,首次空 → Set-Cookie 下发 | ✅ 首次 collect 闭环 |

#### UNKNOWN(const_hex93 深挖结论 2026-08-09)
| i | role | 值 | 结论 |
|---|------|---|------|
| 78 | const_hex93 | `4FC2517BE8CE...`(48B大写hex) | 见下方深挖 |

**const_hex93 深挖结论**:
- 48 字节大写 hex(96 ASCII chars in plain),真机 8/5 与 8/9 相同(但设备未重启,boot_ts 一致)
- **不在持久存储**:NSUserDefaults/容器文件/keychain 均无(SSH grep 确认)
- **不是哈希**:SHA384/SHA256/HMAC(idfv/uuid_extra/#dd 等所有 preimage)均不匹配
- **不是密钥**:SDK 不调 SecKey API
- **不是 MobileGestalt**:MGCopyAnswer 抓取无 48B 返回
- **不是 keychain**:SDK SecItemCopyMatching 只读 XXID
- **极可能是运行时计算的非持久值**(类似 code_gadgets/ASLR:每次启动从内存/代码段读取,
  同启动内固定,跨启动可能变)。48字节随机分布支持此判断。
- **profile 阶段不校验**:随机值 → code=000(多次验证)
- **结论**:const_hex93 可随机生成(非持久设备身份,profile 接受)。
  如同 code_gadgets/dsc_addrs(运行时 ASLR 值,每次启动变,同盾不用它做设备识别)。

#### CONST(固定值,不变)
i=28/29/30(0)、i=32(0)、i=43(none)、i=52(1970 epoch)、i=54(2)、i=58(0)、i=61(0)、i=68(0\|0)、i=69(0)、i=73(1)、i=74(0)、i=75(0)、i=79(echo=h0)、i=80(tail)

---

## 3. 当前生成器状态(td_device_pure.py)

**已全新生成(脱离真机)的字段**:35 处 patch
- DEVICE_UNIQUE 全换:idfv/idfv2/composite/uuid_extra/iphone_os/fe80
- DERIVED 自洽:md5_a/md5_s1(进程序列MD5)/md5_b/md5_c(SM3新根)/hex64_var
- REDUNDANT 同步:mem_pair/bin9/bin10/page_stats/bin11/ver2/bin8
- RUNTIME 全新:proc_list/code_gadgets/dsc_addrs(ASLR slide)/dyld_addrs/boot_ts/uptime/battery/collect_ts
- UNKNOWN:const_hex93(随机,待还原)
- SERVER_ISSUED:XXID 首次 collect

**唯一未还原**:`const_hex93`(48字节设备常量,来源未知)

---

## 4. profile vs check 阶段的差异(关键)

- **profile 阶段**(POST profile.json):**code=000**(同盾接受 token)。全全新身份 plain → 000 ✅
- **check 阶段**(checkGoodsInfo):**isHasException=True**(交易风控标记)

profile 000 ≠ check 过闸。check 阶段同盾做**深度风控评估**(设备信任分+行为+一致性)。
