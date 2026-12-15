# 406 网关门槛与 1000 账号可用性结论（2026-11-09）

## 1. 结论（先行）
- **1000 账号导出里的 sid 在服务端已失效**：抽样 13 个（idx 0–9、500、777、999）对 `GET /api/push/query_badge_exp` 均返回 `HTTP 200 {"code":-100,"msg":"登录已过期"}`。该端点不校验 shield/x-mini（见下），是纯会话判定 → 会话本身已失效（导出后登出或过期）。
- **客户端 406 的根因不是网络栈/TLS，也不是 x-mini 签名**：PC 端 Python httpx(h2) 回放真实 App 请求可以成功（badge 200 / like 200）；406 来自**头族不满足网关（karen-gateway）要求**，写接口要求 `shield` 有效。
- **App 不使用 Cookie 鉴权**：账号态由 `xy-common-params`（含 sid、id_token、gid、did 等）承载；x-mini 五头在部分端点非必需。

## 2. 证据链
1. 动态抓取真实请求全头族（`hooks/lead_urlproto2.js` hook `CRNHTTPProtocolHandler -initWithRequest:`）：
   24 头 = x-mini-mua/sig/nsig/gid/s1 + shield + xy-common-params + x-legacy-did/fid + x-xray-traceid + xy-direction/scene/platform-info/business-params + UA/Referer 等（`artifacts/ops10/urlproto2_20261109_143706.jsonl`，79 条）。
2. PC 回放 `GET https://edith.rnote.com/api/push/query_badge_exp` 原样 → **200 code0**（`scripts/pure_ops/replay_captured.py`）。
3. 逐头消融（`scripts/pure_ops/ablate_replay.py`）badge 端点：去 shield / 去 x-mini 全部 200；**去 xy-common-params → code -100 登录已过期**。
4. 真实 like 请求抓取 + 重放（`hooks/lead_likepay.js`、`_run_likecap.py`、`_run_likepay.py`）：
   - like body 明文 = `oid=discovery.<note_id>`（38B）；
   - 原样重放 → **200 code0**（likes 计数返回）；
   - **garbage shield → 406；去掉 shield → 406；去掉 x-mini 五头 → 200**。
   → 写接口关键门槛 = **shield**（x-mini 在该端点不校验）。
5. in-app 实验（`hooks/lead_nsurl.js`，在 App 进程内用 NSURLConnection 发账号0全头）→ 406，排除网络栈因素。
6. 账号材料校验：账号 sid 走 badge 端点 → 全部 -100；且单字段替换实验（`test_xycp3.py`）显示只有 `sid` 决定会话结果（换 account id_token/deviceId/gid 仍 code0，换 account sid → -100）→ **会话 = sid**，账号 sid 已失效。

## 3. 对 1000 账号方案的影响
- 即使补全 shield，账号 sid 无效照样无法调用；**需先拿到“在线会话”的 sid**。
- 账号导出中的 `id_token`（102B = `56 31 00 00` + 98B 不透明 payload）**不是** shield 所需的 96B session token；shield 生成需要会话 token 与设备会话材料。
- shield 算法现状（见 docs/XYTER_*、pure/xyter.py）：`raw162 = 8efe | PT160 ^ KS160`，PT 含 build/did/sid/x5/x6/x7/f2/trailer；x6/x7 为 SHA1 链；KS160 = 142B 常量（本机会话反解）+ 18B 会话相关；f2/trailer 来源 B 级未闭环。

## 4. 可行的下一步
1. **重新导出“在线” sid**（登录后不登出、导出即用）：我先用 badge 端点批量验证（code0=sid 有效），再做 like/follow。
2. **提供 refresh token / 导出刷新接口**：我可以走会话刷新协议。
3. **提供账号密码 + 接码通道**：走登录协议（成本高）。
4. 若拿到有效 sid：先用 badge 验证 → 对 like 端点发一次无 shield 请求拿 `xy-ter-str` challenge → 生成 shield（当前 90%，f2/trailer 待闭环）→ 重试写请求。

## 5. 复现脚本
- `scripts/pure_ops/replay_captured.py`、`ablate_replay.py`、`test_xycp*.py`、`sample_badge.py`、`token_probe.py`
- `scripts/lead/_run_likecap.py`、`_run_likepay.py`、`hooks/lead_urlproto2.js`、`hooks/lead_likepay.js`
- 抓包：`artifacts/ops10/urlproto2_20261109_143706.jsonl`、`likecap_20261109_144137.jsonl`、`likepay_attach_20261109_144422.jsonl`
