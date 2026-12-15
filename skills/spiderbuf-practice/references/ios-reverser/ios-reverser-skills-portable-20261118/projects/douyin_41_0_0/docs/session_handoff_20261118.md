# 抖音 41.0.0 会话交接 / 暂停快照（2026-11-18 01:2x，重启前收尾）

## 当前状态（已全部停止）
- 无运行中后台 job（job_list 全 completed/killed）；无待收子代理（vm-devirt2 已按要求停止）。
- 设备：iPhone 7 Plus iOS 15.8.8（UDID `RETIRED_DEVICE_UDID`），`Aweme` 已 kill，无 hook/注入残留；常驻 `coreservd`（魔改 frida 服务 re.reload.svc2，27045）保留。
- 主机：MCP 服务（frida-mcp / ios-device-mcp / ida-pro-mcp）与 tidevice relay 27045 为会话基础设施，随客户端退出自然结束；无遗留分析进程。
- 设备容器：pv102 前清过一次，pv102 运行后 App 数据仍在（下次采集前按流程清容器冷启动）。

## 交付与结论（可用层）
1. 纯协议 feed：`scripts/douyin_pure.py`、`feed_fetch.py`、`douyin_e2e_client.py`（curl_cffi chrome 指纹 + HTTP/3；游客 10 条 / 设备 4–6 条 awemes）。
2. 纯协议注册（设备无关）：`scripts/register_pure.py` + `douyin_e2e_client.py --tag …`。累计 4 台新设备成功：newC1(did 2310553573808000)、newdev2(did 3577190970036060)、e2e1(did 2134631715996400)、e2e2(did 234676084554988, logid 202611180112008424872FFDCC58AC190D)；e2e2 用早 9h 的旧 kh(1794817282) 仍被接受 ⇒ x-medusa 只验 kh 自洽+可解密，无新鲜度/设备绑定。
3. 签名/头纯算链（已闭环）：tc 容器（AES-128-CBC + SHA-512 KDF，KDF 常量 X=0x2A61D9F0）、x-ss-stub=UPPER(MD5(body))、x-khronos=unix 秒、x-argus=b64(LE32(unix))、x-ladon=b64(4B 0)、x-tt-dt=device_token、x-helios（双 aid：KDF salt 取 URL aid 参数，尾 `-712198790-1128`，942/948）、x-gorgon（PT20=MD5(query)[:4]‖MD5(body)[:4]‖00000000‖VER4‖BE32(kh)，855/948）、ticket-guard REE HMAC（HKDF-SHA256 + ECDH，144/144）。
4. 全量 hook 不截断采集：`hooks/full_capture.js` + `scripts/full_capture.py`（SSL 明文/全头/体/URL/tc 边界；full4=1930 blobs/13.5MB）。
5. 互动端点测绘：digg `/aweme/v1/commit/item/digg/`、collect `/aweme/v1/aweme/collect/`、follow `/aweme/v1/commit/follow/user/`（body=TLB；游客 → `{"status_code":8,"用户未登录"}`）；分享无服务端 API（短链来自 feed/detail）。

## 唯一字段级未解
**x-medusa CT body（`ct597 = s700[9:606]`，ks597 = ct597 XOR pt597）的生成式。**
- 布局：`envelope(653)=hdr20(20)+var2(2)+flags"0102"(2)+x(2)+body606+T21(21)`；`s700(627)=body606+T21(21)`；`body606=9B 结构头+ct597`；PT 有效 597B。
- `hdr20 = 5×LE32(kh) XOR KS20`（KS20=`050000002d4b4fca49750d433fb5ae2c226dcc56`，7/7）。
- 同会话 PT 恒定而 ks 每请求全随机（594–596/597 字节差）⇒ ks 非 PT 函数。
- 同会话+跨会话标准密码族全否定（AES-CTR/OFB/CFB、SM4-CTR、ChaCha20、RC4、SM3/SHA 计数器链、ECB 已知明文反查）；cfg blob（146B 会话变、260B/32B 恒定）非 protobuf ⇒ **判定为 VM 内自实现白盒 PRF**。
- 设备侧观测路线全判死：handler bank Interceptor、MemoryAccessMonitor、Thread.setHardwareWatchpoint、hook 回调内 setInterval、libSystem memcpy attach。
- 有效手段只剩：engine 0x791ABB4 / blr 站点 0x791D388 / provider in-out / Stalker.follow 单线程 / findModuleByAddress。

## 关键文件索引
- 文档：`docs/static_k2b_medusa_ct_devirt.md`（§1–§18，44,562B，含 mid-state boot、7 路线判死表、patch 位平面结论、ks597 结构分析）、`docs/static_k2_medusa_vm.md`、`docs/e2e_final_20261116.md`（附录 F：device-free 注册口径）、`docs/e2e_status_20261116.md`、`docs/register_pure_protocol.md`、`docs/static_g3_pure_sign_impl.md`。
- 数据：`artifacts/pv85_payloads/`、`artifacts/pv102/`（同会话 PT/env/ks/s700/s2140 + cfg_*.bin）、`artifacts/ks597_samples.json`、`artifacts/medusa_ks597_structure_analysis.json`、`artifacts/mssdk_vm_final_status.json`（verdict=NOT_ACHIEVED_PURE_OFFLINE__FIELD_LEVEL_KS597_GENERATOR）、`artifacts/handler_real_table.json`、`artifacts/medusa_handler_stores.json`、`artifacts/medusa_ct_loop_scan.json`、`artifacts/vm_pv72/81/91…`。
- 采集脚本：`scripts/shot.py`（清容器→spawn→attach→resume→tap→装 hook→N 秒→os._exit）、`probe2.py`；hook 模板 `hooks/vm_pv9x.js`、`hooks/vm_native_id.js`、`hooks/vm_pv102.js`。
- 离线：`scripts/_ct_devirt_boot.py`、`_ct_devirt_boot71.py`、`_ct_boot_v2.py`、`_ct_native_real.py`、`boot_op30*.py`、`boot_trace_ops.py`（handler 入口重定向读 *(x28)=VM PC）。

## 恢复后的建议下一步（task-21 载体）
1. 设备一发（60s，清容器冷启动）：blr 站点 0x791D388 对 n==8..10 记录 `{x8, module/offset, code32}` 及 obj[0] 目标模块，识别 0x19806d904 及 0x79EA4FC 多态目标；判 native vs VM 生成。
2. 若 native 命中已知 crypto ⇒ 定向复现；若全 AwemeCore glue ⇒ 继续 VM 完整反虚拟化（Sem 模型 + 补堆页/注入 real-call 模型）。
3. 备选交付口径：已可用的「静态 medusa 材料 + 纯协议注册/feed」客户端（4 台实证，kh 可复用 9h）。

## 纪律提醒
- 设备请求同字节总计 ≤3；每次采集前清容器（否则无 medusa 帧）；事件即时 send（`send({t:'line',v:JSON})`），数据落盘先于收尾；不删容器 metadata plist。
