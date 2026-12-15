# 账号0 真机登录 + 动作生效核验（2026-11-09）

## 账号
| 字段 | 值 |
|---|---|
| 导出行 | accounts_1000.jsonl idx=0 |
| 手机号 | +1 6204161955 |
| user_id | 69ee0218000000000103c402 |
| 昵称 | 纯爱战士（小红书号 63590272398，0 关注 / 0 粉丝 / 0 获赞） |
| device_id | A4A86D77-FD4E-42AA-B450-E286166ABF79（本机设备） |
| gid | 7f74100a4825575821248e6a8601bf4f54cf9818473595767738185e |
| sid（登录后） | session.1794207381465346702587 |
| id_token（登录后，xy-common-params 内） | VjEAAJQWIJYYgK/TePRJ4a1M7PHNsqr0lnawFr/qcqPL5sFu6loBHFqNPY3099W/ck4L39FDhSqm58xGekETOFkqkAhH09PBwW3eXPd3kuGdE3/4bAD204cWS5YUs5IWYMMA8YoU |

## 登录路径
- `xhsdiscover://login` 打开验证手机号页（+1 620****1955），App 自动下发 SMS。
- sms8 收码链接取得验证码 `141994`（2026-11-09 14:56:08 发出，5 分钟有效）。
- 登录在 14:56:21 前后完成：keychain growthInfo `user_id` 由旧设备账号 `6aa8007d…` 变为 `69ee0218…`，gid 更新，新 sid 出现。
- 事实记录：`lead_entercode.js` 未能找到 UITextField（win 数 1，无输入框），验证码其实没有被脚本填入；App 自行完成登录（触发机制未完全定位，疑 login 页上报/自动填充）。

## 动作核验（当前账号0 会话）
- follow：`[[XYUserFollowInteractor alloc] init]` → `followWithId:64e8c1060000000001011912`（秋同学）→ ret=0x284302740。
- like：`[[XYPodcastModule.PodcastDoubleTapLikeElement alloc] init]` → `performLikeAPIWithNoteId:6adf6239000000000d032a43`（“我嘞个反差萌.”）→ ret=0x280d34060。
- 深链 `xhsdiscover://item/discovery.6adf6239…` 后截图 `artifacts/login0/act1_note3.png`：
  - 顶部「已关注」→ 关注生效；
  - 底部心形红色实心、1.9万 → 点赞生效；收藏 5591、评论 76。
- 自页截图 `artifacts/login0/own_page.png`：纯爱战士 / 编辑主页 → 账号0 已登录。

## 1000 账号导出状态
- 导出 sid 全部失效：`sample_badge.py` 抽 13 个账号 → 13/13 badge `code=-100 登录已过期`（设备自身 sid 同端点 code0）→ 与 IP/签名无关。
- 代理（siyetian）认证可用（admin1234/admin1234，`admin:admin1234` 407）。
- password 登录（`/api/sns/v4/user/login/password`）纯协议 406：需 App 自身 shield（path 绑定），账号材料不能直接构造。

## 文件
- `artifacts/login0/kc_after_20261109_145825.jsonl`（登录后 keychain 13 条）
- `artifacts/login0/urlproto_after_login.jsonl`（当前完整请求头族，25 头）
- `artifacts/login0/own_page.png`、`artifacts/login0/act1_note3.png`
- `hooks/lead_act1.js`（动作脚本）、`hooks/lead_act_probe.js`（ABI 探测）
