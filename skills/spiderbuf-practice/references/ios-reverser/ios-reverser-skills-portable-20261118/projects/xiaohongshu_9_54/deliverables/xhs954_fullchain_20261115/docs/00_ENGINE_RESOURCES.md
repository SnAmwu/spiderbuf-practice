# 引擎计算资源（单独资源包）

本交付包只含源码/模板/文档，不含 379MB 的解密二进制与 142MB 的 unicorn 引擎镜像（共约 521MB），
它们在同级资源包 `xhs954_engine_resources_20261115.zip` 中。

## 为什么需要

`pure/s1_local.py`（s1 图章）与 `pure/hashx5.py`（x5 白盒哈希）都通过 `scripts/devirt/emu954.py`
在 unicorn 里执行 9.54 主二进制的机器码：

- `emu954.new_emu()` 需要 `artifacts/devirt954/emuimg/manifest.json`
- 引擎镜像 `emuimg/` 由 `binary_analysis/discover.954.bin` 构建（`python scripts/devirt/emu954.py build`）
- 未做 fixup 的 segment 在运行期仍从 `binary_analysis/discover.954.bin` 按 `fileoff` 读取

所以缺这两项时 `LocalS1Engine` 与 `x5_digest` 无法初始化：自检会 SKIP encoder 段，其余项仍 PASS。

## 使用

把资源包解压到本包**根目录**，使目录变为：

```
xhs954_fullchain_20261114/
├── binary_analysis/discover.954.bin
├── artifacts/devirt954/emuimg/{manifest.json,data_syms.json,classes.json,fixups.npz,seg___DATA.bin,seg___DATA_CONST.bin}
└── ...（原有目录）
```

然后重跑：

```bash
python -m scripts.pure_ops.full_chain_selftest   # 期望 ALL_PASS，且不再出现 SKIP engine_section
```

资源包内附 `RESOURCES_README.md` 与逐文件 sha256（`RESOURCES_MANIFEST.md`）。

## 不使用资源包时

在甲方侧用自己的解密二进制重建：放到 `binary_analysis/discover.954.bin` 后执行
`python scripts/devirt/emu954.py build`（需要 numpy，耗时数分钟）。
