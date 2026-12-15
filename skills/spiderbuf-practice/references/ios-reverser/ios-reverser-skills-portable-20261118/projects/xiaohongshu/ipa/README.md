# ipa 资产（2026-10-21 整理后）

> 33 个文件 / 25.3 GB。**这里没有完整 IPA**（无 `.ipa`/`Payload`/完整 `.app`），
> 9.45.2 的完整 Bundle 在 `discover_app_9452.tar` 里。
> 每个版本的「保留哪个文件」判断依据见 `docs/IPA_944_DIFF_20260902.md` 与本次清理记录。

## 按版本

### 9.38（build 9380855，7/11 砸壳）
| 文件 | 大小 | 说明 |
|---|---|---|
| `discover.decrypted` | 378.3 MB | ✅ 主二进制，cryptid=0（frida 砸壳 thin arm64） |
| `discover.decrypted.i64` | 6458.4 MB | IDA 数据（packed，9/4 最后保存） |
| `discover.decrypted.id0/.id1/.id2/.nam/.til` | 6458 MB | 同一 IDA 数据的 unpacked 表示（9/17–9/21 最后保存） |
| `discover.decrypted.nam` / `.til` | 18.2 MB | 同上 |

### 9.44.1（build 9441802）
| 文件 | 大小 | 说明 |
|---|---|---|
| `discover944.encrypted` | 376.6 MB | ✅ 设备 SFTP 直拉原版，cryptid=1（仅一页加密） |
| `discover944_header.bin` | 0.5 MB | 头部切片 |

### 9.45.2（build 9452801，当前主分析版本）
| 文件 | 大小 | 说明 |
|---|---|---|
| `discover.9452.original.encrypted.bin` | 373.0 MB | ✅ 原版加密二进制（cryptid=1，从 repack2/discover.app 提取，全项目唯一原版） |
| `discover.9452.proper.bin` | 373.0 MB | ✅ 正式解密版（cryptid=0），**静态分析以它为准** |
| `discover.9452.proper.bin.i64` | 6120.0 MB | ✅ 9.45.2 的 IDA 数据 |
| `discover_app_9452.tar` | 422.1 MB | ✅ 完整 Bundle（1642 项，含 Info.plist） |
| `discover.r0.final.bin` | 373.0 MB | 最终重建二进制（cryptid=0） |
| `discover.9452.r0.bin` / `r7.bin` | 822.0 MB ×2 | 真机内存区域 dump（原始证据，可再重建） |
| `discover.9452.r1–r8.bin` | ~674 MB | 其余区域 dump |
| `discover.9452.r0.injected3.bin` | 822.0 MB | frida-gadget 注入版（可重建） |
| `discover.9452.proper.injected.bin` | 373.0 MB | 同上（proper 的注入版） |
| `discover.9452.r0.injected.bin` | 271.1 MB | 旧的注入区域 dump |
| `discover.9452.raw` | 271.1 MB | 另一份原始内存区 |
| `frida-gadget.dylib` | 18.0 MB | 注入用 gadget（arm64） |
| `ida_9452.log` / `ida_9452p.log` | 19.2 MB | IDA 批处理日志 |
| `tmp/xhs_gadget.*` | <1 KB | gadget 配置 |

## 本次清理删掉了什么（全部有 manifest 记录）

`archive/2026-10-21-cleanup/manifest/deleted.jsonl` 可逐条对账：

- **未完成/损坏 IDB**：`discover.9452.full.cryptid0.bin.id0/.id1/.id2/.nam/.til`（9/18 中断产物，已被 `proper.bin.i64` 取代）。
- **重复二进制**：`discover.9452.text_dump.bin`（与 `.raw` 完全一致）、`discover.9452.full.bin`（与 `full.cryptid0.bin` 仅 cryptid 字段不同）、`discover.9452.full.cryptid0.bin`（proper.bin 的前缀切片）、`discover.9452.decrypted.bin`（cryptid=1 中间件，proper.bin 是正式版）。
- **重复打包**：`repack2.tar`（=原版加密二进制，已提取）、`repack3.tar`（=r0.injected3）、`repack4.tar`（=r0.final）、`repack_app.tar`（=proper.injected+gadget）、`discover.app/`（仅原版二进制）。
- **重复压缩**：`discover.injected.gz`（zlib 解压后 = proper.injected.bin）。
- **近似重复注入件**：`discover.9452.r0.injected2.bin`（与 injected3 仅 62 字节差异）。
- **0 字节文件** 11 个（各版本 plist/日志/空 tar 等）。

## 2026-10-28 已执行回收（约 8.5 GB）

| 项 | 大小 | 状态 |
|---|---|---|
| 9.38 `.i64`（保留 unpacked IDB） | 6.4 GB | 已删 |
| 注入件 `injected3/proper.injected/r0.injected` | 1.47 GB | 已删（注入脚本保留，可再生） |
| `.raw` 旧内存区 | 271 MB | 已删 |
| `discover945_dump.bin`（9.45 旧版） | 204 MB | 已删 |
| 两份 IDA 日志 | 19 MB | 已删 |

保留：9.38 unpacked IDB（`.id0/.id1/.id2/.nam/.til`，9/17–9/21 保存，是当前 9.38 库的唯一表示）、
9.45.2 主库 `discover.9452.proper.bin.i64`、区域 dump `r0–r8`、`discover_app_9452.tar`、`discover.decrypted`。
清单与重建方式：根 `artifacts/_cleanup_20261028/`。

## 仍可继续回收（未执行，约 2.9 GB）

| 项 | 大小 | 条件/风险 |
|---|---|---|
| 区域 dump `r0/r7/r1–r8` | ~2.9 GB | 删了就不能再重建 proper.bin（当前 proper.bin 已存在） |

## 校验

```powershell
# 主二进制 cryptid 应为 0
.venv\Scripts\python.exe -c "import struct;b=open(r'projects\xiaohongshu\ipa\discover.9452.proper.bin','rb').read(0x4000);print(struct.unpack('<I',b[:4]))"
```
