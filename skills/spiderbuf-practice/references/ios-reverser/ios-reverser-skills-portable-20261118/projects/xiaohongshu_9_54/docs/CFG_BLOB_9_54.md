# CFG 响应 data blob 消费与解密（task-19，小红书 iOS 9.54 / 9540813）

- 版本锚点：XHS iOS `CFBundleShortVersionString=9.54` / `CFBundleVersion=9540813` / bundle `com.xingin.discover`；主二进制 `projects/xiaohongshu_9_54/binary_analysis/discover.954.bin`（sha256 `d50f4fe6ac6d4f5b26e4bc686cfad124799d8ff3e22bb75e9424528083cf1f89`）。
- 端点：`POST https://as.rnote.com/api/v1/cfg/ios`（TI env / tihalo 端点之一，请求 `{"appid":"ECFAAF02","channel":"","did":"<uniform id>","ext":"1","kernel_os_version":"<os>","magic":<rand int>,"os":"ios","sdk_version":"2.2.42"}`）。
- 判定总表：**A 级闭合**（算法与 key 均静态定位 + 实解全量密文得合法 JSON + key 代码 xref 唯一 + 三窗口同密文）。

## 1. 密文特征

| 项 | 值 |
|---|---|
| 来源 | 响应 `{"result":0,"success":true,"data":"<b64>"}` 的 `data` 字段 |
| b64 长度 | 13,952 字符；标准字母表（含 `+` `/`，不含 `-` `_`；13952%4==0 故无 `=`） |
| raw 长度 | **10,464B**，16 字节对齐 |
| raw sha256 | `a01c2a32bf1ad82bba36f0b022fe4558645ea571797f7d1454ad09abdecd8793` |
| 熵 / 可打印率 | 7.98 / 0.376（密文特征） |
| 魔数 | 无 zlib/gzip/zstd/brotli/bplist 头 |
| 跨窗口一致性 | `probe5_1936`、`zero_1922`（`artifacts/*_asrnote_h2_R_sid1.txt`，b64 len 均 13952）与 `F_20261108_1414` 三窗口 raw sha256 **完全相同** → 同一份配置密文，静态固定 key 可解释（非每次会话协商） |

## 2. 算法与静态证据

**算法：`data` = standard base64 → AES-128-CBC(PKCS7) → UTF-8 美化 JSON（无压缩层）。**

| 项 | 值 | 证据 |
|---|---|---|
| AES key | `0c0bda827b5bc7c6d87988f52e5a2609`（16B） | `__RODATA` VA `0x1156b88e0`（紧邻 `"St31logic_error"`/`"St9exception"`） |
| AES IV | `d361a1f7dbb7465618fe38865a417c24`（16B） | VA `0x1156b88f0`（= key + 0x10，代码里 `add x3, x1, #0x10`） |
| key 代码 xref | **全二进制唯一 1 处**：`0x1035971d4`（函数 `0x103597194` 内） | vectorized adrp+add 扫描（66M 指令） |
| 解密实现链（A） | `0x103597194` = 解密包装（`NSString` → `UTF8String` → `std::string`）<br>`0x10358d854` = base64 decode（OLLVM 平坦化，表 `0x1147251e0`）<br>`0x10358fd44` = AES-CBC decrypt（平坦化 dispatcher 表 `0x114725600`；`x0=data, x1=key, w2=0x10, x3=iv, w4=0x10`）<br>`0x10358f50c` = PKCS7 unpad 校验（末字节 vs 长度，`memmove` 0x107d9bff0，失败返回 nil） | 逐指令反汇编 |
| 加密/解密对照 | 同目录另有 `0x10358f578` 加密（mua/d 链已用），本链为独立 decrypt 实现 | — |
| 静态 key 与 d 链 key 无关 | d/mua 用同 launch X25519 shared secret `ss[:16]/[16:]`；cfg 用本固定 key。Lead 已实测同 launch ss 解 cfg 失败（PKCS7 fail），此处解释该失败原因 | — |

## 3. 解密后明文结构（A 级，全量 10,454B）

- 明文 sha256 `cc034b1b1df7f5f2d55bfe83e02f68a0680316ac436e61682442d8683e78d698`，UTF-8 美化 JSON（2 空格缩进），可打印率 0.9687；明文副本 `artifacts/mua954/cfg_plain_10454.json`。
- 顶层键：`version`、`blocklist`、`tr`、`x97`、`vw`、`c8.c`、`c8.d`。

| 键 | 内容 | 语义判定 |
|---|---|---|
| `version` | `"14"` | 配置版本（A） |
| `blocklist` | `{}` | 空（A） |
| `tr` | `{"1":{"xiaohongshu.com/api/v1/cfg/ios":1000}}` | 疑似速率/刷新规则（B：字段名+数字 1000，未追消费点） |
| `x97` | `{"s":{"1":[14 项]}, "d":{"1":[130 项],"2":[55 项],"3":[7 项],"4":[10 项],"5":[5 项],"6":[1 项]}}` | **反越狱/反注入取证规则表**（A：条目全部为路径/端口/dylib/类选择器） |
| `vw` | 10 个 host → 路径数组 | 请求路径白名单（A 结构；B 用途） |
| `c8.c` | 172 字符 b64 → 128B | 待解（B）：疑似加密子块 |
| `c8.d` | 44 字符 b64 → 32B | 待解（B）：疑似 32B 密钥/摘要 |

### 3.1 x97 规则表（反越狱/反外挂/反注入取证）

