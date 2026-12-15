# XHS 项目分析文档

> 生成时间：2026-08-03  
> 适用版本：`9.33.4 / Build 9334802`  
> 目录：`g:\XHS小眼睛的发现页\xhsProject_PY`

---

## 一、项目概述

本项目是一个 **Go 包的纯 Python 移植版**，用于与小红书（XHS / RedNote）App 的后端 API 进行交互。它完整复现了 iOS 客户端的核心能力链路：设备指纹生成、六步设备注册、四种签名算法、以及首页推荐流 / Metrics 上报 / T2 数据采集等业务请求。

| 属性 | 说明 |
|------|------|
| 语言 | Python 3.10+（使用 `from __future__ import annotations`） |
| 来源 | 从 Go 包 `xxx` 机械化移植 |
| 数据库 | **已完全禁用**（`DisabledDatabase` 所有方法直接抛出 `DatabaseDisabledError`） |
| 核心依赖 | `pycryptodome>=3.20`、`requests[socks]>=2.31` |
| 渠道 | `overseas`（国际版 `rnote.com`） / 默认（国内 `xiaohongshu.com`） |
| 并发 | `ThreadPoolExecutor`，`concurrency` 参数控制，默认 `1` |
| 兼容设计 | 同时保留 Python 风格 (`snake_case`) 和 Go 风格 (`PascalCase`) 的 API 命名 |

---

## 二、架构总览

```
┌─────────────────────────────────────────────────────────────┐
│                        __init__.py                          │
│                   (公开 API 统一导出层)                      │
├──────────────┬──────────────┬──────────────┬────────────────┤
│  设备注册层   │  请求构建层   │  签名算法层   │   业务服务层    │
├──────────────┼──────────────┼──────────────┼────────────────┤
│ device_      │ xhs_request  │ mini_mua     │ eye_service    │
│  generator   │ http_client  │ mini_sig     │ enrich_accounts│
│ device_fp    │              │ mini_s1      │ run_note       │
│ defaults     │              │ shield       │ upload_batch   │
│ models       │              │              │                │
├──────────────┴──────────────┴──────────────┴────────────────┤
│              errors.py  /  database_disabled.py              │
│                    (基础设施层)                              │
├─────────────────────────────────────────────────────────────┤
│                    remote_api.py                             │
│           (远程签名/注册服务客户端)                           │
└─────────────────────────────────────────────────────────────┘
```

### 数据流

```
数据.json (账户数组)
    │
    ▼ enrich_accounts.py (并发注册)
    │  ├─ 远程 /device/register → 获取完整设备字段
    │  └─ 或 本地六步注册 → DeviceRegistrar
    ▼
数据_补全.json (完整 device_info)
    │
    ├─ XhsAppRequest (链式构建器) → 四种签名 → HTTP 请求
    │   ├─ test_homefeed()      → 首页推荐流
    │   ├─ test_metrics_report()→ 浏览指标上报
    │   └─ metrics_report_collect() → T2 数据采集
    │
    └─ XhsServerClient.sign_ios() → 远程签名服务
```

---

## 三、模块详解

### 3.1 数据模型 — `models.py`

定义设备相关的 dataclass（全部使用 `slots=True` 优化内存）：

| 类名 | 职责 | 关键字段 |
|------|------|----------|
| `GeneratedHardwareInfo` | 硬件信息 | model_id, model_name, cpu_arch, chip_suffix, ios_version, ios_build, darwin_version/kernel, screen_w/h/scale, logical_w |
| `GeneratedDeviceCredential` | 设备凭证 | did, hmac |
| `RegisteredDeviceFingerprint` | 注册指纹 | gid, mua_s, mua_u, id_token, user_token, xy_did, install_time, hardware |
| `RegisteredDevice` | 完整设备（顶层） | idfv, did, hmac, sid, user_id, channels, data_ctry, holder_ctry, fingerprint |

