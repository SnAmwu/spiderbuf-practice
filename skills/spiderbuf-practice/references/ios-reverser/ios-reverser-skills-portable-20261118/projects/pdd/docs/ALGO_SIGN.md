# ALGO_SIGN — PDD 8.28.0 `rctk` / `rctk-sign` 纯算法还原（已闭合，含真机逐字节验证）

> 任务：还原拼多多 iOS 8.28.0（build **202610181455**）请求头 `rctk` 与 `rctk-sign` 的纯算法，
> 交付**可离线复算**的 Python 实现与**逐字节验证**。本文件含静态证据、算法、hook 规格、字段谱系与验证结论。
>
> 版本锚：主二进制 `projects/pdd/binary_analysis/pinduoduo.1a7428ea6d3d2141.raw`（sha256 前缀 `1a7428ea6d3d2141`，
> BundleVersion `8.28.0`）；RVA 基准 `__TEXT vmaddr 0x100000000`，运行期 = `module base + RVA`（PIE/ASLR）。
> 证据强度：静态反汇编（实测）+ unicorn 原始函数执行（强）+ 真机抓包逐字节（强）+ 真机 hook trace（强，hash 层）。

| 交付物 | 路径 | 状态 |
|---|---|---|
| 算法实现（纯离线、零第三方依赖） | [`projects/pdd/tools/proto_client/sign_rctk.py`](../tools/proto_client/sign_rctk.py) | ✅ 105/105 真机请求逐字节 |
| 离线校验器（抓包 + hook trace 双源） | [`projects/pdd/scripts/verify_sign.py`](../scripts/verify_sign.py) | ✅ captures 210/0/0；trace 141/0/8 |
| 真机 trace hook（纯原生 Interceptor，v2） | [`projects/pdd/hooks/proto_trace_sign.js`](../hooks/proto_trace_sign.js) | ✅ v2（respondsToSelector 门控 + post 按 NSData 读） |
| trace runner | [`projects/pdd/scripts/run_sign_trace.py`](../scripts/run_sign_trace.py) | ✅ 已用于 2026-10-21 冷启动 |
| unicorn oracle / 反汇编 / 拟合脚本 | [`projects/pdd/artifacts/algo_sign/`](../artifacts/algo_sign/) | ✅ 取证留档 |

> **结案状态（2026-10-21，Lead 复核确认）**：`rctk` / `rctk-sign` 纯算法 **已结案**。
> 判据：固定完整输入的确定性运算与真机逐字节相等 —— **105/105 真机抓包请求（含 43 个 gzip body）**
> 双 header 全中（captures 210 OK / 0 FAIL / 0 SKIP）+ trace hash 层 43/43 + 两阶段链 45/45 + unicorn 90/90。
> 明确保留的边界：`debug_rctk` = 调试候选（非 header 字段，未在设备逐字节确认）；登录态 `access`(rctk_ak) 未取样
> （现有 105 抓包 + 45 trace 全为冷启动未登录 `access`→`"logout"`）。详见 §7 / §8 / §9。

---

## 1. 结论（可直接使用）

```text
rctk     = "rctk_plat=" + bundleId + ".ios"            # com.xunmeng.pinduoduo.ios
         + "&rctk_ver=" + version                      # CFBundleShortVersionString = "8.28.0"
         + "&rctk_ts=" + ts                            # 13 位毫秒 epoch 字符串（调用方系统时钟）
         + "&rctk_nonce=" + nonce                      # 32 位大写 hex = NSUUID.UUIDString 去掉 "-"
         + "&rctk_rpkg=" + rpkg                        # 正常版 "0"

raw_sig  = "rctk_plat=" + bundleId + ".ios"
         + "&rctk_ver=" + version
         + "&rctk_ts=" + ts
         + "&rctk_nonce=" + nonce
         + "&rctk_rpkg=" + rpkg
         + "&rctk_ak=" + access                          # access 为 nil/空串时 -> "logout"
         + "&rctk_path=" + path                          # 请求 path（不含 query）
         + "&rctk_post="                                 # 尾部为空；body 不进 raw 串

get_norm = "" 或 "&" + orderQueryString(query)           # query 为空时为空串；见 §3.4
rctk-sign = base64( hash2( utf8(raw_sig) ++ post_bytes ++ utf8(get_norm) ) )   # 32B -> 44 字符 base64
```

> ⚠️ **关键点（2026-10-21 真机 trace 修正）**：`post` 是请求体 **NSData 原始字节**，`appendData:` 原样拼接，
> **不做 UTF-8 重编码**。JSON body = wire 正文字节；`application/octet-stream` + `content-encoding: gzip`
> 的请求（pmm/defined、pmm/front_err 等）= **gzip 压缩后的字节**（trace hash 输入可见 `1f 8b 08` gzip magic）。
> 之前"按解压后 UTF-8 文本"的模型只对未压缩 JSON body 恰好等价，已修正（见 §5.2/§5.3）。

