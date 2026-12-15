# 抖音 41.0.0 iOS —— X-Gorgon 纯算复原（slot1 收口）

> 交付：`scripts/static_h_verify_gorgon.py`（自包含核 + 自动对拍 + CLI）、本文件、`binary_analysis/static_h_gorgon_evidence.json`。
> 版本锚点：App **41.0.0**（`rv:410017`，UA `Aweme 41.0.0 rv:410017 (iPhone; iOS 15.8.8; zh-Hans_US) Cronet`）；
> 主二进制 `ipa/app_bundle/AwemeCore`，size **1,036,201,232 B**，arm64 Mach-O（`vmaddr == fileoff`），SHA-256 `ebff71423dd8cfba563acc56ed6f46acfebfb55d00268daf8a53fac7e744b7a4`，运行期 base `0x280000000`。
> 状态：**slot1 / slot2 / mid / VER4 / ts 五项全部收口**；`st_st1` 45/45 帧逐字节复现，独立 wire 数据 690/769 帧逐字节复现。剩余异常簇（st_st2 2 帧、flows 67 帧）与算法无关，见 §7。

---

## 1. 结论：26B 帧的完整公式

```
PT20 (20B) = MD5(raw_query)[0:4]            # slot1 —— 本次收口项
           || MD5(raw_body)[0:4]            # slot2  (无体 → 00 00 00 00; 空体 POST → d4 1d 8c d9)
           || 00 00 00 00                   # mid（恒 0，4B）
           || 01 05 0a 04                   # VER4（41.0.0 固定，4B）
           || BE32(x-khronos)               # ts（10 位秒级时间戳，4B）

CE0 (8B)   = [0x05, pad_lo, 0x50, nonce_lo, 0x47, 0x1e, pad_hi, nonce_hi]
           = [0x05, 0x08,     0x50, nlo,      0x47, 0x1e, 0x01,     nhi ]   # 本批 pad=0x0108

CT20 (20B) = _calculate(_initial(PT20, _addr_ba8(CE0)))      # 公开 8404 族变换，见 §6.4

frame (26B) = 0x84 0x04 || CE0[7] || CE0[3] || CE0[1] || CE0[6] || CT20
            = 84 04 || nonce_hi || nonce_lo || pad_lo || pad_hi || CT20
X-Gorgon 头值 = frame.hex()                                # 52 个十六进制小写字符
```

- **raw_query** = 传给 signer 的 URL C 字符串里**第一个 `?` 之后的原样子串**：不重排、不重新 percent-encode、不 decode、不裁掉尾部 `&`。URL 无 `?` 时按 `MD5("")[0:4] = d41d8cd9`（公式推论；本批抓包无无-query 请求，未实测）。
- **raw_body** = 上送 body 的**原始字节**（TTNet 打包/装饰/压缩之前由签名器看到的明文）；签名器把它同时写进 `x-ss-stub = UPPER(hex(MD5(body))) + 28 字符`，因此 **slot2 == x-ss-stub 前 8 个 hex 字符**（47/47 同时含两者的 wire 请求逐字节相等）。
  无 body 时 **没有** `x-ss-stub` 头，slot2 = `00000000`；`content-length: 0` 的空体 POST 则有 `x-ss-stub=D41D8CD98F00B204E9800998ECF8427E`，slot2 = `d41d8cd9`。
- **nonce**（2B）每请求随机；**pad** 本批 135 帧恒为 `0x0108`。二者不参与 PT20，只决定 CT20 与帧头、密文；生成新签名时任意取值都合法，要逐字节复现某条抓包帧则取该帧明文字节。

## 2. PT20 参数谱系表

| 字段（偏移） | 来源 | 生成算法 | 生命周期与绑定 | 单变量验证 |
|---|---|---|---|---|
| slot1 `[0:4]` | **派生**（URL query） | `MD5(raw_query)[:4]` | 随 query 内容；同一 query 跨 host/path 恒定 | sg 抓包 86/86 = 135 帧中全部可复现帧；wire 690/769；改 query 1 字节即变 |
| slot2 `[4:8]` | **派生**（body） | `MD5(raw_body)[:4]`；无体 `00000000`；空体 `d41d8cd9` | 随 body；与 `x-ss-stub` 同源 | 47/47 同时含 stub 的 wire 请求；101 个带 stub 的 sg 对中 99 逐字节（2 例见 §7.1） |
| mid `[8:12]` | 静态常量 | `00000000` | 固定 | 135/135 帧 + wire 757/757 |
| VER4 `[12:16]` | 版本常量 | `01 05 0a 04` | 41.0.0 固定（dongchedi=01060904 无 body 槽） | 135/135；队友 948 条中 932 票同值 |
| ts `[16:20]` | 本地时钟 | `BE32(x-khronos)` | 秒级；每次重新取 | 135/135 帧 ts==x-khronos；wire 757/757 |
| CE0 nonce | 每请求随机 | 2B RNG | 单次请求 | 135 帧 nonce 两两不同 |
| CE0 pad | 常量 | `0x0108`（wire 字节 `08 01`） | 本批恒定 | 135/135 帧 |
| `x-ss-stub` | TTNet 本地生成 | `UPPER(hex(MD5(body)))` + 28 字符（后 28 字符与 Gorgon 无关） | 每请求 | slot2 逐字节一致 47/47 |