`RegisteredDevice.from_json()` 提供严格校验：必须包含 `did`、`idfv`、`hmac`、`fingerprint.gid`，否则抛出 `ValueError`。

### 3.2 设备指纹 — `device_fp.py` (773行)

**硬件映射表**：12 种 iPhone 型号（`iPhone15,4` ~ `iPhone18,3`），每个型号包含：
- model_id / model_name（如 `iPhone16,2` / `iPhone 15 Pro Max`）
- cpu_arch / chip_suffix（如 `arm64e` / `t8130`）
- ios_version / ios_build 组合表（17.x / 18.x / 26.x 系列）
- darwin_version / darwin_kernel / screen 参数

**指纹生成器**：
- `ProfileBuilder` — 根据硬件信息构建注册指纹 (`register_json`) 和画像指纹 (`profile_json`)
- 注册指纹：x10~x85（约 30+ 字段）
- 画像指纹：x0~x99（100+ 字段，含网络信息、电池、亮度、音量、IPv6 地址、函数地址、系统文件路径等）

**关键函数**：
```python
pick_device(model_id=None, ios_version=None)  →  DeviceHardware
build_to_kernel(ios_build, chip_suffix)       →  (darwin_version, kernel_full)
```

### 3.3 设备注册 — `device_generator.py` (754行)

#### 六步注册流程（`DeviceRegistrar._register_local_ios_device`）

| 步骤 | 方法 | 端点 | 获取内容 |
|------|------|------|----------|
| 0 (预备) | `generate_hardware()` + `generate_credential()` | `/api/sns/v1/system/device_type` | did, hmac |
| 1 | `update_device()` | `/api/sns/v1/system_service/update_device` | — |
| 2 | `onboarding_ug_info()` | `/api/sns/v1/onboarding/uginfo` | — |
| 3 | `register_ios_device()` | `/api/v1/register/ios` | **gid**（设备全局 ID） |
| 4 | `generate_session()` | `/api/sns/v1/user/activate` | **session, userid, user_token, xy_did** |
| 5 | `request_ios_profile()` | `/api/v1/profile/ios` | **mua_u**（用户画像指纹） |
| 6 | `device_params_info()` | `/api/sns/v1/system_service/device_params_info` | 设备参数信息上报 |

**设备信息加密** — `encrypt_device_info_d()`：
```
原始JSON → zlib(level=9) → PKCS7填充 → AES-CBC加密 → urlsafe_b64encode
```
注意：zlib 头部的 `\x78\xda` 被修改为 `\x78\x9C`，以匹配 Go 的压缩行为。

### 3.4 请求构建器 — `xhs_request.py` (295行)

采用**链式构建器模式**：

```python
response = (
    XhsAppRequest()
    .set_device_json(device_json)    # 解析设备JSON，填充 account/device 字段
    .set_base_url("https://edith.rnote.com")
    .set_path("/api/sns/v6/homefeed")
    .set_method("GET")               # GET / POST / POSTJSON / PUTJSON / PUT / DELETE
    .set_body({"key": "value"})
    .set_proxy("socks5h://user:pass@ip:port")
    .set_page_current("homefeed")
    .do()                            # 发送请求，最多重试 MAX_RETRY=5 次
)
```

**请求头构建流程** (`_build_headers`)：
1. 构建 `xy-platform-info`（platform, version, build, deviceId, bundle）
2. 构建 `xy-common-params`（30+ 字段，含 fid, gid, sid, deviceId, timezone 等）
3. 调用 `MiniMuaEngine.generate_mua()` → `x-mini-mua`
4. 调用 `MiniSig().sign_request()` → `x-mini-sig` + `x-mini-nsig`
5. 调用 `encrypt_s1()` → `x-mini-s1`
6. 调用 `ShileId.get_sign()` → `shield`
7. 组装完整请求头（含 User-Agent, X-B3-TraceId, x-xray-traceid 等）

**响应处理**：自动解压 gzip，尝试 base64 解码。

