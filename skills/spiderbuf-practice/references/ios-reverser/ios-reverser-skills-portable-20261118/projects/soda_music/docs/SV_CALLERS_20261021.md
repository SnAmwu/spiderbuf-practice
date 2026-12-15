# setValue 调用者函数定位（task-119，21.3.0）

> 材料：np52/np53 runtime target `SchubertAppStore+0x974f5d8` 等；新 binary ObjC 方法表（类/方法名）与 selref 常量解析。
> 产出：`devirt/sign_core/sv_callers/svc_scan.json`、`svc_selref.json`；脚本 `scripts/vm_svc_scan.py`/`vm_svc_scan2.py`。纯离线。

## 0. 核心结论

| # | 结论 |
|---|---|
| 1 | **`+0x974f5d8` 所属函数 = 0x10974ed50 = `TTHTTPRequestSerializerBaseChromium -URLRequestWithURL:headerField:params:method:constructingBodyBlock:commonParams:bypassXWwwFormUrlencoded:`**（3136B）——App 层 **NSMutableURLRequest 请求序列化器** |
| 2 | 该函数内 setValue 调用点 3 处：<br>• 0x10974f394 → **X-SS-QUERIES**（query 参数头）<br>• **0x10974f5d4（返回地址 0x974f5d8）→ Content-Type: application/x-www-form-urlencoded**<br>• 0x10974f680 → 运行期 dict 值（headerField 参数/遍历，非静态常量） |
| 3 | 其余 caller 函数：<br>• 0x974f624 同一函数 0x10974ed50（Content-Type 设置之后的 multipart/_buildStorageIfNeeded 区）<br>• 0x974fa24 → **0x10974f990 `TTHTTPRequestSerializerBaseChromium -_buildRequestHeaders:`**（284B，构建 header 字典）<br>• 0x974ed3c → 0x10974ed0c `URLRequestWithURL:params:method:constructingBodyBlock:commonParams:`（68B 包装）<br>• 0x974eb9c → 0x10974eb2c `URLRequestWithURL:headerField:params:method:constructingBodyBlock:commonParams:`（480B 包装/转发） |
| 4 | 这一簇函数 = **App 请求序列化/预置头**（Content-Type/X-SS-QUERIES/body 构造/headerField 字典），**不是 filter engine**；np53 见到 bd-ticket-guard-key-sign / x-tt-token-supplement 应是第三处（0x10974f680）从 **headerField 字典/参数** 写入的运行期 header（或同簇其他 serializer），不是本函数常量 |
| 5 | **三头候选判定：低（非直接生成点）**。本函数只把传入的 headerField/params 写入 NSMutableURLRequest；x-gorgon/x-helios/x-medusa 未以静态常量出现（21.1.0/21.3.0 一致），三头仍在 TTNet/MSSDK 层（B1/CFF）生成后注入。 |
| 6 | np53 的 req_headers 栈帧（0x974fa24/0x974f624/0x974ed3c/0x974eb9c）全部解释为本 serializer 族调用链：buildRequestHeaders → URLRequestWithURL* → setValue |

## 1. 函数表（new VA / 身份 / setValue 证据）

| 函数 new VA | 大小 | ObjC 身份 | 关键内容 |
|---|---|---|---|
| **0x10974ed50** | 3136B | `TTHTTPRequestSerializerBaseChromium URLRequestWithURL:headerField:params:method:constructingBodyBlock:commonParams:bypassXWwwFormUrlencoded:` | 3 处 setValue：X-SS-QUERIES(0x10974f394)、**Content-Type: application/x-www-form-urlencoded(0x10974f5d4 → 返回 0x974f5d8)**、0x10974f680 运行期值；调 `_buildStorageIfNeeded`/`setHTTPBodyPartEnumerator:` 等 |
| 0x10974f990 | 284B | `TTHTTPRequestSerializerBaseChromium _buildRequestHeaders:` | header 字典构建（allHTTPHeaderFields 读取/遍历）；0x974fa24 在其中 |
| 0x10974ed0c | 68B | `URLRequestWithURL:params:method:constructingBodyBlock:commonParams:` | 包装/转发到长版本（0x974ed3c） |
| 0x10974eb2c | 480B | `URLRequestWithURL:headerField:params:method:constructingBodyBlock:commonParams:` | 包装/转发（0x974eb9c） |
| 0x10974c82c / 0x10974c580 | — | TTHttpRequestChromium setValue / setAll IMP | 目标 setter（np53 hook 点） |