- `s.1`（14 条可疑文件/目录）：`/Applications/Cydia.app`、`/usr/sbin/sshd`、`/etc/apt`、`/usr/libexec/sftp-server`、`/private/var/lib/apt/`、`/private/var/lib/cydia`、`/usr/sbin/frida-server`、`/usr/libexec/cydia/firmware.sh`、`/var/lib/cydia`、`/var/log/apt`、`/private/var/cache/apt/`、`/var/binpack`、`/usr/lib/libsubstitute.dylib`、`/Library/MobileSubstrate/MobileSubstrate.dylib`。
- `d.1`（130 条 dylib/plist/目录路径）：如 `/var/mobile/iGrimace`、`/var/mobile/Library/Preferences/org.ioshack.igrimace.adv.plist`、`/var/mobile/Library/Preferences/com.007gaiji.selapp.plist`、`/Library/MobileSubstrate/DynamicLibraries/{ALS,rstweak,AXJ,fakephonelib,IGG,AWZ,iGrimaceX9Tweak,igvx,R8}.plist` 等。
- `d.2`（55 个 dylib 名）：`hdfaker.dylib`、`quickdob.dylib`、`Unflod.dylib`、`SogouInputIPhone.dylib`、`MTTweak.dylib`、`iAcess.dylib` 等。
- `d.3`（7 个包/协议名）：`comsengledprotocolbtspeaker`、`comgpsmockgps`、`comcompanyaccessory`、`comqzbzsproqpro1810`、`commmpmmp`、`comlocaspritihw`、`comlogitechm100`。
- `d.4`（10 个端口）：`22, 4444, 6000, 6100, 8100, 10080, 10081, 18500, 18924, 27042` —— **与 `docs/DYNAMIC_CHAIN_9_54.md` §6 记录的 JFTD 自检端口集完全一致**（A 级交叉锚点）。
- `d.5`（5 组类/方法探针）：`{UIDevice,hwmodel,libobjc}`、`{NSBundle,executablePath,Foundation}`、`{NSBundle,bundleIdentifier,Foundation}`、`{NSFileManager,fileExistsAtPath,libobjc}`、`{NSString,isEqualToString,libobjc}`。
- `d.6`：`["HKSubstitutor"]`。

### 3.2 vw（host → 路径白名单）

`edith.xiaohongshu.com` 14 条（`/api/sns/v2/note/widgets`、`/api/sns/v1/note/video_finished`、`/api/sns/v1/note/get_thumbnail`、`/api/sns/v1/note/videofeed/exit`、`/api/sns/v1/note/video_played`、`/api/sns/v4/note/videofeed`、`/api/sns/v1/note/metrics_report`、`/api/sns/v1/note/metrics_report/sketch_report`、`/api/sns/v6/sketchfeed` 等）、`rec.xiaohongshu.com` 1（`/api/sns/v4/note/videofeed`）、`apm-fe.xiaohongshu.com` 1（`/api/data`）、`referee.xiaohongshu.com` 2（`/v1/stateReport`、`/v1/third/collect`）、`picasso-static`/`qimg`/`ci`/`live-mall`/`live-room`/`live-go` 均 `["*"]`。

## 4. 客户端消费链（A 级）

```
POST /api/v1/cfg/ios  (descriptor CFString 0x111b94560, engine 0x10359e310)
  → 续延 0x1035b2b40
      statusCode cmp #0xc8 (HTTP 200)
      → [NSString initWithData:encoding:4] → UTF8String → JSON 解析 (0x10359f100)
      → json["data"]  (key cstr @0x1162e8828; 校验 tag==3 string)
      → std::string(0x10325b3c4) → NSString(stringWithCString:encoding:)
      → 三个消费者：
         ├─ 0x1035d649c(data)
         ├─ 0x1035b2e2c(data)
         └─ 0x1035b3528()
      → now_ms → 全局 0x114f0e000+0xde0
```

| 消费者 | 行为 | 级别 |
|---|---|---|
| `0x1035d649c` | `0x103597194` 解密 → `0x1035e82e8` JSON 解析；若为 dict：`[[NSLock alloc] init]`+`lock`；**`[TIOptions sharedInstance] setRiskItem:(原始 data b64 字符串)`**；`setVw:(json["vw"])`；解锁 | A |
| `0x1035b2e2c` | 解密+JSON；用前缀常量 `"c8."`(0x111b94c00) 与 3 个 `__CFConstantString` 元素 `b/c/d`（对象 0x111b94640/660/680，+0x10 → 运行时 XOR 解码缓冲 0x114726471/473/475）拼键名 `c8.b/c8.c/c8.d`，取非空值建 dict，`copy` 存全局 `0x114f0e000+0xbe8`（锁 `0x114f0e000+0xdd8`）；随后读 `json["evd"]["sc"]`（version-14 中不存在 → nil） | A(链)/B(用途) |
| `0x1035b3528` | 异步应用：读全局 `0x114f0ebf0` copy → `dispatch_async` 全局队列 → 按 3 个解码键应用配置（解码器 0x1019fada4/fadec/fae34） | B |

补充证据（A）：
- 类 `0x1135a0458` = **`TIOptions`**（`binary_analysis/classes_9_54.txt`：`cls=0x113680ff8 size=160 mlist=0x11221da98`）。
- `riskItem` getter `0x107cc8808` 的 BL 调用者仅 3 处：`0x1035d59e4`、`0x1035d64d0`（本消费者内）、`0x1035e6888`；`setRiskItem:` 调用者 2 处：`0x1035d6540`、`0x1035e7bd4`（另一条 TIOptions 填充路径，`0x1035e7xxx` 区）。`setVw:` 调用者唯一 = `0x1035d6580`。
- `0x1035e6888` 读 `riskItem` 后写入局部槽（缺省常量 0x111bbb000+0xba0）→ 位于 `0x1035e6xxx` TI 证据组装区，**与 `__ti_collect__` 产 env 的链路相邻**（B 级推断：riskItem 供 TI 引擎做风险采集）。

## 5. 验证矩阵