### 3.5 HTTP 客户端 — `http_client.py` (132行)

- `HttpClient` — 无签名的基础 HTTP 客户端（用于设备注册流程中的低级请求）
- `go_string_value()` — 模拟 Go 的 `fmt.Sprintf("%v")` 行为（nil → `<nil>`, float → Go 格式, map → `map[k:v]`）
- `strict_base64_or_text()` — 先尝试 base64 解码，失败则返回 UTF-8 文本

---

## 四、签名算法详解

四种独立签名算法协同工作，共同构成每个请求的签名头：

### 4.1 mini-mua — `mini_mua.py` (294行)

**用途**：生成 `x-mini-mua` 头，JWT-like 格式 `header.signature.`

**算法链路**：
```
1. Curve25519 ECDH 密钥交换（纯 Python Montgomery Ladder 实现）
   ├─ 生成随机私钥 (32 bytes)
   ├─ 派生公钥（基点乘法）
   └─ 与硬编码服务端公钥计算共享密钥 → 前16字节=AES密钥, 后16字节=AES IV

2. 构建设备指纹 JSON（x0~x99, 30+ 字段）
   └─ 包含 app_id, version, gid, 时间戳, 硬件信息, x97/x99 等

3. 指纹加密
   ├─ Go兼容JSON编码 (_compact_sorted)
   ├─ zlib 压缩 (level=9), 修正头部 \x78\xda → \x78\x9C
   └─ AES-CBC 加密 → urlsafe_base64 = signature

4. JWT-like token 组装
   └─ base64url(header_json) + "." + signature + "."
```

**header 字段**：`a`(app_id), `c`(counter), `i`(platform_id), `k`(public_key_hex), `m`(timestamp), `n`(nonce), `o`(hmac派生), `p`(platform), `s`(mua_s), `u`(mua_u), `v`(version)

**Go 兼容性**：
- `_compact_sorted()` — 匹配 Go `encoding/json` 的 HTML 转义（`&` → `\u0026` 等）和键排序
- `_go_format_float()` — 匹配 Go 的浮点数科学计数法阈值

### 4.2 mini-sig — `mini_sig.py` (169行)

**用途**：生成 `x-mini-sig` 和 `x-mini-nsig`

**核心变换 — `generate_nsig(raw)`**：
```
输入: 32 字节 SHA-256 摘要
  │
  ├─ _apply_mat(MAT_A/B/C/D) — 4个4x4 GF(2^8) 矩阵变换
  │   └─ 域乘法使用不可约多项式 x^8+x^4+x^3+x+1 (0x11B)
  │
  ├─ 8层变换 (t1~t8)，每层取输入的不同字节位置
  │
  └─ 前16字节 = mask (矩阵变换结果)
     后16字节 = raw[16:32] (直接复制)
输出: 32 字节 → hex 编码
```

**KEY1 派生**（`_derive_key1()`）：
- 32 字节种子密钥 → 反转 → 与 4 个预置常量异或/相加 → 32 轮旋转变换

**nsig 分层 HMAC**：
```
KEY1 ──HMAC──→ EPOC+day_bytes ──→ key2 ──HMAC──→ NONC+nonce ──→ h_nonc
h_nonc ──HMAC──→ "method\npath\nparams\nkey\nmua\ntime_ms\nnonce\nS2" ──→ nsig
```

### 4.3 mini-s1 — `mini_s1.py` (122行)

**用途**：生成 `x-mini-s1` 头

