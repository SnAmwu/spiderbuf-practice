# 咪咕视频 `com.wondertek.hecmccmobile` — iOS 逆向子项目

> 真机 iPhone 7 Plus / iOS 15.8.8 / Dopamine 3.0.4 rootless。
> 入口：冷启动 spawn + 魔改 frida `systemagentd@27045`，hook 系统 `libboringssl` 抓数据接口明文。
> 现状（2026-08-21）：**6.6.25 冷启动已出业务明文**。播放 `playurl`、首页 display/recommend、节目 datavo、passport、搜索均已见到。细节见 `docs/data_apis_first_pass.md`。

## 目标说明

- Bundle：`com.wondertek.hecmccmobile`（Wondertek / 咪咕视频 6.6.25）
- 网络栈：业务走系统 `libboringssl`（http/1.1 + 少量 h2）；进程内还有 `Cronet` / `Tquic` / `LibNetWork`
- 抓包路径：纯原生 Interceptor → `SSL_write`/`SSL_read` + 离线 HPACK

## 入口

```bash
# 抓包（spawn 挂起态先装 hook 再 resume；只连 27045）
.venv\Scripts\python.exe projects\miguvideo\scripts\capture.py 180
.venv\Scripts\python.exe projects\miguvideo\scripts\parse_flows.py
```

- `hooks/ssl_capture.js`：系统 + 自带 SSL，延迟补钩，`pthread_getname_np` 清洗
- `scripts/capture.py`：spawn，实时打 H2 `:path` / HTTP/1 请求行
- `scripts/parse_flows.py`：还原完整 req/resp → `artifacts/flows_full.json`
- `capture/`：jsonl；`artifacts/`：summary / flows
- 动态参数谱系：`docs/dyn_params.md`（`l_s` / 搜索 `sign` 已对拍；playurl / mrule 未闭合）
- 已对拍生成：`.venv\Scripts\python.exe projects\miguvideo\scripts\gen_known_signs.py`
- **喜剧纯协议**（不连真机）：`.venv\Scripts\python.exe projects\miguvideo\scripts\comedy_client.py` → `docs/comedy_protocol.md`
- **带 sign**：`.venv\Scripts\python.exe projects\miguvideo\scripts\signed_client.py`（搜索 SHA256 + H5 `signN`；iOS playurl v1 未对拍）→ `docs/signed_protocol.md`

## 红线

- 只连 27045，禁 `get_usb_device` / `--set-default`
- 本机魔改 agent 无 ObjC bridge，不走 swizzle / objection
- e2e 不高频重试无效请求
