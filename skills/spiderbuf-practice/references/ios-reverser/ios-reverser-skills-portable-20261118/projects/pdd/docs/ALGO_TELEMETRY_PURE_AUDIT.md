# ALGO_TELEMETRY_PURE_AUDIT —— 埋点 replay 清除审计（task-13）

> 目标：te.gif / t.gif / APM pmm 三类埋点**从"模板/真机样本复制值"升级为纯生成**：
> 模板只提供**结构**（字段名、顺序、事件块数、protobuf 字段号/wire type/map key 集合），
> 任何 leaf 值均由 `(profile, 时间, rng, config, 协议 token)` 重算；不允许静默 replay。
> 边界：只读本地；不连设备、不发请求、不改 `run_homepage_e2e.py` / `telemetry.py` 结构。

## 0. 结论总表

| 生成链 | 字段数 | 审计前 replay | 审计后 | 验证 |
|---|---|---|---|---|
| `telemetry_pure.te_generate`（te.gif 29 字段） | 29 | **11 个字段读模板值** | 全部按①②③规则重算；模板仅取顺序 | 模板值打乱（GARBAGE）→ 生成字节**完全相同**；生成体不含真机观测值 |
| `telemetry_pure.tgif_generate`（t.gif 事件块） | 125 字段名 / 48 事件模板 | **125 个字段名全部读模板值** | 全部按①②③/事件合成规则重算；模板仅取块结构 | 同结构不同模板值 → 字节**完全相同**（37 事件块）；不含真机观测值 |
| `pmm_proto.pmm_generate_pure`（APM pmm） | 顶层 8 类 / #7 11 键 / 事件 map key 39 个 | 全部 leaf 值来自样本树 | schema 只取结构；值全部重算（custom_*/biz timestamp/URL/logId…） | wire 自解码→重编码相等；生成体不含真机观测值 |

**合计：te/t.gif 11 + 125 = 136 个字段由 replay 改为纯算/显式输入；pmm 全部 leaf 值重算。**
同一 rng 种子下生成结果完全确定（模板值不参与）。

验证命令（全部断言 PASS）：

```powershell
Set-Location E:\PythonCodeObject1\ios_reverser_opus
$env:PYTHONIOENCODING='utf-8'
.\venv\Scripts\python.exe projects\pdd\scripts\verify_telemetry_pure.py
# [4] replay 清除审计：te 模板不变性=True、t.gif=True、pmm wire 自洽=True
#     观测值命中: te=[] tgif=[] pmm=[]；最终产物扫描（demo/pure_demo）: 全部干净
# PASS  report -> artifacts/algo_telemetry/verify_report.json
```

产物：`artifacts/algo_telemetry/pure_audit.json`、`pure_audit_counts.json`、`pure_demo_te.form`、
`pure_demo_tgif.form`、`pure_demo_pmm.bin`。

## 1. te.gif：29 字段逐字段审计表

分类统计：① 12 字段、② 10 字段、③ 7 字段

