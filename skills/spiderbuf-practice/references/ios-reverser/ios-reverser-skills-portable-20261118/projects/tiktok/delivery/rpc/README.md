# TikTok 四件头纯算 RPC 服务（材料抽取 + 离线签名）

> 版本 v1.0 ｜ 2026-10-17
> **签名 = 100% 纯算（离线），材料 = 真机一次性抽取**
> 性能：~5ms/签（HTTP 端到端），纯算 1.9~3.5ms；压测 51/51 + 30/30 + 10/10 全通过

## 架构

```
阶段1（偶尔，需设备）：
  POST /extract ──▶ 连接 iPhone ──▶ JIT 锚点自动重定位 ──▶ oracle 签名 + 帧捕获
                 ──▶ 抽出会话材料（head8/tail18/frame 模板）──▶ materials.json

阶段2（每请求，纯离线）：
  POST /sign ──▶ 读 materials.json ──▶ 纯算四件头 ──▶ 返回（<5ms）
                 （不碰设备）
```

| 头 | 纯算 | 材料 | 说明 |
|---|---|---|---|
| X-Khronos | ✅ 100% | 无 | epoch 秒 |
| X-Gorgon | ✅ 100% | 无 | MD5(query)+XG 核，8/8 真值对拍 |
| X-Ladon | ✅ 100% | 无 | LTC 密码链，24/24 + e2e 服务端接受 |
| X-Argus | ✅ 算法 | head8+tail18+450B 帧模板 | 全链 6/6 逐字节，e2e 服务端材料绑定（R349） |

## 快速开始

### 0. 启动服务

```bash
IOS_DEVICE_UDID=<设备UDID> python tk_material_rpc.py --port 18080
```

### 1. 抽取材料（需设备在线 + TikTok 运行中，~30s）

```bash
curl -X POST http://127.0.0.1:18080/extract
```

返回：
```json
{
  "ok": true,
  "extracted_at": "2026-10-17 15:42:25",
  "head8": "6c152fbf278860a4",
  "tail18": "…18字节hex…",
  "argus_available": true
}
```

材料存入 `materials.json`，后续签名不再碰设备。
抽取内置 **JIT 锚点自动重定位**（Stalker 执行路径直录 + 反汇编识别三 handler），
App 每次重启 ASLR/JIT 布局变化后依然可用，无需改代码。

### 2. 离线签名（不碰设备，<5ms）

```bash
curl -X POST http://127.0.0.1:18080/sign \
  -H 'Content-Type: application/json' \
  -d '{"url": "https://api22-normal-c-alisg.tiktokv.com/aweme/v1/feed/?aid=1233&count=10"}'
```

返回：
```json
{
  "ok": true,
  "compute_ms": 1.9,
  "headers": {
    "X-Khronos": "1792225189",
    "X-Gorgon": "8404ce5d0000…",
    "X-Ladon": "sJepPQxIOgktqp8Y…",
    "X-Argus": "/TFpsJmZMI6st5Oq…"
  }
}
```

## API

| 端点 | 方法 | 请求 | 响应 | 设备 |
|---|---|---|---|---|
| `/extract` | POST | — | `{ok, head8, tail18, frame_template, argus_available}` | ✅ |
| `/sign` | POST | `{url, body?}` | `{ok, headers, compute_ms}` | ❌ 纯离线 |
| `/health` | GET | — | `{status, argus_ready, stats, uptime}` | ❌ |

错误统一返回 JSON（`{ok:false, error}`），不挂断连接。

## 命令行客户端

```bash
python client.py refresh       # 抽材料（需设备）
python client.py sign "<url>"  # 离线签一签
python client.py bench 30      # 压测
python client.py health
# 服务不在默认端口时：TK_RPC_BASE=http://127.0.0.1:18081 python client.py …
```

## Python 客户端（代码内嵌零依赖示例见 client.py，requests 版）

```python
import requests

class TikTokSigner:
    def __init__(self, base='http://127.0.0.1:18080'):
        self.base = base

    def refresh_materials(self):
        r = requests.post(f'{self.base}/extract', timeout=60)
        return r.json()

    def sign(self, url, body=''):
        r = requests.post(f'{self.base}/sign',
                          json={'url': url, 'body': body}, timeout=5)
        r.raise_for_status()
        data = r.json()
        if not data.get('ok'):
            raise RuntimeError(data.get('error'))
        return data['headers']

s = TikTokSigner()
s.refresh_materials()   # 每会话一次
h = s.sign('https://api22-normal-c-alisg.tiktokv.com/aweme/v1/feed/?aid=1233&count=10')
```

## 性能（实测 2026-10-17，i7 主机）

| 指标 | 值 |
|---|---|
| 纯算计算 | 1.9 ~ 3.5 ms |
| HTTP 端到端 | 4.6 ~ 10 ms（p95 ≈ 22ms） |
| 压测通过率 | 51/51、30/30、10/10（100%） |
| 设备依赖 | 仅 `/extract` |
| 并发 | 单进程串行（extract 全程持锁，sign 无状态） |

## 材料说明

| 材料 | 来源 | 生命周期 |
|---|---|---|
| head8 (8B) | oracle token 解析 | 会话级（逐窗旋转） |
| tail18 (18B) | oracle token 解析 | 会话级 |
| frame_template (450B) | JIT 锚点重定位 + 帧捕获 | 会话级（含设备 ID f5、会话块 f24；khronos/f14 每签动态更新） |
| r3tail4 (4B) | oracle token 解析 | 会话级 |

### 帧模式注意（实测）

Argus 帧长随会话状态**动态变化**（观测 450B 与 404B、280 字符短 token 等模式）。
离线 Argus 链当前在 **450B 帧模式**逐字节闭环（6/6 已知 + 3/3 全新）；
`/extract` 捕获到非 450 帧时置 `argus_available:false`（G/L/K 不受影响），
服务端签 Argus 前有 450 长度保护，模板不符返回明确错误而非崩溃。
短 token（280 字符）模式为后续研究项。

### Argus e2e 注意（R349 实证）

离线生成的 Argus 因会话材料时效性，在线被服务端拒 ×2：
- **高保障场景**（写接口/风控敏感）→ `/extract` 刚抽的新材料后立即签
- **一般场景**（读接口/探测）→ X-Gorgon/X-Ladon/X-Khronos 三件套已 e2e 证实（R349 R2 通过）

## 目录

```
├── tk_material_rpc.py        # 主服务（extract 重定位+捕获 + 离线 sign）
├── client.py                 # 命令行客户端（零第三方依赖）
├── hooks/                    # 设备侧 hook（服务自动注入）
│   ├── tk_oracle_block.js    # oracle 签名 hook
│   ├── tk_live_reloc.js      # JIT 锚点自动重定位（跨 boot）
│   └── tk_live_iowrite3.js   # 帧捕获（锚点运行时注入）
├── scripts/                  # 纯算算法（自包含，含设备连接器）
├── materials.json            # 已验证的会话材料（450B 模式）
└── README.md
```

## 依赖

- Python ≥ 3.10；纯算部分**零第三方依赖**（标准库）
- `/extract` 需：`frida`（主机侧 pip）+ 魔改 frida-server（iPhone 侧 :27045）+ `tidevice`
- 环境变量 `IOS_DEVICE_UDID` 必填（fail-closed，防误连）
