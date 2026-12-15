# nice（com.KKGOO.kk）— 逆向子项目

> 潮玩/球鞋社区 **nice**，设备显示名 `nice` / `nice dev`，二进制 `KKShopping`，版本 **5.9.64 (5.9.64.20)**。
> iPhone 7 Plus / iOS 15.8.8 / Dopamine rootless。魔改 frida `systemagentd@27045`。

## 目标

- Bundle：`com.KKGOO.kk`
- 路径：`/var/containers/Bundle/Application/A43891E4-81FE-4398-A4ED-83894E64791C/KKShopping.app`
- 网络栈：系统 `libboringssl` + Network.framework（`nw_connection_*`），业务域 `api.oneniceapp.com`（h2）
- 设备指纹：数美 `fp-it.fengkongcloud.com`（HTTP:80）+ 友盟 / AppsFlyer / Firebase / 网易云信

## 现状

| 环节 | 结论 |
|---|---|
| 连接 | 魔改 27045 已通；`ios-device` MCP 本会话未加载，走 `frida_conn.py` |
| 抓包 | 只用 `fullchain_lite.js`（DNS + nw send/recv + BoringSSL）。重 hook 会 `0x8BADF00D` |
| 设备身份 | 三轮对照见 `docs/device_register_mint.md`。清 App keychain 后 **did / smid / UTDID / nuid 已 mint**；launch-`openudid` 仍粘 |

## 入口

```bash
.venv\Scripts\python.exe projects\niceapp\scripts\test_nice_sign.py
.venv\Scripts\python.exe projects\niceapp\scripts\device_register.py
.venv\Scripts\python.exe projects\niceapp\scripts\test_sdk_protocol.py
.venv\Scripts\python.exe projects\niceapp\scripts\sdk_register.py
```

纯协议谱系：`docs/protocol_lineage.md`  
数美 / 友盟：`docs/sdk_lineage.md`  
链路说明：`docs/device_register_chain.md`（冷启动报到）  
首装 mint：`docs/device_register_mint.md`  
机读拆解：`docs/device_register_lineage.json`
