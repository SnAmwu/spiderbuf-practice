1. 当前 PID 结果：复用已有 coreservd relay `127.0.0.1:27045`（监听进程命令行 UDID `RETIRED_DEVICE_UDID`），项目 `.venv` Frida 17.15.3，`connect.get_modded_device()` 只做枚举。名称或 bundle 含 musically / TikTok / Aweme 的命中只有 PID 87050，进程名 TikTok，bundle `com.zhiliaoapp.musically`。76559 未出现。没有 87050 和 76559 以外的 PID。未 attach。

2. 纯算仍缺的材料：整段 s1（含 seeds=s1[:2]）、整段 head8、整段 tail18。

3. 下一次能区分“有没有纯算公式”的证据：用户手动打开 TikTok 后出现新的 PID，再对那个新 PID 做窄观察。本次未执行观察，未写 hook。

这不是纯算交付，目标未完成。