| 验证 | 结果 |
|---|---|
| 全量解密 | F 窗 13,952 b64 → 10,464B → AES-128-CBC(key/iv) → PKCS7 末字节 0x0a 合法 → 10,454B JSON ✅ |
| 三窗口密文一致 | probe5_1936 / zero_1922 / F 窗 raw sha256 均 `a01c2a32…8793` ✅ |
| 两窗口解密一致 | probe5 / zero 全量解密后明文（含 pad 10,464B）sha256 相同（`98e878727555f8cf…`）✅（注：去 pad 后 10,454B 版本 `cc034b1b…78d698`） |
| key xref 唯一 | adrp+add 全扫描：key 常量仅 1 处代码引用 `0x1035971d4` ✅ |
| key/iv 位置 | `__RODATA` 文件字节可读（非运行期生成）✅ |
| 明文合法 JSON | `json.loads` 成功，顶层 7 键 ✅ |
| 排除 zlib/gzip | 解密即 JSON，无压缩层 ✅ |
| 排除 d 链 ss | 同 launch ss 解 cfg PKCS7 失败（Lead 实测）+ 本处固定 key 正解 ✅ |

## 6. 已排除假设

1. 不是 zlib/gzip/zstd/brotli/plist（解密后直接 JSON）。
2. 不是 d/mua 链的会话 X25519 shared secret（同 launch ss 失败；加密 key 为静态常量且 xref 唯一）。
3. 不是 RSA-2048 包裹（密文为 654 个 16B 块整块 AES-CBC，与 256B 段无结构关联）。
4. 不是 base64url（字母表含 `+` `/`，无 `-` `_`）。
5. 不是每次会话协商的 ephemeral 材料（三窗口密文逐字节相同）。
6. 不是 `generate_key`/S 链派生 key（均试过，PKCS7 全失败）。

## 7. 未解

1. `x97` 规则表 → TI env `x97`/`riskResult` 的消费路径（B：cfg→TIOptions.riskItem→`0x1035e6xxx` 证据组装区，待动态/静态续追）。
2. `c8.c`(128B)/`c8.d`(32B) 语义（B：疑似加密子块/32B 密钥或摘要；也可能是给其他版本用的键）。
3. `tr` 的 1000 语义（B：刷新/采样周期？）。
4. `evd`/`sc` 分支在 version-14 配置中不存在（可能是更高版本配置的开关）。
5. key 是否在服务端配置轮换时更换（静态 key 为 9.54 版本固定；服务端只能换密文不能换 key，除非升级 App）。

## 8. 复现

```bash
cd projects/xiaohongshu_9_54
python - <<'PY'
import base64, json
from Crypto.Cipher import AES
K=bytes.fromhex('0c0bda827b5bc7c6d87988f52e5a2609')
IV=bytes.fromhex('d361a1f7dbb7465618fe38865a417c24')
b64=open('artifacts/cfg_full/20261108_F/cfg_data_b64.txt').read().strip()
raw=base64.b64decode(b64)                       # 10464B
pt=AES.new(K,AES.MODE_CBC,IV).decrypt(raw)      # PKCS7
pt=pt[:-pt[-1]]                                 # 10454B JSON
print(json.loads(pt.decode())['version'])       # "14"
PY
```

## 9. 产物

| 文件 | 说明 |
|---|---|
| `artifacts/mua954/cfg_blob_analysis.json` | 机器可读分析（密文/算法/明文结构/消费链/排除/未解） |
| `artifacts/mua954/cfg_plain_10454.json` | 解密后明文（10,454B） |


## 10. x97 → TI env 消费链（task-21 追加，2026-11-08）

**判定：A 级（谱系到字段级）+ B 级（计数语义 / 服务端是否二次判定）。**

一句话：`cfg.x97` 规则表随 cfg 响应下发 → 解密后写入 `TIOptions.riskItem`（原始 b64 串）→ 客户端两个原生判定器读取 riskItem，按规则做本地采集与计数（`0x1035d5xxx` 产 s 组，`0x1035e6808` 产 d 组）→ 结果 JSON 写回 `TIOptions.riskResult` → 该 JSON 串作为 env JSON 的 **x97 字符串字段** → 随 mua 第二段（小 env）与 d（全量 TI env）上行到 as.rnote `register/profile/prb`。⇒ **本地采集 → 本地判定 → 上报**；服务端是否二次判定无静态/动态证据（B/未解）。

### 10.1 谱系表（字段 | 来源 | 生成/消费算法 | 生命周期 | 验证）

