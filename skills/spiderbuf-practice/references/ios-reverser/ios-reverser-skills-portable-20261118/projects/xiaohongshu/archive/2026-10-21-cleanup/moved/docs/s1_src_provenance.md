# s1 linmem 来源求证（接口证据）

- 产物：`capture/s1_prove_src.json` / 本文件
- dig（入口窗）=042c10531ff72eca2667d0921371994e
- gold dig=042c10531ff72eca2667d0921371994e match=False
- 历史抓包目击配置类 URL：**8**
- **any_mem_overlap = False**

## 方法

1. 从 `capture/requests.jsonl` 列出 App 真实打过的 cfg/register/cold_start 等路径。
2. 用 harvested 头主机重放这些 URL，拿响应体。
3. 与 `s1_locals_entry.json` dig→pay 入口 linmem 窗做 ≥16B 子串对齐。
4. HIT → 标 ③，必须实现该接口拉值闭环；miss → **不能空口认 ③**，回 ① 修 XVM，并补行为级对照（拦接口看 pay 变不变）。

## 历史目击 URL

- `https://edith.xiaohongshu.com/api/push/get_server_racing_result?flags=%5B%22ios_push_token_reregister_enable_v2%22%2C%22ios_push_token_reregister_interval%22%2C%22ios_push_guide_new_frequency_exp%22%2C%22ios_serv_enable_smart_push_auth_pop%22%2C%22ios_serv_smart_push_priority%22%2C%22ios_serv_smart_push_active_count_1%22%2C%22ios_serv_smart_push_active_count_2%22%2C%22ios_serv_smart_push_active_count_3%22%2C%22ios_serv_smart_push_active_count_4%22%2C%22ios_serv_smart_push_active_count_5%22%2C%22ios_serv_smart_push_active_count_6%22%2C%22ios_serv_smart_push_active_count_7%22%2C%22ios_serv_smart_push_active_count_8%22%2C%22ios_push_guide_circle_animation%22%2C%22ios_serv_nearby_preload_detail_enable%22%2C%22ios_serv_nearby_preload_wknet_score%22%2C%22ios_push_auth_dialog_style%22%2C%22switch_status_upload_optimize%22%2C%22token_regist_fail_retry%22%2C%22ios_serv_nearby_preload_independent_downloader%22%2C%22ios_serv_nearby_defer_avatar_poi%22%2C%22ios_serv_nearby_reload_cache_delay%22%2C%22ios_serv_nearby_kv_cache_enable%22%2C%22ios_serv_nearby_card_uncover_strategy%22%2C%22ios_serv_nearby_async_cache_refresh%22%5D`
- `https://as.xiaohongshu.com/api/v1/cfg/ios`
- `https://edith.xiaohongshu.com/api/sns/v2/system_service/config?api_level=15.7.2&config_hash=1783741020556%406a51b6460000000010000000%249.38%24zh-Hans%24AppStore%241783741062786%24113.247.32.140%240&rednote_channel=0`
- `https://edith.xiaohongshu.com/api/sns/v1/system_service/config?launchtimes=4&package=com.xingin.discover`
- `https://as.xiaohongshu.com/api/v1/register/ios`
- `https://edith.xiaohongshu.com/api/sns/v1/system_service/device_params_info`
- `https://as.xiaohongshu.com/api/v1/profile/ios`
- `https://edith.xiaohongshu.com/api/sns/v1/system/cold_start_config?need_user_info=1`

## 重放对齐结果

- [miss] status=406 len=40 `https://edith.xiaohongshu.com/api/push/get_server_racing_result`
  - peek: `{"code":0,"msg":"成功","success":true}`
  - err: HTTP Error 406: Not Acceptable
- [miss] status=405 len=158 `https://as.xiaohongshu.com/api/v1/cfg/ios`
  - peek: `{"timestamp":"2026-07-14T13:44:41.264+0000","status":405,"error":"Method Not Allowed","message":"Request method 'GET' no`
  - err: HTTP Error 405: Method Not Allowed
- [miss] status=200 len=1462581 `https://edith.xiaohongshu.com/api/sns/v2/system_service/config`
  - peek: `{"code":0,"success":true,"data":{"configs":{"activity_select_album":"true","address_list_route":"\"https://www.xiaohongs`