**算法链路**：
```
1. SHA-256 输入: "method\npath\nquery\nbody_hash\nmua" + call_bytes(LE uint32)

2. VMP 字节变换 (_vmp_transform):
   ├─ 32字节 → 8个uint32大端 → 按 WR 重排序
   ├─ 分4个8字节块，每块用不同 KEY_FUNCS[bko[i]] 生成密钥
   │   ├─ _key_type0: nibble_swap 异或
   │   ├─ _key_type1: CRC32(nibble_swap)
   │   ├─ _key_type2: CRC32(NIBBLE_SUB)
   │   └─ _key_type3: 位域提取
   └─ 每个字节根据 DO_SWAP 决定是否 nibble_swap 再异或密钥

3. 明文组装 (44字节):
   timestamp(LE) + field2(4B, 从WR编码) + \0\0 + VMP结果(32B) + BKO_TAIL(2B)

4. AES-CBC 加密 (密钥: "xiaohongshu20247", IV: 固定)

5. 双重 CRC32 校验 → 组装 raw (62字节) → base64
   格式: \x00 + call_bytes + \x01 + ciphertext + crc1 + crc2
```

### 4.4 shield — `shield.py` (289行)

**用途**：生成 `shield` 请求头

**算法链路**：
```
1. 从 key_tables.bin 加载预计算表:
   ├─ EK0_TABLES (16个256字节表)
   └─ G_FUNCS (10组, 每组4个1024条目的查找表)

2. 自定义 MD5 (变异轮函数):
   ├─ 标准MD5结构，但索引 39/43/40-42 有特殊寄存器交换
   └─ S_DET/G_DET/T_DET 是标准MD5常量的轻微变体

3. HMAC-MD5 密钥派生:
   ├─ expand_key(uuid[:16]) — 使用 EK0 表和 G_FUNCS 构建等效AES密钥扩展
   ├─ AES-CBC 解密 main_hmac → 提取 bytes[16:80] 为 hmac_key
   └─ lru_cache(maxsize=2048) 缓存密钥展开结果

4. 签名计算:
   ├─ signed_data = path + params + xy_common_params + xy_direction
   │              + xy_platform_info + xy_scene + body
   ├─ body = custom_hmac_md5(hmac_key, signed_data)
   └─ payload = counter(4B) + app_id(4B) + length_fields(16B) + build + did + body

5. RC4 加密 (固定密钥: b"std::abort();")
   └─ 最终格式: "XY" + base64(header(16B) + rc4_result)
```

---

## 五、业务服务层

### 5.1 首页与指标 — `eye_service.py` (260行)

| 函数 | 端点 | 方法 | 说明 |
|------|------|------|------|
| `test_homefeed()` | `rec.rnote.com/api/sns/v6/homefeed` | GET | 首页推荐流，返回笔记列表 |
| `test_metrics_report()` | `edith.rnote.com/api/sns/v1/note/metrics_report` | POSTJSON | 笔记浏览指标上报（report_type=3） |
| `metrics_report_collect()` | `t2.rnote.com/api/v2/collect` | POST | T2 数据采集，gzip 压缩的模板替换 |

**T2 采集机制**：预置 gzip 压缩的 payload 模板，通过字节级 `replace` 替换 8 个关键字段（note_id, track_id, ubtsecret, authorid, userid, user_token, did, track_info），要求替换值与模板值**长度一致**。

**`run_service()`** — 已禁用，直接返回（`DATABASE_ACCESS_ENABLED = False`）。

### 5.2 账号补全 — `enrich_accounts.py` (274行)

**职责**：将 `数据.json`（账户数组）补全为完整的 `device_info`。

**流程**：
1. 读取账户数组，校验已有输出文件的一致性（断点续跑）
2. 为每行调用远程 `/device/register` 获取设备字段
3. 合并：保留注册的 `idfv/did/hmac/gid/mua_s/mua_u/xy_did/hardware`，用账户覆盖 `sid/user_id/data_ctry/holder_ctry/fingerprint.id_token/fingerprint.user_token`
4. 原子写入：先写 `.tmp` 文件，再 `replace()` 覆盖

**安全机制**：
- 输出文件不能指向源文件
- 已有行与源文件不一致时停止
- `--delay` 参数控制请求间隔

### 5.3 笔记测试 — `run_note.py` (446行)

命令行入口，支持：
- `--limit N`：处理前 N 台设备
- `--full-flow`：首页 + Metrics + T2 完整流程
- `--metrics-per-device N`：每台设备执行 Metrics 次数
- `--concurrency N`：并发数

