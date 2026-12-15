# X-Argus：清点结果与当前进程

只读 `projects/tiktok/docs/ARGUS_PURE_CENSUS.md`。没有重扫脚本，没有打开 `replay_snap_20261009_231541.json`，没有试算。

## 1. 有没有可试的低维函数

没有。

可试条件是：文档点名恰好一个函数，它不在 `rand3field`、`head2_of_rand2`、`wvar_of_rand2`、`fill_keystream` 和 AES 封装（`aes_cbc_encrypt`、`aes_cbc_decrypt`、`aes_encrypt_block`、`aes_decrypt_block`）里，形参只有低维整数或 query、body、khronos、rand2、rand3、常量，并且返回 8 字节、18 字节或整段 s1。

清点第 3 节写明：除上述已分类局部函数外，没有函数被用作整段 s1、整段 head8 或整段 tail18。表内没有固定 8 字节的返回。唯一写明固定 18 字节的是 `build_tail`（`tk_argus_pure_final.py` 180），形参是 `wvar, x_bytes, y_bytes`，不是仅低维整数或上述允许输入。其余固定长度是 1、2、4、9、16、24、32、80 字节，或长度随输入变化。

因此未比较返回值第 0 字节。

## 2. 当前进程

缺口是运行中的进程身份，所以按 ios-dynamic 只做只读枚举。主机 Frida 是项目 `.venv` 的 17.15.3。

枚举前，本机 `0.0.0.0:27045` 与 `[::]:27045` 已由 PID 56272 监听。其命令行是项目 `.venv` 的 `tidevice.exe -u RETIRED_DEVICE_UDID relay 27045 27045`。UDID 与指定设备一致，所以复用这条 relay，没有新建。`IOS_DEVICE_UDID` 设为该完整 UDID 后调用 `connect.get_modded_device()`，设备 id 是 `socket@127.0.0.1:27045`。枚举后监听 owner 仍是 56272。

`enumerate_processes` 返回 277 个进程。名称或参数含 musically、TikTok、Aweme 的只有 PID 87050，进程名 `TikTok`。为核对 bundle，另读了运行中应用标识：同一 PID 的名称是 `TikTok`，identifier 是 `com.zhiliaoapp.musically`。没有其他命中 PID。76559 不在这次命中里。

没有新进程。

没有 attach，没有 spawn，没有 uiopen，没有 kill，没有 SSH-L，没有 kickstart，没有 `--set-default`，没有 `get_usb_device()`，没有使用 27042。

未改代码。

这不是纯算交付。
