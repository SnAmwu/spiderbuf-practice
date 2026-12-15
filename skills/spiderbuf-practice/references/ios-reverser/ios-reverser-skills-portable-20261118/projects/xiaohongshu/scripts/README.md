# scripts 索引（2026-10-21 整理后）

> 只保留「当前依赖链 + 关键证据生成器」共 39 个 py。
> 一次性探针（455 个，含 142 个 `*_once.py`）已归档到
> [`archive/2026-10-21-cleanup/moved/scripts/`](../archive/2026-10-21-cleanup/moved/scripts/)，
> 保留闭包与归档原因见 `archive/2026-10-21-cleanup/manifest/scripts_plan.json`，可用 `restore.ps1` 还原。

## 核心库（被 import 的稳定层）

| 文件 | 职责 |
|---|---|
| `xhs_device.py` | 设备注册/激活/登录/warmup 主管线（`XHSDevice` + `align_boot`），1450 行 |
| `xhs_sign.py` | x-mini 五件套纯算（`XHSSigner`、mua/vd、P1/P2、s1） |
| `mua_crypto.py` / `gf_sig_engine.py` / `gf_engine.py` / `sig_first_half.py` | mua 编解码、X26 GF 签名半算子、sig/nsig 材料 |
| `s1_xvm_interp.py` / `s1_host_stubs.py` | S1 XVM 解释器（`s1_freeze_gold` 金样本自检） |
| `shield_crypto.py` | shield 纯算（61/61 抓包对拍，`__main__` 可跑） |
| `forge_fingerprint.py` / `forge97.py` / `ti_env.py` / `forge_lng.py` | 设备画像、97 字段 env、31 键 TI env、lng 遥测 PB |
| `secure_gen.py` | secure v3（vfc/check_code，字节级对齐真机 blob） |
| `app_attest.py` / `device_check.py` | App Attest / DeviceCheck 材料生成与本地验证 |

## 链路 / 业务

| 文件 | 职责 |
|---|---|
| `warmup_v2.py` | warmup v2/v3/v4（金样本启动序 + 浏览行为 + lng） |
| `intl_pipeline.py` | 国际号纯协议链（`STOP.json` 硬闸，默认停） |
| `login_retest.py` | 登录 + 资料修改回归（9/6 产物生成器） |
| `profile_pure.py` / `profile_kv_final.py` | 资料修改纯协议链 / KV 收口 |
| `avatar_upload.py` | 头像八步链（代码完整，无成功产物） |
| `vfc_fullboot.py` / `bootstrap_homefeed.py` | VFC 全链冒烟 / bootstrap→homefeed 冒烟 |
| `birth_via_device.py` | 借真机 App 进程发首装链（设备依赖） |
| `full_signer.py` / `device_mirror_like.py` / `vfc_realdevice_test.py` | 9/27 最后一批：完全体签名器、真机镜像 like/follow、真机值发码对照 |
| `ida_rpc.py` | IDA Pro MCP RPC 小工具 |

## 证据采集 runner（配合 hooks/）

`fullnet_capture_run.py`、`fullnet_parse.py`、`full_trace_v4_runner.py`、`final_capture_runner.py`、
`encrypt_spy_runner.py`、`trigger_dump_runner.py`、`dump945_runner.py`、`dump_kc_all_run.py`、
`full_env_capture.py`、`intl_fullcap.py`。

## 杂项

`check_usb.ps1`、`stopper.sh`、`repl_boiler.js`、`mitm-ca.mobileconfig` / `mitm-ca2.mobileconfig` / `reqable-ca.mobileconfig`。

## 使用约定

- 这些脚本假设 `sys.path` 含本目录，通常在项目根运行：
  `.venv\Scripts\python.exe projects\xiaohongshu\scripts\<name>.py`
- 需要联网/连设备的脚本默认直连（`xhs_device._DIRECT`），在代理环境下会按脚本逻辑处理，不要自行改全局代理。
- 历史探针（抓包/对拍/一次性实验）虽然归档，但仍可从归档目录按原路径运行；引用时把 `scripts` 加回 `PYTHONPATH` 即可。
