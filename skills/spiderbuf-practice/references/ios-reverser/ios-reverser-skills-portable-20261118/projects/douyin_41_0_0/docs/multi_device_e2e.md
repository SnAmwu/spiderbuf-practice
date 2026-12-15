# 新设备可用性 e2e：纯协议新设备身份拉 feed（可重复）

> 版本锚点：App 41.0.0 (410017)，bundle `com.ss.iphone.ugc.Aweme`，aid=1128。
> 证据时间：2026-11-16 17:50（主机出网，无真机/模拟器/浏览器；单 IP 155.117.84.94；HTTP/3 经 curl_cffi）。
> 前序：`docs/register_pure_protocol.md`（纯协议注册，newC1 已发号）+ `docs/feed_pure_protocol.md`（游客 feed 纯协议 200）。
> 本文件补齐目标①+②的闭环证据：**纯协议造两台新设备 → 各自用新身份拉 feed → 服务端按「已注册新设备」受理**。

## 1. 结论

| 项 | 结果 |
|---|---|
| 新设备 #1（newC1） | did=`2310553573808000` / iid=`2310553573812096`；feed `200`，protobuf 解析出 **6 条 aweme** |
| 新设备 #2（newC2） | did=`3577190970036060` / iid=`3577190970040156`；feed `200`，protobuf 解析出 **6 条 aweme** |
| 对照（游客，不带设备身份） | `200`，解析出 **10 条 aweme** |
| 服务端受理证据 | 两次设备 feed 均收到 `set-cookie: odin_tt=<128 hex>; max-age=31536000; domain=.amemv.com`（游客对照 **无** set-cookie） |
| 签名依赖 | 全部签名头本地纯算（x-khronos/x-argus/x-ladon/x-helios/x-gorgon/x-ss-stub），**未带**任何 ticket-guard / x-medusa / TEE 头 |
| 设备身份载体 | query `device_id/iid/klink_egdi/cdid` + header `x-tt-dt=<device_token>` + cookie `install_id/ttreq/store-region(-src)` |
| 结论 | **新设备身份被 feed 端点接受，行为可重复（2/2）**；feed 不强制 x-medusa（与注册端点不同） |

## 2. 设备材料摘要（来自注册快照，token 打码）

| 项 | 新设备 #1 | 新设备 #2 |
|---|---|---|
| 注册快照 | `artifacts/register_pure_newC1_20261116_174552.json` | `artifacts/register_pure_newC2_20261116_175034.json` |
| 注册 logid | `20261116174553E09EF109F5C9B6400C1D` | `202611161750341663986A6BBAC01D4EBC` |
| device_id | 2310553573808000 | 3577190970036060 |
| install_id | 2310553573812096 | 3577190970040156 |
| new_user | 1 | 1 |
| device_token | `AAAV6PHI…W2SII2HDU`（125 字符） | `AAAWGXMM…JVOJQ5S`（125 字符） |
| klink_egdi（注册响应换发） | `AAK5P7cz6j7lNX4cFaI1d3JHn6JYd-Sbrhf3cfPdGAu1YURJIKrQfE4k` | `AALR8tO2YmBegyNutlkiKGz2Vtg043zLx0QO3vJXsFbIBvrJBxJqqDO0` |
| cdid（注册请求画像） | `F0D01721-D39B-420A-91B3-C2CBB804B796` | `110149A2-F71A-48C5-A9E7-3F2CDA098E3B` |
| vendor_id | `A4FB5472-928A-4F72-B4D2-6965FB4D9D0A` | `65023AEF-1CDF-48F1-93B6-A5284ADCDF65` |
| ttreq（注册响应 set-cookie） | `1$77d402c4…` | `1$ab313ef8…` |

> 两台设备的注册均用 `register_pure.py --profile new --variant C --source artifacts/flows_tgaddr2.json:89`：
> 画像字段（cdid/vendor_id/时间/egdi）全新纯算，仅 x-medusa/cookie 复用同一安装的抓包值（x-medusa 纯算未完成，见 task-14）。

## 3. 请求构造（feed）

- URL：`POST https://api3-core-c-lq.amemv.com/aweme/v2/feed/?<base_query>&device_id=<did>&iid=<iid>&klink_egdi=<egdi>&cdid=<cdid>`
  - base_query = `scripts/feed_fetch.py:FEED_QUERY`（游客纯协议已验证的 36 项协议常量：app 版本/构建号/mcc_mnc/os_api/device_type…）。
  - 设备身份 4 项直接 URL-encode 追加；`klink_egdi`/`cdid` 与注册 body 中同值。
- body：`scripts/feed_fetch.py:DEFAULT_BODY`（11 键应用层 JSON）→ compact JSON **336B** → gzip（level 6）wire **214B**；`x-bd-content-encoding: gzip`。
- 签名（g23_sign，对**gzip 前明文**计算；query 变化后 gorgon slot1=MD5(query) 自然重算）：
  - `x-khronos=<unix秒>`、`x-argus=b64(LE32(kh))`、`x-ladon="AAAAAA=="`、
    `x-helios=b64(r4||KS32^PKCS7(f"{kh}-712198790-1128"))`、
    `x-gorgon=8404+…`（PT20=MD5(query)[:4]||MD5(plain)[:4]||0000||01050a04||BE32(kh)）、
    `x-ss-stub=UPPER(MD5(plain))`。
- 设备身份头（本任务新增，其余沿用 feed 模板）：
  - `x-tt-dt: <device_token>`（注册响应换发的新 token）；
  - `cookie: install_id=<iid>; ttreq=<注册响应 set-cookie>; store-region=cn-hn; store-region-src=did`；
  - `x-tt-store-region: cn-hn`、`x-tt-store-region-src: did`。
