# 抖音生活服务（AwemeLS）iOS 逆向

样本：`com.ss.iphone.ugc.lifeservices` 38.1.2（rv 381201，aid=905678）。
当前结论与证据入口见 `docs/REGISTER_CHAIN_ANATOMY.md`（注册链六头）与 `scripts/awemels_sign.py`。


## 2026-10-28 瘦身

（本次补记）删除 IDA 库 `dump/AwemeLSCore_decrypted.id*/.nam/.til`(6.4G) 与 `sign_slice*.i64`(0.6G)；项目 8.9G→2.4G。`AwemeLSCore_decrypted`/`orig_AwemeLSCore`/`_crypt.bin`、`capture/`(964M)、`artifacts/` 全部保留。
明细：`artifacts/_cleanup_20261028/manifest.tsv`；重建方式：`artifacts/_cleanup_20261028/README.md`。