| 字段 | 来源 | 生成/消费 | 生命周期 | 验证（证据锚点） |
|---|---|---|---|---|
| cfg 响应 `data`（10,464B b64） | ③服务端下发 | base64→AES-128-CBC(静态 key/iv)→PKCS7→UTF-8 JSON | 每次 cfg 拉取 | §1–§3，A 级 |
| `TIOptions.riskItem` | ②本地属性（值=③原始 b64） | 消费者① `0x1035d649c`：`0x103597194` 解密校验 JSON 后 `setRiskItem:`（0x1035d6540），NSLock 保护 | per-launch 单例 | A：反汇编 + 唯一 BL 调用链 |
| `cfg JSON x97.s.1 / x97.d.1..d.6` | ③服务端下发规则表 | 静态规则（路径/包名/端口/类探针），d 组 130+55+7+10+5+1 条，s.1 14 条 | 随 cfg 版本（v14） | A：§3.1 明文逐条 |
| `TIOptions.riskResult`（s 组） | ②本地生成 | `0x1035d5904–0x1035d5ef8`：读 riskResult/riskItem→6 检查器（0x1035ce684/0x1035d2940/0x1035d2bbc/0x1035d34a4/0x1035d54f0/0x1035d5740）→5×`setValue:forKey:`(/s1../s5)→JSON→`setRiskResult:`(0x1035d5ebc) | per-launch（首次评估时） | A：`artifacts/oracle_d` F 窗 profile env |
| `TIOptions.riskResult`（d 组） | ②本地生成 | `0x1035e6808`：读 riskResult(copy)/riskItem→6 provider（0x1035e4ed8/0x1035e513c/0x1035e5438/0x1035e5848/0x1035e627c/0x1035e5e18）→`setValue:forKey:`(/d1../d4)→JSON→`setCVersion:`+`setRiskResult:` | per-launch（s 组之后） | A：同上 + 键串解码 |
| `env.x97`（字符串） | ②派生（= riskResult dict 的 JSON 串） | env 组装时以 `x97` 键写入（字符串化 JSON） | 每请求（env 内含 ms/时间戳） | A：A 窗 90 条 mua env + F 窗 4 条 + d 语料 3 条实值 |
| `TIOptions.vw` | ③服务端下发（json["vw"]） | 消费者① `setVw:`（0x1035d6580，唯一 BL）→业务侧白名单（vw getter 3 调用者 0x1073b0b1c/0x1073b0d10/0x1073b0d24） | per-launch | A：反汇编 + §3.2 |
| `c8.b/c8.c/c8.d` | ③服务端下发 | 消费者②取 3 键（运行时解码 "b"/"c"/"d" + "c8." 前缀），非空入字典→`copy` 存全局 `0x114f0e000+0xbe8` | per-launch | A：键解码；语义未解（§10.5） |
| `tr` | ③服务端下发 | 消费者②/③读取；`{"1":{"xiaohongshu.com/api/v1/cfg/ios":1000}}` | 随 cfg | B/未解（§10.5） |

### 10.2 VA 链（应答点 → 消费者 → 判定器 → env）

```
[cfg 请求] 引擎 0x10359e310(descriptor 0x111b94560)
   └─ 续延 0x1035b2b40: HTTP 200 → UTF8→JSON(0x10359f100) → json["data"](key @0x1162e8828) → NSString
        ├─ 消费者① 0x1035d649c: 0x103597194 解密→JSON；setRiskItem:(原始 b64) / setVw:(json["vw"])   [NSLock]
        ├─ 消费者② 0x1035b2e2c: 0x103597194 解密→NSJSONSerialization→c8.b/c8.c/c8.d→copy→全局 0x114f0e000+0xbe8 [os_unfair_lock 0x114f0e0dd8]；再读 json["evd"]["sc"]
        └─ 消费者③ 0x1035b3528: 读全局→dispatch_async 应用

[本地判定器 A：s 组] 0x1035d5904–0x1035d5ef8
   riskResult getter 0x107cc8810 → 0x1035e82e8(JSON dict)
   riskItem   getter 0x107cc8808 → 0x103597194(解密 cfg) → 0x1035e82e8
   6 检查器 → dict → 5×setValue:forKey: 键: 0x111b95080/a0/c0/e0/100
            → 运行时解码 0x11472d42c" s1"/42f"s2"/432"s3"/435"s4"/438"s5"
   → dataWithJSONObject:options:error:(0x107c9d358) → NSString → NSLock → setRiskResult:(0x1035d5ebc)

[本地判定器 B：d 组] 0x1035e6808
   riskResult(copy) / riskItem→0x103597194→cfg JSON → 6 provider
   → dict → setValue:forKey: 键 0x111b96640/660/680/6c0
            → 运行时解码 0x11472e53c"d1"/53f"d2"/542"d3"/547"d4"（d5/d6 键串 0x11472e54c/551 同区）
   → dict["version"?]→setCVersion:(0x107ccd7a8) → dataWithJSONObject → NSString
   → NSLock → riskResult getter(0x107cc8810) → setRiskResult:(0x1035d5ebc) → unlock

[env 组装] env JSON 内 x97 = riskResult dict 的字符串化 JSON（A/F 窗实测）
   → mua 第二段（zlib6+AES-128-CBC(ss[:16],ss[16:])+urlsafe b64） / d（同 key 同算法，urlsafe b64）
   → as.rnote register/profile/prb 上行
```

- 键解码器：`0x101a004ac..0x101a00714`（风险结果键）、`0x101a01914..0x101a01cfc`（JFTD 键）是惰性 XOR 解密 thunk（dispatch_once 风格），把 `0x11472d4xx/0x11472e5xx` 的加密字节解成上述字符串；这也解释了 `classes_9_54.txt`/strings 里没有 `c8.b`、`d1` 明文。
- JFTD 采集侧（d 组来源）：CFConstantString 探针表（0x111b95200 起，18 条：`/private/var/containers/.../lsd.iconscache/.com.apple.mobile_container_manager.metadata.plist`、`/private/var/containers/Data/System/com.apple.geod/...metadata.plist`、`//private/var(/mobile(/Library))`、`.../Caches/com.apple.itunesstored/url-resolution.plist`、`.../GeoServices/Resources/altitude-551.xml`、`autonavi-1@2x.png`、`tomtom-autonavi-mask-4@2x/3x.png`、`SFShields*-Bold-1.otf`、`LocalizationStyleAttributes-5.plist` 等）+ hook 键串 `open/stat/opcode/fname/saddr/addr` 与 `"%d|"/"%ld|"` 计数拼接 → d 组数值（如 `d1="121|122"`）。

### 10.3 字段级时序证据（同一 launch 内 x97 演进，A 级）