其中 `hash2(x) = H_phase2(H_phase1(x))`，`H_phase*` 是**定制初始向量的 SHA-256**（不是 MD5/SHA-1/HMAC，
也不是 CommonCrypto）：块长 512 bit、输出 32B、标准 SHA-256 压缩函数与 K 常量、**非标准 IV + bitlen 预置 512**。
IV/K 全部可由二进制常量恢复 → 纯离线可复算。

离线复算：

```python
import sys; sys.path.insert(0, r"projects/pdd/tools/proto_client")
import sign_rctk as S
h = S.make_headers(path="/api/alexa/homepage/hub", query="engine_version=2.0&...", post=b"",
                   access=None, ts="1792574109762", nonce="84BB59B76D5549E1A375E358C3997666")
h["rctk"], h["rctk-sign"]     # 与真机抓包 header 逐字节一致
# transport 集成（见 §9）：
S.signed_header_pairs("POST", "/api/pmm/defined", body=gzip_body_bytes)
```

---

## 2. 静态证据（RVA 表，全部实测反汇编）

| 环节 | 符号/函数 | RVA | 证据 |
|---|---|---|---|
| rctk 头组装 + 总入口 | `-[PddSignature generateSignatureWithTimestamp:path:access:host:post:get:]` | **0x102f7c** | 格式串 CFSTR@0x1030e1000+0xa38；返回 dict 键 `rctk`/`rctk-sign`/`debug_rctk` |
| raw 签名串 | `-[PddSignature generateRawSignatureWithBundleId:Version:timestamp:nonce:rpkg:access:path:]` | **0x10328c** | 格式串 CFSTR+0xad8；`"logout"` 回退 CFSTR+0xab8 |
| raw 签名串（debug） | `…BundleIdDebug:…` | **0x1033a4** | 格式串 CFSTR+0xaf8（占位符顺序不同，见 §7） |
| rctk-sign 生成 | `-[PddSignature generateSignatureString:post:get:mode:]` | **0x103908** | `utf8(sig) ++ post(NSData 原样) ++ utf8(get)` → 0x1027dc → base64 |
| rctk-sign（debug） | `-[PddSignature generateSignatureStringDebug:post:get:mode:]` | **0x1037d0** | **不哈希**：`debug_rctk = utf8(get ++ debug_raw_sig)`（§7，候选） |
| query 归一化 | `-[PddSignature orderQueryStringFromQueryString:]` | **0x10350c** | 排序比较器 block@0x1037c4 = `compare:options:0x40(NSNumericSearch)`；CFSTR `&`/`=`/`%@=%@` |
| urldecode | `-[PddSignature urldecode:]` | **0x1034bc** | `+`→`" "` 后 `stringByRemovingPercentEncoding` |
| 哈希包装（两阶段） | C 函数 | **0x1027dc** | 先 `0x102740(in,len,tmp32,phase=1,mode)` 再 `(tmp32,32,out32,phase=2,mode)` |
| 哈希主体 | C 函数 | **0x102740** | init 0x103fcc / update 0x104260 / block 0x104320 / final 0x104518 |
| IV 常量（S-box 化） | init 0x103fcc | 0x104000-0x10418c | 4 组 × 10 字常量，逐字节经 AES 逆 S-box 解码 |
| AES 逆 S-box 表 | 256B 常量 | **0x1026ae1c0** | 标准 AES inv S-box（首字节 `52 09 6a d5 …`） |
| SHA-256 K 表（S-box 化） | 64×u32 | **0x1026ae2c0** | 经同一 inv S-box 解码 = 标准 SHA-256 K（`428a2f98, 71374491, …`） |
| header 消费侧 | `-[AMMCmtAdaptor headersForURL:data:]` | **0x21157e0** | 最终 headers 注入点（trace hook 覆盖；抓包 105/105 证明值上链） |
| 请求改写入口 | `-[AMHTTPRequest rewrite_httpRequest]` | 0x73e64 | 调 `+[PDDSignatureHelper signatureWithPath:access:host:post:get:]` RVA 0x15e7cf4 |
| 旧版（不用） | `generateSignatureWithTimestamp:version:post:` | 0x102858 | 格式 `rctk_plat=iOS&…&rctk_post=%@`，与现网不符，排除 |
| V2（不用） | `generateSignatureV2WithTimestamp:version:post:st:dfp:` | 0x102b94 | 输出 header 名 `sctk`（CFSTR+0xa18），不是 `rctk`，排除 |

关键 CFSTR（`__cfstring` @0x1030e1000 页）：

| 偏移 | 字符串 |
|---|---|
| +0xa38 | `rctk_plat=%@.ios&rctk_ver=%@&rctk_ts=%@&rctk_nonce=%@&rctk_rpkg=%@` |
| +0xad8 | `rctk_plat=%@.ios&rctk_ver=%@&rctk_ts=%@&rctk_nonce=%@&rctk_rpkg=%@&rctk_ak=%@&rctk_path=%@&rctk_post=` |
| +0xaf8 | `rctk_plat=%@.ios&rctk_ts=%@&rctk_rpkg=%@&rctk_nonce=%@&rctk_ak=%@&rctk_ver=%@&rctk_path=%@&rctk_post=`（debug） |
| +0xab8 | `logout`（access 回退常量） |
| +0x9d8 / +0xa78 / +0xa98 | `rctk` / `rctk-sign` / `debug_rctk`（返回 dict 键） |
| +0xa58 | `&%@`（get 前缀 + 归一化 query） |
| +0x978 / +0x998 / +0xb18 / +0xb38 / +0xb58 / +0xb78 / +0xb98 | `-` / `""` / `+` / `" "` / `&` / `=` / `%@=%@` |