| # | 字段 | 分类 | 生成方式（纯算后） | 审计前 |
|---|---|---|---|---|
| 1 | `tlp` | ① | 采样时延合成 n,<float>,n | **replay 模板值 → 已纯算** |
| 2 | `idfa` | ② | profile.idfa（默认空；显式画像输入） | 纯算/显式画像输入 |
| 3 | `source` | ③ | config.source 常量 | **replay 模板值 → 已纯算** |
| 4 | `op` | ① | 常量 event | **replay 模板值 → 已纯算** |
| 5 | `time` | ① | now_ms | 纯算/显式画像输入 |
| 6 | `user_id` | ② | profile.user_id（默认空） | 纯算/显式画像输入 |
| 7 | `internal_version` | ② | profile.internal_version（设备态显式输入） | 纯算/显式画像输入 |
| 8 | `app_version` | ② | profile.app_version（协议版本常量） | 纯算/显式画像输入 |
| 9 | `pdd_id` | ② | profile.pdd_id | 纯算/显式画像输入 |
| 10 | `log_id` | ① | secrets 16B hex 随机 | 纯算/显式画像输入 |
| 11 | `install_token` | ② | profile.install_token（设备态显式输入） | 纯算/显式画像输入 |
| 12 | `local_port` | ① | 随机高端口 | 纯算/显式画像输入 |
| 13 | `orient` | ① | 传感器值合成（随机 3 float） | 纯算/显式画像输入 |
| 14 | `local_ip` | ② | profile.local_ip（显式） | **replay 模板值 → 已纯算** |
| 15 | `_sr` | ③ | config._sr 常量 | **replay 模板值 → 已纯算** |
| 16 | `platform` | ① | profile.platform / 常量 iOS | 纯算/显式画像输入 |
| 17 | `idfv` | ② | profile.idfv（设备态显式输入） | 纯算/显式画像输入 |
| 18 | `acc` | ① | 传感器值合成（随机 3 float） | 纯算/显式画像输入 |
| 19 | `network` | ③ | config.network 常量 | **replay 模板值 → 已纯算** |
| 20 | `gravity` | ① | 传感器值合成（随机 3 float） | 纯算/显式画像输入 |
| 21 | `data_type` | ③ | config.data_type 常量 | **replay 模板值 → 已纯算** |
| 22 | `sub_op` | ③ | config.sub_op 常量 | **replay 模板值 → 已纯算** |
| 23 | `uin` | ② | profile.uin（默认空） | 纯算/显式画像输入 |
| 24 | `model` | ② | profile.model（设备态显式输入） | 纯算/显式画像输入 |
| 25 | `_ck_sequ` | ① | profile.ck_sequ_base + 序号 | **replay 模板值 → 已纯算** |
| 26 | `seq` | ① | now_ms + 序号增量 | 纯算/显式画像输入 |
| 27 | `sensor_time` | ① | now_ms - 随机 50..400ms | 纯算/显式画像输入 |
| 28 | `czx` | ③ | config.czx 常量 | **replay 模板值 → 已纯算** |
| 29 | `sctk` | ③ | 协议 token：sctk_generate(st=显式参数, post=去 sctk 的 form, ver, ts, nonce) | **replay 模板值 → 已纯算** |

## 2. t.gif：48 事件模板 / 125 字段逐字段审计（按分类聚合，完整字段名见列）

分类统计：① 90 字段名、③ 19 字段名、② 16 字段名

| 分类 | 字段（跨 48 事件模板聚合） | 生成方式 |
|---|---|---|
| ① | `_ck_sequ`、`_x_cid`、`action`、`activity_name`、`app_dark_mode`、`app_version`、`badge_image_gif`、`badge_material_id`、`boot_time`、`carrier_country_code`、`carrier_network_code`、`charizard_groups`、`charizard_icons`、`charizard_pv_id`、`content`、`country_code`、`currency`、`dark_mode_settings`、`deduction_id`、`device_launch_time`、`device_launch_time_us`、`device_name`、`display_layout`、`element_id`、`enlarged_view`、`entrance_size`、`entry_view_height_new`、`exposure`、`exposure_query`、`font_scale`、`font_size_follow_system`、`font_size_setting`、`from_cache`、`goods_id`、`hardware_model`、`has_reddot`、`icon_bottom_style`、`icon_group`、`icon_id`、`icon_idx`、`idfa`、`idfa_source`、`idx`、`in_new_style_grey`、`install_time`、`install_time_cache`、`is_caring_mode`、`is_deliver_home_gif`、`item_idx`、`language`、`language_code`、`link_url`、`log_id`、`module_sn`、`name`、`new_install`、`new_style_show_type`、`op`、`page_el_sn`、`page_element`、`page_goods_list_last_request_time`、`page_id`、`pfresh`、`q_search`、`query_type`、`raw_client_time`、`rec_goods_id`、`region_id`、`resume_time`、`seq`、`sim_count`、`sku_id`、`status_change_time_ns`、`store_id`、`style_status`、`sync_id`、`system_file_time`、`system_file_time_ns`、`system_version`、`target_query`、`template_page_id`、`template_sn`、`test_id`、`time`、`time_zone`、`timeline_status`、`type`、`uin`、`user_id`、`visit_uuid` | 现算/确定性合成（时间、随机、序列、事件内容 hash；events= 可覆盖） |
| ② | `disk_size`、`file_time1`、`file_time2`、`file_time3`、`install_time_tmp`、`install_token`、`internal_version`、`kern_version`、`local_ip`、`local_ipv6`、`local_port`、`memory_size`、`model`、`pdd_id`、`uuid`、`vender_id` | profile 显式输入（设备/账号态） |
| ③ | `_sr`、`czx`、`event`、`is_gif`、`is_independent`、`network`、`p_rec`、`page_name`、`page_section`、`page_sn`、`page_type`、`platform`、`scroll_y`、`sctk`、`size_type`、`style`、`sub_op`、`switch_type`、`tab_idx` | config 常量或协议 token |