- 传输：curl_cffi `impersonate="chrome"`，`accept-encoding: gzip, deflate, br`（未带 ttzip），单发不重试。
- 对照请求：同一模板，只去掉上述 4 个 query 设备参数与 3 个身份头（x-tt-dt/cookie/store-region 覆盖）。

## 4. 三次发送结果（同 IP 同会话，2026-11-16 17:50）

| # | 请求 | 状态 | HTTP | 耗时 | 响应长 | x-tt-logid | aweme 条数 | set-cookie |
|---|---|---|---|---|---|---|---|---|
| 1 | 新设备 #1 feed | 200 | 3 | 2195ms | 304,529B | `202611161750065F0711A65BA26D49C5EC` | 6 | `odin_tt`（128 hex） |
| 2 | 新设备 #2 feed | 200 | 3 | 1919ms | 295,674B | `20261116175038C3A4523F430ED67215A6` | 6 | `odin_tt`（128 hex） |
| 3 | 游客对照 feed | 200 | 3 | 575ms | 495,989B | `20261116175043FD7510D075EF67861810` | 10 | 无 |

- 三次 `content-type: application/x-protobuf`，`server: Tengine`，`x-tt-trace-tag: id=03;cdn-cache=miss;type=dyn`。
- aweme 样本重叠（设备组 vs 游客组）= **0**（两组推荐池不同；每组内设备1/2 首个 item 相同，样本量小不作强结论）。
- 设备 feed 的 6 条与已注册态抓包 feed 的 `count=6&is_cold_start=1` 一致（冷启动新设备口径），游客模板为 10 条 —— 服务端确实按「新设备/新用户」返回。

响应 envelope（`newdev_verify.py --envelope`，设备 #1）：顶层 20 字段全部可解析：
`f1/f2/f3=0`（status 类）、`f4=1`、`f5×6`（aweme 项，各 47–52KB）、`f7/f8=1`、`f9=<log 结构>`、
`f10` 含本次 `x-tt-logid` 回显、`f24` 为服务端配置 JSON（`{"async_ad_req_traffic_value_thres":2000…}`）。

## 5. 判定

1. **新设备身份被 feed 接受**：两台独立新设备（did/iid/token/egdi 全不同）均 200 + 6 条 protobuf 数据，服务端下发 `odin_tt` 持久 cookie —— 与游客（无 set-cookie、10 条）行为可区分。
2. **可重复**：连续两次「注册 → 新身份拉 feed」全成功（2/2），说明不是单次偶然/缓存。
3. **feed 不强制 x-medusa / ticket-guard**：本任务 feed 请求完全无 ticket-guard 头、无 x-medusa、无 TEE static-sign，仍被受理并成为设备会话；与注册端点（`register_pure_protocol.md` §4.2：删 x-medusa 即 100B 零响应）形成对照 —— **x-medusa 是注册端点门槛，不是 feed 门槛**。
4. 签名链对**新 query/新 body** 重算即被接受，说明 gorgon/helios 的 query 绑定逻辑在真实服务端成立（非仅对抓包样本成立）。

## 6. 复现命令

```bash
# 环境：F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe -X utf8

# 1) 新设备 #1 feed（读 newC1 快照；--dry 只看构造）
python projects/douyin_41_0_0/scripts/newdev_verify.py --tag=newC1 --dry
python projects/douyin_41_0_0/scripts/newdev_verify.py --tag=newC1 --send --label=newdev1

# 2) 注册第二台新设备（1 次注册）+ 其 feed
python projects/douyin_41_0_0/scripts/newdev_verify.py --register-new --tag=newC2 --source artifacts/flows_tgaddr2.json:89
python projects/douyin_41_0_0/scripts/newdev_verify.py --tag=newC2 --send --label=newdev2

# 3) 游客对照
python projects/douyin_41_0_0/scripts/newdev_verify.py --control --send --label=guestctl

# 4) 三次结果汇总 / envelope 解析
python projects/douyin_41_0_0/scripts/newdev_verify.py --summarize
python projects/douyin_41_0_0/scripts/newdev_verify.py --envelope artifacts/newdev_newdev1_*.bin
```

产物：`artifacts/newdev_{newdev1,newdev2,guestctl}_<stamp>.{json,bin}`（json 含完整 sent_headers/query/响应头/解析样本）。

## 7. 未解与边界

- **只有 3 次 feed + 1 次注册**（任务预算）：单 IP、单会话、同一小时；重复性=2/2，长期/跨 IP 稳定性 UNVERIFIED。
- **did/iid 作为 query 参数是否被服务端消费** UNVERIFIED：已注册态抓包 feed 的真实 query 并**不**含 `device_id/iid/cdid`（身份走 `klink_egdi`+`vid` 参数 + `x-tt-dt`/cookie）；本次按任务要求显式加了 4 项并被接受，但未做「只留 x-tt-dt+cookie、去掉 query 设备参数」的单变量对照（预算已尽）。
- **odin_tt 语义未解**：128 hex = 64B，具体是设备会话/风控令牌未还原；但其仅出现在设备身份请求，可作「服务端建会话」的观测锚点。
- **新设备 feed 只验证首页推荐**，其它需登录/风控端点（点赞等）未测；新 did 的长期可用性（后续请求是否被降级）未测。
- x-medusa 纯算仍未完成（task-14 在攻）；注册端点的新设备复现目前仍依赖同一安装的 medusa 抓包重放（本次 newC2 即如此）。
