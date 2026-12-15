# 码上爬平台状态（2026-12-15 终态判定）

## 平台后端故障证据链（与 glidedsky 同型）
1. GET /register/ 200 正常（静态页活着）
2. POST /register/ 恒 500 —— 空 POST/错码/全字段三种输入均 500 → 服务端未捕获异常，非输入问题
3. GET /login/ 返回"获取二维码失败，请稍后重试"（13字节，登录上游服务挂）
4. POST /send_verification_code/ 返回 200 {"status":"success"} 但邮件从未投递（2026-12-15 三次发送 0 封到达；12/9 的 735071 曾到达证明邮箱链路本身通）

## 结论
- 注册链路：视图层 500 + 邮件投递队列死 → **无法完成注册**（验证码有效也无意义）
- 用户已指示"不行的先不用管了"（2026-12-14，指 QQ 邮箱投递）——本轮扩证：是平台服务端全故障

## 恢复探测（每轮 ≤3 分钟）
- 探测点：POST /register/ 空 POST 是否返回非 500（200/302 即恢复）
- 恢复后流程：battle_plan.md 作战序列 → 发码 → Firefox QQ 邮箱 UIA 读码（见 skill 蒸馏）→ 注册 → 18 题爬塔

## 已就绪资产（恢复即可用）
- battle_plan.md（18 题作战计划，6 题预破：题5/11 wasm 16358+a+b//3、题13/14 XHR hook、题16 JSVMP btoa(h5st+t)、题17 字体模板）
- encrypt.wasm / font_decrypt_template.py / mashangpa_creds.json（凭据草稿）
- 验证码读码链路已打通：computer-use 控制 Firefox QQ 邮箱 → UIA 树搜索（本轮 12/9 邮件实测成功捕获 735071）
