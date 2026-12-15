# 汽水音乐 21.3.0 — round 74 状态（纯算专项续：Memory.scanSync 失效发现 + 小写头名表定位）

## 本轮关键发现

### 1) Memory.scanSync 在本机魔改 Frida 中静默失效（方法论修正，重要）
- np243 对照实验：同一 blob 缓冲区内，**手写 JS 搜索**在偏移 19 处找到 `X-Gorgon`，而 `Memory.scanSync(ptr, 0x800, "58 2d 47 …")` 返回 **0 命中**；
- 推论：此前所有基于 Memory.scanSync 的“未找到 trio/头名”结论**不可信**（含 np167/206/207/209/236/242 等），需改用**手写分块读内存 + indexOf** 扫描；
- 已实现 manualFind（0x40000 分块、binary string indexOf）并用于后续探针。

### 2) 小写安全头名表在堆中被定位（np244/np245）
- blob 时刻手动扫描堆（±128MB 范围，48MB 上限）：
  - `'x-gorgon'`（小写）命中堆地址（如 0x74EFAB840、0xBE0FCA660）；
  - 命中区域上下文 = **连续头名表**：`tt-request-time`、`x-tt-trace-id`、`x-argus`、`x-gorgon`、`x-khronos`、`x-ladon`（std::string 数组/名表，运行时构建）；
  - 另一处命中 = JSON 配置（`hpack_optimization_headers_set:["x-ss-cookie","tt-request-time","x-luna-is-background-req","x-tt-trace-id","x-argus","x-gorgon","x-khronos","x-ladon","x-ss-stub"]`）；
  - `X-Gorgon`（大写）仅存在于 blob dump 文本内；tail hex 亦仅在 dump 文本内。

### 3) 原始摘要字节搜索（np247b）
- 用 gorgon 20B raw + helios 36B raw（b64 解码后）在 69MB 堆范围手动扫描：**0 命中**；
- ⇒ 摘要原始字节不在 blob 时刻的堆常驻内存（已成临时寄存器/栈值或已编码消费）。

## 结论
- 纯算算法仍未导出；但扫清了工具层假阴性，并拿到**小写头名表**这一新锚点（头名表/JSON 配置位置）。
- 可继续方向：以头名表地址为锚，扫描其**所有者对象**（指针/引用）→ 追头值写入与计算；或以 hpack 配置消费点为线索。

## 下一步（round 75）
1. 以 np244/np245 的头名表地址为锚，手动扫描“指向该地址的 qword”（生成指针字节串），定位头名表所属容器；
2. 容器上下文中找 header 值槽（std::string value 或 map 节点）→ 确定 trio 值存放结构；
3. 若需要，改在 **签名完成前**（gen_all 时刻，而非 dump 时刻）对 heap 做手动摘要搜索（此时摘要可能仍存留）。

## 状态
设备在线、App 21.3.0 已登录；未发真实点赞请求；goal active（round 73+/80）。探针：np241–np247b；脚本：`dyn_probe244_manualscan.js`、`dyn_probe247_rawdigest.js`。
