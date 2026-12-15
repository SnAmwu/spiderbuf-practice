# 四神签名规则（examples/sign_headers.py）

## 调用

```bash
python examples/sign_headers.py --materials device/materials.json \
  --url "https://api22-normal-c-alisg.tiktokv.com/aweme/v1/user/follower/list/?<query>" \
  [--body "..."] \
  [--send --cookie "<Cookie>" --proxy http://127.0.0.1:7892]
```

输出四个头：`X-Khronos` / `X-Gorgon` / `X-Ladon` / `X-Argus`。

## 规则（必须遵守，否则 200/0B）

1. **X-Khronos = materials.json 里的 kh**（frame f12//2，不能自铸当前时间）；
2. **counter**：每次签名使用 `材料 counter + 2`，签完回写（脚本自动）；
3. **query**：从完整 URL 中 `?` 之后取原文；Gorgon/Argus 都对 query 计算；
4. **body**：
   - GET 无 body → `--body` 留空；
   - 有 body 的 POST → `--body "<原始body>"`，且实际发送必须与签名 body 完全一致；
5. **身份绑定**：materials 来自哪台设备会话，URL query 的 `device_id/iid/设备参数` 就必须是哪台；跨设备会 200/0B；
6. **Cookie** 与设备签名独立，可来自另一登录会话（`--cookie` 传入）；
7. **速率**：请求间隔 ≥25s；连续快速请求会被风险采样拒绝（200/0B），冷却后恢复；
8. 代理：请使用贵方自己的可用出口；示例默认 `127.0.0.1:7892` 仅为本项目环境。

## X-Argus 本地计算链（脚本内部）

```
materials.frame_template
 → patch_frame(kh, query, counter+2, f3/f31 原值)
 → ks=SM3(SK‖LE32(rand2)‖SK) → fill_piece → B=fill[::-1] → T=TLoop(B)
 → TC → B2 → s2 → X → payload(r3f+s2+X+Y)
 → AES-128-CBC 信封 → base64 = X-Argus
```
X-Gorgon / X-Ladon / X-Khronos 不依赖材料，纯算法（见 scripts/）。