rctk 字段生产者（0x102f7c 内实测）：

| 字段 | 生产者（指令） |
|---|---|
| `rctk_plat` 的 bundleId | `[self bundleId]`（0x103048-0x10305c，IMP 0x103b0c，CFBundleIdentifier） |
| `rctk_ver` | `[self bundleVersion]`（0x103040-0x103058，IMP 0x103b58，CFBundleShortVersionString） |
| `rctk_ts` | 入参 x2（调用方传入 13 位毫秒 epoch） |
| `rctk_nonce` | `[NSUUID UUID]` → `.UUIDString` → 去掉 `-`（0x102ff8-0x10303c）→ 32 位**大写** hex |
| `rctk_rpkg` | `[self repackage]`（0x103070-0x103084，IMP 0x103ba4，正常版 "0"） |
| `host` 入参 | **本函数未使用**（x5 无读取）→ host 不参与签名 |

---

## 3. 算法细节（逐步与反汇编对应）

### 3.1 `rctk` 头串（0x102f7c，0x1030c8 `stringWithFormat:`）

```
rctk = format('rctk_plat=%@.ios&rctk_ver=%@&rctk_ts=%@&rctk_nonce=%@&rctk_rpkg=%@',
              bundleId, bundleVersion, timestamp, nonce, repackage)
```
`nil` 字段以 `@""` 兜底（0x10308c-0x1030bc 的 `cmp/csel`）；dict 值以 `rctk` 键返回（0x1031c8-0x103218）。
rctk **不含 path/query/post**；这些只进 rctk-sign。

### 3.2 raw 签名串（0x10328c）

```
raw_sig = format('rctk_plat=%@.ios&rctk_ver=%@&rctk_ts=%@&rctk_nonce=%@&rctk_rpkg=%@&rctk_ak=%@&rctk_path=%@&rctk_post=',
                 bundleId, Version, timestamp, nonce, rpkg, access_or_logout, path)
```
- 参数布局：x2=bundleId, x3=Version, x4=timestamp, x5=nonce, x6=rpkg, x7=access, **stack[0]=path**
  （8 参方法第 8 参在栈；0x103ea8 shuffle / `ldr x25,[x29,#0x10]`）。
- access：`if (access == nil || length(access)==0) access = @"logout"`（0x1032d8-0x1032f0）。
- 尾部 `rctk_post=` 之后无内容；返回 `NSMutableString`（0x103360-0x1033a0）。

### 3.3 rctk-sign（0x103908 → 0x1027dc）

```
data    = utf8(sig) ++ post_bytes(NSData 原样 appendData:) ++ utf8(get)   # 0x1039c4-0x1039f4
out32   = hash2(data.bytes, data.length, mode)                            # 0x1027dc；mode=1（0x103178 mov w5,#1）
sign    = base64(out32)                                                   # 0x103a20-0x103a7c
```
- 三次 `appendData:`：`x25`=sig 的 `dataUsingEncoding:4`、**`x20`=post 入参（NSData，直接 append，无再编码）**、
  `x26`=get 的 `dataUsingEncoding:4`。post 为 nil/空 NSData 时不追加字节。
- base64 选项 0x20（EndLineWithLineFeed，无 line-length）⇒ 不换行标准 base64，含 `=` 填充，32B→44 字符。
- **真机验证**：trace 中 pmm 家族 hash 输入在 `&rctk_post=` 之后直接是 gzip magic `1f 8b 08 …`；
  抓包 105/105 用"wire 原始 body 字节"作为 post 全部逐字节命中（见 §5.2）。

### 3.4 query 归一化（0x10350c）

```
parts = query.componentsSeparatedByString:@"&"
parts = parts.sortedArrayUsingComparator:^(a,b){ return [a compare:b options:0x40] }  # NSNumericSearch（0x1037c4）
for p in parts:
    i = p.rangeOfString:@"="
    if i == NSNotFound: k = v = urldecode(p)                 # 无 "=" 段 → "x=x"
    else: k = urldecode(p.substringToIndex(i)); v = urldecode(p.substringFromIndex(i+1))
    out.append(format("%@=%@", k, v))
return out.componentsJoinedByString:@"&"
```
urldecode（0x1034bc）= `+`→`" "` 后 `stringByRemovingPercentEncoding`。
get 段是**解码后**的 `k=v&k=v`（值内可含 `?`/`=`/`&`）；排序发生在**解码前**的原始分段串上（NSNumericSearch）。

### 3.5 自实现哈希（0x1027dc + 0x102740）——定制 IV 的 SHA-256

