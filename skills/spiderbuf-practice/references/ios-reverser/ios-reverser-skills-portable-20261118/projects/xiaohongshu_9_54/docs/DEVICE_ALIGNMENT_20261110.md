# 真机首启对齐审计（小红书 9.54 / com.xingin.discover）

> 目的：按用户 m16151 要求「完整和真机对齐，不要丢失缺少 log 或者前置」，逐项核对纯协议前置序列与真机零态首启抓包，并修复偏差。
> 证据：`capture/xhs954_zero_fullcap_20261109_2245.jsonl`（真机零态全量 hreq 1215 条，30s 首启窗口）
> 模板：`artifacts/zero_state/launch_api_templates.json`（68 条 API）
> 复跑：`python -m scripts.pure_ops.full_launch --seed <n>` → `artifacts/synth/full_launch_<n>.json`

## 1. 请求集与顺序（A）
- 真机首启 30s 窗口 API hreq = **68 条**；模板 68 条，**集合与顺序完全一致**（switch_config → growth → update_device → ads/apple/record → uginfo → activate → device_params_info×N → … → preload → signal_report → … → media/v1/upload/permit?scene=xhslog_crash → capa/configlist）。
- 复跑输出 69 条 = 68 + update_device 二次重发（零槽 406 → token → engine → 200）。

## 2. 已对齐的签名/头时序（A）
| 字段 | 真机实测 | 修复 |
|---|---|---|
| `xy-common-params` 的 `launch_id` | 全流程恒定 `815924232` | 改为每次 prelude 常量（不再逐请求随机） |
| `x-mini-mua` 的 `c` | 逐请求 +2（17,19,21,25…325） | `ctr=17+2i` 逐请求传入并重签 |
| `x-mini-s1` 计数器 | 前 2 字节 LE = 2304,2560,…（+256/次） | `s1c=2304+256i` 逐请求传入 |
| `xy-common-params` 的 `t` | epoch 秒，逐请求递增 | `int(time.time())`（已符合） |
| `Content-Length` | 与实际 body 一致 | 发送时统一改写；GET 删除 CL/CT |
| shield | 每请求整头重算 | 保持（122 anon shield + engine 槽位） |

## 3. 请求体补齐（B→A 逐项）
| 端点 | 真机行为 | 修复状态 |
|---|---|---|
| `POST /api/sns/v1/ads/apple/record` | body 含 idfv | 补 `idfa=000…&idfv=<uuid>` → **200 code=0** |
| `POST /api/push/empty_push/badge` | 需 userId/name | 补 `userId=<did>&name=badge` → **200 code=0** |
| `POST /api/sns/v1/system_service/signal_report` | JSON 数组 | 试 `[]` / `[{...}]` 仍 **400 JSON parse**（schema 未采到） |
| `GET /api/sns/thoth/decision/result` | 真机有请求 | 我们的 GET 仍 **404**（路由/参数待查） |
| `GET /api/sns/v1/user/login/validate/device-password` | 仅已登录设备发 | 新设备无 user_id → 400（合理，真机新设备也不该发） |
| `POST /api/multilanguage-query/i18n/cdn-url` | form project_key | 补 `project_key=0&project_version=1&lang=zh-CN` → 仍 400（参数类型待查） |
| 其余 60+ 端点 | 空体或已补 | 已按模板发送 |

## 4. APM / 日志上报
- 真机 CRN 抓包未覆盖 APM/log（hook 层限制），但二进制证据：`apm-fe.xiaohongshu.com/api/data`、`apm-native.xiaohongshu.com/api/collect`、`vesta.xiaohongshu.com/api/infra/log/upload`、`/api/infra/log/ackCompleted`、`/api/infra/v2/log/ackCommand|failed`、`media/v1/upload/permit?scene=xhslog_crash`。
- 当前 prelude 已发 4 条 telemetry：
  - `apm-fe/api/data`（`biz-type: apm_fe`, `batch: true`, body `[]`）→ **200 code=0**
  - `apm-native/api/collect`（body `[]`）→ 200 code=-1
  - `vesta/api/infra/log/upload`（body=真实 logFileV2 加密帧）→ **400**
  - `vesta/…/ackCompleted`（body `{}`）→ 400
- **新交付 `scripts/pure_ops/logfilev2.py`**：按 `docs/LOGFILEV2_FORMAT_9_54.md` 还原的 logFileV2 帧构造器
  - 帧头 `02 + BE16(count)`；entry=`02 + 00 41 + 65B 临时 P-256 公钥 + BE32 dlen + data`
  - data = `AES-128-CBC(整 16B 块)` + clear_tail；key/IV=`ECDH(d_e, 内置服务器公钥)[:16]/[16:32]`
  - 服务器公钥：`BJNgwnvpC+zya9aAHdHcEKIDxSdnqmJT16HXAknby6CgDsaf7IgoqBGiVB8LeIYfSxZg8pMmx7jKoV9EOR/gCXo=`
  - 压缩：deflate + `Z_SYNC_FLUSH`（尾部 `00 00 FF FF`）
  - 自检：构造→解析帧长一致（`frame OK`）
- 400 原因（B）：`/api/infra/log/upload` 的真实上传契约（multipart/授权头/文件名、ackCompleted 的 log id 字段）未从静态拿到，需真机抓一次成功上传（或补齐 fields）。

## 5. 当前状态汇总
- 复跑 `seed=777003`：69 条请求、**ok=64**；engine=True、token 取得、update_device 二次 200。
- 非 200：`signal_report`×2(400)、`thoth/decision/result`(404)、`device-password`(400，设计如此)、`i18n/cdn-url`(400)、`vesta log upload/ackCompleted`(400)。
- 43 条 `code=-100 登录已过期` 属**新设备未登录**预期（真机未登录态同样会 -100；差异需真机响应码对照才能下定论）。
- 与真机一致项：请求集/顺序、launch_id、mua.c/s1 双计数器、t、Content-Length、shield 重算、APM 上报、log 帧格式。

## 6. 未解与下一步
1. `signal_report` JSON schema、`i18n/cdn-url` 参数类型、`thoth/decision/result` 路由 → 需从真机响应/其他 capture 或反汇编补。
   - 追加探测（seed 777004）：`signal_report` 的 `[]` / `[{name,value,ts}]` / `{"signals":[]}` 均返回 **406**（form-encoded 为 415）；`i18n/cdn-url` 的 `project_key=1` / `project_key=xhs` / JSON 变体均 **406**；`thoth/decision/result` GET/POST 均 **404**。判读：这两条在 edith 上需要额外的内容级校验（或本设备未取到所需前置材料），不是简单补 body 可闭环。
2. `vesta log upload` 契约 → 真机抓一次（需有登录态设备，日志上传在 homefeed 首次上报时触发）；静态字符串只有 URL，无 multipart 字段名/授权头。
3. 43 条 -100 的响应码需真机对照（目前只有 hreq，无响应体）。
4. 公开计数问题（账号级动作已落库、公开 likedCount 不涨）另案处理：`docs/NEW_TARGET_50_20261110.md`、m16033/m16061 记录，倾向「账号行为被折叠/影子记录」或目标笔记折叠，需干净的对照账号做判别实验。
