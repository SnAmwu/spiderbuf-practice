# 设备与环境清单（B 路线：甲方自备设备）

## 1. 设备要求

- iPhone（真实设备；**需可注入 Frida**：越狱 + frida-server，或贵方已有的 Frida relay 通道）；
- iOS 版本以目标构建可运行为准（本项目验证环境为 iOS 16.7.15，palera1n rootless）；
- TikTok **43.8.0 / build 438034 / aid=1233** 已安装并能正常启动到可交互界面（登录页/首页均可，需 App 完成 SDK 初始化）；
- 建议设备已登录/完成首次初始化，避免启动过程注入导致初始化时序问题。

## 2. PC 要求

- Python 3.10+；
- `pip install -r device/requirements.txt`（frida / requests）；
- USB 连接设备并信任此电脑（或使用远程 relay，见下）；
- 能访问 TikTok 服务端的代理（本项目使用 `http://127.0.0.1:7892`；**请勿照抄他人代理端口**）。

## 3. Frida 连接方式

```bash
# USB（默认）
set TIKTOK_FRIDA=usb

# 远程 relay（例如设备侧 frida-server 监听 0.0.0.0:27045，PC 端口转发到 PROXY_HOST:27045）
set TIKTOK_FRIDA=PROXY_HOST:27045
```

验证：
```bash
frida-ps -U | findstr /i tiktok      # 应能看到 TikTok 进程
```

## 4. 提取前检查

1. App 已启动并进入可交互界面；
2. `frida-ps` 能看到进程（名称或 identifier 含 tiktok/zhiliaoapp）；
3. 代理可用（提取本身不需要外网，但后续签名请求需要）；
4. 不要用 spawn 模式启动 App（保持现有进程 attach-only，避免触发反调试/初始化异常）。