> 谱系结论：**没有一项依赖服务端下发配置或设备硬件**——slot1/slot2 都是请求自身数据的 MD5 前缀，mid/VER4 是版本常量，ts 取本地时钟，nonce 随机。即签名 100% 可离线纯算（属逆向签名三分类中的 **①客户端纯算**）。

## 3. 机制：为什么"同一 slot1 覆盖 10 个不同 host/path"

这是最初的核心疑问，答案很朴素：**这些请求的 query 字符串逐字节相同**。

- 抖音把一份 564/565 字符的 common-params（`iid / device_id / device_platform / aid / app_name / version_code / js_sdk_version / mcc_mnc / screen_width / os_api / build_number / …` 固定顺序）拼在 URL 尾部；endpoint 参数要么在 body、要么在 path 里、要么根本不带。
- 于是不同 host/path 的请求可能共享**完全相同的 query** → `MD5(query)[:4]` 相同 → slot1 相同。逐条核对（`static_h_corr.txt`）：每个 slot1 分组内的 query MD5 相等，且每帧 slot1 == 自身 query MD5。
  - 例：`9ed1e457` 覆盖 `api3-normal-xh / webcast3 / log-lq / log0 / api3-normal-c-lq / mon0 / logbk` 等 7+ 个 host；`815615b9` 覆盖 `mssdk3-normal-lq.zijieapi.com/ri/report`（两抓包各 5 条，query 逐字节相同）。
- 反向：**同一 endpoint 在两次抓包里 slot1 不同**，因为 query 里的易变字段变了：64 字符 base64url 令牌（如 `KyaLA9k4…` vs `ILrHMjlX…`）、`js_sdk_version=4.33.0.1` vs `4.37.0.4`（也有 `04330001` 形态）、`tma_jssdk_version`、splash/feed 的数字参数。`ri/report`、`pitaya/api/v4/pitaya/distribute` 两次抓包同值，是因为这两类 query 无易变字段、逐字节相同。
- 这也解释了为什么此前"MD5(url/query) 已排除"是假阴性：抓包 hook 用 `readCString(4096/8192/16384)` 读的是**精确长度**（Frida 在给定 size 时不吃 NUL 截断），`sg_in.url` = 真实 URL 前缀 + 相邻堆字节（含 UA、bd-ticket-guard、passport_csrf_token 等），把整段脏串做 MD5 自然对不上。正确做法是 `clean_prefix()`：只取开头连续可打印 ASCII（0x20–0x7E）直到首个不可打印字节。

## 4. 动态证据（判官：逐字节对拍）

工具链：`hooks/sign_trace.js` 在 VM 入口 `*(AwemeCore+0x3BE72E60)` 处 hook（`rel = 0x7944D2C`），记录 `a[0]=URL`、`a[1]=extra 头块`、返回值=签名头块；三批抓包 + 现有 `artifacts/flows_*.json`（TTNet 线上真实 wire 字节）。

### 4.1 自测（`python scripts/static_h_verify_gorgon.py`，exit 0，~7s）

| 数据集 | 对数 | 帧逐字节 | slot1 | slot2 | ver | ts | 说明 |
|---|---|---|---|---|---|---|---|
| `capture/st_st1_20261116_171442.jsonl` | 45 | **45/45** | 45 | 45 | 45 | 45 | pad 全 `0801`；36 带 stub（36/36 匹配）+ 9 无体 |
| `capture/sg_sg2_20261116_171209.jsonl` | 43 | 41/41 | 41 | 41 | 41 | 41 | 2 条 `wss://` 升级请求签名器不返回签名块（unsigned，非失败） |
| `capture/st_st2_20261116_171913.jsonl` | 51 | 49/51 | 49 | 49 | 49 | 49 | 2 条异常见 §7.1；pad 全 `0801` |
| `artifacts/flows_*.json`（独立 wire 字节，11 文件） | 769 | **690/769** | 690 | 757 | — | — | slot2 757/757 全对；79 例属 §7.2 复用/§7.1 类 |