- [miss] status=200 len=4587 `https://edith.xiaohongshu.com/api/sns/v1/system_service/config`
  - peek: `{"code":0,"success":true,"data":{"tabbar":{"tabbarbackimage":"","tabselectitlecolor":"FF2741","tabtitlecolor":"999999","`
- [miss] status=405 len=163 `https://as.xiaohongshu.com/api/v1/register/ios`
  - peek: `{"timestamp":"2026-07-14T13:44:41.699+0000","status":405,"error":"Method Not Allowed","message":"Request method 'GET' no`
  - err: HTTP Error 405: Method Not Allowed
- [miss] status=404 len=18 `https://edith.xiaohongshu.com/api/sns/v1/system_service/device_params_info`
  - peek: `404 page not found`
  - err: HTTP Error 404: Not Found
- [miss] status=405 len=162 `https://as.xiaohongshu.com/api/v1/profile/ios`
  - peek: `{"timestamp":"2026-07-14T13:44:41.904+0000","status":405,"error":"Method Not Allowed","message":"Request method 'GET' no`
  - err: HTTP Error 405: Method Not Allowed
- [miss] status=406 len=50 `https://edith.xiaohongshu.com/api/sns/v1/system/cold_start_config`
  - peek: `{"code":0,"success":true,"msg":"成功","data":{}}`
  - err: HTTP Error 406: Not Acceptable

## 闭环要求（用户约束）

- 若证成服务端下发：必须定位字段并实现「请求接口 → 取到值 → 喂 `s1_xvm_interp` / 签发」完整链路。
- 禁止只改成 opaque session bag 收尾。


## POST 重放（cfg/register）+ base64 字段解码对齐

- **any_mem_overlap_post = False**

- [miss] POST status=200 len=13669 `https://as.xiaohongshu.com/api/v1/cfg/ios`
  - peek: `{"result":0,"success":true,"data":"o+MzzfJwjVdcBtrIBjRgxyeoyqq+L1tH25Y19UwoaE6P3JYu0E0wuJK9WT+FeeWWetQvfnh8FtAq9T9OVEWJH`
- [miss] POST status=200 len=109 `https://as.xiaohongshu.com/api/v1/register/ios`
  - peek: `{"result":0,"success":true,"data":{"g":"7c99eec3efe054ae682355bff81593eee6af89c847359b1e7722bdf7","v":false}}`
- [miss] GET status=200 len=1462581 `https://edith.xiaohongshu.com/api/sns/v2/system_service/config`
  - peek: `{"code":0,"success":true,"data":{"configs":{"activity_select_album":"true","address_list_route":"\"https://www.xiaohongs`
- [miss] GET status=200 len=4587 `https://edith.xiaohongshu.com/api/sns/v1/system_service/config`
  - peek: `{"code":0,"success":true,"data":{"tabbar":{"tabbarbackimage":"","tabselectitlecolor":"FF2741","tabtitlecolor":"999999","`

## cfg/ios → CCCrypt → linmem（行为求证）

- cipher_len=10224 needle16=a3e333cdf2708d575c06dac8063460c7
- crypt_hits=0
- any_decrypt_to_mem=False
- sign_ms=736
- 结论：本次未见到「cfg ciphertext → CCCrypt → 输出落入 dig→pay linmem」；继续修 XVM / 换解密原语。

## call#1 副作用 / call#9 入口对照（本轮）

- call#1：40 次采样，`ret==b`，**linmem 窗无 diff** → 可维持 `return TOS` stub。
- call#9 入口：`g0_tos=468017`（与主机一致）；dig 与 gold 一致。
- **入口种子 `linmem[468129]` 主机≠真机**（约 14/44 字节同）：
  - 真机 `00f1536539560e20…0a441f2a`
  - 主机 `5124070039560e20…e2ac1f2a`
- 归因：f10 在 call#9 **之前**写 seed 已偏（非 cfg 下发、非 g0 初值）。下一刀：对拍 f10 写 `local6+80` 的前 4 字节来源。

## call#5 铁证（本轮）

- 真机 call#9 入口：`ws+72 = 00f15365` = freeze `time.sec=1700000000`；seed 前缀同此。
- 主机误把 `call#5` 当 workspace → 写入 `51240700`（`local6` 指针 LE）。
- **已改**：`call5 → clock.sec`；`call6 → 0`（仅此一次、对齐 seed[8:10]=0000）。
- 种子对拍曾停在 **28/44**：`seed[16:24]⊕0xfb`、`seed[32:40]⊕0xe8`（`ws+208` 源偏）。