| 窗口/载体 | 请求 | env 大小 / 键数 | x97 实值 |
|---|---|---|---|
| F 窗 mua env | cfg | 652B / 33 | s1..s5、d1..d5 全空串（10 键） |
| F 窗 mua env | register | 652B / 33 | 全空 |
| F 窗 mua env | profile | 786B / 34 | `s1="0|0|0|0|0", s2="1|0", s3="0|0", s4="0|0|0|0", s5="0|0"`；d 组空 |
| F 窗 mua env | prb | 806B / 34 | s 组同上 + **`d1="121|122"`** + 出现 `d6` 键（空）→ 全量 11 键 |
| A 窗 mua env | 90 条（pre-login） | 293B / 13 | 全空（10 键，无 d6） |
| F 窗 d env | register | 849B / 29 | 无 `x97` 键（null） |
| F 窗 d env | profile | 10,103B / 100 | s 组 + `d1="121|122"` + `d6=""`（全量 11 键） |
| A 窗 d env | profile | 9,545B / 87 | s 组 + `d1="121|122"`（10 键，无 d6） |

⇒ 采集/判定发生在启动后早期（profile 前完成 s 组，prb 前完成 d 组）；env.x97 是 riskResult 的字符串化拷贝；同一请求的 mua 小 env 与 d 全量 env 取值可不同步（F 窗 profile：mua env 仅 s 组、d env 已含 d 组）——说明 d env 在稍后时刻重新组装。

### 10.4 本地判定 vs 服务端判定

- cfg 只提供**规则表**（③下发）；**命中判定全部在客户端原生代码**完成（6+6 个 checker/provider，A 级反汇编），结果以整数计数串写回单例并经 env 上行。
- ⇒ 性质：**local collect → local evaluate → report**（A 级：native 判定逻辑 + env 实测字段对应）。
- 服务端是否二次判定：**无证据**（B/未解）；env.x97 确实到达服务端（随 mua 段/d 上行，A 级），但服务端使用方式未观测。
- 交叉证据（task-21 要求③）：`cfg.x97.d.4` = 10 端口 `[22, 4444, 6000, 6100, 8100, 10080, 10081, 18500, 18924, 27042]`，与 `docs/DYNAMIC_CHAIN_9_54.md` §6 的 JFTD 自检端口集**逐项一致**；x97 同时含 frida-server/libsubstitute/MobileSubstrate/Cydia 路径、`HKSubstitutor`、类/selector 探针 → 反越狱/反注入检测面在本链上闭合。

### 10.5 未解（字段级）

1. `s1..s5` 与 `cfg.x97.s.1`（配置只有 1 组）的精确映射：结果 5 键、规则 1 组 → 疑 s1..s5 = 5 类独立检查（进程/文件/dylib/端口/类方法），s.1 只是其中之一；未逐一分配。
2. `"|"` 连接计数的语义：每键 N 个计数（s1=5、s2=2、s3=2、s4=4、s5=2、d1=2…），与 JFTD hook（open/stat 等）类别的对应未闭合。
3. `d5/d6` 生成 provider 未逐一确认（键串存在；d6 在 prb env 出现，空值）。
4. `c8.b/c8.c/c8.d` 语义未解：c8.c=128B、c8.d=32B，存全局 `0x114f0e000+0xbe8` 后下游读取点未定位。
5. `tr` = `{"1":{"xiaohongshu.com/api/v1/cfg/ios":1000}}` 语义未定（疑 cfg 拉取间隔/阈值，B）。
6. env 中 x97 字符串的**写入点**未在静态中唯一定位（env builder `0x1035b4404` 只是 NSDictionary→JSON 转换器；实际可能由 TI 引擎/Lua `__ti_collect__` 组装），但 A/F 窗实值已证明字段内容 = riskResult。
7. `riskResult` 两写者的合并顺序：实测同 launch 先 s 组后 d 组（profile→prb），d 写入后 s 保留 → 语义为“读旧 dict + 更新键再序列化”；逐指令合并逻辑未完全展开。

### 10.6 复现（只读 oracle/artifacts，不连设备）

```bash
cd projects/xiaohongshu_9_54
python - <<'PY'
import json, sys; sys.path.insert(0,'.')
from pure import mua as MU, d as D
# F 窗 mua env
SS=bytes.fromhex('625f5c9249e95855c864cb44c23f4fe82eb03e47e73b12b306bd2d48bb5cab4d')
evs=json.loads(open('artifacts/oracle_d/F_20261108_1414/asrnote_events.jsonl',encoding='utf-8').read().splitlines()[0])
for e in evs:
    mf=e.get('mua')
    if not mf: continue
    env=MU.decrypt_env_blob(SS, MU.decode_mua(mf)['blob'])
    print(e['url'][-24:], len(env), json.loads(env).get('x97'))
# d env
for r in map(json.loads, open('oracle/d_corpus.jsonl',encoding='utf-8')):
    env=D.decrypt_d(bytes.fromhex(r['ss_hex']), r['d_b64'])
    print(r['endpoint'], len(env), json.loads(env).get('x97'))
PY
```

## 11. c8.b / c8.c / c8.d、tr、evd-sc 语义判定（task-26，2026-11-09）

### 11.0 结论总表（逐字段判级）