| 步骤 | 函数/RVA | 行为 |
|---|---|---|
| init | 0x103fcc | 按 `(phase∈{1,2}, mode∈{1,0})` 选 4 组之一；每组 **10 个 u32 常量**逐字节过 AES 逆 S-box 后写 ctx+0x40..0x64；bitlen/bufcount 清零 |
| update 前置混洗 | 0x104260 | 每次 update 一次：`s7=s6; s5=s4,s6=s5; s3=s2,s4=s8+s3; s1=s0,s2=s1; s0=s9+s8`（s8/s9 不变）；0x102740 只调一次 update ⇒ 固定有效 IV |
| block | 0x104320 | **标准 SHA-256 压缩**（σ/Σ/Ch/Maj；K 表 0x1026ae2c0 经同一 inv S-box 解码 = 标准 K） |
| final | 0x104518 | `0x80`+补零+64 位大端长度（bitlen 预置 **512**）；输出 8 字**大端** |
| 包装 | 0x1027dc | `hash2(x) = H_phase2(H_phase1(x))`，两次 mode 相同；rctk-sign 路径 mode=1 |

4 组 IV（解码后；前 8 字进状态，s8/s9 参与混洗；实现见 `sign_rctk.IV10`）：

| phase, mode | 10×u32 |
|---|---|
| (1,1) | `538e9210 10661aa2 ff9230d5 20b98f75 0bc029e5 b341837d f0634f08 8278eab1 2f0bb030 a64b61b7` |
| (2,1) | `7b84041d 8258030b 68bc3b2f 59e2649f deaba195 bef5002e 5a84c797 61d48bdf 787f96f1 190da284` |
| (1,0) | `d6b48f06 697fc458 407466ce 2c0f0913 41e51f7a 29bc52c7 e778e82a 5dbb3124 e6100ed7 f668bd15` |
| (2,0) | `7639b525 0f90e473 01ea0ba3 7d0901bc a4d05a2f 88197192 a73b6ea4 b7d2dfe0 a8b9d764 9847d25b` |

### 3.6 候选算法区分

| 候选 | 判据 | 结论 |
|---|---|---|
| 标准 SHA-256 | 输出 32B/块 64B/K 标准 | 结构相似，但 **IV 非标准** + **bitlen 预置 512** + **两阶段** ⇒ 非标准 SHA-256 |
| MD5 / SHA-1 | 输出应 16B/20B；对应 IV 不存在；无 Σ | 排除 |
| HMAC-SHA256 | 应存在 key 入参、ipad/opad 两轮 block；0x1027dc 无 key 参数、init 常量固定 | 排除 |
| CommonCrypto `CC_SHA256` | imports 无 CommonCrypto（0x102740 只依赖 stack_chk_guard） | 排除 |
| **定制 IV SHA-256 + 双阶段** | unicorn 90/90；真机抓包 105/105；真机 trace hash 层全中 | **确认（强）** |

---

## 4. 字段谱系表（①客户算/②设备安装态/③服务端下发）

| 字段 | 来源分类 | 生产者（RVA/证据） | 输入拼接 | 编码 | 消费者 | 证据/强度 | 未验证 |
|---|---|---|---|---|---|---|---|
| `rctk_plat` | ① 静态常量 + 应用标识 | `[PddSignature bundleId]` 0x103b0c | `bundleId+".ios"` | UTF-8 明文 | 服务端（未直接观测） | 静态实测 + 抓包恒 `com.xunmeng.pinduoduo.ios`（强） | 服务端是否校验 plat/UA 一致性 |
| `rctk_ver` | ① 静态常量 | `[PddSignature bundleVersion]` 0x103b58 | raw 串第 2 段 | UTF-8 | 服务端 | 静态 + 抓包 `8.28.0`（强） | — |
| `rctk_ts` | ① 本地生成（系统时钟，caller 传入） | gen_sig x2 | raw 串第 3 段 | 13 位十进制毫秒 | 服务端 | 抓包 ts 与请求时刻同秒级（强） | 服务端时间窗/容差 |
| `rctk_nonce` | ① 本地随机 | `[NSUUID UUID].UUIDString` 去 `-`（0x102ff8） | raw 串第 4 段 | 32 位大写 hex | 服务端 | 静态实测 + 抓包形态/熵一致；trace 中 45 次均新值（强） | 唯一性窗口/重放策略 |
| `rctk_rpkg` | ① 静态/环境 | `[PddSignature repackage]` 0x103ba4 | raw 串第 5 段 | 明文 | 服务端 | 静态 + 抓包/trace 恒 `0`（强） | 重打包版取值 |
| `rctk_ak`（access） | ① 回退常量 / 登录态来源未知（候选②/③） | gen_sig x4；nil/空 → `"logout"` | raw 串第 6 段 | UTF-8 | 服务端 | 105 抓包 + 45 trace 样本全部 `logout`（强）；登录态未取样 | **登录后 access 内容/来源未验证** |
| `rctk_path` | ① 请求路径 | gen_sig x3（不含 query） | raw 串第 7 段 | UTF-8（含前导 `/`） | 服务端 | 抓包 105/105 + trace raw_sig 前缀 43/43（强） | 大小写/尾斜杠规范化（未见额外处理） |
| `rctk_post` | ① 请求体**原始字节** | 0x103908 x3（NSData） | 哈希输入第 2 段（原样 append） | **bytes**，不重编码 | 服务端 | 抓包 105/105（含 43 个 gzip body）；trace hash 输入 gzip magic 实测（强） | — |
| `get`（query 归一化） | ① 客户端计算 | 0x10350c + 0x1034bc（0x102f7c 内 0x1030dc） | 哈希输入第 3 段，前缀 `"&"` | UTF-8（解码后） | 服务端 | 抓包 10 GET 全中；trace get_only 4/4 已排序（强） | 纯 Unicode/`%26`-in-value/重复键边界 |
| 哈希 IV / K | ① 静态常量 | init 0x103fcc / K 表 0x1026ae2c0 | — | u32 常量（inv S-box 化） | 客户端 | unicorn 90/90 + 抓包（强） | — |
| `rctk-sign` | ① 客户端计算 | 0x103908 → 0x1027dc | `sig ++ post ++ get` | base64(32B) | 服务端 | 抓包 105/105 + trace hash 43/43 + 90/90 unicorn（强） | 服务端校验失败语义/时效 |
| `debug_rctk` | ① 客户端计算（仅返回 dict，不进 header） | 0x1037d0 = `utf8(get ++ debug_raw_sig)`（不哈希） | — | UTF-8 | 无（header 无此键） | 静态推导（中）；v1 trace 字符串丢失未能逐字节 | 需 v2 trace（可选） |
| header 注入 | ① | `-[AMMCmtAdaptor headersForURL:data:]` 0x21157e0 | — | — | 请求头 | 抓包 105/105 证明 gen_sig 值上链（强） | rctk 空头分支条件（0x1031b0-0x1031c8） |

