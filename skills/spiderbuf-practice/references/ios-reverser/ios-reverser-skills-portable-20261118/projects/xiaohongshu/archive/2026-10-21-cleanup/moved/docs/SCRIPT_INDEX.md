# 小红书 scripts 当前索引

> 更新时间：2026-07-27。`scripts/` 只保留当前可运行入口；历史探针、旧测试、训练脚本已移动到 `archive/2026-07-27-scripts-cleanup/`，没有删除。

## 当前核心链路

| 文件 | 用途 |
| --- | --- |
| `xhs_sign.py` | 统一签名器，生成 `x-mini-sig` / `x-mini-nsig` / `x-mini-s1` / `x-mini-mua` / `xy-common-params` |
| `mua_crypto.py` | `x-mini-mua` 尾密文：X25519 -> AES-128-CBC(zlib+PKCS7) |
| `shield_crypto.py` | `shield` / XYSS 本地纯算，对拍抓包 61/61 |
| `gf_engine.py` | GF(2^8) 基础运算 |
| `gf_sig_engine.py` | sig/nsig X26 lane16 纯算 |
| `sig_first_half.py` | `gf_sig_engine.py` 的底层 X26/补洞实现 |
| `s1_xvm_interp.py` | s1 dig -> pay56 XVM host interpreter |
| `s1_host_stubs.py` | s1 XVM host call stubs |
| `repro_fields.py` | mua JSON / xy 字段复现参考；不是最终签名入口 |

## 当前运维入口

| 文件 | 用途 |
| --- | --- |
| `e2e_pure_home.py` | 主机纯算 homefeed 单次 e2e；会打真实接口，低频使用 |
| `check_login_status.py` | 真机登录状态检查 |
| `mitm_full_chain.py` | mitm 抓业务链路 |
| `patch_ios_proxy.py` | 生成/修补 iOS Wi-Fi 代理 plist |
| `run_ssl_unpin.py` | 注入 SSL unpin hook |
| `recap_live_session.py` | 重新采集 live session 材料 |
| `unlock_device.py` | 点亮/解锁辅助 |
| `run_helao_one_shot.py` / `run_authkit_now.py` / `probe_authkit_ui.py` / `dump_authkit_now.py` | 登录 UI / AuthKit 历史自动化入口 |
| `check_modded_frida.py` / `deploy_modded_usbmux.py` / `_ssh.py` | 魔改 Frida 和 SSH/usbmux 运维 |

## 验证命令

```powershell
.venv\Scripts\python.exe projects\xiaohongshu\scripts\mua_crypto.py
.venv\Scripts\python.exe projects\xiaohongshu\scripts\xhs_sign.py
.venv\Scripts\python.exe projects\xiaohongshu\scripts\s1_xvm_interp.py
.venv\Scripts\python.exe projects\xiaohongshu\scripts\shield_crypto.py
```

期望输出：

```text
mua_crypto selftest OK
XHS Signer OK ... mua cipher pure-python
pay_match True
OK 61 pairs matched (skipped truncated bodies)
```

## 已归档内容

| 目录 | 数量 | 说明 |
| --- | ---: | --- |
| `archive/2026-07-27-scripts-cleanup/frida-s1-probes/` | 65 | s1 动态探针、call/linmem/wasm/opcode 采样 |
| `archive/2026-07-27-scripts-cleanup/scratch-analysis/` | 51 | `_*.py` 一次性分析/求解脚本 |
| `archive/2026-07-27-scripts-cleanup/frida-run-probes/` | 30 | 非 s1 的 run/probe 动态脚本 |
| `archive/2026-07-27-scripts-cleanup/research-tools/` | 16 | 训练、扫描、GF/whitebox 研究工具 |
| `archive/2026-07-27-scripts-cleanup/legacy-e2e/` | 7 | 旧 e2e / 混合 Frida 验证 |
| `archive/2026-07-27-scripts-cleanup/old-tests-training/` | 5 | 旧测试与训练脚本 |
| `archive/2026-07-27-scripts-cleanup/capture-legacy/` | 8 | 早期采集/拉包脚本 |
| `archive/2026-07-27-scripts-cleanup/misc/` | 6 | 未归入当前入口的杂项脚本 |
| `archive/2026-07-27-scripts-cleanup/generated-pycache/` | 11 | 清理前的 `.pyc` 缓存 |

归档清单：`archive/2026-07-27-scripts-cleanup/manifest.json`。

## 回滚

需要恢复某个历史探针时，从归档目录把对应 `.py` 移回 `scripts/`。多数归档脚本依赖顶层核心模块，若直接在归档目录运行，先设置：

```powershell
$env:PYTHONPATH="E:\PythonCodeObject1\ios_reverser_opus\projects\xiaohongshu\scripts"
```
