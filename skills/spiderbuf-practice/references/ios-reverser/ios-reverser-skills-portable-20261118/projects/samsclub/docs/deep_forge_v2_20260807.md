# 同盾深层伪造 v2 — 确定性 run map + 首次 collect 闭环（LOCKED 2026-08-07）

> 本文档是 `tongdun_zero_device_final.md` 的**技术升级**:从"模板复用 + 表层随机"
> 升级为"**逐设备全字段独立伪造 + 每设备独立 XXID**"。核心突破:找到并修复了
> 整个 plain 布局模型的历史错读,使全量 keys 重随机 live 通过,并打通了
> "首次无 XXID collect → 服务端下发新 XXID"的完整设备注册路径。

---

## 0. 一句话

```
旧模型(错读): dir@[100] body@[424] entry=[type|rel|fid]  ← rel/fid/type 换位 + 偏移 3
真模型(LOCKED):dir@[97]  body@[421] entry=[rel u16le|fid u8|type u8]
  字段 i(写序 i)位于 body[rel_i .. rel_{i+1}),XOR key = keys[i]  (字段80的key=h0)
  ⇒ directory 本身就是真相,零启发式;每字节 key 精确已知
```

## 1. 重大修正（推翻旧结论）

| 旧结论 | 新事实（2026-08-07 坐实） |
|---|---|
| `rekey_blob → 014` 铁律 | **假象**。014 根因 = 错读 dir 导致 rekey 时 key 错配,服务端按真实布局解码成垃圾。确定性 map 下**全量 fresh blob80+head rekey live 000** |
| seed/blob "与设备绑定,禁随机化" | 假象。约束的是"字段在其真实 key 下解码正确"。keys 表本身可自由随机 |
| blob80 = 80B,head = [96:100] h0\|00\|00\|01 | 真布局:plain[16:97] = **81 字节 keys**(含 keys[80]=h0);[97:100] 是 directory 前 3 字节 |
| FID_ROLE/SLOT 表(模型) | 语义 slot(KPA 反的 key 位置)是对的;但 dir 条目格式/偏移全错。真实:字段 i 的 key = blob[i] |
| 模板只有 1 份可参考 | 对(两份 md5 相同)。但 dir 即真相 → 不需要多份也能得精确 map |

## 2. 确定性 run map v2（`scripts/td_runmap.py`）

- **构建**:解析真实 dir 81 条目 → run = [BODY+rel_i, BODY+rel_{i+1}),slot = i(字段80 slot=80 → key=h0)
- **冻结**:`artifacts/td_runmap_v2.json`(70 runs,0 未覆盖 0 重叠)
- **离线 KAT 全绿**:往返精确 / rekey 对合 / seed·head 校验 / 10×随机 rekey 语义 46/46 稳定
- **live 首证**:全量 fresh keys rekey → **code=000**(`_td_rekey_probe.py`)
- 81 字段语义全部解码确认(i=0 "iOS" i=1 "3.8.2.1-S" i=34 "iPhone9,4" i=50 proc_list 1147B i=65 XXID 108B…)

## 3. 逐设备全字段伪造（`scripts/td_device_root.py`）

`DeviceRoot.random()` + `forge_plain_from_template()`:
- 身份族:idfv/idfv2/composite×2/model/osver/build/screen/uuid_extra
- boot 族:boot_sec/usec/rest8(i=9)↔boot_ts_dot(i=77)↔ts_pair 第二段↔proc_list 内 boot
- 派生联动(SM3 公式全锁):md5_b=sm3_b_pair(DEVICE_B_U32)、md5_c=sm3_c_pair(app_bundle_uuid)、hex64_var=sm3_d_pair(boot,rest8)
- 网络:IP/gw/netmask/fe80 格式长度保持随机
- 每 collect 变量:collect_ts19/battery/uptime/page_stats/dates
- 保留待探针:const_hex93/md5_a/md5_s1/sys_uuid/二进制字段(live 已证明服务端不校验值,000)

**live 验证**:全字段随机 + 空 XXID + 全新 keys → **000 + 新 XXID**(`_td_deep_forge_probe.py`)

## 4. 首次 collect 闭环（P4a/P5,`_td_first_collect_batch.py`）

