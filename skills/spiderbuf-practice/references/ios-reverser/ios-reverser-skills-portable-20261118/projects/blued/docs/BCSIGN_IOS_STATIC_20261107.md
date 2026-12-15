# iOS x-bcsign 静态还原记录（7.51.1）

日期：2026-11-07（Asia/Shanghai）  
样本：`projects/blued/binary_analysis/blued_7511_decrypted.bin`（磁盘件 + 内存 `__TEXT` 覆盖 + cryptid=0）  
函数：`BDBCSignRequestSigner`（class_t 不在 `__objc_classlist`；metaclass ro `0x1080d1dd0`，baseMethods `0x10623da40`）  
反汇编：`binary_analysis/signer_code_20261107.asm.txt`（原地址 = vmaddr + `0x4828000`）；
注释版 `binary_analysis/signer_code_sel_names.txt`。

## 1. 关键常量（已从 __DATA_CONST 的 CFString 结构解出）

| 用途 | 值 |
|---|---|
| 时间戳格式 | `%.0f`（`floor(NSDate.timeIntervalSince1970)`） |
| signingString 前缀数值 | `%ld` |
| signingString 拼接格式 | `%@%@%@%@%@`（5 段直接相连，无分隔符） |
| signingString 尾段 | `bcencode-sign-v1` |
| canonical 8 段分隔符 | `\n`（换行） |
| canonical 默认 method | `GET` |
| canonical 默认 path | `/` |
| 空串 | `""` |
| query 分隔/键值符 | `&` / `=` |
| 最终签名格式 | `%@:%@:%@` |
| 最终签名第 1 段 | `v1` |
| TTL 段 | `300`（同时作为 canonical 的 ttl 实参） |
| 请求头名 | `x-bcsign-timestamp` / `x-bcsign-signature` |

（以上均按 `__cfstring` 结构 `isa/flags/data/length` 解出：`data` 字段为 chained-rebase 编码
`0x2000000<36bit target>`，vmaddr = `0x100000000 + target`。）

## 2. `bd_sortedQueryStringForURL:`

```
url == nil            -> ""
comps  = [NSURLComponents componentsWithURL:url resolvingAgainstBaseURL:NO]
q      = comps.percentEncodedQuery ?: url.query
q.length == 0         -> ""
parts  = [q componentsSeparatedByString:@"&"]
sorted = [parts sortedArrayUsingComparator:^(a,b){
            key = [a rangeOfString:@"=" options:2];   // 2 = NSLiteralSearch
            key = (key.location == NSNotFound) ? a : [a substringToIndex:key.location];
            cmp = [key compare:keyB options:2];       // 大小写敏感逐字节
            if (cmp) return cmp; else return [a compare:b options:2];
         }]
return [sorted componentsJoinedByString:@"&"]
```

## 3. `bd_canonicalRequestForRequest:userAgent:version:ttl:timestamp:`

参数顺序按选择子：`(request, userAgent, version, ttl, timestamp)`。

```
method = request.HTTPMethod; (空 -> "GET")  [uppercaseString]
path   = request.URL.path;    (空 -> "/")
q      = [self bd_sortedQueryStringForURL:request.URL]
body   = request.HTTPBody
h      = [self bd_sha256HexForData:(body ?: [NSData data])]   // 空 body = sha256("")
canonical = [@[method, path, q, h, userAgent, version, ttl, timestamp]
                componentsJoinedByString:@"\n"]
```

`ttl` 与 `timestamp` 在本调用点分别是常量 `"300"` 与已格式化时间戳字符串。

## 4. `signRequest:`

```
isKindOfClass 检查失败 -> nil
ts   = [NSString stringWithFormat:@"%.0f", frintm([NSDate date].timeIntervalSince1970)]
a    = [NSString stringWithFormat:@"%ld", +[BDMediator applicationID]]  // 前缀段（整数）
ua   = +[BDMediator userAgentForHttpRequest]                            // UA 段（nil -> ""）
auth = [[<singleton> sharedInstance].authorization firstObject] ?: @""  // uid 段
ver  = +[<class> bd_appVersion] ?: @""                                  // version 段
canonical = [self bd_canonicalRequestForRequest:request
                                       userAgent:ua
                                         version:ver
                                             ttl:@"300"
                                       timestamp:ts]
signingString = [NSString stringWithFormat:@"%@%@%@%@%@", a, ver, auth, ts, @"bcencode-sign-v1"]
key  = [self bd_sha256HexForString:signingString]          // 64 hex ASCII
sig  = [self bd_hmacSHA256HexForString:canonical key:key]  // HMAC-SHA256(key=key UTF8, msg=canonical)
sigS = [NSString stringWithFormat:@"%@:%@:%@", @"v1", sig, @"300"]
req[x-bcsign-timestamp] = ts
req[x-bcsign-signature] = [self bd_base64StringForString:sigS]
return req
```

### 与安卓的位置差

安卓 `bcsign.py`：`canonical = METHOD\npath\nquery\nsha256(body)\nUA\nversion\n300\nts`，
`signingString = "7"+version+uid+ts+"bcencode-sign-v1"`。
iOS 在结构上同构，差异只在 **canonical 第 6 段 version 的取值来源**与 **signingString 前缀段**
（`%ld` 格式化，值来源尚未钉死），以及 `authorization.firstObject` 作为 uid 段。

