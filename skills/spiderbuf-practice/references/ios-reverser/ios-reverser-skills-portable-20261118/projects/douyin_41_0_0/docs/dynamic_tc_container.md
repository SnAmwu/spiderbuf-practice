# 抖音 41.0.0 tc 容器结构（动态验证 + 静态还原对照）

> 关联：`docs/dynamic_register_chain.md` §8；静态来源 `docs/static_b_signature_core.md`（task-2）
> 样本：`artifacts/tc_fresh3/`（真实注册请求实例）、`artifacts/register_body_fresh3`（明文）、`artifacts/register_fresh3/`（请求/响应元数据）

## 1. 结构与长度公式（动态硬验证）

```
tc_container = 6B header "74 63 05 10 00 00"
             + 32B nonce
             + AES-128-CBC( PKCS7 )( SHA-512(plaintext)64B || plaintext )

总长 = 38 + ceil16(64 + len(plaintext))
```

- 动态取到的注册实例：`plaintext`（gzip 压缩体）= **1306B** → `38 + ceil16(64+1306) = 38+1376 = 1414` → 与抓包 `content-length: 1414`、body hook `decor:out len=1414` 完全一致。
- 第二个独立实例（已注册态冷启动 postreg2，15:00）：`plaintext` = **1351B** → `38 + ceil16(64+1351) = 38+1424 = 1462` → 与请求头 `content-length: 1462`、`decor:out len=1462` 一致（第三次精确命中）。
- 对 fresh3 的 **27 个 tc 容器**逐个校验长度公式：**25 个精确 MATCH**；2 个差 **+16B**，经查为我的事件配对在跨线程交错时取错了相邻 `decor:in`（差值恰为一个 AES 块，换正确入参后公式成立）→ 公式可靠。
- 对已注册态 postreg2 的 **9 个 tc 容器**（`scripts/tc_verify.py`）：**9/9 全部 MATCH**（累计 36 个容器）。
- 容器头 6 字节固定：`74 63 05 10 00 00`（= `"tc"` + 版本/类型 0x05 + 保留 0x10 0x00 0x00；与 static 的 `mov w8,#0x6374; movk w8,#0x1005,lsl#16` + `strh wzr` 写头一致）。
- nonce 位置：`container[6:38]`，32B 随机（例 `792b26abd20dec68d948da7ca1ab45367e95ea7c22cf42133ef33e24e01088d8…`）。
- 密文：`container[38:]`，长度 `16*ceil((64+len(plain))/16)`；明文前置 64B = `SHA-512(gzip_plain)`。

## 2. 静态支撑（task-2 已还原，地址=AwemeCore vmaddr）

| 环节 | 地址/证据 |
|---|---|
| ObjC 入口 | `-[NSData(DataDecorator) bd_dataByDecorated]` IMP 0x12D21984（thunk）→ `bd_dataByRandom` 0x12D21994 → 编码核心 0x12D21A4C/0x12D21B40 |
| 头写入 | 0x12D258C4（`mov w8,#0x6374; movk w8,#0x1005,lsl#16`；nonce 32B memcpy） |
| 明文组装 | `SHA-512(原文)64B ‖ 原文`：SHA-512 IV @`__const 0x2A0B97D0`、K @`0x2A0B9550`，实现 0x12D2463C/F8/0x12D24A44 |
| KDF | 0x12D22804（实路径 0x12D22868）→ **0x12D22968 的 64 项相对跳转表解释器**（表 `__const 0x2A0B8DF0`，程序数据候选 0x2A0B9370，首 word 0xE7BDF015→handler 0x12D22CC0）；输出 key1=KDF(nonce)[0:16]、key2=KDF(nonce)[16:32]（IV） |
| AES | keyexp 0x12D25B60，AES-CBC 主体 0x12D26468、块 0x12D26914；S-box __const 0x2A0B4DC0/51C0/55C0/59C0，Rcon 0x2A0B5DC0 |
| 派发表 | `__data` 混淆派发表 delta=`0xFFFFFFFFFED3E060`；槽 0x3AA0FCF0→0x12D21B40、FCF8→nonce 填充 0x12D221A4、FD00→头写入 0x12D25830、FCB0→AES-CBC 0x12D26468、FCC0→KDF 0x12D22968（scripts/static_b_tc.py 可复跑断言） |
| 密码学归属 | **tc 不用 SM4、不经 isecgm**（isecgm = mbedTLS 2.1.12 fork 国密库，给 CJPay 用；与本链无关） |

## 3. 动态样本与文件

| 文件 | 内容 | 长度 |
|---|---|---|
| `artifacts/tc_fresh3/gzip_in_2476.bin` | 注册 body 的 JSON 序列化原字节（gzip 前） | 2476 |
| `artifacts/tc_fresh3/gzip_out_1306.bin` | gzip 压缩体 = tc plaintext | 1306 |
| `artifacts/tc_fresh3/decor_in_1306.bin` | `bd_dataByDecorated` 入参（应 == gzip_out） | 1306 |
| `artifacts/tc_fresh3/decor_out_1414.bin` | tc 容器（6B 头+32B nonce+1376B 密文） | 1414 |
| `artifacts/tc_postreg2/gzip_in_plain_2304.bin` | 已注册态注册 body JSON 原字节（gzip 前；header 49 字段） | 2304 |
| `artifacts/tc_postreg2/gzip_out_1351.bin` | 已注册态 gzip 压缩体 = tc plaintext | 1351 |
| `artifacts/tc_postreg2/decor_in_1351.bin` | `bd_dataByDecorated` 入参（== gzip_out） | 1351 |
| `artifacts/tc_postreg2/decor_out_1462.bin` | 已注册态 tc 容器（6B 头+32B nonce+1424B 密文） | 1462 |
| `artifacts/register_body_postreg2.bin` | 已注册态注册明文 JSON（2304B） | — |
| `artifacts/register_body_fresh3` | 注册明文 JSON（3.3KB 文件，含 magic_tag+header） | — |
| `artifacts/register_fresh3/register_request_meta.json` | 请求行/头/响应（含 cert 之外字段） | — |

