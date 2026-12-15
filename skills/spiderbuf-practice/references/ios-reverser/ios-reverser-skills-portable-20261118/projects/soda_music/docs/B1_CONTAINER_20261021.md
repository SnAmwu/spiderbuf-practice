# 0x80B hash 容器 / 构造器 / TTNet filter 调用点（task-75）

> 材料：task-72 的 0x80B 容器/工厂/虚拟调用点；main Mach-O。
> 产出：`devirt/sign_core/b1_container/b1c_scan.json`；脚本 `scripts/vm_b1c_scan.py`。纯静态。

## 0. 核心结论

| # | 结论 |
|---|---|
| 1 | **0x10d1c0224 = 自定义 hash map 的 insert/lookup**（572B）：x0=map、x1=key 对象；key 取 `*(u64*)x1`；hash=`0x10d1c054c`（→0x10d10f4f8 对 8B key 求 hash）；**返回 node+0x18（value 槽）**；rehash 用 `std::__next_prime`（0x10e996334），load factor=1.0f |
| 2 | **节点 40B（malloc 0x28）精确布局**：`+0x00 next`、`+0x08 hash(u64)`、`+0x10 key(u64)`、`+0x18..+0x28 value 16B`（insert 返回 `node+0x18`）；**节点内无 std::string（24B 放不下）** → key=8B ID，value=16B（疑 ptr+len 或两 u64） |
| 3 | **map 头布局**：`+0x00 bucket 数组指针`、`+0x08 bucket 数/mask`（pow2 用 and，非 pow2 用 udiv/msub）、`+0x10 辅助指针`、`+0x18 size`、`+0x20 float load factor`；bucket 链：`slot → node`，node+0x00 为 next；插入时 `[node]=[prev]; [prev]=node` 头插 |
| 4 | **0x80B 对象构造器链（0x10d1c0144→0x10d1c0b64→0x10d1c0b3c）**：malloc(0x80)→清零→**+0x00 vtable=0x1122E80C0**、+0x08=0、**+0x10..+0x50 pthread_mutex_t（pthread_mutex_init attr protocol=1）**、+0x50..0x70 清零、**+0x78=1.0f**；0x10d1c0b3c→0x10d1c0950 包装并调 0x10d147e44(obj+8)（引用计数/持有），`w1=0` |
| 5 | **工厂 0x10d1c01f4 无静态 caller**（经函数指针/vtable 注册）；**容器 insert 0x10d1c0224 的唯一 caller = 0x10d1bff80**（0x10d1bfff8 调用点，356B，TTNet C++ 0x10d1b 区）→ map 实际使用位置 |
| 6 | **调用 env 0x1096b130c（1404B）= TTNet old filter block 循环**：字符串 `ttnet_old_filter_block`、`ttnet_old_filter_block_timing`、`ttnet_old_array_filter_blocks_total_timing`；sel `requestFilterBlock`/`requestFilterName`/`filterObjectsTimeInfo`/`count`/`date`；对每 block 经 `[block+0x10]` 虚调用（LR=0x1096b15bc），x1=context；→ **B1 invoke 是 TTNet request filter block 之一** |

## 1. 容器 ops（0x10d1c0224）伪代码

```c
Value16* map_insert_or_lookup(Map* m, KeyObj* k) {
  u64 key = *(u64*)k;                       // key 对象首 8B
  u64 h = hash_fn(key);                     // 0x10d1c054c -> 0x10d10f4f8(key,8)
  u64 mask = m->bucket_count;               // +0x08
  u64 idx = (mask & (mask-1))==0 ? (mask-1)&h : h % mask;
  Node* slot = m->buckets[idx];             // +0x00
  for (Node* n=slot; n; n=n->next)          // +0x00
     if (n->hash==h && n->key==key) return &n->value; // +0x08/+0x10/+0x18
  // 未找到：malloc(0x28)
  Node* n = malloc(0x28);
  n->next=0; n->hash=h; n->key=key;         // +0/+8/+0x10
  n->value[0]=n->value[1]=0;                // +0x18/+0x20
  // 头插 + 负载检查（+0x18 size vs +0x20 loadfactor*+0x08 count）
  ...
  m->size++;                                // +0x18
  return &n->value;
}
```
- 注意：open-addressing 不可能，是 **separate chaining**；bucket 槽可能是「节点指针」或「指向链头 next 域的指针」（代码里有 `str x22,[x9]`/`ldr x8,[x9]` 两种形态），probe38 遍历时按 **slot 值直接当 node 指针** 先试，若节点字段不自洽再按 `slot-0x00`/`slot+0x00` 处理。

## 2. 0x80B 对象布局（构造器实测）

| 偏移 | 内容 | 证据 |
|---|---|---|
| +0x00 | **vtable = 0x1122E80C0** | 0x10d1c0b64 `adrp 0x1122e8000; add #0xc0; stp x8,xzr,[x0],#0x10` |
| +0x08 | 0 / 引用计数（wrap 时 obj+8 传 0x10d147e44） | 0x10d1c0b3c→0x10d1c0950→0x10d147e44 |
| +0x10..+0x50 | **pthread_mutex_t**（64B） | 0x10d18ec5c: pthread_mutex_init(attr protocol=1) |
| +0x50..+0x70 | 清零 | `stp q0,q0,[obj,#0x50]` |
| +0x70 | 0 | `str xzr,[obj,#0x70]` |
| +0x78 | **float 1.0f** (0x3f800000) | `mov w8,#0x3f800000; str w8,[obj,#0x78]` |