> 对拍口径（非循环）：输入 = wire 上的 URL、`x-ss-stub`（取前 4 字节作 slot2）、`x-khronos`、帧内明文的 nonce/pad；**不使用 wire 上的 x-gorgon 参与生成**；输出 26B 与线上 x-gorgon 逐字节比较。sg 三批合计 **135/139 帧逐字节**（139−2 unsigned−2 异常 = 135）。
>
> `static_h_cli_check.py`：用 CLI 子进程（`--url/--khronos/--nonce/--pad/--json`）复算 st_st1 无体行 → **9/9 逐字节**；带 body 的 36 行因抓包只留下 body 的 MD5 前缀、没有 body 明文，跳过（自测里直接用 stub 前缀覆盖）。

### 4.2 反解（从线上帧反推 PT20）独立复核

`invert_calculate()` 对 20B CT20 做 8404 族逆变换，每帧最多 256 个候选，用 `ver==01050a04 且 mid==0 且 ts==x-khronos` 唯一化：
- st_st1：45/45 每帧反解唯一 PT20，且 `slot1 == MD5(query)[:4]`、`slot2 == x-ss-stub[:4]`；
- sg_sg2：41/41 同；st_st2：49/51 同；
- 反向验证 **x-ss-stub 前 8 hex == slot2**：47/47（flows 中同时含两者的请求）逐字节相等 → slot2 语义闭合。

## 5. 静态证据（地址 + 反汇编关键行）

> 反汇编产物均在 `binary_analysis/`；地址为文件/内存等值偏移（`vmaddr==fileoff`），运行期地址 = `0x280000000 + rel`。

### 5.1 生成器入口（VM）

| 项 | 值 | 证据 |
|---|---|---|
| 运行时指针槽 | `*(AwemeCore + 0x3BE72E60)` | 项目既有 hook 记录的 BDTicketGuard 回调指针 |
| VM 状态机入口 | **`0x7944D2C`** | `binary_analysis/static_h_disasm_vmentry.txt` |
| VM dispatcher / 字节码循环 | `0x792E204` | `static_h_disasm_vmdisp.txt` |
| VM 区 | `0x7880000–0x7A10000`（MSSDK VM） | `docs/static_f_mssdk_crypt.md`、`docs/static_b_header_gen3.md` |
| ABI（动态核实） | `x0=URL C 串`、`x1=extra 头块 C 串`、`x0(返回)=签名头块 C 串` | `hooks/sign_trace.js` 三批抓包 |

VM 入口反汇编关键行（`static_h_disasm_vmentry.txt`）：

```asm
0x7944d2c  sub  sp, sp, #0xa0
0x7944d30  stp  x1, x0, [sp, #8]        ; 保存 arg0/arg1
0x7944d34  stp  x28, x27, [sp, #0x90]
...
0x7944d60  adrp x27, #0x3b8d0000
0x7944d64  add  x27, x27, #0xe74       ; __DATA,__bss 状态块
0x7944d68  adrp x22, #0x3b8d0000
0x7944d6c  add  x22, x22, #0xe6b
0x7944d74  mov  w21, #0x3c
0x7944d78  adrp x23, #0x2a1b1000
0x7944d7c  add  x23, x23, #0xe1b       ; 常量/配置表
...
0x7944da4  ldr  x24, [sp, #0x10]
0x7944da8  cmp  w20, #0xb1
0x7944dac  b.ne #0x7944eec
0x7944db8  cmp  w21, #0xb7
0x7944dbc  b.eq #0x7944dd4
...
0x7944dc4  bl   0x7945f54             ; 状态机子过程
0x7944dc8  bl   0x78d4cd4             ; VM 区内部调用
```

> 该入口是 **x-gorgon / x-argus / x-ladon / x-tython / x-khronos 等整块签名头**的生成器；VM 内为字节码解释执行，未导出 CommonCrypto 符号——st_st1 447 条 `cc_md5` hook 事件里**没有一条**命中 slot1/slot2 的摘要（`static_h_proof.json`、`static_h_body.txt`），与"MD5 由 VM 内自实现"一致。

### 5.2 头名 / 每请求签名配置构造器（TTNet 侧）