---

## 5. 验证（四层，均可复跑）

### 5.1 unicorn 原始函数 oracle（实现等价性）

`artifacts/algo_sign/emu_hash.py` 直接映射二进制 `__TEXT/__DATA_CONST`，执行 0x102740 / 0x1027dc：

```
len ∈ {0,1,3,7,31,32,55,56,63,64,65,100,119,120,127,128,200,1000}
× phase ∈ {1,2} × mode ∈ {0,1} + wrapping  ⇒  90/90 与 Python 实现逐字节一致
```

### 5.2 真机抓包逐字节（确定性核心）—— **105/105 全闭合**

`verify_sign.py --captures`：对 `projects/pdd/capture/pdd_full_*.jsonl` 重新做 h2/HPACK 解析，
取**派发前 wire body 原始字节**作为 post（gzip 不解压），rctk/rctk-sign 与实现比较：

```
[captures] 带 rctk 请求 = 105
[captures] OK=210 FAIL=0 SKIP=0        # 105 rctk + 105 rctk-sign = 210
RESULT: PASS
```

覆盖：全部 GET（含 `%3F/%3D` 转义、16 参数 query）、全部空 body POST、全部 JSON body POST、
**全部 43 个 `application/octet-stream`+gzip 请求（pmm/defined、pmm/front_err）**。
（修正前曾因把 post 当"解压后 UTF-8 文本"而 SKIP 这 43 个；v1 trace 的 gzip magic 证据 + 抓包复算确认后闭合。）

固定回归向量（`sign_rctk.SELFTEST_VECTORS`，`--selftest` 13/13）：

| 样本 | 验证点 | 结果 |
|---|---|---|
| `POST /api/winnie/message_box_seq/pdd_id_un_read`（空 body） | raw 串/空 post/get | rctk+sign ✅ |
| `GET /api/alexa/cells/hub/v3`（16 参数 query） | get 归一化+排序 | rctk+sign ✅ |
| `POST /api/luther/user/status/update`（JSON body） | post=UTF-8 body bytes | rctk+sign ✅ |
| `GET /api/alexa/homepage/hub`（`%3F/%3D` 转义） | urldecode + 排序 | rctk+sign ✅ |

### 5.3 真机 hook trace（2026-10-21T17:37 冷启动 60s）—— hash 层全中

trace：`artifacts/proto_trace/sign_trace_20261021_173733.jsonl`（942 events，45 次签名，10 hook 全部 attach OK，js_errors=0）。

该次用的是 **hook v1**：`object_getClassName` 在本机魔改 agent 下不可用 → 所有 ObjC 字符串/字典事件读成
`{__cls:"",__desc:null}`（此问题已在 **v2** 用 `respondsToSelector:` 门控修复，见 §6）。
但 `hash_wrap`/`hash_main` 记录的是 **C 指针原始字节**，不受影响，因此仍可做 hash 层强判定：

```
[trace] OK=141 FAIL=0 SKIP=8
hash_wrap 输入→32B:           43/43 （另 2 条输入 >32KB 被 v1 hook 的 32KB 上限截断 → SKIP）
hash_level:raw_sig_prefix     43/43 （make_raw_signature(解析字段) == hash 输入前缀）
hash_level:payload_rebuild    43/43 （raw_sig ++ 余量 == 完整 hash 输入）
hash_level:get_sorted         4/4   （真机 get_only payload 的分段顺序符合我们的 NSNumericSearch 比较器）
hash_level:two_phase_chain    45/45 （phase1 的 32B 输出全部被 phase2 输入消费）
payload_kinds                 get_only=4, post=32, empty=1, post_or_post_get=6
coverage                      gen_sig=45, sig_str=45, hash_wrap=45
```