- 0x80B 与「map」关系：0x80B 对象内含 mutex 等，map 结构（+0x00 bucket 指针）属于**另一个结构**（或 map 嵌在对象某偏移后）。**probe38 需 hook 0x10d1c0224 拿 x0=map 基址**，再按 §1 布局读；0x80B 对象按上表读头部。
- 工厂 0x10d1c01f4 分配 8B holder 存对象指针（0x10d1c0144 返回 0x80B），无静态 caller → 由 vtable/函数指针创建；holder 无静态消费者（需动态追）。

## 3. env 0x1096b130c（TTNet filter block 循环）
- 字符串：`ttnet_old_filter_block`（0x1096b139c）、`ttnet_old_filter_block_timing`、`ttnet_old_array_filter_blocks_total_timing`
- sel：`requestFilterBlock`、`requestFilterName`、`filterObjectsTimeInfo`、`count`、`countByEnumeratingWithState:objects:count:`、`date`、`timeIntervalSinceNow`
- 流程：取 block 数组（0x107c440a4/0x107c440b0 枚举）→ 每 block 取 [block+0x10] 虚函数 → `x1=context` → 调用 → 计时/记录；**LR=0x1096b15bc 即调用后继续点**。
- ⇒ B1 invoke 0x10cdb9218 是 **TTNet request filter block**（`ttnet_old_filter_block`）的虚函数；0x80B 是传给 filter 的 **context/输出对象**；返回值忽略（filter 主副作用写 context）。

## 4. probe38 节点遍历/字符串读取精确偏移

**Step A：拿 map 基址**
- hook `0x10d1c0224`（insert/lookup）与 `0x10d1bff80`（唯一 caller）；`x0` = map 基址；dump map+0x00..+0x30。
**Step B：读 map 头**
- `bucket_array = *(u64*)(map+0x00)`；`bucket_count = *(u64*)(map+0x08)`；`size = *(u64*)(map+0x18)`；`load = *(float*)(map+0x20)`。
- 遍历：for i in 0..bucket_count-1: node=bucket_array[i] (8B each)；若 node 为 0 跳过。
**Step C：节点（40B）**
- `next = *(u64*)(node+0x00)`；`hash = *(u64*)(node+0x08)`；`key = *(u64*)(node+0x10)`；`value = node+0x18`（16B；先按两 u64 dump：`v0=*(u64*)(node+0x18)`、`v1=*(u64*)(node+0x20)`）。
- 若 v1 像长度(<=0x1000)且 v0 像指针（0x100000000–0x140000000 或堆 0x16xxxxxxxxx）→ 可能是 **(ptr,len) 字符串**；dump v0[0:v1]；注意 PAC：指针可能带 PAC 位，需 `ptrauth_strip`/`& 0x0000FFFFFFFFFFFF` 或 xpaci 处理；SSO 字符串可能内联在 value 16B 中（若 v0 是 ASCII 字节）。
**Step D：字符串判定**
- value 16B：若前 8B 落在堆/常量区且第二 8B 为长度 → ptr+len；否则两 u64 整数/ID；节点内**没有 std::string 24B** 布局（节点仅 0x28=40B，key/value 都不是 24B std::string）。
- 若读到 char*+len：长度 <= 4096、可打印率 >0.9 即 header 文本（可能为三头值或其 hex）；对照 probe32/33 `8404…`/`3zt…`。
**Step E：对象头（0x80B）**
- `vtable=*(u64*)(obj+0x00)`（期望 0x1122E80C0）；`mutex@obj+0x10`（64B，勿当数据）；`float@obj+0x78`；其余字段按 §2。
- PAC 注意：对象内指针（如 +0x08 refcount 指针）可能带 PAC；dump 时用原始 8B 并标记高 16 位非零。

## 5. dynamic 验证清单
1. hook **0x10d1c0224**（insert）与 **0x10d1bff80**：dump map 基址、key、hash、node；返回后读 node+0x18 value 16B。
2. hook **0x10d1c0144/0x10d1c0b64/0x10d1c0b3c**：dump 0x80B 对象地址、vtable、mutex、float 0x78；确认 0x80B 与 map 关系（是否相邻/嵌套）。
3. hook **0x1096b15b8（blr x8）**：dump block 对象、[block+0x10] 虚拟函数指针、x1=context；返回后 dump context（含 0x80B/map）。
4. hook invoke 0x10cdb9218：入口/返回 + 栈；确认其 virtual target 与 [block+0x10] 值一致。
5. 遍历 map 后与 probe32/33 真值对拍；若 value=ptr+len 且内容为 `8404…`（hex 文本）说明 filter 内已编码；若为二进制 26B 说明编码在后续路径。

## 6. 未解/边界
- 0x80B 与 map 的确切嵌套关系（vtable+mutex 对象 vs map 结构）需动态 map 基址/对象地址对比确认。
- 节点 key 的 8B 语义（hash ID/字符串指针/SSO 前 8B）、value 16B 语义（ptr+len？两 u64）需 probe38 内存 dump 判定。
- 工厂 0x10d1c01f4 无静态 caller（vtable/函数指针注册）；holder 消费者未知。
- env 0x1096b130c 只负责调用 filter blocks 与计时；0x80B 的创建/消费在调用链上游（0x1096b129c/0x1096b1888/0x1096736f4/0x109674b68/0x109688f3c）。

## 7. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_b1c_scan.py
# 输出 devirt/sign_core/b1_container/b1c_scan.json（容器布局/节点/对象头/调用者/env 字符串与反汇编）
```