| 项 | 值 |
|---|---|
| 配置构造器函数 | **`0x12ECFB34`**（`stp x22,x21,[sp,#-0x30]!`；`sub sp,sp,#0x380`） |
| 'x-gorgon' 字符串 | `0x2B68A60A`（邻块 `x-ladon`@`0x2B68A613`、`x-tython`@`0x2B68A61B`、`x-argus`@`0x2B68A624`） |
| 'x-gorgon' 代码引用 | **`0x12ECFDA0`**：`adrp x1,#0x2b68a000` / `add x1,x1,#0x60a` |
| 'x-khronos' | `0x2B68A600` @ `0x12ECFD94`；'x-ladon' `0x2B68A613` @ `0x12ECFDB4`；'x-argus' `0x2B68A624` @ `0x12ECFDD4` |
| 头名表（顺序，共 35 项） | `x-metasec-bypass-ttnet-features, x-bd-client-key, x-bd-lanusk, x-bd-kmsv, x-bd-lanusv, x-common-params-v2, tt-cold-start, tt-config-updated, tt-config-version, tt-tnc-etag, tt-tnc-canary, x-ss-stub, x-ab-id, x-tt-store-idc, x-tt-store-region, x-tt-store-region-src, x-tt-store-region-did, x-tt-store-region-uid, x-tt-local-region, x-tt-trace-id, x-tt-trace-log, x-client-ip-v4, x-tt-bp-v4, x-tt-request-tag, x-ss-tc, x-ss-dp, x-tt-bypass-dp, x-ss-req-ticket, x-vc-bdturing-sdk-version, x-khronos, x-gorgon, x-ladon, x-tython, x-argus`（每项 `adrp+add` 指向 cstring，见 `static_h_disasm_hdrmap.txt`） |

### 5.3 x-ss-stub 注入点（slot2 的静态载体）

| 项 | 值 |
|---|---|
| 函数 | **`0x14C88250`**（`sub sp,sp,#0x60`；`mov x20,#-0x5555555555555556`） |
| 调用链 | `bl 0x12ad9ad4`（x1=arg3, x2=sp+0x18）→ `bl 0x12d93768` → `bl 0x157d6c44` → `bl 0x157d6c58`（`x1='x-ss-stub'` 名）→ `bl 0x14caec68` → `bl 0x157abca4` → `bl 0x157abdb4` |
| 引用 | `0x14C882B0`：`adrp x1,#0x2b674000` / `add x1,x1,#0x2a4`；另一处 `0x12ECFC50` |
| 产物 | `binary_analysis/static_h_disasm_ssstub_site.txt`、`static_h_strrefs.txt`（全二进制 adrp→cstring 扫描） |

> 结论：静态侧定位到**生产者（MSSDK VM `0x7944D2C`）→ 头名/配置（`0x12ECFB34`）→ 头注入（`0x14C88250`）** 三段接口；因生成体在 VM 字节码内，未做逐指令语义还原，公式依据来自动态对拍（86/86 sg 帧 + 690/769 wire 帧）。

## 6. 复跑方法

```powershell
$py = 'F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe'
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\douyin_41_0_0

# 1) 全量自测 + 证据包（st_st1 必须 45/45 才 exit 0）
& $py scripts\static_h_verify_gorgon.py --evidence binary_analysis\static_h_gorgon_evidence.json

# 2) CLI 交叉核对（st_st1 无体行 9/9）
& $py scripts\static_h_cli_check.py

# 3) 单请求生成（给定 url / body / khronos）
& $py scripts\static_h_verify_gorgon.py --url "https://api3-normal-c.amemv.com/aweme/v1/feed/?iid=2803134721164048&device_id=1&aid=1128&version_code=41.0.0" --khronos 1794820495 --json
& $py scripts\static_h_verify_gorgon.py --url "<url>" --body-file body.bin --khronos <秒> --nonce <4hex> --pad 0801 --json
#   输出含 query/body_md5_4/ce0/pt20/x-gorgon_hex（52 hex = 26B）
```

依赖：Python 3.8+ 标准库（`hashlib/argparse/json/glob/os/sys/time/base64`），无第三方包、无跨项目 import、不连设备。

### 6.4 公开 8404 族变换（自包含实现，与线上帧逆/正两向互证）

