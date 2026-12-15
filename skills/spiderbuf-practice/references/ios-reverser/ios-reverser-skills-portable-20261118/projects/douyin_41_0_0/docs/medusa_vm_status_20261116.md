# x-medusa keystream 纯算：VM 反虚拟化状态（2026-11-16 21:30）

## 结论
- 注册端点**强制 x-medusa**（实测：只删 medusa → HTTP 200 + 100B 零响应 `{"device_id":0,...}`；随机 CT 同样 200+零响应）→ 纯算新设备注册的**唯一未闭环项**。
- medusa CT = CT(PT) 的流式 XOR（同请求重签大部分 CT 相同、608 族仅 26 个受约束 bit）；PT = MSSDK 设备/环境报告 protobuf（可离线构造，`scripts/medusa_keystream.py --verify` 214/214 layout）。
- 生成算法在 MSSDK VM 内：主程序 = `AwemeCore+0x2A2BF9D0`（18544 words）；引擎 = `0x7918C40 → 0x791ABB4 → 主循环 0x791F75C`；handler 表 `0x3234E038`、bias `0x4E8C`；ISA 64/64 op 语义已还原（op15 `X[dst]=X[src]+sext16(imm)`、VM-CALL=op22 sub16 ×10 处）。
- 离线复现当前 **0/3**（608 族 3 对 (PT,CT) 金样本）：阻断 = 缺两份动态数据——
  1) **OPH**：medusa 帧内 op 执行序 `(op,word,regfile)`；
  2) **THK**：8 步 provider 回调的 sret 输出（provider_1_256B→2_320B→3_64B→4_32B→b64decode→5_256B→b64decode→b64encode_A）。

## 已落盘证据
- VM 程序 dump：`capture/vm_vd1_20261116_204857/000002_x.bin`（32768B，ptr=0x2bc137130，sha256 前缀 `14bfe00b4baf8d96…`）+ `000001_x.bin`（槽区 280B）；两次快照与跨启动逐字节一致（无随机化）。
- 引擎调用：`capture/vmid2_stdout.log`（UTF-16，"VMID "）：17 个引擎程序，medusa 主程序 37 次、`ct_alloc` 296 次（depth=2）。
- provider 长链 LR：`capture/vm_cbl1_20261116_210120.jsonl`（632 cbl + 296 cta；native lr = 0x793CF08/0x7913A3C/0x793D73C/0x7913C5C/0x78E0668/0x78DE718）。
- 动态采集尝试：`capture/vm_thk1_20261116_211623.jsonl`（THK 20 条，x8h 全 null、疑似 sret 读法错误、18s 后 app 崩溃）；`capture/vm_oph1_*.jsonl`、`capture/vm_oph2_*.jsonl`（仅 `OPH {"n":12}`，零 op 事件；stdout `capture/oph2_stdout.log` 无 FRIDA-error）。
- 静态交付：`docs/static_k_mssdk_vm.md`、`docs/static_k2_mssdk_medusa_vm.md`、`docs/static_j_medusa_keystream.md`、`binary_analysis/mssdk_vm_medusa*.json`、`artifacts/mssdk_vm_medusa_prog_disasm.txt`(1.28MB)、`scripts/mssdk_vm_*.py|js`。

## 追加实验（21:26–21:28）
- `mssdk_vm_ophook.js` 三次（40s/25s 默认顺序 + 45s `--eager`）：全部只有 `OPH {"n":12}`，**零 eng/op 事件**；`capture/vm_oph3_20261116_212727.jsonl` 为 eager 跑，tap=False（hook 先装后隐私点击未生效，app 疑似在早期 medusa 执行时被 hook 影响崩溃）。默认顺序两次（oph1/oph2）tap 生效但同样零事件——推断 **medusa 帧执行发生在 hook 安装（8s）之前**：当前容器为"已同意隐私 + 已注册"的 warm 态，冷启动在 ~1–2s 内即完成 device_register/签名，而 probe2 默认在 8s 才装 hook；eager 模式能覆盖但疑似被 hook 副作用打断。
- 建议 vm-static 若要复现：先清 App 容器（保留 metadata）制造"隐私未同意"冷态 → probe2 `--eager`（hook 在 1–2s 安装）→ 8s 点隐私 → 注册在 hook 之后发生，可完整覆盖 medusa 帧；或改脚本在 `spawn` 阶段（resume 前）attach 引擎（避免早期执行窗口）。

## 下一步（vm-static 处理中）
1. 修 OPH/THK 脚本（门限/地址/寄存器上下文读法；或换确定性 hook 点——例如 hook 主循环取指后单点 dump `(op,word,regfile)`，或 hook 8 个 provider 的 sret 写回）。
2. 拿到数据后：反推剩余 op 语义 → Python 解释器跑 medusa 程序 → 3 对 (PT,CT) 逐字节验证 → 抽 `build_ks()/build_ct()`。
3. 验收后接入 `scripts/register_pure.py --variant C`，实现**全纯算新设备注册**（当前 3 台设备注册成功，medusa 字节仍取自同安装抓包）。

## 已知环境坑
- 本机 frida：`Module.findBaseAddress` 返回 null（用 `Process.enumerateModules()`）、`Memory.readPointer` 不存在（用 `ptr().readPointer()`）、attach 函数内部派发点会被 Frida 拒（attach-safe 版本已避开）。
- 本机 unicorn 2.1.4 对 `__DATA` 页 CPU 读不可靠（`UC_ERR_READ_UNMAPPED`）→ 离线执行需「常量窗复制到 scratch + 改 slot 指向」重定位。
