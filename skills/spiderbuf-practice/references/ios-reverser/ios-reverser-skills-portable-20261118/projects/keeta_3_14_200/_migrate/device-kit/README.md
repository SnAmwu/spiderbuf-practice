# device-kit —— 真机取证的等价件

这个目录是 `ios_reverser_opus/frida-mod/` 的**精简等价子集**，只保留换机后继续做
Keeta 动态取证必须的东西。原件在项目根的 `frida-mod/`（含 408 MB 的
`frida-build/` 源码树，那里没有打进来）。

## 内容

| 文件 | 用途 |
|---|---|
| `coreservice.dylib` / `systemagentd` | **设备上真正在跑的魔改 frida 服务**（名字伪装成系统组件，监听 27045，daemon label `re.coreload.svc2`）。重装设备时推这两个 |
| `frida-server.patched` | 打补丁后的 frida-server（备用形态） |
| `frida-agent.patched` | 打补丁后的 host/agent 侧 dylib |
| `*entitlements.plist` | 重签用的 entitlements |
| `patch_frida.py` / `patch_host_protocol.py` | 补丁生成脚本（要改内核行为时用） |
| `deploy_frida.py` / `verify_rpc.py` | 部署与 RPC 自检 |
| `keys/id_ios` | 主机 SSH 私钥（连设备 2222 端口用；`ssh -i keys/id_ios root@127.0.0.1 -p 2222`） |
| `keys/id_ios_acl` | 设备端 authorized_keys 的对应条目 |

## 关键约束（照抄自 CLAUDE.md，别踩）

- 设备端入口固定 **27045**，**不是 27042**；27042 上跑的是原版 `frida-server` 17.23.3，只作回滚锚，日常不用。
- 主机侧 `frida` 必须是项目自建的魔改版（本机 `17.15.3`），PyPI 官方包连不上这个 daemon。
- 禁用 `get_usb_device()`、禁用 `--set-default`；独立脚本走 `connect.get_modded_device()`。
- `ios_frida` 的 owned worker 只用已有核身份的 relay，不在 MCP 主进程里自动起 relay。
- 设备 UDID：`RETIRED_DEVICE_UDID`（iPhone 7 Plus / iPhone9,4 / iOS 15.8.8 / rootless）。

## 没有打进来的

`frida-mod/frida-build/`（408 MB，frida 源码 + 构建产物）、`frida-mod/_pull/`、
`frida-mod/device-current` 之外的历史备份。需要重新编译魔改 frida 时，从原机拷
`frida-mod/frida-build/` 整目录过去即可。