**该 trace 带来的关键修正**：
1. 43 个 pmm/octet-stream 请求的 hash 输入在 `&rctk_post=` 后直接是 **gzip 字节** ⇒ post = NSData 原始字节；
2. 由此把抓包侧 43 个 SKIP 全部闭合为 105/105（§5.2）；
3. access 在 45 次签名中全部 `logout`（冷启动未登录）。

**v1 trace 无法闭合的两项**（字符串层丢失，非算法缺口）：
- `debug_rctk` 返回值：只有 gen_sig 返回 dict 才能看到（v1 读成 null）；
- `order_query`/`raw_sig` 的输出字符串：v1 读成 null（hash 层已用字节替代验证）；
- `headers_for_url` 的返回 dict：v1 读成 null（但"值已上链"由抓包 105/105 证明，消费侧不阻塞）。

### 5.4 自检与合成 trace（离线，防止判定器自身错误）

- `sign_rctk.py --selftest`：13/13（哈希单元向量 + 4 组真机抓包向量 + get 归一化）。
- `verify_sign.py --trace artifacts/algo_sign/synth_trace_test.jsonl`（v1 格式）：PASS。
- `verify_sign.py --trace artifacts/algo_sign/synth_trace_v2.jsonl`（v2 格式，含 NSData post 的 gzip body）：
  `OK=17 FAIL=0 SKIP=0`，覆盖 sig_str 字节 post、gen_sig sign、debug_rctk 候选、headers 消费侧。

---

## 6. 真机 trace hook 规格（v2，`hooks/proto_trace_sign.js`）

- 纯原生 Interceptor + objc runtime C API（`objc_msgSend`/`sel_registerName`/`respondsToSelector:`），**无 ObjC bridge**；
- **v2 修复**：类型门控从 `object_getClassName` 改为 `respondsToSelector:`（v1 在本机魔改 agent 下读不到类名，
  导致字符串事件全丢）；按 selector 存在性依次判 NSString(`UTF8String`)/NSData(`bytes`+`length`)/NSDictionary(`allKeys`)/NSArray(`count`)，
  最后回退 `description`；不修改任何参数/返回值/控制流；
- 主模块 base：`Process.getModuleByName('pinduoduo')`（兜底 mainModule/bundle 路径匹配）；
- 每个 attach 点先校验函数序言 u32（版本锚，build 202610181455），不匹配则记 `hook ok=false` 不挂；
- 单点限次 + 全局 12000 事件上限；字符串/字节预览上限（hash 输入/NSData post 上限 256KB，v1 为 32KB）；
- 全部 hook 内代码 try/catch。

| what | RVA | 参数布局 | 抓什么 |
|---|---|---|---|
| `gen_sig` | 0x102f7c | x2=timestamp(NSString),x3=path(NSString),x4=access(NSString),x5=host(NSString),**x6=post(NSData)**,x7=get(NSString) | 6 入参 + 返回 dict（rctk/rctk-sign/debug_rctk） |
| `raw_sig` | 0x10328c | x2=bundleId,x3=Version,x4=timestamp,x5=nonce,x6=rpkg,x7=access(均 NSString)，**stack[0]=path** | 7 入参 + 返回 raw 串 |
| `raw_sig_dbg` | 0x1033a4 | 同上 | debug raw 串 |
| `sig_str` | 0x103908 | x2=sig(NSString),**x3=post(NSData)**,x4=get(NSString),x5=mode(int64) | 真实材料 + 返回 rctk-sign |
| `sig_str_dbg` | 0x1037d0 | 同上（实现不使用 post） | debug 串 |
| `order_query` | 0x10350c | x2=query(NSString) | 归一化输入/输出 |
| `urldecode` | 0x1034bc | x2=str(NSString) | 解码输入/输出 |
| `hash_wrap` | 0x1027dc | C: x0=in,x1=len,x2=out32,x3=type | **哈希输入原始字节** hex + 32B 输出 |
| `hash_main` | 0x102740 | C: x0=in,x1=len,x2=out32,x3=phase,x4=mode | 两阶段中间态 |
| `headers_for_url` | 0x21157e0 | x2=URL(NSURL),x3=data(NSData) | 最终 header dict |

事件协议（JSONL）：

```
{tag:"ready", ok, name, base, pid, hooks[]}
{tag:"hook",  what, ok, rva, addr, pro}
{tag:"objc",  what, n, dir:"in"|"out", in/out:{...}}
  - NSString → str；NSData → {__kind:"data", len, preview_len, trunc, hex}；dict/array → 结构
{tag:"hash",  what, n, dir:"in"|"out", len, hex, trunc, [phase/mode/type]}
{tag:"err"|"cap", ...}
```

运行（一次性冷启动；不重复刷设备）：

