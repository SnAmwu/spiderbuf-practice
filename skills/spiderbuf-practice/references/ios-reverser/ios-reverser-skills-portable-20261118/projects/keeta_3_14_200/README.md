# keeta_3_14_200

Keeta（`com.sankuai.sailor.ifooddelivery`）iOS 客户端 `mtgsig` 请求头的离线复现工程。

- App：Keeta
- `CFBundleShortVersionString` = **3.14.200**
- `CFBundleVersion` = **19350**
- bundle id = **com.sankuai.sailor.ifooddelivery**
- 样本：`ipa/Keeta.orig`（89 374 256 B，sha256 `d67aff9d6928b726a36951e80803be58d3661b52b15acb29a56ac92742a411bd`，FairPlay `cryptoff=0x2272000 cryptsize=4096 cryptid=1`）
- 取证设备（只做取证，不是运行依赖）：iPhone 7 Plus / iPhone9,4 / iOS 15.8.8 (19H422) / rootless / UDID `RETIRED_DEVICE_UDID`

## 主线交付目标

**不依赖真机、不依赖 frida、不依赖任何中间态**：给「入参」，离线算出 Keeta iOS 客户端
`mtgsig` 请求头的全部字段。逐字节对拍对象是真机抓到的 `mtgsig` 语料。

## 当前状态（详见 `docs/A2_STATUS_20261117.md`）

| 部分 | 状态 | 判官 |
|---|---|---|
| `a0 a3 a4 a6 a8 a10 x0` 常量/时间字段 | 已闭环 | `deliver/selfcheck.py` C1–C5 |
| `a5`（RC4 + zlib deflate 全链） | 已闭环，4/4 逐字节 | `deliver/selfcheck.py` C3/C4 |
| `a7`（80B DFPXID） | 已闭环（前 48B 持久、后 32B 每进程派生） | 语料 17/17 |
| `a9`（Twofish 变体 / AES-128-CBC 三分支） | 已闭环，72 PASS / 0 FAIL | `deliver/a9_cipher.py --all` |
| `a2` 的 seal（第 8/9 字节） | 已闭环，S0–S6 全 PASS | `deliver/seal_check.py` |
| `a2` 的 48 位校验段 | 已解，4704/4704 精确 | `scripts/a2_parity_full.py` |
| `a2` 的输入侧（canon → MAT36 → H20） | 已闭环，`H20 = HMAC-SHA1(MAT36, canon)` 15/15 | `scripts/a2_chain2_pairs.json` |
| **`a2` 的 `H20 → data8`（8 字节）** | **未闭环（唯一缺口）** | `scripts/a2_core_pure.py --check` S5/S6 |

`a2` 缺口的确切位置：VM 内的 `FE898(Keeta+0x38e898)` 已被离线完整复现
（`scripts/a2_fe898_lib.py`，`f: 16B → 16B`，真机 32/32 忠实），但它的输出**不是**线上
`core16` —— 中间还夹着一层由 VM 解释器本体执行的第二级变换，该层非 GF(2) 仿射、
非 Z/2^64 仿射、非 GF(256) 线性，且不经过任何可 hook 的 helper。见
`docs/A2_STATUS_20261117.md` §2。

## 目录

```text
keeta_3_14_200/
├── ipa/                # 原始样本（Keeta.orig，不重签、不改名）
├── headers/            # jtool2 / class-dump 结果
├── binary_analysis/    # Mach-O / IDA 数据库
├── hooks/              # 目标专属 Frida 脚本（金配方 + 各类取证探针）
├── scripts/            # 反虚拟化、离线重放、判官、卫生工具
├── deliver/            # 纯算交付主体（mtgsig_pure.py / a9_cipher.py / 判官）
├── capture/            # 真机 JSONL 语料（*_device.jsonl 是取证证据）
├── artifacts/          # 中间产物（FE898 常量、parity 表、离线重放快照、报告）
├── docs/               # 分析文档与状态报告
└── _hygiene_quarantine/# 清理时移出但未删除的历史产物（见 MANIFEST.md）
```

## 用法

Python 环境（Windows，本机固定用项目 venv，不要用全局解释器）：

```powershell
$py = F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\keeta_3_14_200
$env:PYTHONIOENCODING = 'utf-8'
```

依赖：Python 3 标准库 + `lief` / `capstone` / `unicorn`（仅静态与离线重放需要；
`deliver/` 下的纯算实现只用标准库）。

判官（全部可离线复跑）：

```powershell
& $py -X utf8 deliver\selfcheck.py                 # a0–a10 端到端对拍（C6 仍 SKIP）
& $py -X utf8 deliver\seal_check.py                # a2 seal 模型 S0–S6
& $py -X utf8 deliver\a9_cipher.py --all           # a9 三分支 72 例
& $py -X utf8 scripts\a2_core_pure.py --check      # a2 core（S5/S6 预报 NOT ACHIEVED）
& $py -X utf8 scripts\validate_mtgsig_corpus.py    # 300 条真机 mtgsig 语料
```

一键跑全部 14 个判官并留档：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\hygiene_baseline.ps1 -Out artifacts\judges.txt
```

离线复现 a2 的已知部分：

```powershell
& $py -X utf8 scripts\a2_fe898_lib.py              # FE898 自测（输入→输出）
& $py -X utf8 scripts\a2_vmrun.py --n 1            # 整个 a2 wrapper 的 unicorn 重放
& $py -X utf8 scripts\a2_blobtrace.py              # a2 字节码取指 trace
```

## 边界

- 样本与语料是冷启动证据：`capture/*_device.jsonl` 只增不改，重跑探针会追加，解析前先按
  `BOOT` 记录切分。
- 已知 `capture/a2map2_device.jsonl` 有 4 条 canon 在 4096 字节处被截断，不能拿去做逐字节对拍。
- `a2` 的 `H20 → data8` 未解，因此 `deliver/selfcheck.py` 的 C6 保持 SKIP、
  `scripts/a2_core_pure.py` 的 S5/S6 保持 "NOT ACHIEVED"，这两处是刻意的诚实标记，不要改成 PASS。
- 服务端并不校验 `a2` 本体（`hooks/keeta_a2tamper*.js` 已实证：整个 mtgsig 换成 14 字节桩仍
  `code:0`），但这不改变"a2 必须纯算"的交付要求。

## 项目卫生

清理过程完全可逆：删除前先把候选文件移动到 `_hygiene_quarantine/`，并留下三道自动闸门。

```powershell
& $py -X utf8 scripts\proj_refscan.py         # 哪些 artifacts/capture 真的被代码引用
& $py -X utf8 scripts\hygiene_verify.py       # 闸门1：被引用却进了隔离区 = 硬失败
& $py -X utf8 scripts\hygiene_importcheck.py  # 闸门2：Python import 图是否被破坏
& $py -X utf8 scripts\hygiene_globcheck.py    # 闸门3：glob 语料匹配数是否变少
& $py -X utf8 scripts\hygiene_apply.py --restore   # 全部还原
& $py -X utf8 scripts\hygiene_purge_safe.py        # 只删零信息量的桶
```

判官结果在清理前后逐字节一致（`artifacts/hygiene_baseline_before.txt` 与
`artifacts/hygiene_baseline_after2.txt` sha256 均为
`1B74BDFFD9F43A3AB7B1E029FB38189E3A163243A9CEDF71F2B975857B59F07E`）。
