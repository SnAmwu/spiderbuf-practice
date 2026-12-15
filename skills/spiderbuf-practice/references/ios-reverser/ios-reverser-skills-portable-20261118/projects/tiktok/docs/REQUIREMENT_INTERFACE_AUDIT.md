# 需求接口与判官核查（2026-10-16，R314）

## 1. 需求原点（`artifacts/tiktok需求.MD`）

需求：**给定 `device_info` + `cookies`，产出请求签名头 `x-gorgon` / `x-ladon` / `x-argus`**。需求给了两个"类似签名效果"的真实样本：

| # | 接口 | 方法/体 | 用途 |
|---|---|---|---|
| 1 | `/aweme/v1/user/follower/list/` | GET（无 body） | 读粉丝列表 |
| 2 | `/aweme/v1/commit/follow/user/` | **POST，带 body**（`action_time=…&is_network_available=true&type=0&user_id=…`） | 关注（写） |

另外项目里有两条**参考判官样本**：`artifacts/fans_url.json`（follower/list）、`artifacts/send_message.json`（**`/v1/message/send/`**，IM 服务风格 URL：`aid=1233&device_platform=iphone2619486&version_code=4380`）。

⇒ **最终要打通的是写接口，最可能是 `/v1/message/send/`（发私信）**；读接口（follower/list）是低风险验收代理。

## 2. 本轮核查结果（用 XG 纯公式逐字节对拍）

| 样本 | 结果 |
|---|---|
| 需求样本 1（follower/list） | ✅ **MATCH**（VER4=`21090304`，body 槽=00000000） |
| **需求样本 2（commit/follow/user，带 body）** | ✅ **MATCH**（body 槽=`MD5(body)[:4]`）⇒ **README 里"有 body 分支无样本文件"这条未闭项现在逐字节证实** |
| `fans_url.json` | ✅ **MATCH**（VER4=`21090304`） |
| **`send_message.json`（`/v1/message/send/`）** | ❌ **不匹配**：逐字节坐标下降反解 PT **无法收敛到 0 距离**；最优 PT 显示异常槽 `PT[4:8]=001800ef`（其余样本恒为 `00000000`） |

**新结论**：`/v1/message/send/` 这条**最终目标接口**的 Gorgon **不服从**其它样本已验证的 PT/CE0 模板（VER4=21090304 + 常量槽 0000 + CE0 模板）。候选解释（未定）：
- 该 IM 端点是**另一套 PT 模板/VER4**（其 URL 形态、`version_code=4380`、`device_platform=iphone2619486` 都与其余样本不同族）；
- 或该样本的 **CE0 非模板值**（4 个未传输字节的假设失效）；
- 或确实是另一套算法分支。

⚠️ **这条直接影响最终目标**：在拿到 `/v1/message/send/` 的更多真样本并确定其 PT 模板之前，不能声称"最终接口已覆盖"。

## 3. 另一条覆盖性遗漏

项目的 e2e 判官**只跑过读接口**（follower/list，`scripts/tk_e2e_probe.py`、`tk_r248_e2e_reuse.py`）；**两个写接口（关注、发私信）从未做过 e2e**。技能库 S-11 明确警告："首页软校验 e2e 当还原完成 → 首页放过 ≠ 写接口硬校验"。⇒ 即使纯算全部闭合，也必须用写接口设判官。

## 5. R314 结论：最终接口**不需要**单独的模板（假设被否定）

用活 oracle 对 4 种 URL 形态各签一次并做 CT 反解（坐标下降），**全部成功**：

| URL 形态 | PT 反解 | PT 模板 |
|---|---|---|
| **`/v1/message/send/`（IM/最终目标形态）** | ✅ 成功 | `md5(q)[:4] \| 00000000 \| 00000000 \| 21030205 \| BE32(kh)` |
| `/v1/message/send/` + params | ✅ 成功 | 同上（**slot4:8 仍全零** ⇒ oracle 的 params 参数不进 Gorgon 的 body 槽） |
| `/aweme/v1/commit/follow/user/` 形态 | ✅ 成功 | 同上 |
| `/aweme/v1/feed/`（对照） | ✅ 成功 | 同上 |

⇒ **目标构建（43.8.0/438034）对所有端点用同一套 Gorgon 模板**，"最终接口是另一套模板"的假设**否定**；无需为写接口另做算法分支。

**`send_message.json` 异常的归宿（未解但已降级）**：联合反解（PT 20 字节自由 + CE0 常量 4 字节自由）最小距离只到 **3/20**，未收敛 ⇒ 差异不止 PT 槽与 CE0 常量，属于该样本**那个构建/配置**的差异（该样本 `version_code=4380`、`iOS 26.6.x`，与目标构建不同代）。**它不是端点属性**——同一端点在目标构建上完全正常。待办：如需彻底解释，取一份同代构建的 IM 样本再比；否则按"构建级配置差"归档。

**勘误（R321 自查）**：本节原写"pad 随签变化"为**误标**——变化字节是 CE0[7]/CE0[3]（nonce）；4 签实测 CE0[1]/CE0[6]（pad）恒 `a8,80` ⇒ pad 是会话级常量（旧记录 0080/本次 a880），按可配置常量交付；`ce0_from_gorgon` 模板重建 4/4 成立不变。


## 4. 工具沉淀

本轮做出一个通用工具（inline，未落脚本）：**XG PT 逐字节坐标下降反解**——利用 XG 变换的位置局部性（`PT[i]` 仅影响 `CT[i-1], CT[i]` 及首尾进位），可在无逆函数的情况下从任意真实样本反解 PT，用来核对"PT 模板假设"。反解 `fans_url.json` 成功、`send_message.json` 失败，即上表结论。