## CRC 表窗口残缺（本轮铁证 → 种子 44/44）

- 同 nibble/`tbl[0:512]` 下宿主 `key@551=0x1d`、真机 `0xe6`（差 `0xfb`）；根因不是算法常数，而是 **线性内存 CRC 表越界读到 0**。
- 入口窗原先：`o_45056`/`o_46080` 各 512B；CRC 基址 `46160`，有效下标仅 ~0..107。下标 ≥108（如 `46836`）宿主读 0，真机非 0。
- 已用真机 dump 扩窗：`capture/s1_crc_tables.json`；并写入 `s1_locals_entry.json`（`o_45056`→2KiB，`o_46080`→1104B）。
- **call#9 入口种子 44/44**（`00f1536539560e20…0a441f2a`，与 `s1_xor_key` 真机窗一致）。
- 仍未对齐：`pay56`（call#9 内 ~23 万步后写出；金样仍 miss）。

## call#9 体内（续）

### 已闭合
- **linmem[1024:]** 查表：`load8(idx+1040)`。仅 4KiB 时 idx≥4339 读 0→sbox 被清零。已扩为 `bytecode.bin[7896:]` 全长 57640B（`s1_locals_entry.json` o_1024）。
- **i64.load**：按原生 peek TOS + 写回 lo/hi（与 i32.load 一致）。
- f9 头 `i64.load offset=1024/1032` 把该表 16B 填入 `alloc+16`（key16=`6e2052fb…`）。
- XOR 工作区在 `*(alloc+48)`（`call0_alloc(48)`），~rel500 与真机 seed⊕key 一致。
- **call#1 = AES GF(256) 乘法**（非 TOS identity）。MixColumns 后 sbox@5000 与真机一致：`f353b39d59a6f66cc67cd075f7a12a7f`（= mixcol 首字节列）。
- 真机 xor 工作区 ~rel100000 起等于 **gold pay56 前缀** `59b99064…`。

### c9 写入源（已闭合）

- **真机**：`s1_a196_watch.json` — call#9 step **2952**，`i32.store8` @ f9 **pcOff=1469**，`alloc+199` 写入 **0xc9**。
- **字节码**（LEB memarg）：`load8(alloc+216/220) → call1(a,b) → local.set1 → i32.load(alloc+332/+324) → add(=addr) → local.get1 → store8`。
- **`cc 02` / `c4 02` 不是 opcode 0x02**：offset 字节高位触发 LEB，续字节 `02` 计入 offset（332/324）。旧「i64.split 被吞」假说 **作废**。
- **call#1 = `gf_mul(a,b)`**：`local.set1` 后 `get1→store8` 写入 `gf(71,3)=0xc9`。主机改 GF 后 a196 前缀 / sbox@467777@5000 与真机对齐。
- 旧 `ret==b` 采样与 store 铁证矛盾；以 store/a196/sbox 为准，保留 call1=GF。

### pay56 已闭合（主机纯算）
- 扩 `o_1024` 后：`pay_match=True`，`pay56==gold`（`59b99064bc15f5f6…`）。
- 查表 OOB=0；gold 出现在 work@467601；主码 pack/`memory.copy` 路径正确。
- **已接**：`s1_xvm_interp.dig_to_pay56`；`xhs_sign.compute_s1_payload(p1=..., ctr=..., sec=...)` 走 XVM，不再依赖 `S1_COEFFS`。
- **纯算 home**：曾×5 `-100`；根因是 `XHSSigner` 重拼 xy（硬编码 `sid=session.1`），非 XVM。
- **探针**：`e2e_mua_keep` / `e2e_pure_mua_probe` → 纯算 mua+sig + 抓包 xy → **`406+code0`**（纯 mua 可用）。
- **s1 swap**：错误 endian/不同 pay56 仍 code0 → 游客路径 s1 校验松；gold 对拍仍是算法铁证。
- **真机重采 + 代理复验**（2026-07-15）：设备内 TITiny home `406+code0` → 刷新 `live_session.json`（新 gid/id_token/sid）→ 主机全套纯算 + `XHS_HTTP_PROXY` → **`code==0`**（`artifacts/e2e_pure_home.json`）。此前 `-20240855` 为旧会话/出口软封，非硬件、非 XVM。
