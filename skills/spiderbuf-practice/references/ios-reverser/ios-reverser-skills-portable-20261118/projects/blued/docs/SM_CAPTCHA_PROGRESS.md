# 数美验证码（SmCaptcha）纯算进展（2026-11-05）

> **已被取代**。本文件写于"以为验证码在 Blued 主线"的阶段；后续全量抓包证明
> Blued 只调 `fp-it.fengkongcloud.com/deviceprofile/v4`，**不调验证码**。
> 请看 `SM_SCOPE_CORRECTION.md`（范围更正）与 `SM_CAPTCHA_PROTOCOL.md`（协议已全部还原）。


## 1. 结论：协议全通，fverify 参数待调

Blued 二进制里有 `/ca/v1/conf`、`/ca/v1/register`、`/ca/v1/fverify`、`castatic.fengkongcloud.com`，
且类名含 `SmCaptchaWKWebView` → **iOS 端用 WKWebView 加载同一套 H5 验证码**，
协议可直接复用 Qoder_Object 的 Web 版成品（`F:\ProBlemObjectSet\Qoder_ObjectProdemo2\sites\ishumei_com`）。

## 2. 已验证（带证据）

| 项 | 结果 |
|---|---|
| `conf` | `GET https://captcha1.fengkongcloud.cn/ca/v1/conf?organization=qRLrIEyYwqE1vOhOACQy&appId=default&model=slide&...` → **200 / code 1100 / riskLevel PASS** |
| `register` | 同上路径 → **200 / PASS**，返回 `bg / fg / k(base64 8B DES key) / l:8 / rid / bg_width=600 / bg_height=300` |
| 加密算法 | `base64(DES-ECB-ZeroPad(key, 明文))`（crypto.md Phase4 实证，pycryptodome 与 Node oracle 4/4 一致） |
| 各参数 key | `gt='ed4576ba'`、`sn='cfa425d6'`、`ox/sp` = register 的 `k`（base64→8B）或固定 `b06aad3b`/`735c85df` |
| ox 明文格式 | `[[x,y,t],...]` JSON；slide 用像素偏移 + 相对 ms（crypto.md 实证 `[[0,-21,0],[87,-13,100],...]`） |

**payload 结构（fverify）**：
```
organization, rid, captchaUuid, ox, sp, gt, sn,
protocol=207, sdkver=1.1.3, rversion=1.0.4, act.os=web_pc|ios, ostype=web, callback=sm_<ts>
```

## 3. 未解（本轮卡点）

`fverify` 稳定返回 `{"code":1100,"message":"success","riskLevel":"REJECT"}`。

已排除的组合（全部 REJECT）：
- 距离：195 / 197 / 199 / 203 / 205 / 275 / 309 / 315 / 337
- ox key：register.k（base64→8B）/ `b06aad3b` / `735c85df`
- gt 明文：13 位时间戳 / 4 位数字 / 4 位数字+4×null
- act.os：`web_pc` / `ios`

**因此缺口不在"距离猜错"，而在更基础的一层**，候选：
1. **缺口坐标语义**：`ox` 的 x 可能是"归一化 0~1"而非像素（crypto.md 说 slide 是像素，但需复核）
2. **`sp` 与 `ox` 是否应不同**：crypto.md 说两者明文相同，但实际可能有差异
3. **`sn` 的明文**：crypto.md 只说"如 300"，真实值未知
4. **缺少参数**：真机可能存在额外 query（如 `lang`、`appId`、`channel` 在 fverify 也要带）
5. **`gt` 的 `Mlwff()` 真实实现**：deobf.js 里未定位到定义

## 4. 图片分析现状

`bg` 600×300 常含**两个云/形状**（一个真缺口、一个干扰）。`fg` 是拼图块。
已验证的手工判断案例：某次 bg 左云单圆弧、右云双峰，fg 为单圆弧 → 缺口在左（x≈205）。
但即便如此 fverify 仍 REJECT，说明**坐标不是主因**。

## 5. 工具

`projects/blued/scripts/sm_captcha.py`：完整流程（register → 下载图 → 找缺口 → fverify），
内置 `find_gap()`（白色高亮列聚类 + 彩色模板匹配双策略）+ `desk()`（DES-ECB-ZeroPad）。
`artifacts/captcha/`：当前样本 bg/fg/rid/k。

## 6. 推进建议（按性价比）

1. **抓一次真机的 captcha fverify 请求**（需要让真机触发 4036002）—— 直接对照 ox/gt/sn 的真实密文，用 k 解密即可反推明文格式。这是最短路径。
2. 若拿不到真机请求，用 deobf.js 的 Node oracle：`globalThis.__crypto` 提取后，反解密真实 fverify（需要 Web 端跑一次带 captcha 的登录）。Qoder_Object 的 phase4 就是这么做的。
3. 检查 fverify 是否还需 `appId`/`channel`/`lang`（当前只带了 organization/protocol/sdkver/rversion）。