## 2. setValue 现场（0x10974ed50）

```
0x10974f394 setValue:forHTTPHeaderField: x3(field) = cfstr 'X-SS-QUERIES'
0x10974f5b8 ldr x1,[selref setValue:forHTTPHeaderField:]   ; x1 = sel
0x10974f5bc x2 = cfstr 0x1125211f8 = 'application/x-www-form-urlencoded'
0x10974f5c8 x3 = cfstr 0x112520cf8 = 'Content-Type'
0x10974f5d0 x0 = x20（NSMutableURLRequest）
0x10974f5d4 bl objc_msgSend                 ; ← 返回地址 0x10974f5d8（np53 target 命中）
...
0x10974f680 setValue 第三次调用：x2/x3 来自栈（headerField 字典/运行期值）
```
- 静态 cfstr 名单：`Content-Type`、`application/x-www-form-urlencoded`、`X-SS-QUERIES`（与 21.1.0 该 serializer 一致）。
- `0x974f624` = 0x10974ed50 内 0x10974f624（Content-Type 后、`_buildStorageIfNeeded`/`setHTTPBodyPartEnumerator:` 附近）→ 同一函数。
- np53 的 bd-ticket-guard-key-sign / x-tt-token-supplement：不在本函数常量中，来源为 headerField 字典/参数（第三处 setValue 0x10974f680）或其它 serializer，需 dynamic dump 参数确认。

## 3. 与 filter/engine 关系
- 本簇函数属于 **TTHTTPRequestSerializerBaseChromium**（App 请求序列化层，生成 NSMutableURLRequest）；
- **不调用** runRequestFiltersAndStart（0x109756f50）/header copy（0x109754f64）/filter engine；这些在其上层（TTHttpTaskChromium）随后执行；
- 即：serializer 先把 headerField/params/默认头写入 NSMutableURLRequest → task 再跑 filters（B1）→ header copy → C++ map。三头若在请求对象头部出现，应在 filter/header copy 阶段（动态 hook 见下）。

## 4. dynamic 下一步 hook 建议

| # | 目标 | 动作 |
|---|---|---|
| 1 | **0x10974ed50 入口** | dump 全部 7 个参数：x0=self(serializer)、x1=URL、x2=headerField(NSDictionary)、x3=params、x4=method、x5=constructingBodyBlock、x6=commonParams、x7=bypassXWwwForm；把 headerField 全键值 dump（三头可能在此字典里传入） |
| 2 | **setValue 调用点** | 0x10974f394（X-SS-QUERIES）、**0x10974f5d4（Content-Type）**、0x10974f680：dump x2/x3（name/value）→ 确认第三处写入的 header 名（可能是 bd-ticket-guard-key-sign/x-tt-token-supplement） |
| 3 | **0x10974f990 `_buildRequestHeaders:`** | dump 入参/返回 NSDictionary；对比 request.allHTTPHeaderFields 差异 |
| 4 | **上游 caller** | 对 0x10974ed50/0x10974f990 的 ObjC 调用者（objc_msgSend）在 onEnter 记录调用方函数（BLR 后返回地址）→ 找到传入 headerField 的业务/安全模块 |
| 5 | **三头链路** | 继续用 B1 invoke 0x10ce9e218、CFF 0x10ce61958/0x10ce2a11c、0x10ceb60b0（36/52）、XOR 原语 0x10cd43b1c 的 hook（task-110/111 清单），与 serializer 时间对齐 |
| 6 | 过滤 | header 名含 gorgon/helios/medusa/argus/ss-stub，或值长度 26/36/48/52/942 |

## 5. 未解/边界
- 本函数第三处 setValue（0x10974f680）的 name/value 来自栈（headerField 字典/运行期）→ 需 dynamic 抓；
- bd-ticket-guard-key-sign / x-tt-token-supplement 具体写入者需按 dynamic 返回地址回溯（可能来自 commonParams/headerField 的调用者）；
- 三头仍未在 App serializer 常量中出现 → 维持“TTNet/MSSDK 层生成”的判断。

## 6. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_svc_scan.py
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_svc_scan2.py
# 输出 devirt/sign_core/sv_callers/svc_scan.json / svc_selref.json
```