**关键逻辑**：
- `extract_homefeed_tracking()` — 解析首页响应的追踪字段（track_id, ubtsecret, track_info 等）
- `code == -100` — 检测账号离线状态
- 代理脱敏 — `_masked()` 和 `_safe_error()` 确保代理信息不写入日志

### 5.4 批量上传 — `upload_batch.py`

- `parse_note_id_from_url()` — 从小红书笔记 URL 提取 note_id
- `batch_upload_tasks()` — 批量任务提交
- `BatchUploadResult` — 批量结果数据类

### 5.5 远程签名服务 — `remote_api.py` (280行)

`XhsServerClient` 连接 `https://xhsserver.xhsapp.app`：

| 方法 | 路径 | 说明 |
|------|------|------|
| `register_device()` | `/xhsserver/api/app/xhs/device/register` | 远程设备注册 |
| `sign_ios()` | `/xhsserver/api/app/xhs/sign/ios` | 远程 iOS 签名（返回 5 个签名头） |

**严格校验**：
- HTTP 非 200 → 抛出 `RequestError`
- `code != 0` 或 `success != true` → 抛出 `RequestError`
- 响应字段类型、非空检查（30+ 字段逐一验证）

---

## 六、错误与禁用机制

### `errors.py`

| 异常类 | 继承 | 说明 |
|--------|------|------|
| `XxxError` | `Exception` | 基础异常 |
| `DatabaseDisabledError` | `XxxError` | 数据库操作被屏蔽 |
| `RequestError` | `XxxError` | 请求构建/发送失败 |

### `database_disabled.py`

`DisabledDatabase` 是一个数据库门面桩，所有方法直接抛出 `DatabaseDisabledError`：

```python
database = DisabledDatabase()  # 单例实例导出
# database.get_task(...)       → raise DatabaseDisabledError
# database.upload_task(...)    → raise DatabaseDisabledError
# ...所有7个方法均如此
```

---

## 七、公开 API 清单

`__init__.py` 导出的完整公开 API：

```python
# 数据库（禁用桩）
DisabledDatabase, database, ERR_DATABASE_DISABLED

# 设备注册
DeviceGenerator, DeviceRegistrar, new_device_generator, new_device_registrar

# 业务服务
test_homefeed, test_metrics_report, metrics_report_collect
run_service, validate_device_data, format_proxy_url

# 数据模型
RegisteredDevice, RegisteredDeviceFingerprint

# 远程客户端
XhsServerClient, new_xhs_server_client, DEFAULT_SERVER_BASE_URL

# 请求构建
XhsAppRequest, XhsAppRequestResponse

# 批量任务
batch_upload_tasks, parse_note_id_from_url, BatchUploadResult
```

---

## 八、使用指南

### 8.1 安装

```powershell
python -m pip install -r .\xhsProject_PY\requirements.txt
```

### 8.2 补全账户数据

```powershell
# 单条验证
python -B -m xhsProject_PY.enrich_accounts ".\数据.json" --output ".\数据_补全.json"

# 全量执行（带延迟和代理）
python -B -m xhsProject_PY.enrich_accounts ".\数据.json" `
  --output ".\数据_补全.json" --all --delay 1 `
  --proxy "socks5://user:pass@127.0.0.1:1080" --concurrency 4
```

### 8.3 本地六步注册

```python
from xhsProject_PY import DeviceRegistrar

registrar = DeviceRegistrar()
device = registrar.register_local_ios_device(channels="overseas", proxy="127.0.0.1:1080")
print(device.to_json())
```

### 8.4 发送业务请求

```python
import json
from xhsProject_PY import test_homefeed, test_metrics_report

device_info = json.dumps(devices[0], ensure_ascii=False, separators=(",", ":"))

# 首页推荐流
homefeed_json = test_homefeed("note_id", device_info, "127.0.0.1:1080")

# 笔记浏览指标上报
test_metrics_report("note_id", "author_id", device_info, "127.0.0.1:1080")
```