| 字段 | 判级 | 结论 | 关键证据 |
|---|---|---|---|
| `c8.c` | **A（闭合）** | `b64(128B)` → AES-128-CBC(`key=c8.d[0:16]`, `iv=c8.d[16:32]`, PKCS7) → 明文 **118B = 一条 HTTPS URL**（`.enc` 加密材料下载地址，含服务端预签名 `sign=`/`t=`） | 本地复算 + 明文 URL 在三个运行窗口的签名 GET 事件中逐字节命中（§11.2） |
| `c8.d` | **A（闭合）** | `b64(32B)` = `key(16)‖iv(16)`，即 c8.c 的对称钥/IV；**不参与** d/mua/cfg 任何加密链 | 唯一用途见 §11.2；AES 调用点全集仍为 5 处（§11.4） |
| `c8.b` | 未解（字段可选） | v14 cfg 无 `c8.b`；消费者按 `["b","c","d"]` 循环容错，存在时即同族"加密 URL 描述符" | 消费者②反汇编 0x1035b2e2c（elem 数组 3 项 + 顶层/子字典双路 fallback） |
| `tr` | **未解** | 结构 `{"1": {"xiaohongshu.com/api/v1/cfg/ios": 1000}}` = 版本组"1" → `host/path` → 数值；静态**未找到** cfg JSON `tr` 的读取点（对照 c8/evd/vw 都有明确 CFString 键与读取点） | 全库 "tr" cstring 4 处、len=2 CFString 仅 0x111b59c20，唯一代码引用 0x101fe4588 属静态 NSDictionary 字面量（非 cfg 解析）（§11.5） |
| `evd.sc` | **A（解析闭合）/ fallback B** | 消费者② `json["evd"]["sc"]` → 取 `b/c/d` → `whitespaceAndNewlineCharacterSet` + `stringByTrimmingCharactersInSet:` **只做 trim** → 存全局 `0x114f0e000+0xbf0`；v14 无 `evd` → 空 dict → 消费者③三值为 nil → Lua 桥空参静默 no-op | 反汇编 0x1035b3120–0x1035b3350（§11.6） |

### 11.1 c8 的生成（客户端侧，A 级）

消费者② `0x1035b2e2c`（cfg 响应 `data` 解密后的 JSON 处理）：
1. `bl 0x103597194` 解密 cfg → NSString → NSString→NSData→`NSJSONSerialization`→ root dict。
2. `root["c8"]`（CFString **0x111b94be0 = "c8"**，cstr 0x115cf57d9）→ 子字典；元素数组 `["b","c","d"]`（CFConstantString 0x111b94640/0x111b94660/0x111b94680，len=1，指向运行时缓冲 0x114726471/473/475，由 XOR 解码 thunk `0x1019fada4/0x1019fadec/0x1019fae34` 分别写出 `'b'/'c'/'d'`）。
3. 对每个 elem：先拼 `"c8." + elem`（前缀 CFString **0x111b94c00 = "c8."**，cstr 0x115cf57dc），用辅助 `0x1035b7e94` 从 **root 顶层**取 `c8.b/c8.c/c8.d`；取不到则 fallback 从 `root["c8"]` 子字典取 elem。取到（NSString 且非空）就 `setObject:forKeyedSubscript:` 存进 `[[NSMutableDictionary alloc]initWithCapacity:3]`。
4. `copy` 后写入全局 **`0x114f0e000+0xbe8`**（唯一写点 0x1035b30c4/0x1035b30c8，`os_unfair_lock 0x114f0e000+0xdd8`）。
5. 同一函数随后处理 `evd.sc`（§11.6），末尾 `bl 0x1035b3528`（消费者③）并写 `now_ms` 到 `0x114f0e000+0xde0`。

⇒ 语义：`c8` = **加密下载描述符**（c8.c 密文 URL + c8.d 钥/IV），由 cfg 服务端下发；v14 只给 c 与 d，b 缺省。

### 11.2 c8.c 解密关系与运行时实证（A 级，本任务核心新证据）

实测字节（来自 `artifacts/mua954/cfg_plain_10454.json`，只读）：

- `c8.c`（172 字符 b64 → **128B**）hex：
  `09cb09c763069341dd2dbf53b2dbfbac5db343838a72a90ebbc027201fb23fa1c1d62303a72f58483e8fabea08ddc937560c1b1888e52a885edeb413f73c00feafb819c22ae224c1e6f9f384964f62ddcc52dd8112c17751ae64f2d7a4c5511514d802accfb75477136b959cb8147143376cd1f94c4c4616f062169a21542d34`
  熵 6.619、可打印率 0.344、16B 对齐。
- `c8.d`（44 字符 b64 → **32B**）hex：
  `64961764d770281a1a0397c8b9112c11eb5e36b3df0b2cf46d72e7865cde4ea4`
  熵 4.750、可打印率 0.375。
- 解密（`AES-128-CBC, key=c8.d[0:16]=64961764d770281a1a0397c8b9112c11, iv=c8.d[16:32]=eb5e36b3df0b2cf46d72e7865cde4ea4`，去 PKCS7，pad=0x0a 合法）→ 明文 **118B**：

```
https://cgljdhvyzxm.xhscdn.com/c/99174202b39e2aee6d746e980afa0dd3.enc?sign=8f57beb9cc3aa5ab3b0324afe189e29a&t=6e2c0f07
```

- **运行时三重命中（A 级）**：同一 URL（含 `sign=8f57beb9cc3aa5ab3b0324afe189e29a&t=6e2c0f07`）出现在
  - `artifacts/probe5_events.jsonl`：`{"tag":"sign","method":"GET","url":"https://cgljdhvyzxm.xhscdn.com/c/99174202b39e2aee6d746e980afa0dd3.enc?sign=…&t=…","headers":{x-mini-sig/x-mini-mua/…}}`；
  - `artifacts/probe6_probe_records.jsonl`：S5 HMAC msg = `GET./c/99174202b39e2aee6d746e980afa0dd3.enc.sign=8f57…&t=6e2c0f07.<sha256(empty)>.mua_jwt`（即该 GET 走同一套 mua/nsig 签名）；
  - `artifacts/spawn1_key.txt`：`GET https://cgljdhvyzxm.xhscdn.com/c/99174202b39e2aee6d746e980afa0dd3.enc?sign=…` 并带 `x-mini-sig/x-mini-mua/x-mini-nsig/x-mini-gid/x-mini-s1`。