容器实例（hex 头 48B）：

```
746305100000 792b26abd20dec68 d948da7ca1ab4536 7e95ea7c22cf4213 3ef33e24e01088d8
              2e2264e06f615bd1 e2277c9a74914d6b d33cfd05c07a093c 14b8...
```

## 4. KDF 已解 + 动态×静态交叉验证（task-4 收口）

**算法（纯 python 可复现，不依赖 unicorn）**

```
KDF(nonce32) = SHA-512( SHA-512(nonce32) || X )[0:32]     # key1 = [0:16], key2(IV) = [16:32]
X = 64B 静态常量 @ AwemeCore __TEXT,__const 0x2A61D9F0
    = 4dd4c2e6b83162090e52b3c7a6733ba41cb2462b829ab58a196b39db5717752
      4f49baf7f08e8d68d26a72e37c1a95a2f1f05a51892aef2949732b62a38aadd58
container = b"tc\x05\x10\x00\x00" + nonce32 + AES-128-CBC(key1, iv=key2, PKCS7( SHA-512(plain)64B || plain ))
```

- **X 来源**：VM 程序 0x2A0B9370 → 解释器 0x12D22968 产出，与 nonce 无关（换 nonce 实测输出不变）；KDF 后处理在 0x12D24358 调 SHA-512 init/update/final（0x12D2463C/F8/0x12D24A44）。
- **static byte-exact 对拍**（`scripts/static_b_tc_offline.py --verify`，证据 `binary_analysis/static_b_tc_offline.json`）：fresh3 1414B sha256 `363caa1d…6827fa`、postreg2 1462B sha256 `d27bb21c…bc8cf1`，均 byte_exact=True；反向 `open_container` digest_ok/plain_ok 全通过（PKCS7 尾 06×6 对齐）。
- **nonce 来源**：0x12D221A4 = `srand(time(NULL))`（0x12D2225C/60）后逐字节 `bl _rand`（0x12D222E4）→ nonce = **32 字节 libc `rand()`**。同批 4 容器共享 8B 前缀（`792b26abd20dec68…`）与"同秒重播种 + 进程全局 rand 流"一致；尾部差异机制仍 UNVERIFIED。
- **动态 oracle 交叉验证**（`scripts/kdf_crosscheck.py` → `artifacts/kdf_crosscheck.json`）：
  - KDF 探针 hook 运行时 `AwemeCore base+0x12D22968`（0x12D22804/22868 从未触发），调用形态 `f(ptr, 0x20, out1, 0x10, out2, 0x10)` = (nonce32, key1, key2)。
  - `capture/douyin_kdf_20261116_151003.jsonl` → **8/8** 三元组与静态 `kdf()` 逐字节一致；`capture/douyin_kdfcombo_20261116_151137.jsonl` → **15/15** 一致，且 **15/15 容器用动态 key 解密成功**（pad=True、digest=True；含注册 1462B → 明文 1350B、gzip=True；最大 41462B 容器 OK）。
- 仍待解：
  - **KV/定长头字段**：容器只有 6B 头无长度字段，接收侧按"nonce 后固定 32B + 剩余全密文"约定解析（0x05 可能内含算法版本语义）。
  - 已注册态容器（1462B）nonce = `62aeb6ae49a2c33612d944e29acb98949b7b542ba7629667bac180817b5bf425`（`decor_out_1462.bin[6:38]`），与首装批次不同，可作第二组 nonce 复用样本。

## 5. 复算命令

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus
# 长度公式 + 头/nonce 打印（27 个容器）
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\tc_verify.py projects\douyin_41_0_0\capture\douyin_body_fresh3_20261116_144214.jsonl
# 静态还原自检：两个真实容器 byte-exact 复现 + 反向解密
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\static_b_tc_offline.py --verify
# 用指定 nonce 生成容器 / 解容器
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\static_b_tc_offline.py --nonce <nonce32hex> --plain projects\douyin_41_0_0\artifacts\tc_fresh3\decor_in_1306.bin --out out.bin
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\static_b_tc_offline.py --parse projects\douyin_41_0_0\artifacts\tc_fresh3\decor_out_1414.bin
# 动态 oracle：hook KDF 解释器抓三元组 → 与静态公式交叉验证（含解容器）
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\kdf_probe.py 60
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\kdf_crosscheck.py
# 提取二进制样本（首装 fresh3 / 已注册态 postreg2）
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\save_tc_sample.py
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\save_tc_pair.py projects\douyin_41_0_0\capture\douyin_body_postreg2_20261116_145935.jsonl projects\douyin_41_0_0\artifacts\tc_postreg2
# 扫 body jsonl 取注册明文（会自动 gunzip；_b64 是 base64）
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\reg_body_scan.py projects\douyin_41_0_0\capture\douyin_body_postreg2_20261116_145935.jsonl --dump projects\douyin_41_0_0\artifacts\register_body_postreg2.bin
```
