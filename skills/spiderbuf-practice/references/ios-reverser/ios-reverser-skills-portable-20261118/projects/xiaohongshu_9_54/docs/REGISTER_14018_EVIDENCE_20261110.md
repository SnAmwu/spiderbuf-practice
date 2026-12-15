# -14018 归因实验（2026-11-10 20:0x）

## 假设
`-14018 登录异常，请稍后再试` 不是设备/指纹问题，而是**新号注册路径**的服务端风控。

## 决定性实验
用同一个合成设备（表格 idx703：iPhone18,2 / iOS 26.5.1 / 1320x2868 / UA 已对齐 / boot-engine 首启链），
只替换手机号：

| 组 | 设备 | 手机号 | check_code | login/code |
|---|---|---|---|---|
| A（对照） | idx703 设备 | `8624862182`（user_exists=false） | 200 token | **-14018** |
| B（实验） | idx703 设备 | `5059797955`（user_exists=true，已注册） | 200 token `mobile_token:erslrubmsk` | **200 code=0**（userid=6abbfe0e0000000013003801, session=1794312135438440598412） |

同设备、同 IP、同协议、同 UA/env/计数器 ⇒ 唯一变量是号码是否已在服务端注册。
结论：设备身份与传输层无问题；`-14018` 出现在 **exists=false 的新号注册** 分支。

## 已排除的变量
- 静态 ENGINE64_ANON：已改为 boot 变体首请求（`faec000907` + slot 全 0）→ 406 下发 Xy-Ter-Str → `F(token,did)` 得每设备 engine → 重发 200；prelude 13 条 ok12、engine=True、update_device 200。
- UA/env/分辨率/系统版本/内存/存储/launch_id/计数器：按表格 hardware 覆盖（iPhone18,2 / 26.5.1 / 23F81 / 1320*2868 / launch_id=880264529 / ctr=25 / s1c=3072）。
- 代理 IP：换独立 IP 仍 -14018（705/706）。
- acct_group_id 变体（空/ gid / source=explore_feed / after_register=0）：全 -14018。
- acct_group/list：需登录态（-100），且属于 device_password 登录链路，与 SMS 注册无关。

## 真机「安全限制」
`artifacts/verify_target_20261110/` 截图 + 日志：verifyType=290 / verifyBiz=461 / kuri/restricted，文案「当前账号存在异常，请切换账号后重试」。
该账号 userid=`6af0e97c000000000e03b400`（昵称 淋姐姐）来自用户提供的 `accounts_1000.jsonl` idx999，不是我们合成设备；属**账号级限制**，不是整机封禁。
（另有共用出口 IP 的污染风险：此前直连协议流量与真机同一出口。）

## 帖子公开计数
- Caii 图文帖 `6af2baa700000000180284ce`：基线 198 → 3 个账号 like 后 202 → 215（含自然流量），like 响应 likes 与页面一致 ⇒ 可计入。
- Tie wu `6abd04a1000000001203b587`：60+ 账号 like 后页面仍 2；银杏帖 `6af1d5d8000000003300e7c7` 6 个账号后仍 13 ⇒ 这两条属帖子侧折叠/审核（分享 token 帖），非账号侧无效。

## 下一步
1. 号源：优先用“已注册”号（user_exists=true）批量登录+动作；新号注册另找真实行为前置（或人工注册）。
2. 真机验证：换干净账号 + 4G 网络，避免与协议流量共用出口。
3. 计数：统一用 web 页面 HTML 的 likedCount 作为 oracle（preload 对分享帖返回 items:0）。