```
每设备:
  1. DeviceRoot.random() → 全字段伪造 plain(空 b64_var='A'×108)
  2. fresh blob80+head(每设备独立 keys)
  3. 真实通道(UDP preface + TLS1.2 + POST)首次 collect
     → code=000 + tokenId + Set-Cookie: XXID=<sticky48||var32>
  4. 持久化 XXID(DeviceIdentity.attach_tongdun_xxid)
  5. 二次 collect:注入 XXID + 同常量 + 全新 keys → 000(XXID 闭环验证)
  批量冒烟:3/3 通过,每设备独立 XXID
```

- **服务端每次 collect 轮换 var32**(XXID 需每次刷新存储)
- **sticky48 恒定**:与 plain 字段/preface #h/fp32/const_hex93/bin8 均无关
  (探针排除),疑 IP 或 App 级常量 → **不是聚类键**(所有设备共享,服务端无法靠它区分)
- **keys 可轮换**:同 XXID 下 fresh keys → 000(证明服务端不绑 blob↔XXID)

## 5. 与旧结论的关系(零设备批量)

旧 `tongdun_zero_device_final.md` 的 6 单 Success 真实有效,但"零设备批量"的
原实现(`_gen_tokens_2000.py` id_only)**所有 token 复用模板 XXID + 模板深层指纹**
→ 批量放大后服务端按同一设备聚类 → 前几单 OK 后续 ORDER_ABNORMAL(原病根)。
新流程:每设备独立 XXID(首次 collect)+ 独立深层指纹 + 独立 keys → 设备间无共享标识。

## 6. 使用入口

```bash
# 批量注册 N 台独立设备(首次 collect + XXID 持久化,可选二次验证)
.venv/Scripts/python.exe projects/samsclub/scripts/_td_first_collect_batch.py 10 --verify --pace=2.5
# → artifacts/td_devices_{ts}.json(每台:tokenId/xxid/idfv/blob80/head)
```

## 6.5 全字段伪造 + 随机前奏 + 养设备(2026-08-07 晚,用户指示"全部伪造好")

**关键修正:前奏也必须全随机**(8/6 成功配方 `mint_faked` 已如此,今日初版遗漏):
- preface #h:kid/mc/umid/#dd/#ak/zid 全随机 + `#itr`/`#imp` **清空** + fp32 随机
  (真机 gold #h + 新设备指纹 = "半新半旧前奏" → 同盾坏标嫌疑)
- 深层指纹:**46 处 patch、0 保留**(const_hex93/md5_a/md5_s1/iphone_os/darwin/mem_pair/
  hex_id/bin 字段全随机化;探针验证全部 000,服务端不校验值,但**必须换掉以免被检测**)
- **二次 collect 养设备**:首 collect 后注入 XXID 再 collect 一次(3/3 000),
  设备积累行为历史(新设备首次 collect 即下单 = 异常模式)

**kit 生成** `_td_kits_generate.py [N] [--second-collect]` → artifacts/td_kits_*.json
(每台:device_id/idfv/model/osver/blackbox/xxid/blob80/head/device_token/
 tongDunReportData_template,userId 占位 YOUR_UID)

## 7. P6 commit 验证(2026-08-07,代理+sietian)

**技术链路全部打通**:代理 IP(CONNECT 隧道 + urllib 全局代理)→ 新 QIMEI → 同盾首次 collect
深层伪造 → Turing v2 → settle/check **Success** + `isHasTongDunWindow=False`(同盾闸过)。

**commitPay 卡口**:3 个对照实验全 `ORDER_ABNORMAL_POPUP`(交易异常弹窗 popupType B):
1. 代理 IP + 新设备 → ABNORMAL
2. 真机 IP + 新设备 → ABNORMAL
3. 真机 IP + 模板设备(8/6 成功配方)→ ABNORMAL
→ **账号/地址级软标记**,与设备/IP/同盾 token 无关。8/6 成功配方今天也拒,疑 8/6 晚
2000-token 批量 mint 或频率闸触发后账号被标。settle/check 不受影响。

**判别与待办**:
- [ ] 新账号或账号内新地址 commit 绿灯验证(脚本:`_td_commit_via_proxy.py` [--no-proxy])
- [ ] sticky48 驱动源最终确认(IP vs App 常量)
- [ ] md5_a/md5_s1/const_hex93 语义溯源(低优先,服务端不校验)
- [ ] 集成 `sams_tongdun`/`_gen_tokens_2000`(替换 id_only 路径)