- ⇒ **c8.c 不是随机材料或 key，而是"服务端预签名的材料下载 URL 的密文"**；客户端解出 URL 后带签名头 GET `.enc` 载荷（材料侧后续解密未覆盖，见 §11.9）。
- 注：`sign=`/`t=` 是服务端在 URL 内预置的签名参数，客户端不重算（本地重算 SSE 不成立）；因此该 URL 属于"服务端下发材料"（③透传）与本地密文（①）的混合形态：**密文结构本地可纯算解出，URL 内容由服务端定**。

### 11.3 c8 的下游消费（VA 级）

1. **存储**：`0x114f0e000+0xbe8` = NSDictionary{"b","c","d"}（值 = cfg 原始 b64 字符串），锁 `+0xdd8`。
2. **消费者 A**（消费者③/异步）：`0x1035b3528` 读的是 **0xbf0（evd.sc）**，不是 c8（见 §11.6）。
3. **消费者 B**（请求/载荷组装路径，大函数 ~0x1035ab2c0 起，栈 0x4000+）：
   - `0x1035ab318`：`os_unfair_lock_lock(0x114f0e000+0xdd8)` → 经 `[0x114728000+0x100]+(-0x69f0|0xf102<<16)` 取全局、`copy` → `unlock`；nil 时用默认对象 `0x111f2b000+0xca0`。
   - `0x1035ab384/0x1035ab3bc/0x1035ab3f0`：`0x1035b7e94(dict, CFString 0x111b94640/660/680)` 依次取 `"b"/"c"/"d"`。
   - 读全局 `0x114727e40`（同混淆偏移）与 `now_ms`（`0x1035dc9fc`）。
   - `0x1035ab474`：`x0=全局值, x1=now_ms, x2=c_utf8, x3=d_utf8, x4=b_utf8` → **`bl 0x1035ec280`**（sret std::string 到 sp+0x820）。
   - 结果 std::string 经 SSO 判定后交 `0x10359f100`（nlohmann JSON 解析）→ 平坦化派发（按 JSON 值类型分支）。
4. **0x1035ec280 内部（A/B 级）**：创建 `NSMutableDictionary`；通过 closure **`0x1035ec73c`** 执行 Lua：从 `LUA_REGISTRYINDEX` 取函数、压入 4 参 `(now_ms:int, c8.c, c8.d, c8.b)`、`lua_pcall(L,4,2,0,0)`；返回的 table/JSON 合并进 dict；再把结果包成 `{"x1": <number>}`（key CFString **0x111b969c0 = "x1"**）→ `dataWithJSONObject:options:error:` → 序列化为 JSON 字符串返回。
   ⇒ c8 的 b/c/d 最终进入**内嵌 Lua TI 证据引擎**（该引擎暴露 `crypt(){aes,aes_decrypt,base64_encode,base64_decode,rsa_make_key,generate_key,md5,hex_encode}` 与 `hybrid(){requestHttp,unix_million,inChina}` 两张表，见 §2.2b）——Lua 侧用 `base64_decode(c8.c)+aes_decrypt(key=c8.d[0:16],iv=c8.d[16:32])` 即可解出 URL 并 `requestHttp` 下载，与 §11.2 观测完全吻合；Lua 字节码内部具体调用顺序为 **B 级**（自定义字节码未反编译）。
5. **另有一条"业务侧白名单"支路**：`vw` getter（0x107cc8800）在业务代码 0x1073b0b1c/0x1073b0d10/0x1073b0d24 被消费（§10.4 已记），与 c8 无关。

### 11.4 与已交付纯算链的交叉验证（Lead 关注项）

- **AES 调用点全集仍为 5 处**：`0x1035caa68`（mua 第二段 `0x1035ca664` 内）、`0x1035cc850`/`0x1035ccce4`（env blob 缓存族 `0x1035cc6fc`）、`0x1035ca3f8`（body builder `0x10359cc74` 内 d）、`0x1035ee490`（Lua `aes` 绑定）。**没有任何 AES 站点以 c8.d 为 key**（c8.d 缓冲无 adrp+add xref；5 站点 key 分别为 ss@0x114726747 × 3、ss × 1、Lua 参数）。
- c8.d 只用于解 c8.c（§11.2）；不参与 mua（ss 派生）、d（ss）、cfg（静态 key 0x1156b88e0）任一链路；也不进入 sign core（0x1035b9f8c）的 key 派生。
- ⇒ **结论：c8 不参与已交付 pure 模块（mua/d/vd）的任何密钥派生，pure/ 无需改动**（A 级）；新增的仅是一条"Lua 侧材料下载"支路（B 级）。
- 安全侧注记：由于 cfg 本身用静态 key 可解（§1–§3），c8.c/c8.d 可离线获得，因此该 `.enc` URL 也可离线还原（本次已做到）；`.enc` 载荷内容未解（未连网、非本任务范围）。

### 11.5 tr 语义（未解，附检索证据）

- 明文值：`tr = {"1": {"xiaohongshu.com/api/v1/cfg/ios": 1000}}`（外层键"1"、内层键 = 本 cfg 端点 host+path、值 1000）。
- 静态检索（A 级检索，结论为"未找到消费者"）：
  - 全库 `"tr\0"` cstring 仅 4 处：0x110f93ea8 / 0x110ff0e28 / 0x1111ade84 / 0x115bbf905；其中只有 0x115bbf905 被 CFString 对象引用（len=2，对象 0x111b59c20）。
  - 该 CFString 的**唯一代码引用**在 `0x101fe4588`——一串 `adrp/add` 后接 `stp` 的**静态 NSDictionary 字面量构造**（键集为另一业务结构，非 cfg JSON 解析上下文）。
  - 对照：cfg 明文里的其它键都有明确 CFString 与读取点——`c8`=0x111b94be0、`c8.`=0x111b94c00、`evd`=0x111b94c20、`sc`=0x111c17f80、`vw`=0x111b95140，且分别被 0x1035b2e2c / 0x1035d649c 等引用；**未找到 `json["tr"]` 形态的读取点**。