## 5. 未钉死的三个值（下一步唯一缺口）

1. `a`（`%ld` 前缀段）：`+[BDMediator applicationID]` 的整数值（选择子 `BDMediator_applicationID`，
   实现不在主二进制 `__objc_classlist`/`__objc_catlist` 内，疑似运行时动态注册/转发），
   候选无法静态枚举 → 只能真机 hook 取值。
2. `ver`（canonical 第 6 段 & signingString 第 2 段）：`+[... bd_appVersion]`（选择子 `bd_appVersion`，
   字符串常量在 `__objc_methname` va `0x106ee84af`；实现同样未在 class/category 列表中找到）。
3. `auth`（signingString 第 3 段）：`[[singleton sharedInstance].authorization firstObject] ?: @""`
   （选择子 `authorization`），未登录态大概率是空串，但账号态应为 token/uid。

**指令级证据**（`binary_analysis/signer_code_20261107.asm.txt`，运行期地址 = vmaddr + `0x4828000`）：

```
0x1061869c0  ldr x0,[x27,#0x490]; bl sharedInstance; bl 0x10a74c7c0  ; +[BDMediator applicationID] -> x0
0x1061869d8  str x0,[sp]; fmt 0x10c46aa40 ("%ld"); bl stringWithFormat -> x24 (前缀段 a)
0x106186a08  ldr x0,[x8,#0x718]; bl 0x10a790b60                     ; bd_appVersion -> x20 (ver)
0x106186a20  ldr x0,[x8,#0x440]; bl sharedInstance; bl authorization; bl firstObject -> x26; nil->"" x23 (auth)
0x106186a8c  ldr x0,[x27,#0x490]; bl sharedInstance; bl 0x10a74e1a0  ; userAgentForHttpRequest -> x28 (ua)
0x106186ad0  x5="300"; bl 0x10a790ee0(canonical) x2=req x3=ua x4=ver x6=ts -> x26
0x106186b1c  stringWithFormat(fmt 0x10c4ec780 "%@%@%@%@%@", [sp]=a,[+8]=ver,[+0x10]=auth,[+0x18]=ts,[+0x20]="bcencode-sign-v1") -> x27
0x106186b44  bl 0x10a794560(bd_sha256HexForString) -> key(x28)
0x106186b60  bl 0x10a792380(bd_hmacSHA256HexForString:key:) data=canonical(key: x26) key=keyhex(x28) -> x24
0x106186b94  stringWithFormat("%@:%@:%@", "v1", sig, "300") -> x22 -> base64String -> x21
0x106186bc8  setValue:x25(ts) forHTTPHeaderField:0x10c4ec720("x-bcsign-timestamp")
```

## 6. 离线对拍进展

- `scripts/bcsign_ios.py` 已实现上述算法骨架；
- `scripts/brute_bcsign.py` 用真实样本（ts 1793959076 / sig `79326c3a…cb1f`）枚举
  UA(5) × path(3) × query(2) × version(10) × prefix(8) × uid(4) 共 9600 组合 → **0 命中**；
  说明至少一个未知值不在候选集内（大概率是 `%ld` 前缀段或 uid 段，也不排除 UA 用了
  `ua` 短串/`BDMediator` 自建 UA）。
- 需要一次真机前台 + hook 采集真实调用参数（`signRequest:` 的 5 个入参与中间值），
  或让 App 在前台跑一次「获取验证码」。

## 7. 设备侧阻塞与已备好的取证脚本

Blued（pid 56819）处于后台/挂起（屏幕锁定）：Frida `create_script()` 抛
`frida.TransportError: timeout was reached`，最小 `_ping.js` 同样超时；SpringBoard（pid 52781）
attach 正常 → 需用户解锁屏幕并把 App 切到前台后再采集。

已写好 **参数专用、不碰返回值** 的探针 `hooks/bcsign_args.js`（只有 `Interceptor.onEnter`，
只读 `UTF8String`，无 `onLeave`、不描述任意对象——此前 `bcsign_dump.js` 在 `onLeave` 里描述返回值
触发 `-[NSObject doesNotRecognizeSelector:]` 导致 App SIGABRT，故重写）：

- `bd_sha256HexForString:` → SHA-IN（= signingString，可直接读出 a/ver/auth/ts 四段）
- `bd_hmacSHA256HexForString:key:` → HMAC-IN（= canonical 原文 + keyhex）
- `bd_base64StringForString:` → B64-IN
- `bd_canonicalRequestForRequest:userAgent:version:ttl:timestamp:` → CANON-IN（UA/ver/ttl/ts 明文）

挂载命令（解锁后）：

```
$env:IOS_DEVICE_UDID='RETIRED_DEVICE_UDID'
$env:PID='<当前 Blued pid>'
$env:HOOK_FILE='projects\blued\hooks\bcsign_args.js'
$env:CAPTURE_SECS='900'
$env:OUT_DIR='projects\blued\capture\bcsign_args_20261107'
.\.venv\Scripts\python.exe projects\blued\scripts\attach_capture.py
```

然后在 App 里点一次「获取验证码」，即可从 events.jsonl 读出 signingString 与 canonical 原文，
把这三个值钉死后 `bcsign_headers()` 就能 1:1 复现（再用 7 条历史样本离线对拍验收）。
