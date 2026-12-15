# X-Argus：replay_snap 的 242 字节能否被 parse_argus 解开（2026-10-16）

材料是 `artifacts/replay_snap_20261010_061324.json` 的 `headers["X-Argus"]`。标准 base64 解码后长度是 242。`projects/tiktok/scripts/tk_argus_pure_final.py` 的 `parse_argus` 没有抛异常，按它现有的 base64 接口解开了。

与已知回放帧 `9a718dee` 的第一处不同是 `head8`。解开结果前 8 字节是 `0000000000000000`，已知帧是 `0588833b18896837`。

这不是纯算交付。

证据类型：项目 `.venv` 的 `python.exe` 用标准库 `base64.b64decode(..., validate=True)` 核对长度，并按现有签名调用 `parse_argus` 一次。强度：长度 242、未抛异常，以及 `head8` 前 8 字节，都是这次返回值。没有外推成纯算。
