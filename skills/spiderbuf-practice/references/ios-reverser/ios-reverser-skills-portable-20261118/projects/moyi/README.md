# 心遇（moyi）iOS 逆向

样本：`com.netease.moyi` 2.30.2。
当前结论与证据入口见 `artifacts/CSJM攻破纪要.md`、`scripts/moyi_pure.py`、`scripts/csjm_codec.py`。


## 2026-10-28 瘦身

（本次补记）删除 IDA 库 `dump/Moyi.dec.id*/.nam/.til`(2.2G)；项目 2.7G→442M。`Moyi.dec`/`Moyi.enc`、`capture/`(135M)、`artifacts/` 全部保留。
明细：`artifacts/_cleanup_20261028/manifest.tsv`；重建方式：`artifacts/_cleanup_20261028/README.md`。
