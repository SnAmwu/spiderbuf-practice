# 9.45 vfc 发码链路 — 静态分析白盒全解（2026-09-03）

> 版本对齐: 设备当前 9.45 (9450825)，子 Agent 之前拉的是 9.44.1 — 本文档全部基于 9.45 运行时实证。

## 1. 路由表结构（XYGCGrowthAPISet 实证）

- vfc 路径字符串 `/api/sns/v1/system_service/vfc_code`（len=35）在 `__DATA_CONST`
- 指向它的路由表条目 32 字节：`{char* 字符串指针, u64 长度, void* 类型指针, u64 常量}`
- 第三字段 = `__NSCFConstantString` 的 isa（0x1f653afb8 共享缓存）
- 第四字段恒 0x7c8（所有条目相同）
- 字符串连续存储（前串尾+1 是下串头）
- **路由表在 dyld rebase 阶段被处理，运行时无代码访问该条目**（MemoryAccessMonitor 实证：运行中发码 + 冻结启动初始化均零命中主模块访问）

## 2. 发码请求的网络发送调用栈（write() 时刻实证）

模块偏移（ASLR 无关），共 16 帧，全部主模块内：

| # | 偏移 | 语义（反汇编确认） |
|---|---|---|
| 00 | 0x6C6C78 | write 包装（EINTR 重试，bl 0x7c9da28） |
| 01 | 0x6C6BF4 | 写调度（正常/异常双路径） |
| 02 | 0x6C7F98 | 发送缓冲组装（adrp 0x6c7000 数据区） |
| 03 | 0x638540 | socket 写入口 |
| 04 | 0x62AD94 | 缓冲消费循环（[x22,#0x68] 缓冲 + [x22,#0x72] 长度） |
| 05 | 0x62AC04 | 缓冲写分支 |
| 06 | 0x4013D8 | **虚函数写出** `blr x8`（vtable 分发，流写） |
| 07 | 0x4842D4 | 流缓冲写出（调 0x40139c） |
| 08 | 0x4813C8 | 流缓冲管理 |
| 09 | 0x481100 | 流缓冲状态 |
| 10 | 0x48A450 | QUIC 流发送调度 |
| 11 | 0x631710 | **会话发送**（调 0x48a39c，[x19,#0x3c0] 会话对象，[x19,#0x2d0] vtable） |
| 12 | 0x63165C | 发送包装（[x20,#0x2d8] 状态字节，bl 0x6316b4） |
| 13 | 0x65BF58 | **协议分发点** `blr x8`（[x21] vtable +0x28，x19+0xb38 数据源，x19+0x670 状态对象） |
| 14 | 0x65BC1C | **请求状态机**（[x0,#0x6b0] 状态 0/1/2 分支 → 发送/等待/完成） |
| 15 | 0x65BB7C | 状态机上层 |

## 3. Hook 点结论

**推荐 hook：偏移 0x65BF58 所在函数**（协议分发点）：
- 调用前 `x19` = 请求/session 对象（x19+0xb38 数据缓冲，x19+0x670 状态）
- `blr x8` 是 vtable 分发——hook 此函数可截获每次请求发送的完整对象
- 模块偏移固定，运行时 = Module.base + 0x65BF58

**次选 hook：0x63165C**（会话发送包装，[x20,#0x2d8] 状态机）
**数据面 hook：0x62AD94**（发送缓冲消费，[x22,#0x68] 指针 + [x22,#0x72] 长度 = 明文请求帧可 dump）

## 4. 为什么之前的 hook 全落空（实证排除）

| 尝试 | 结果 | 原因（实证） |
|---|---|---|
| apiSnsV1* selector | 运行时零存在 | 9.45 API 层全 Swift 化 |
| NSJSONSerialization | 未命中 | Swift 用 JSONDecoder 原生路径 |
| NSURLRequest.requestWithURL: | 未命中 | cronet 不走 CFNetwork |
| CRNHTTPRequestInfo setUrl: | 零命中 | 该类是 metrics 用途非请求路径 |
| 路由表 MemoryAccessMonitor | 零命中 | 表在 dyld 阶段消费 |
| SSL_write（vfc 关键字） | 零命中 | 发码走 QUIC(h3) 不经过 SSL_write |

## 5. 传输实证

发码走 **QUIC/UDP write()**（fd 45/46，帧长 1273/1747 等）——传输层 100% 实证。

## 6. 结论

- vfc 发码 = Swift API → cronet(C++) → quiche QUIC → write(UDP)
- 网络链路全白盒（16 帧偏移全记录）
- 下一步：hook 0x65BF58 验证请求对象内容（明文 URL/headers 在此可 dump）
