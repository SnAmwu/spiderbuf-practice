# X-Cylons 静态排查记录（2026-10-19）

## 1. 已知形态（前序 R273–R283 结论，复核无误）

- 第三方样本：`Sec-WebSocket-Key: Nctq24NIcu3GqwOHInVp/g==`
  `X-Cylons: mQkPXl+COfeImPc0CrrvAUfr`
- `X-Cylons` = 24 个 base64 字符 = **18 字节** = **[2B 前缀 ‖ 16B 块]**，与 X-Argus 信封同构 ⇒ 算法生成，非纯随机串。
- 社区共识：X-Cylons 是 **MSSDK 的 WebSocket 握手安全头**，与 X-Argus/Ladon/Gorgon/Khronos 同族。
- 运行期门控：TNC 配置 `frontier_urls` + `hs_open:1` 才产生该头；**登录态 frontier WS 才走该路径**（guest 态不产生）。
- 前序结论：本机 guest 态不产生 X-Cylons；样本头曾出现 iPhone10,3 + iOS 26.6.1 的不存在组合（第三方样本有伪造嫌疑）。

## 2. 今日复核（2026-10-19）

样本解码：

```
ws_key  = 35 cb 6a db 83 48 72 ed c6 ab 03 87 22 75 69 fe (16B)
cylons  = 99 09 | 0f 5e 5f 82 39 f7 88 98 f7 34 0a ba ef 01 47 eb (18B)
          head2  = 99 09
          block16= 0f5e5f8239f78898f7340abaef0147eb
```

- 用项目已知密钥族（K_ARGUS / IV_ARGUS / f235 等，脚本内 5 组 HEX 常量）尝试 AES-128 ECB/CBC 解密该 16B 块（IV 取 0 / key / head2 扩展 / ws_key）→ **全部无结构化明文**（与 R273 记录一致）。
  ⇒ 无 MSSDK 专用密钥/明文域，纯靠样本无法反推。

`MusicallyCore`（545 MB，已解密）字面量扫描：

| 字面量 | 命中 | 说明 |
|---|---|---|
| `X-Cylons` / `Cylons` | **0** | 头名不在二进制里 |
| `Sec-WebSocket-Key` | **0** | WS key 由库生成（SocketRocket/NIO） |
| `frontier` | 0（小写） | — |
| `Frontier` | 17 | 类名 `BDUGFrontier*`（BDUGFrontierManager/Service/Protocol/CommonUtils/PayLoad/Aps/Alert/Value/WsDelegate） |
| `MSSDK` | 7 | `PodsDummy_Pods_MSSDK`、`MSBOV`、`MSConfigOV`、`MSManagerOV`、`MSModelCa*`（阿里 MSSDK 类族） |
| `hs_open` / `frontier_urls` | 0 | 配置键由 TNC 下发（运行期才出现） |

⇒ **推断**：X-Cylons 头名/开关来自服务端配置；头的值由 **MSSDK 签名/加密 API**（`MSManagerOV`/`MSBOV` 一族）生成；App 侧注入点在 `BDUGFrontier*` 的 WS 握手代码或 MSSDK 内部。二进制内无明文头名，纯静态无法定位"拼接点"字面量。

## 3. 结论

- **只有 1 个第三方样本且头部疑似伪造**：无法完成密钥/明文域反推。
- **纯静态可确认的只有形态与生产者族**（18B 信封 + MSSDK + BDUGFrontier WS 门控），**不足以推出算法**。
- 闭环所需最小材料（与 R273/R283 一致）：
  1. **登录态**下 frontier WS 实连产生的 **2+ 组 X-Cylons 金样本**（含对应 `Sec-WebSocket-Key`、URL、时间）；
  2. 生成现场：`BDUGFrontier*` WS 握手 header 注入点 + MSSDK 加密调用/入参（Frida 定点 hook 或 IDA 反编译）。

## 4. 已布好的自动化（设备回归后自动执行）

- `scripts/tk_device_supervisor.py`：轮询 iPhone X USB 回归 → 自动起 tidevice relay(2222) / SSH 反向隧道(设备 127.0.0.1:7892→PC 7892) / 校验设备代理 → 调 `tk_login_autopass.py` 跑单次干净登录（冷却后最多 2 次）。
- `scripts/tk_login_autopass.py`：重启 App → 挂 bundle-id hook + SSL/tc 抓包 → 程序化导航登录 → 邮箱密码登录 → 从 `mailapi.top` 秒取验证码 → 提交校验 → **登录后 90 秒专抓 WS/Cylons 明文**（搜索 `X-Cylons` / `Sec-WebSocket-Key` / `Upgrade: websocket`），命中即落盘 `artifacts/x_cylons_samples_*.json`。
- 只要登录过一次，X-Cylons 金样本与生成现场即可自动进入分析队列。

## 5. 当前状态（2026-10-19 19:5x）

- **blocker**：iPhone X USB 掉线（usbmux 只剩旧 iPhone 7 Plus `RETIRED_DEVICE_UDID…`），设备侧任何操作（登录/抓样本）都无法进行；supervisor 在后台持续轮询，设备插回并解锁后自动恢复链路并跑登录。
- 服务端风控冷却：最后一次校验尝试 18:59（"访问太频繁"），冷却已过 35+ 分钟；新出口 IP `209.137.178.246`（OneLite 已换节点）。
