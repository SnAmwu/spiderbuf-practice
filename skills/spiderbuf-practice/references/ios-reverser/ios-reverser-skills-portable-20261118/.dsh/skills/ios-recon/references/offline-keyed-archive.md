# Foundation 归档的离线对象图

使用已有本地 `NSKeyedArchiver` XML/binary plist，保留 `$objects` 原始索引、命名 `$top`、`$class` 与 UID 引用，避免把共享/循环关系递归展开成一个看似完整的普通字典。工具由 ios-recon 拥有，不新增 Skill、MCP 或设备入口。

## 已落地工具

在项目根目录使用[inspect_keyed_archive.py](../../../../tools/inspect_keyed_archive.py)，仅依赖 Python 标准库：

```powershell
.\.venv\Scripts\python.exe -X utf8 tools/inspect_keyed_archive.py projects/<target>/artifacts/archive.plist --output projects/<target>/artifacts/archive-graph.json
.\.venv\Scripts\python.exe -X utf8 tools/inspect_keyed_archive.py projects/<target>/artifacts/archive.plist --root root --offset 1000 --limit 1000
```

替换成实际已有文件和根名；输出目录须已存在，输出文件不得已存在。默认 stdout 是 UTF-8 JSON，失败写 stderr 并返回 1，不把失败包装成空成功。输入必须为本地常规文件；UNC/URL、symlink/reparse 路径被拒绝，不自动连接设备、处理远端路径或装依赖。输入文件不改写。

## 读取结果

| 返回事实 | 含义与限制 |
|---|---|
| `source_path/archive_sha256/archive_bytes` | 绑定本次读取的原始字节；不是 IPA、整目录或设备身份摘要 |
| `objects[].id/value` | 原 `$objects` 索引和序列化值；分页不重新编号；缺失字段保持缺失 |
| `class_id/class_name/status` | `$class` 指向的 class descriptor；`unknown-class` 表示名字虽可读但类语义未执行/恢复，`unresolved-class` 不猜类型 |
| `references[].source/path/target/status` | 原始 UID 边；`source=null` 是 `$top`，状态区分 resolved/nil/unresolved/malformed；resolved 仅表示表内索引存在 |
| `total_objects/total_references/next_offset/truncated` | 总量来自完整结构扫描，页内仅包含该页对象和它们的边及所选根的边；截断不得写成全量 |

`--root` 只选择某个 `$top` 名称，不筛选可达对象；对象分页仍按完整原表。即使选定 root，也不能将其他节点视为该 root 的已证业务依赖。真正 binary UID 与普通 `UID`/`CF$UID` 同名字典区分；XML 仅把单键、数值型 `CF$UID` 按该格式的 UID 约定解释，同形普通数值字典无法仅凭 XML 字节区分意图。

合法 UID 自环/互环/共享保留为边，不实例化类或解引用执行。底层 binary plist 容器自身成环则拒绝，两者不同。UID 0 只有在对象 0 为 `$null` 时标 nil；不能区分 conditional nil 与普通 nil。`bytes` 输出 base64 typed value、date 输出 UTC 字符串、大于 JSON 精确整数范围的普通 integer 输出十进制字符串、非有限 real 保留 typed marker；不把 typed marker 当原存储字段。

## 有界支持与后续分诊

- 输入最多 8 MiB，binary plist/归档表最多 100,000 个对象，原始容器引用与展开访问各最多 200,000，嵌套最多 128 层，每页 1–20,000 对象。投影数据与最终 UTF-8 JSON 各受 32 MiB 预算；JSON 逐块计量后才写输出。预算失败是未产出结果，不是“没有对象”。
- XML 支持 UTF-8 与 plistlib/Expat 接受的 BOM 编码；重复字典键、自定义 XML entity、越界/截断及未覆盖 binary marker 显式失败。预算和格式门是本工具边界，不能宣称完整 REA 解码覆盖。
- 普通 `Info.plist`、compiled `NIBArchive`、storyboard UI 关系、IPA 解包、Mach-O/dyld、FairPlay、签名信任和真实设备行为不在此工具范围。现有 Mach-O/加密/签名步骤继续按 ios-recon / ios-unpack；未实现的 IB/dyld 引擎不能换名宣称已吸收。
- `NSKeyedArchiver` 存储在 Keychain 或缓存只证明该文件中的序列化事实，不证明运行期仍在用、服务端已登记或字段可纯算；字段归属与生命周期交 ios-protocol-signature 的现有谱系流程。

## 来源与验证等级

图语义参考本地 REA commit `21650455a9c90a26e725c3505a3c17054cc4516c` 的 `src/domain/apple/keyedArchive.ts`、`src/artifacts/apple/KeyedArchiveReader.ts` 与 `docs/native-investigation.md`，按项目 Python 环境实现更窄的单功能工具；MIT 归属及许可保留在脚本头。未复制整个 REA、Node 引擎、MCP schema 或原 iOS Skill。

[合成 fixture 测试](../../../../tools/test_inspect_keyed_archive.py) 验证格式、UID图与拒绝/不覆盖边界；不证明真实 App 归档语义、iPhone 运行或业务成功。本轮维护范围及精确来源/hash/回退记录在项目维护工件和 `.claude/skills/EVOLUTION_LOG.md`，不新增第二套历史索引。