- B 级假设（不作结论）：`tr` 可能服务于其它组件（如 Cronet 网络层限速/刷新策略）或由 Lua/`.enc` 下载材料消费，值 1000 疑为"路径级刷新间隔/限流阈值"（单位未定）；v14 客户端主二进制里无静态消费点。
- 区分实验（只读、离线优先）：① 动态 hook `objectForKeyedSubscript:` 的出参 dict（cfg root）并过滤 "tr"；② hook Cronet 限速/重试/刷新配置读取点，比对 1000；③ 换更高版本 cfg 观察 tr 结构演变；④ 反编译 `.enc` 载荷/`__ti_evidence__` 自定义字节码，检索 tr 字面量。

### 11.6 evd.sc 解析与 v14 fallback（解析 A / fallback 结论 B）

- 消费者②（A 级）：
  - `json["evd"]`（CFString **0x111b94c20 = "evd"**）→ 校验 NSDictionary；
  - `["sc"]`（CFString **0x111c17f80 = "sc"**）→ sc 字典；
  - 对 elem ∈ {b,c,d}：`v = 0x1035b7e94(sc, elem)`；`charset = [NSCharacterSet whitespaceAndNewlineCharacterSet]`（0x107cedfc0）；`trimmed = [v stringByTrimmingCharactersInSet:charset]`（0x107ce4e10）；非空则 `setObject:forKeyedSubscript:` 进新 NSMutableDictionary → `copy` → 全局 **`0x114f0e000+0xbf0`**（唯一写点 0x1035b3338/0x1035b333c，锁 `+0xddc`）。
  - ⇒ `evd.sc` = "带空白/换行的配置字符串"，客户端只做 **trim**，不做解码/解密。
- 消费者③（A 级）：`0x1035b3528`：
  - 门控 `bl 0x10359a7bc(CFString 0x111b94160)`，返回 0 直接 return；
  - `lock 0xddc` → `copy 0xbf0` → unlock（nil → 默认对象 `0x111f2b000+0xca0`）；
  - 取 b/c/d → `dispatch_get_global_queue(QOS=-2,0)` + `dispatch_async`（block invoke `0x1035cbb3c`，descriptor 0x111b1b700，附 8B 常量/指针 `0x115b95000+0xc88`）；
  - **block 0x1035cbb3c**：取 block 捕获的 3 个 NSString → `UTF8String` → `bl 0x1035ecdc8(b_utf8, c_utf8, d_utf8)`。
- Lua 桥 **0x1035ecdc8（A 级）**：全局 `lua_State` = `0x11472e000+0xc00`、状态 int `+0xc08`，互斥原语（`0x114f0f000+0x1e0` ldarb once + `0x11472e000+0xc10`）。
  - 已有 state：closure **`0x1035ed010`** = `LUA_REGISTRYINDEX` 取函数 → push 3 个字符串 → `lua_pcall(L,3,0,0,0)`；
  - 无 state：`0x1035f2dd8()` 建 state → closure **`0x1035ed0d4`**：`settop(0)` → `0x1035f889c`(openlibs) → `0x1035ed374`(模块初始化) → `luaL_loadbuffer(L, 0x1156b94b1, len=0x47a, chunkname="__ti_evidence__")` —— 0x1156b94b1 是 **1146B 自定义字节码**（非标准 "\x1bLua" 头，与 token-gen 同族的 XVM/VM 编码）。
- **v14 fallback 结论（B）**：v14 无 `evd` 键 → 消费者②把**空 dict** 写入 0xbf0 → 消费者③三值取不到（nil）→ block 捕获 nil → `0x1035ecdc8` 判空/无 state 分支直接返回。即 **fallback = 静默跳过，不报错、不建 Lua state、不落盘**；下次 cfg 下发带 evd 时才装载 `__ti_evidence__`。
- 与 c8 的关系：两者都汇入同一内嵌 Lua 引擎，但入口不同（c8→0x1035ec280/registry 函数 4 参 2 返回；evd.sc→0x1035ecdc8/registry 函数 3 参 0 返回）。

### 11.7 复现（只读 oracle/artifacts，不连设备）

```bash
cd projects/xiaohongshu_9_54
python - <<'PY'
import json, base64
from Crypto.Cipher import AES
p=json.load(open('artifacts/mua954/cfg_plain_10454.json',encoding='utf-8'))
def b64d(s):
    s=s.strip(); m=len(s)%4
    return base64.b64decode(s+'='*(-m%4))
c,d=b64d(p['c8.c']), b64d(p['c8.d'])
pt=AES.new(d[:16],AES.MODE_CBC,d[16:]).decrypt(c); pad=pt[-1]
print(len(c),len(d),'pad',pad,'url=',pt[:-pad].decode())
# 运行时逐字节命中（A 级）
PY
grep -h '8f57beb9cc3aa5ab3b0324afe189e29a' artifacts/probe5_events.jsonl artifacts/probe6_probe_records.jsonl | head -2
```

### 11.8 未解清单（task-26 视角）

1. `tr` 的客户端消费点未定位（§11.5）；1000 的单位/语义未定。
2. `.enc` 载荷内容与解密方式未解（需网络/离线样本，不属本任务范围）。
3. Lua 自定义字节码（`__ti_evidence__` 1146B）内部逻辑未反编译 → c8/evd.sc 在 Lua 内的具体调用顺序为 B 级。
4. `c8.b` 的历史版本语义（v14 无该键）。
5. 0x1035ec280 结果 `{"x1": <number>}` 中 x1 的业务含义（与 env.x1 版本号同名但语义不同，待核）。

---

写入时间：2026-11-08（Asia/Shanghai）· task-19 · 分析者 mua954
