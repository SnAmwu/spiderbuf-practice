# 内存取证：三头值在进程内存中的分布（round 36, np109）

## 方法
probe109：SSL 三头写入时，对全部 `rw-` 内存（约 918MB）扫描 gorgon/helios/medusa 的 ASCII 串，dump 命中点 ±0x80 上下文。

## 关键命中
### 1) 请求上下文 buffer（0x2832be740）
```
"Luna 21.3.0 rv:100213010 (iPhone; iOS 16.7.15; zh_CN) Cronet"
"ErcKLjqTFH/19UuVgCOeJfxdepwiynCiuaahrforbp2SdyNb"   ← 48-char b64（=helios 长度 36B）
"840440440000ecb6e2b72802c81b653d4c8c9f292bfe8fb7bbe1"   ← x-gorgon
"n9tsfYetZfrpld6f0Yh/0reZNDhBL2ZeZUVX6KSer43XOVnl"     ← x-helios
随后是 AppLog event_v3 字符串（local_time_ms / is_feeling_playing 等）
```
→ UA / 48b64 token / gorgon / helios 相邻存放，疑似 **签名上下文结构**；48-char b64 "ErcKLjqT…" 可能是上一请求 helios 或签名种子。

### 2) AppLog 事件 buffer（0x283222100）
`metric_name`、`detail_config_picker_white_list`、`https://ma.zijieapi.com/microapp/security/meta`、`https://ma.zijieapi.com/api/apps/user/uid` … 其中含 gorgon 串 → 三头也会进 telemetry（不可作为生成点）。

### 3) medusa 相关 buffer（0x870134600 / 0x870167c00 / 0x870180200 / 0x8701b9c00）
- 0x870134600：`p_name=luna&ac=wifi&dms=0&codec_type=0&is_ios_carplay=0&save_power=0&volume=0.00&quality_ab=1&version_code=100213010&channel=app` + **medusa b64 紧跟其后**；
- 0x870167c00：`session_tlb_tag=sttt%7C18%7C...` 等 cookie/上下文 + medusa b64；
- 0x870180200/0x8701b9c00：medusa b64 前有大量 8-byte 负值（0xfff…f6e6、0xfff…f8fc 等）→ 疑似 **加密前的结构化整型数组**（medusa 是加密容器）。

### 4) 三头字节结构统计（123 样本）
- **gorgon（26B）**：byte0=0x84、byte1=0x04 恒定；byte2 8 种、byte3 98 种、byte4∈{0x00,0x28}、byte5=0x00 恒定；byte6..25 随机 ⇒ `84 04 [1B ver][1B rand][1B][00] [20B]`。
- **helios（36B）**：全字节随机（无固定头）。
- **medusa（≥941B）**：byte1=0xFF、byte2=0xD9、byte3=0x6A、byte5=0xB4、byte6=0x96、byte7=0xA0 … 恒定，byte0/4/8/12… 每 4 字节第一个字节有 12 种变化 ⇒ **加密块结构**（4B 对齐的变体字段 + 固定密文）。

## 结论/下一步
- 三头确实在 App 进程内生成并写入请求上下文；gorgon 结构 84 04 + 24B，helios 36B，medusa 为加密容器（4B 对齐变体）。
- 下一轮：
  1. 扫描 **raw 字节形式**（gorgon 26B raw、helios 36B raw、medusa raw）定位生成器原始 buffer；
  2. 对 0x2832be740 类上下文 buffer 抓 **完整 0x800**（找 URL/body/token 字段与 48-char 种子）；
  3. 结合内存中 8-byte 负值数组，确认 medusa 加密算法（分块、4B 对齐）。