> 事件内容字段由**确定性合成**生成（`hash(field, profile, event_time)`；数值/ID 型按名推断）；
> `events=` 显式参数可覆盖为指定业务事件；`sctk` 逐事件由 `sctk_generate(st=显式参数, post=去 sctk 的事件 form, ver, ts, nonce)` 现算。

## 3. APM pmm：顶层 / #7 / #8 逐字段审计表

### 3.1 顶层字段

| 顶层字段 | wire | 分类/生成方式 |
|---|---|---|
| #1 | 0 | ① config.report_interval（默认 82800） |
| #2 | 0 | ① now_ms |
| #3 | 0 | ① hash(profile,time) 派生 |
| #4 | 0 | ① hash(profile,time) 派生 |
| #5 | 2 | ① 常量 pinduoduo |
| #6 | 2 | ① 常量 5 |
| #7 | 2 | ② 画像 map + ③ 常量（见 3.2） |
| #8 | 2 | ① 事件列表（结构 schema / 值全重算） |

### 3.2 #7 设备/账号 map

| #7 key | 分类/生成方式 |
|---|---|
| `pid` | ② profile（pdd_id/user_id/uuid/model/internal_version） |
| `uid` | ② profile（pdd_id/user_id/uuid/model/internal_version） |
| `did` | ② profile（pdd_id/user_id/uuid/model/internal_version） |
| `osV` | ③ config 常量（osV/p/d/channel/reportStrategy） |
| `p` | ③ config 常量（osV/p/d/channel/reportStrategy） |
| `d` | ③ config 常量（osV/p/d/channel/reportStrategy） |
| `m` | ② profile（pdd_id/user_id/uuid/model/internal_version） |
| `channel` | ③ config 常量（osV/p/d/channel/reportStrategy） |
| `internalNo` | ② profile（pdd_id/user_id/uuid/model/internal_version） |
| `reportStrategy` | ③ config 常量（osV/p/d/channel/reportStrategy） |
| `releaseOsVersion` | ② profile.os_version |

### 3.3 #8 事件字段 / map key

| #8 字段/map key | 分类/生成方式 |
|---|---|
| `#8.#1`（varint） | ① 常量/时间派生 |
| `#8.#2`（varint） | ① 常量/时间派生 |
| `#8.#3`（string） | ① 常量/时间派生 |
| `#8.#4`（varint） | ① 常量/时间派生 |
| `#8.#5[isInnerUser]` | ③ config.isInnerUser |
| `#8.#5[custom_resource_domain]` | ③ config.resource_domain |
| `#8.#5[ab_tag]` | ① rand_ab |
| `#8.#5[custom_m]` | ② profile.model |
| `#8.#5[custom_dns_type]` | ③ config.empty |
| `#8.#5[custom_handler]` | ③ config.handler |
| `#8.#5[custom_osV]` | ③ config.osV |
| `#8.#5[custom_internalNo]` | ② profile.internal_version |
| `#8.#5[custom_event_type]` | ③ config.event_type |
| `#8.#5[isAutoTest]` | ③ config.isAutoTest |
| `#8.#5[custom_d]` | ③ config.d |
| `#8.#5[custom_is_pnet]` | ③ config.is_pnet |
| `#8.#5[network]` | ③ config.network |
| `#8.#5[custom_url_suffix]` | ③ config.url_suffix |
| `#8.#5[custom_page_url_domain]` | ③ config.page_url_domain |
| `#8.#6[is_vpn]` | ③ config.is_vpn |
| `#8.#6[localdns_ip]` | ③ config.localdns_ip |
| `#8.#6[page_url_path]` | ① synthetic_path |
| `#8.#6[isForeground]` | ③ config.isForeground |
| `#8.#6[logId]` | ① rand_hex32 |
| `#8.#6[internal_no]` | ② profile.internal_version |
| `#8.#6[biz_svr_timestamp]` | ① now_s |
| `#8.#6[request_method]` | ③ config.request_method |
| `#8.#6[resource_url]` | ① synthetic_url |
| `#8.#6[resource_path]` | ① synthetic_path |
| `#8.#6[page_url]` | ① synthetic_url |
| `#8.#6[res_http_version]` | ① hash 派生（无策略） |
| `#8.#6[dns_type]` | ① hash 派生（无策略） |
| `#8.#6[network_http_version]` | ① hash 派生（无策略） |
| `#8.#6[http_version]` | ① hash 派生（无策略） |
| `#8.#6[Content-Type]` | ① hash 派生（无策略） |
| `#8.#7[biz_svr_timestamp]` | ① now_s |
| `#8.#9`（varint） | ① 常量/时间派生 |
| `#8.#8[resuse]` | ① hash 派生（无策略） |
| `#8.#8[connTime]` | ① hash 派生（无策略） |
| `#8.#8[latencyTime]` | ① hash 派生（无策略） |
| `#8.#8[bodyDecompressCost]` | ① hash 派生（无策略） |
| `#8.#8[time_cost]` | ① hash 派生（无策略） |
| `#8.#8[rspEncodingType]` | ① hash 派生（无策略） |
| `#8.#8[dnsTime]` | ① hash 派生（无策略） |