```powershell
$env:IOS_DEVICE_UDID = "<完整 UDID>"
.\.venv\Scripts\python.exe projects\pdd\scripts\run_sign_trace.py --spawn --kill-first --seconds 150
# 自检（不 spawn）：--attach --selfcheck；已有进程：--attach [--pid N]
```

**验收**（runner 末尾打印 `[verdict]`）：≥3 条 `objc:gen_sig` out（rctk/rctk-sign/debug_rctk）、
≥3 条 `objc:sig_str` in（sig 字符串 + post NSData 字节）、≥3 条 `hash:hash_wrap` in/out；
`verify_sign.py --trace` 应输出 `OK=... FAIL=0`，且出现 `trace:sig_str#…`、`trace:gen_sig#…:sign`、
`trace:gen_sig#…:debug_rctk` 等字符串层 OK 项。

---

## 7. `debug_rctk`（候选，未在设备上逐字节确认）

- `generateSignatureStringDebug:post:get:mode:`（0x1037d0）**不哈希**：`NSMutableData = getData ++ sigData`
  → `initWithData:encoding:4` → `isBlankString:` 为真返回 `@""`，否则返回该串（0x103828-0x1038d4）。
  注意该实现**不使用 post 入参**。
- `generateRawSignatureWithBundleIdDebug:…`（0x1033a4）格式串（CFSTR+0xaf8）占位符顺序为
  `rctk_plat/ts/rpkg/nonce/ak/ver/path/post`，而栈上参数顺序为 `bundleId, timestamp, access, nonce, rpkg, Version, path`
  ⇒ 静态推导 `debug_raw = "...&rctk_rpkg=<access>&rctk_nonce=<nonce>&rctk_ak=<rpkg>&rctk_ver=<Version>..."`（交叉，仅 debug 串）。
- 候选实现：`sign_rctk.raw_debug_signature` / `sign_rctk.make_debug_rctk`；**状态：候选（静态，中）**。
  该字段只出现在返回 dict，不进 HTTP header（抓包 105 个请求均无 `debug_rctk` 头）。
- 若需确认：用 hook v2 再跑一次冷启动（`debug_rctk` 会以字符串出现在 `objc:gen_sig` out 里，
  `verify_sign.py --trace` 自动对拍）；未确认时判定器记为 SKIP 而非 FAIL。

---

## 8. 缺口与结案判断

| 缺口 | 影响 | 状态/下一步 |
|---|---|---|
| gzip+protobuf 请求的 post 语义 | 曾是 43 个抓包 SKIP 的原因 | ✅ **已闭合**：post=NSData 原始字节（gzip 压缩字节），抓包 105/105 |
| debug_rctk 公式 | 仅调试字段，不进 header；不影响线上签名 | 候选；可选 v2 trace 确认（30–60s 冷启动） |
| 登录态 `access`（rctk_ak） | 登录后签名材料 | 未取样（所有现有样本 = 冷启动未登录 `logout`）。需登录态抓包/hook；不影响当前离线交付 |
| 服务端验证语义（时间窗/nonce/错误码） | 不阻塞纯算法交付 | 本任务判官 = 与真机逐字节；线上验收属下游（transport-client 的纯协议客户端） |
| 纯 Unicode / `%26`-in-value / 重复键排序边界 | 极端 query 归一化 | 未见样本；比较器语义已有 4/4 真机 get 排序验证 |

**结案判断（rctk/rctk-sign 纯算法）：已结案（2026-10-21 Lead 复核确认）。**
判据：固定完整输入的确定性运算在 **105/105 真机请求**（含 gzip body）上逐字节相等；
哈希核心另有 unicorn 90/90 与真机 trace hash 层 43/43 + 两阶段 45/45 独立佐证；
仅 `debug_rctk`（非 header 调试字段）保留"候选"标注，登录态 access 标注"未取样"。

### 8.1 `access`（`rctk_ak`）的取值边界：未登录 = `"logout"`

- **代码语义（静态实测，0x1032d8-0x1032f0）**：`generateRawSignature…` 的 access 入参为 `nil` 或空串时，
  函数内部替换为常量 `"logout"`（CFSTR 0x1030e1000+0xab8）；非空时原样写入 `rctk_ak=`。
- **实机样本**：105 个抓包请求 + 45 次真机 trace 签名调用，`rctk_ak` 全部为 `"logout"`（冷启动、未登录）。
  因此 `sign_rctk.make_headers(access=None)` / `signed_headers(access=None)` 默认按 `"logout"` 处理，
  与真机冷启动请求逐字节一致。
- **边界（未验证）**：登录态下 callers 传入的 access 是什么（会话 access token？cookie 派生？其他票据？）
  目前**没有任何样本**，属未取样项；已知的是"只要拿到该字符串，算法无需改动"——
  `make_headers(access=<该字符串>)` 会原样写入 `rctk_ak=`，且该字段参与 rctk-sign 摘要。
  未登录/登出场景可放心用默认 `None`（→ `"logout"`）。

---

## 9. 与 transport-client 的集成（关键：post = body 的 **wire 原始字节**，gzip 请求传**压缩后 bytes**）

