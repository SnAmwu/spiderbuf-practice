# CHANGELOG

## v1.0 — 2026-10-20

首个 device_info 纯算四神交付包：

- 新增 `scripts/tk_argus_deviceinfo_pure.py`：只凭 `device_info + url + khronos` 生成 X-Argus（lane-B / 280 字符），
  不再需要 frame/counter/r3tail/head8/tail/state/key16 等会话材料；
- X-Gorgon（含 body 分支）、X-Ladon、X-Khronos 纯算随包提供；
- 甲方需求样本 held-out 逐字节验证：X-Gorgon 2/2（GET + POST body 86B）、X-Ladon 2/2；
- 离线验收：`python verify_all.py` → **5/5 PASS**；
- 在线验收（开发侧）：纯四头请求 `200 / 91397B / status_code=0 / total=12`；负对照（缺/坏单头）均 `200/0B`；
- 交付内容：README、SIGN_USAGE（详细 API/公式/示例）、VERIFICATION（证据与边界）、示例脚本、device_info 样例、校验和。

### 已知边界
- 适配 TikTok iOS 43.8.0 / 438034 / aid=1233（lane-B 280 字符 token）；其它版本/长族需重新标定；
- POST 写接口的线上验收未由本包执行（body 分支已用甲方 POST 样本逐字节验证）。