## 4. 剩余显式输入清单（客户端 profile / config / token 需显式设置）

| 类别 | 输入 | 用于 | 说明 |
|---|---|---|---|
| ② 画像（必需） | `pdd_id`、`install_token`、`idfv`、`internal_version`、`model`、`local_ip` | te/t.gif/pmm | `new_identity_profile()` 全部合成；缺失即 `ValueError`（不再回退模板） |
| ② 画像（te 可选） | `user_id`、`uin`、`idfa`、`app_version`、`platform`、`ck_sequ_base` | te.gif | 空/默认值合法 |
| ② 画像（t.gif 额外） | `memory_size`、`disk_size`、`kern_version`、`local_ipv6`、`install_time_tmp`、`file_time1/2/3`、`uuid`、`vender_id`、`os_version`、`local_port` | t.gif | `new_identity_profile()` 合成 |
| ② 画像（pmm 额外） | `uuid`、`os_version` | pmm | 同上 |
| ③ 协议 token | `st`（69 字符；`PDDAnalyseTokenManager.getToken`，task-12 定义接口） | te.gif/t.gif `sctk` | **显式参数**；不再 replay；缺失 → `ValueError` |
| ③ config 常量 | te：`source/_sr/network/data_type/sub_op/czx/op`；t.gif：`page_sn/page_type/page_name/event/...`；pmm：`osV/p/d/channel/reportStrategy/...` | 三类 | 代码内 `*_CONFIG_DEFAULTS` 可被 `config=` 覆盖 |
| ① 现算 | 时间/序号/log_id/nonce/传感器/URL/事件时间戳 | 三类 | 由 `now_ms`+`rng` 计算（同 seed 可复现） |

## 5. 接口变化说明（给 transport-client / Lead）

1. `te_generate(profile, template_plain=None, now_ms=None, seq_delta=1, st=None, config=None, rng=None)`
   - 新增 `st`（必需，或 `profile["st"]`）与 `config`；`template_plain` 只取字段顺序（可 None）。
   - 旧调用 `te_generate(profile, template)` 不传 st → **ValueError**（禁止 replay）；`telemetry.py` 需传 `st=`（建议 env `PDD_TELEMETRY_ST`）。
2. `tgif_generate(profile, template_plain=None, events=None, now_ms=None, st=None, config=None, rng=None)`
   - `events` 可显式给事件内容；`template_plain` 只取块结构；`st` 必需。
3. `pmm_generate_new(profile, sample_index=6, now_ms=None, config=None, rng=None)`
   - 签名不变；行为改为**样本仅提供 schema 结构**，值全部重算；`config` 可覆盖 ③ 常量。
4. `telemetry.py` 结构不改，仅把 `st` 透传 + profile 补齐必需键；`run_homepage_e2e.py` 不动。

## 6. 边界 / 未验证

1. 服务端**消费/入库**未验证（仅字节构造 + 链路 200）；不把 200/ACK 当消费。
2. t.gif `$k=v` sctk 注解（③ 配置）与 `#e1#e2` 扩展段：纯生成当前不产出（v3 真机 run 也未触发），属配置层，不阻塞 body 纯生成。
3. pmm 字段**语义**（服务端消费）未还原；仅 schema/字节级闭环。
4. t.gif 事件内容为**合成值**（用于协议/链路验证）；要业务语义一致用 `events=` 显式传入（不改变 replay 清除结论）。