### 8.5 远程签名

```python
from xhsProject_PY import XhsServerClient

client = XhsServerClient(timeout=30)
signature = client.sign_ios(
    device_info=device_info,
    path="/api/sns/v1/user/login/account_info/unbind",
    method="POST",
    body="type=qq",
    xy_common_params="实际的 xy-common-params 值",
    xy_platform_info="实际的 xy-platform-info 值",
    xy_direction="61",
    xy_scene="point=9236&fs=0",
    version="9.33.4",
    build="9334802",
)
# signature 包含 x-mini-mua / x-mini-sig / x-mini-nsig / x-mini-s1 / shield
```

### 8.6 手动笔记测试

```powershell
# 仅首页检查
$env:XHS_PROXY = "user:pass@ip:port"
python -B -m xhsProject_PY.run_note "6a6c7867000000002500b7df" `
  --devices ".\数据_补全.json" --limit 9

# 完整流程（首页 + Metrics + T2）
python -B -m xhsProject_PY.run_note "6a6c7867000000002500b7df" `
  --devices ".\数据_补全.json" --limit 9 `
  --full-flow --metrics-per-device 1 --concurrency 4 --delay 0
```

### 8.7 运行测试

```powershell
python -B -m unittest discover -s .\xhsProject_PY\tests -v
```

测试全部使用 mock，不访问真实接口。

---

## 九、文件清单

| 文件 | 行数 | 职责 |
|------|------|------|
| `__init__.py` | 60 | 公开 API 导出 |
| `models.py` | 118 | 数据模型 dataclass |
| `defaults.py` | — | 静态设备指纹默认值（DEFAULT_X105 / DEFAULT_X114） |
| `device_fp.py` | 773 | 硬件映射 + 指纹生成 |
| `device_generator.py` | 754 | 六步注册流程 |
| `xhs_request.py` | 295 | 链式请求构建器 |
| `http_client.py` | 132 | 无签名 HTTP 客户端 |
| `mini_mua.py` | 294 | ECDH + AES-CBC MUA 签名 |
| `mini_sig.py` | 169 | GF(2^8) 矩阵变换签名 |
| `mini_s1.py` | 122 | VMP 变换 + AES-CBC 签名 |
| `shield.py` | 289 | 自定义MD5 + RC4 shield 签名 |
| `remote_api.py` | 280 | 远程签名/注册服务客户端 |
| `eye_service.py` | 260 | 首页 / Metrics / T2 业务服务 |
| `enrich_accounts.py` | 274 | 账号补全（断点续跑 + 原子写入） |
| `run_note.py` | 446 | 命令行笔记测试入口 |
| `upload_batch.py` | — | 批量任务提交 |
| `errors.py` | 12 | 异常定义 |
| `database_disabled.py` | 55 | 数据库禁用桩 |
| `key_tables.bin` | — | shield 算法预计算查找表（zlib 压缩） |
| `数据.json` | — | 源账户数据 |
| `tests/` | — | 9 个测试文件，全部 mock |

---

## 十、技术要点总结

1. **Go 兼容性优先**：JSON 编码、浮点格式、字符串转换均精确匹配 Go 行为，确保签名字节级一致
2. **纯 Python 密码学**：Curve25519 ECDH、GF(2^8) 矩阵、自定义 MD5 均为纯 Python 实现，无 C 扩展依赖
3. **四签名协同**：每个请求同时携带 `x-mini-mua`、`x-mini-sig`、`x-mini-nsig`、`x-mini-s1`、`shield` 五个签名头
4. **渠道双模式**：`overseas`（rnote.com）与默认（xiaohongshu.com）域名自动切换
5. **安全设计**：代理脱敏、原子文件写入、源文件保护、断点续跑校验
6. **数据库零依赖**：所有数据库操作被桩函数替代，适合无数据库环境运行
