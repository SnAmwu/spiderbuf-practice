# 小红书项目全量代码审查报告（2026-09-18 凌晨）

> 触发: 用户指令——停止线上操作(设备反附加态冷却), 对项目组做完整梳理与详细代码审查。
> 范围: 核心链 8 文件逐行、webapp 生产入口、管线终态、464 个 py 脚本分层。
> 方法: 离线只读审查 + 安全项修复(全部带离线单测) + 已验证行为不动的纪律。

## 一、修复清单（本次审查直接修复）

### FIXED-1 (P1): webapp vfc 传输层缺 Apple 系 TLS 指纹
- **位置**: `webapp/server.py` job_send
- **问题**: vfc 请求本体走 httpx——2026-09-17 已实证派发门第一层验 Apple 系 TLS 指纹
  （同设备同头 A/B: safari17_0→code=0+真实派发 / chrome131、httpx→-13002）。生产入口必失败。
- **修复**: `curl_cffi impersonate="safari17_0"` + Transfer-Encoding 空头 + 域隔离 Cookie。

### FIXED-2 (P1): Cookie 罐无域隔离（跨域渗漏）
- **位置**: `xhs_device.py` cookies/ingest_set_cookie/cookie_header/_send
- **问题**: 平铺存储 `{name: value}`，最后写入者胜出。真机 Cronet 按域隔离（09-16 捕获实证:
  edith/www/t2 各有**独立** acw_tc）。旧逻辑会把 t2/www 的 acw_tc 发给 edith——跨域 cookie
  渗漏是可见的合成设备信号。
- **修复**: 新增 `cookie_hosts = {host: {name: value}}` 域隔离罐；`_send` 发送前用本 host 罐覆盖
  Cookie 头、响应后 Set-Cookie 按本 host 归档；持久化往返（to_dict/from_dict）；两个 curl_cffi
  发码路径显式用 `cookie_header_for("edith.xiaohongshu.com")`。**离线单测通过**（域分离/平铺兼容
  回退/持久化往返三验）。旧设备文件无 cookie_hosts 键时自动回退旧行为，已存设备不受影响。

## 二、已验证为正确的关键实现（审查确认，勿"顺手优化"）

| 模块 | 要点 | 证据 |
|---|---|---|
| xhs_sign.py vd/s1 链 | vd.ctr+1==s1.ctr 同壳链接、XVM dig、`__main__` 自测含金样本回放 | 金样本断言通过 |
| xy-common-params 编码 | id_token 的 `+`→`%2B`（裸+在 form 解析变空格=票作废） | 金样本注释+对齐 |
| _ensure_signer 计数器 | load 后 mua_c/s1_ctr 恢复（269-270 行）——审查中一度误判为缺失，实已实现 | 源码+hydrate 全键透传验证 |
| check_code/login_code | 金样本 query/form 10键契约 | 09-17 659 真实登录实战通过 |
| bootstrap 序列 | cfg→register(e_lite)→profile→mint→activate→prb→edith→authority→cold_start | 真机首开序列对齐 |
| 双闸门（STOP/SUCCESS） | 纪律门逻辑 env 解锁 | 干跑验证 |

## 三、已知偏差（在案不动，附理由）

1. **mua.c 奇偶** (P2): 真机全偶（156/224...），我们起点 1→全奇。大陆全链+国际自账号真实派发
   均在奇数下通过=服务器容忍。已在 xhs_sign.py 加注释；独立首发深水排查时保持此差异在案。
2. **tz 默认 US/Pacific vs holder_ctry=CN** (P2): 跨字段不一致，继承自某一金样本（该会话真机确实
   是 Pacific）；其他金样本（9.38 期）为 Asia/Shanghai。建议后续做 tz↔holder_ctry 联动选项。
3. **intl_pipeline fresh 路径双 activate** (P3): bootstrap 内部已 mint，外层再 activate 一次。
   冗余无害（全部 200），温设备路径不受影响。
4. **compute_sig_head legacy GF 路径**: 代码自带警告"训练集过拟合勿盲信"——保留仅作历史，已标注。

## 四、脚本分层（464 个 .py）

| 层 | 数量 | 说明 |
|---|---|---|
| 核心链（活跃） | 18 | xhs_device/xhs_sign/forge97/forge_fingerprint/ti_env/shield_crypto/mua_crypto/gf_engine/gf_sig_engine/s1_xvm_interp/app_attest/intl_pipeline + 今晚 5 个实验/捕获脚本 |
| 一次性实验 (_once) | 140 | 审计留痕，全部有产物在 artifacts/ |
| 探针/循环 | 55 | probe/loop/exp/retry 类 |
| 捕获 runner | 48 | capture/hook/满 cap 类 |
| 解析工具 | 11 | parse/diff/check 类 |
| 其他历史脚本 | 192 | analyze/attack/auto/batch/avatar 等——含仍活跃的 avatar_upload.py（资料链用）；其余为历史实验，建议按需归档（未删除任何文件） |

## 五、当前项目能力快照（审查时点）

- **大陆号**: 100% 纯协议全链（发码→登录→资料四项→头像→判官）✅ 生产可用（webapp）
- **国际号**: 发码后全链 100% 纯协议 ✅；**发码** = 已登录自账号上下文纯协议实证 ✅（SMS 真实到达）；
  独立合成首发（新设备×任意号）❌——九维审计（DEVICE_REG_AUDIT）定位剩余不可观测维度=
  真机 vfc 不可见层字节 + 服务端跨信号一致性
- **webapp**: 生产入口已同步全部今晚发现（safari/盾兜底/金样本契约/域 Cookie）

## 六、下一步优先级建议

1. **设备冷却后**（反附加态，预计一夜）: 单次晚期 attach 跑 memscan 捕获真机 vfc 明文头块 →
   与我们 diff（工具已就绪: vfc_memscan.py + memscan_hook.js 双回调版）
2. diff 出的字段差 → 补齐 → 独立合成首发复测（267 池）
3. 659 会话资料修改线（白盒交付验证）+ webapp 回归