`tools/proto_client/headers.py` 已按真机顺序放置 `rctk`/`rctk-sign`（`rctk` 紧邻 `rctk-sign`，
见 `artifacts/proto_templates/templates_20261021_171507.md`：GET 头长 rctk=129 / rctk-sign=44）。
本实现提供两个 transport 友好入口：

```python
import sign_rctk as S
# 1) 最小入口：返回两个最终 header 值（ts/nonce 内部随取随生成，保持一致）
h = S.signed_headers("POST", "/api/pmm/defined", body=wire_body_bytes)   # -> {"rctk","rctk-sign",...}
# 2) 顺序对（与真机顺序一致，rctk 在前）
pairs = S.signed_header_pairs("POST", "/api/pmm/defined", body=wire_body_bytes)
```

> ⚠️ **必改**：`headers.py` 的 `_try_external_signers()` 目前固定传 `post=""`。GET / 空 body 请求正确，
> 但**有 body 的 POST 会签错**。签名的第 2 段是请求体 **wire 原始字节**（`appendData:` 原样拼接）：
> - 未压缩 JSON/text body → 传 **body 明文原字节**；
> - `content-encoding: gzip`（`application/octet-stream` 的 pmm 家族）→ 传 **gzip 压缩后的 bytes**，
>   **不能传解压明文**，也不能传空串/占位；
> - 不能把 bytes 再转成 str/UTF-8（gzip 字节非法 UTF-8，任何重编码都会改变摘要）。
>
> 落地方式（二选一）：
> 1. 改 `_try_external_signers(...)`：把 `kwargs["post"] = ""` 改成实际 `body if body is not None else b""`，
>    并让 `kwargs["post"]` 直接是 `bytes`；
> 2. 或直接调用 `S.signed_header_pairs(method, path_only, query=query, body=body_bytes, ts_ms=..., nonce_hex=...)`，
>    把返回值按 `rctk` → `rctk-sign` 顺序插入（替换现有两行）。
>
> 其它集成约束：同一请求的 `rctk_ts`、`rctk`、`rctk-sign` 必须用同一个 ts；`nonce` 每次请求重新生成；
> `rctk` 长度应为 129、`rctk-sign` 应为 44（base64 带 `=`）。
> 已用真机抓包样本验证：`signed_header_pairs("POST", "/api/pmm/defined", body=gzip_wire_bytes, ts_ms=…, nonce_hex=…)`
> 输出的 rctk / rctk-sign 与抓包 **逐字节相等**（129/44）。

---

## 10. 复算与校验命令

```powershell
# 1) 实现自检（无需设备/二进制）：固定抓包向量 + 哈希单元向量
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\sign_rctk.py --selftest

# 2) 抓包逐字节校验（105 请求；期望 OK=210 FAIL=0 SKIP=0）
.\.venv\Scripts\python.exe projects\pdd\scripts\verify_sign.py --captures \
    --json projects\pdd\artifacts\algo_sign\verify_report_captures.json

# 3) 真机 hook trace 校验（v1 trace = hash 层；v2 trace = 字符串+hash 双通道）
.\.venv\Scripts\python.exe projects\pdd\scripts\verify_sign.py \
    --trace projects\pdd\artifacts\proto_trace\sign_trace_*.jsonl \
    --json projects\pdd\artifacts\algo_sign\verify_report_trace.json

# 4) 手工造一组 header；或 transport 集成
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\sign_rctk.py --make \
    --path /api/alexa/homepage/hub --query 'engine_version=2.0&page_sn=10002' \
    --ts 1792574109762 --nonce 84BB59B76D5549E1A375E358C3997666
```

`artifacts/algo_sign/` 取证脚本（只读留档，不属交付接口）：
- `emu_hash.py`（unicorn 直执行哈希，`--selftest`/`--init`）；`extract_rawbody.py`（抓包 wire body 复原）；
- `fit_model.py`/`fit_all.py`/`try_sha.py`（拟合过程）；`mine_trace.py`（从 hash hex 反解材料）；
- `disasm_hash_funcs.txt`、`disasm_order_query.txt`、`disasm_rewrite_httprequest.txt`、`disasm_0x97fa4.txt` 等反汇编；
- `synth_trace_test.jsonl`（v1）/`synth_trace_v2.jsonl`（v2 含 NSData gzip post）用于判定器自测。

---

## 11. 证据修订记录

| 时间 | 事件 | 对结论的影响 |
|---|---|---|
| 2026-10-21 17:22–17:36 | 静态反汇编 + unicorn oracle + 抓包拟合 | rctk/rctk-sign 算法确定；抓包 62/105（43 octet-stream SKIP） |
| 2026-10-21 17:37–17:38 | Lead 真机 hook v1 冷启动（60s，942 events） | hash 层全中；发现 pmm post = **gzip 原始字节**（NSData 语义） |
| 2026-10-21 17:40–17:44 | 修正 post=NSData 原语 + 重新校验 | **抓包 105/105 全闭合（210 OK / 0 SKIP）**；trace hash 层 43/43、两阶段 45/45 |
| 2026-10-21 17:44 | hook v2 修复（respondsToSelector 门控；post 按 NSData；hash 上限 256KB） | 下次 trace 可闭合字符串层 + debug_rctk（可选） |