`_rbit8` 位反转、`_nibble_swap` 半字节交换、`_addr_ba8` 表生成（注意特例 `if a==0x05 and i!=1 and tmp!=0x05: a=0`）、`_initial` 每字节异或密钥流（`out[i]^=f_i`，`f` 由 ba8 派生并就地更新）、`_calculate` 链式变换（`length=0x14`；`out[i]` 依赖 `out[(i+1)%20]`，i=19 用已被改写的 `out[0]`）。逆变换每帧至多 256 候选、用结构字段唯一化。等价关系：`CT20 = _calculate(PT20 ^ K20)`，`K20 = _initial([0]*20, _addr_ba8(CE0))`。

## 7. 未解点与区分实验

### 7.1 P0：st_st2 两帧（`n=38` / `n=50`，tt-data 打包日志，`x-tt-request-tag … s=-1`）

- 已知事实：帧 = `840420a20801b85457b3715a4e142536bc9b0c09fa00694819ff`（n=38）/ `840430340801eec1ddaab72c266f14bae8f52aa7b6a3a3810c8e`（n=50）；`x-khronos` 与调用时刻一致（out_ts−1，**不是旧块复用**）；两帧全库唯一（227 个不同帧无重复）；两行的 `md5(query)` 均 `346956e4`（该 query 在本抓包 14 条请求上正常签名），但按标准 CE0 反解出的唯一 PT20 的 slot1 分别为 `2c8b626e` / `51635b45`，ver/ts 均不合。
- 已排除：CE0 角色全排列 576 种、CE0 单字节扰动 2041 种（用"slot1=md5(query)、slot2=stub[:4]、mid=0、ts=khronos"判定，sanity 行 idx13 能命中唯一标准映射）→ **0 解**；`tt-data=a` 共 22 行，仅这 2 行失败 → 非 tt-data 特有。
- 最接近假设：TTNet 对打包请求**复用了另一条请求/另一时刻的 security block**，或对 s=-1 路径用了不同的签名输入（如装饰后/归一化后的 URL）。属 capture/上游口径，不是公式缺项。
- **区分实验（可动态 hook，ABI 已核）**：
  1. `Interceptor.attach(base + 0x7944D2C)`，`onEnter` 读 `args[0].readCString(4096)`（URL，注意按精确长度读、用 `clean_prefix` 清洗）、`args[1].readCString(8192)`（extra 头块），`onLeave` 读返回头块（16384）；对命中 `service/3/device_sdk/stats_collect` / `service/2/app_log` 且 `x-tt-request-tag` 含 `s=-1` 的调用，逐条记录「当次 URL / 返回的 X-Gorgon」。
  2. 判据：若「当次返回帧」≠「线上帧」→ **块复用实锤**；若相等但 `MD5(当次 URL query)[:4]` ≠ 帧 slot1 → **签名输入 ≠ 线上 URL（归一化）实锤**；若相等且 slot1 也相等 → 说明抓包 wire 拼装错位（抓包侧回归）。
  3. 帧头静态对照：`x-tt-bypass-dp`/`x-ss-dp`（`0x2B370515` / `0x2B68A5CE`）与 s=-1 同时出现，可在 `0x12ECFB34` 头配置构造器上记一次「本请求的 TTNet 签名开关组合」，把异常帧与配置位映射起来。
  4. 若走离线复现：以 `--no-self-test` 生成候选帧穷举 `pad`/`nonce` 无关（PT20 固定），因此只需核对「反解 PT20 是否可能来自另一条已抓 URL 的 query MD5」——本数据集已做：**不存在**（参考表 736 个 query，无一命中）。

### 7.2 P1：flows 67 帧 slot1 不符（去重后 54 组；总 769 帧占 8.7%）

- 事实（`scripts/static_h_flow_case.py`、`static_h_flow_brute.py`、`static_h_reuse_probe.py`，产物 `binary_analysis/static_h_flow_case.txt` / `static_h_flow_brute.txt` / `static_h_reuse_probe.txt`）：
  - 不符帧的 slot1 稳定成组（同一 query → 同一 slot1，跨抓包文件的同一条请求一致；不同抓包会话中同 endpoint 可出现不同 slot1）；
  - 对 54 组做 300+ 种确定性变换（param 前缀/后缀/删单项/逆序/按 key、value 排序/去重/`;` 分隔/`+`→空格/percent decode-encode/path、authority、scheme 拼接等）→ **0/54 命中**；
  - 参考表（所有抓包 URL + 所有 flows query 的 MD5 前 4 字节，共 736 个）中**没有**任何 query 的 MD5 等于这些 slot1；
  - `x-tt-request-tag` 的 retry 位不区分：不符组 26 条 n=1 / 41 条 n=0（匹配组 317 n=1 / 345 n=0）。
