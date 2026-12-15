# mtgsig v2 实测样本（UUTIX 冷启动）

> 来源：`capture/coldstart_20261028_205724`，`POST https://fe_perf_crash.dreport.meituan.net/perf/crash`（status 200）。
> 该请求是上一轮 watchdog 崩溃的上报，body 38,031 B（gzip 后传输），`content-length` 为该值。

## 1. 请求头原文

```json
mtgsig: {
  "a0": "3.0",
  "a1": "463a0fba-0102-4738-a30c-f05c5665d78e",
  "a2": "8883743caf824e0cdc67b7f36a72ab4b",
  "a3": 25,
  "a4": 1793192244,
  "a5": "5LLTPJvSo4038IaO+twsdUBPRVmE/hvR27FeVjQPWLWgIfGIX01ZfHJ/dbV5Sd5rz1XWNbjCqDk28uosyVk2U7OhRA9qzBndfay/rKaBkOYFHv91QoJjZTTIYKvczNEMPbmhLkepFUd1tQyIXHGagv/jn3gMo9FuJoMs+dqejSR1ZpRm+scvhBXQ94EN2g/t4r08xW5W6+2LlhWj0gtmSL1//G3BltztDEsg37NiMmkzTpNEYAt9qqOfOPQEdGb6YaRsTK6138lOjvsXfYp70h5PEJGXjl3avMYv/wjJ9rJkwkjL92IL1W05",
  "a6": 0,
  "a7": "p2Pa7N6RpYCDLLeIIZne/KVo3++9SVd1FXsQ9ma6lJ45ZmfljQ3VWbtYWkFa/uUrXD/mS0vFVNa0MAowZgeP+UVxnaWs8cW578C1kkFrhco=",
  "a8": "dad795e27fb92633fa6cbd0d90e3123f5ff62c397f378b572b8c8572",
  "a9": "d308ffdbhGHn+EEYCSl+0/DQeY2ieyGCp1JvIPCc510wR0MMW9Yy00g8yO20zoH7GNUmA2a8",
  "a10": "5,143,1.1.6",
  "x0": 2
}
```

同请求其他头：`content-type: application/json`、`content-encoding: gzip`、
`user-agent: UUTIX/164 CFNetwork/1335.0.3.4 Darwin/21.6.0`、`accept-language: zh-CN,zh-Hans;q=0.9`。

## 2. 字段形态（仅观测，未验证算法）

| 字段 | 形态 | 备注 |
|---|---|---|
| `a0` | `"3.0"` | 版本 |
| `a1` | UUID v4 形态 | 与 `deviceInfo.signature`、sessionId 均不同 |
| `a2` | 32 hex | 疑似摘要；已排除 = md5(任一单字段/任意 2–3 字段拼接) |
| `a3` | 25 | 整数；含义未解（可能是长度/版本/场景号） |
| `a4` | 10 位秒级时间戳 `1793192244` | 与该请求 body 的 `uploadTime` 同日同时段 |
| `a5` | 312 个 base64 字符 → 234 B | 疑似主签名/密文；已知 8 把 key × 5 种模式未解开 |
| `a6` | 0 | — |
| `a7` | 108 个 base64 字符 → **80 原始字节** | **已闭合**：`XID(a8, a4)`，见 §2.1 |
| `a8` | **56 hex（28 B）** | 设备级常量；同时出现在 a7 的明文里（`mtgsig_probe.py` 验证一致） |
| `a9` | 72 个 base64 字符 → **54 B** | 疑似自定义编码/密文；未解 |
| `a10` | `"5,143,1.1.6"` | 疑似版本三元组 |
| `x0` | 2 | 场景/类型 |


### 2.1 `a7` 已闭合（逐字节）

用 XID 的同一把 key/IV 解 `a7`（80 B = 5 个 AES 块），明文恰为：

```
"1" + a8(56 hex) + "1" + "%08X" % a4      # 66 B，PKCS7 补 14 个 0x0e → 80 B
```

实测：`1 dad795e27fb9…b8c8572 1 6AE1F134`（`a4 = 1793192244 = 0x6AE1F134`）。
所以 `a7 = base64(AES‑128‑CBC(meituan1sankuai0, 0102030405060708, PKCS7(pt)))`，
与独立抓到的 XID 完全同一算法（`scripts/xid_pure.py`）。

**推翻"core+MAC"旧解读**：XID/a7 的「前 48B 相同、后 32B 不同」不是 48B core + 32B MAC。
80 B 是 5 个 AES 块：明文前 45 字节只有 a8、没有时间戳，所以前 3 块恒定；
时间戳落在第 4 块，只有尾部两块随请求变化。**本 build 全链没有 MAC**，
这也解释了"全量抓包无 CCHmac"——本来就不存在。

推论：`a8` 无需 hook，从任意一条 mtgsig 就能离线取回；`a7` 由 `(a8, a4)` 完全决定。
复跑：`python projects/uutix/scripts/mtgsig_probe.py`
（输出 `artifacts/mtgsig_offline_probe.json`，并已挂进 `selfcheck.py`）。

## 3. 同请求 body 的关键字段（旁证）

```json
{"option":"","uploadTime":"2026-10-28 05:57:24","category":"fe_perf_crash",
 "crashTime":"1969-12-31 16:00:00.0","stateDuration":"0","platform":"iOS","log":"…"}
```

`log` 内含被 watchdog 杀死那次的崩溃报告，其中：

```
CrashReporter Key:   357deb08d47187fcf908108a4bdd9464d9bddbde
Hardware Model:      iPhone9,4
Process:         UUTIX [57131]
```

`357deb08d47187fcf908108a4bdd9464d9bddbde` 与我们在 CommonCrypto 侧抓到的
`sha1(idfv 32B ‖ "iPhone9,4" ‖ "D111AP" ‖ "arm64" ‖ "com.maoyan.uutix")` **完全一致**
→ 该 SHA1 同时作为 SAKGuard 设备指纹与 CrashReporter Key 使用（已验证）。

`uploadTime 2026-10-28 05:57:24` 为设备本地时区（US/Pacific），与 `a4=1793192244` 对应同一时刻。

## 4. 本轮未解

- `a5`(234 B) / `a9`(54 B) 的生成算法与密钥来源（a7/a8 已闭合，不再是缺口）。
- `a2` 是否等于某次 CC_MD5/CCHmac 输出：已排除单字段与 2–3 字段拼接的裸 md5；
  未排除"带盐/带 body 摘要"的形态。**mtgsig 样本仅 1 条**，多输入对拍仍需新样本。
- `a3/a6/x0/a10` 的语义。
- 该头只在 **crash 上报**出现；注册与业务网关（app.uutix.com）均未带 mtgsig，
  因此"mtgsig 是否为所有请求必需"不能由本轮样本推断。
- siua 本轮**未**作为请求头出现；horn 响应里下发的是 `sakguard_dynamic_siua_keys`（加密的动态配置）。

## 5. 复现

```bash
.venv/Scripts/python.exe projects/uutix/scripts/parse_flows.py projects/uutix/capture/coldstart_20261028_205724
# flows_full.json 中检索 authority=fe_perf_crash.dreport.meituan.net
```
