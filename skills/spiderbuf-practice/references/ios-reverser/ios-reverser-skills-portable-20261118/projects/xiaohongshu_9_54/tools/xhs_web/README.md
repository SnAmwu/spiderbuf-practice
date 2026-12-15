# xhs — 小红书/rednote 发码器（纯协议登录客户端）

零浏览器、零 SDK 副本：签名 / 滑块帧 / 轨迹全部纯算本地生成，`requests`/`curl_cffi` 直连。

## 快速开始

1. `setup.bat` —— 创建包内 venv 并装依赖（首次运行一次即可；本机已有
   `D:\codex_data\web_ai\venv` 时可跳过，start.bat 会自动回退用它）
2. `start.bat` —— 启动，浏览器打开 <http://127.0.0.1:8788>
3. 选区号（`+86` 直接发短信；`+1` 美区先自动过滑块，约 1 分钟）→ 输手机号 → 发码
4. 收到短信后输 6 位码 → 登录 → 结果卡片给 web_session / id_token / 可复制 Cookie

## 运行依赖

| 依赖 | 说明 |
|------|------|
| Python 3.10+ | 依赖见 `requirements.txt`（requests / curl_cffi / numpy / opencv-python / cryptography） |
| Node.js 20+ | 系统 PATH；滑块组帧 hash32（vm_hash.js）与 dx 反解（puzzle_path.js）走 Node 子进程 |
| 网络 | 直连 rednote.com / xiaohongshu.com；DoH 默认关闭（走系统 DNS） |

## 环境变量（可选）

| 变量 | 默认 | 说明 |
|------|------|------|
| `REDNOTE_DOH_URL` | `off`（start.bat 设置） | DoH 地址；`off/no/0/none` 均关闭，删除该行恢复 dns.google DoH |
| `REDNOTE_MNS` | `PURE` | X-s 签名纯算（vm 形态）；改 `vm` 切回 Node VM |
| `REDNOTE_FRAME` | `pure` | 滑块帧全 Python（RSA blob1 + 白盒 AES blob2） |
| `REDNOTE_BOOTSTRAP` | `1` | 设备指纹随机自举；置空则用 `assets/cloak_logs/live2_20261018/runtime_state_live.json` |

## 目录

```
xhs/
├── start.bat / setup.bat / requirements.txt
├── rednote/                  主程序（ROOT）
│   ├── src/
│   │   ├── web_client.py + web_client.html   本地 Web UI（本包主体）
│   │   ├── client.py          发码/滑块/登录封装（纯算三件套默认开启）
│   │   ├── auto_login_pure.py check_code→activate→209 token 交换→id_token
│   │   ├── main_all.py        协议主流程 + 签名 + 滑块闭环
│   │   ├── signer/            X-s / x3 纯算签名
│   │   └── captcha/           缺口求解 / 组帧 / 轨迹（含 Node 子进程 JS）
│   └── assets/cloak_logs/     runtime_state 快照 + 登录产物（sessions/、auto_login/）
└── xiaohongshu/src/signer/    edith 侧 mns0101 签名（auto_login_pure 相对路径引用）
```

## 注意

- 发码是**真实动作**：同一号码有频控（-34018 = 3 分钟 / -13002 = 长冷却 1~2 小时），连续测试请间隔。
- 换号码直接在页面重输即可，无需重启（旧任务自动废弃）。
- 会话/登录产物落在 `rednote/assets/cloak_logs/`，含真实 Cookie，请勿外传。