- 最接近假设：这些 wire 流带的是**为另一条未上线的 URL（或签名后又被改写的 URL）算出的 security block**；与队友 `docs/static_g2_tiktok_xfer.md` 在 948 条上观察到的 77+16 例同类（该文归因 TTNet security-block 复用/URL 归一化）。
- **区分实验**：hook `0x7944D2C` 连续记录「每次调用 URL → 返回帧」，并与同一时段的 wire 流按 `t_req` 顺序对齐：
  - 若某调用返回帧 == 后面某条 wire 帧，而该调用 URL 的 query 与 wire URL 不同 → **签名后 URL 被改写**；
  - 若某 wire 帧的 gorgon 不出现在任何 hook 返回里（或 hook 调用数 < 请求数）→ **块复用/缓存**；
  - 另加抓包关联自检：在 `0x14C882B0`（x-ss-stub 注入）与 `0x12ECFDA0`（x-gorgon 头名写入）各埋一次记录，确认写入值 == 该请求线上值，排除 h2 流错位。

### 7.3 其他（低优先级，未系统做）

- `artifacts/flows_*.json` 中 `/api/byte/config/v5/` 等下发响应是否包含这些 4 字节常量：**未系统检索**（slot1 已被帧内 86/86 自洽解释，且服务端配置假设无法解释"逐帧等于本地 query MD5"）。
- `x-ss-stub` 后 28 字符的语义（与 Gorgon 无关）、nonce/pad 的 RNG 策略（不影响纯算，任意值均合法）。

## 8. 交付物清单（本次新增，未修改他人文件）

| 路径 | 说明 |
|---|---|
| `scripts/static_h_verify_gorgon.py` | **主交付**：自包含公式/逆解/两套数据自动对拍/CLI/证据输出（798 行） |
| `scripts/static_h_cli_check.py` | CLI 生成路径对拍（st_st1 无体行 9/9） |
| `docs/static_h_gorgon_slot1.md` | 本文件 |
| `binary_analysis/static_h_gorgon_evidence.json` | 证据包（formula / datasets 统计 / static_evidence / known_anomalies / summary） |
| `binary_analysis/static_h_verify_out.txt` | 自测输出（135/139 帧逐字节；ALL GOOD） |
| `binary_analysis/static_h_disasm_vmentry.txt` / `_vmdisp.txt` | VM 入口 / dispatcher 反汇编 |
| `binary_analysis/static_h_disasm_hdrmap.txt` | TTNet 35 头名/签名配置构造器反汇编 |
| `binary_analysis/static_h_disasm_ssstub_site.txt` | x-ss-stub 注入点反汇编 |
| `binary_analysis/static_h_strrefs.txt` | 全二进制 adrp→头名字符串引用扫描（3 命中） |
| `binary_analysis/static_h_anom_ce0.txt` / `static_h_reuse_probe.json` / `static_h_flow_case.txt` / `static_h_flow_brute.txt` | §7 异常取证 |
| `scripts/static_h_*.py`（辅助） | `slot1_probe`（初筛 PT20/slot1 分布）、`proof`（反解+分组）、`corr`（候选哈希对拍）、`bufsem`/`url_struct`（抓包缓冲区语义）、`body`（cc_md5 窗口）、`flows_check`（flows 全帧）、`strrefs`（静态引用）、`anom_ce0`（CE0 扰动）、`reuse_probe`/`flow_case`/`flow_brute`（异常簇） |

## 9. 边界与未逆清单（字段粒度）

- **有效条件**：抖音 41.0.0（rv:410017）；签名器走 MSSDK VM（`0x7944D2C`）路径；query 必须即线上原样串（不同编码/排序会得到另一个合法但不同的签名）。
- **失效表现**：App 升级若改 VER4（`01050a04`）或 VM 变换族 → 帧结构/密文变化，反解失败；若某端点改走"sign_path config"变体 → 对应流量归入 §7.2 异常簇。
- **未逆清单**：① VM 字节码内部实现（未做逐 handler 语义化；公式由动态对拍闭合）；② §7.1 两帧与 §7.2 67 帧的块来源（客户端复用/归一化，字段级未定位）；③ x-argus/x-ladon/x-helios/x-medusa 的生成（不在本交付范围，队友 `docs/feed_pure_protocol.md` 有配方）；④ `x-ss-stub` 后 28 字符、`pad`/`nonce` 的选取策略（不影响 Gorgon 纯算）。
