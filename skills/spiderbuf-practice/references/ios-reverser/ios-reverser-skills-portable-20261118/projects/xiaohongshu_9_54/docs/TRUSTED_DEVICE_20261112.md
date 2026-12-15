# 可信设备深挖记录（2026-11-12）

## 1. 当前结论

**设备/认证层已经接近可信；内容/写接口的 `300011` 是账号级，不是设备 env 级。**

- 表设备真实 18 键 env 已解密并接入；
- 表设备真实 9.52 全层版本可完成 fresh login，`user_me` 200；
- 但同一会话 `user_posted` 仍 `461/300011`；
- 表账号 `risk_frozen` 可见 `frozen:true`（如 idx694）；
- 新手机号在新设备上 `user/register` 200，但注册后的 session 不被 `user_me`/`user_posted` 接受；
- `device_password` 登录可以返回 200 session，但内容接口仍 `-100`。

因此：“可信设备”不等于“可信账号/内容许可”。设备身份层已能过注册、激活、登录、`user_me`；内容层需要干净账号。

## 2. 证据

### 2.1 表设备真实 9.52 登录

`scripts/pure_ops/table_login_smoke.py --idx 693 --execute`

- prelude：5 条，update_device 200，engine True
- vfc 200 code=0，`user_exists:true`
- SMS 收到，check 200 code=0
- login 200 code=0，uid `6ae871c1…`
- `user_me`：**200 / code=0**
- `user_posted`：**461 / 300011**（账号异常）

产物：`artifacts/synth/table_login_smoke_693_113503.json`

### 2.2 表账号状态

- idx694：`user_me` 200，但 `"risk_frozen":{"process_id_list":[7705945223560174485],"frozen":true}`
- idx692/693/701：`user_me` 200，`user_posted` 均 461/300011
- 说明：这些表账号已经进入内容/账号限制；设备 env 换成真实 9.52 不能解除。

### 2.3 新手机号 + 新设备注册

`scripts/lead/register_new_account.py`（表 idx710/712，真实 9.52 env）

- vfc `user_exists:false`
- check `exists:false`
- `POST /api/sns/v4/user/register`：**200 code=0**
  - idx710：uid `6af0f922…`，session `1794454576…`
  - idx712：uid `6af0f91a…`，session `1794454670…`
- 但注册响应 session 直接打 `user_me`：`-1 viewerUserId is empty`
- `user_posted`：`-100 登录已过期`
- `device_password` 登录 idx712 首次 200，但之后 `-9143 更换设备后请使用验证码登录`；内容仍不接受。

产物：`artifacts/synth/token_engine_900710.json`、`token_engine_900712.json`

### 2.4 激活后的匿名 session

在 idx712 注册后调用：
- `POST /api/sns/v1/onboarding/uginfo` → 200
- `POST /api/sns/v1/user/activate`（after_register=1）→ 200，返回 userid `6af353a4…`、session `1794454777…`
- 用该 session 打 `user_me` → 460/-100；`user_posted` → -100

说明 activate 返回的是设备/匿名会话，不等同于可用的登录内容会话。

## 3. 这说明什么

1. **设备身份本身已经被服务端受理**：update_device、vfc/check/login、register、activate 都能 200。
2. **300011 是账号/内容层限制**：同一设备、同一真实 9.52 env，换账号仍 461；表账号全池大多如此。
3. **新号注册虽然 200，但注册后的会话生命周期不完整**：register session / activate session / device_password session 都不能直接打 `user_me` 或内容接口，需要补齐登录/确认步骤；这与设备 env 无关。
4. **“可信设备”要交付，必须同时提供**：
   - 设备侧：真实 18 键 env + 9.52/9.54 全层一致 + 单一 keypair/计数器；
   - 账号侧：干净账号 + 可用的登录内容会话（不是注册响应 session，也不是 activate 匿名 session）。

## 4. 下一步（按优先级）

1. **先解决新账号注册后的 session 生命周期**：
   - 确认 `register` 后是否必须 `login/code` 或 `login/device_password` 之外的确认步骤；
   - 用新号重发 vfc 后取最新 SMS（当前 `sms_poll` 的本地时区过滤会拿到旧码，需按服务端 `code_time` 解析）；
   - 目标：新号 register → 完整 login → `user_me` 200 → `user_posted` 200。
2. **干净账号**：不要再用表内已被 300011/frozen 的账号做“可信”验证；表账号只能用于设备侧兼容性测试。
3. **设备侧继续**：
   - 将 18 键 schema 接到新合成设备生成器；
   - 统一 activate/login/register 的安装 keypair（已完成）；
   - 计数器跨 prelude/login/actions 持久（未完成）。
4. 只有“干净账号 + 完整 session”通过 `user_me`/`user_posted` 后，才做单次写动作验证；现在不做批量 like/follow。

本次没有发出 like/follow 写请求；只做了注册、登录、`user_me`/`user_posted` 只读检查。
