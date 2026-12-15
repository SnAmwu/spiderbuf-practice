# 2026-10-21 清理归档

本次清理把「当前还在用」和「历史/一次性/重复」分开：
- **删除**：字节级重复、明确废弃的中间产物、损坏的未完成 IDB、0 字节文件、pyc。
- **归档（移动）**：过时脚本/ hook / 文档、v1 webapp 遗留数据。全部可用 `restore.ps1` 还原。
- 没有做任何「内容改写」；证据文件（capture/、artifacts/）除了字节级重复外全部保留。

## 目录

| 路径 | 内容 |
|---|---|
| `moved/` | 归档文件，保持原相对路径 |
| `manifest/inventory.jsonl` | 清理前全量清单（path/size/mtime/sha256） |
| `manifest/dupes.json` | 清理前发现的字节级重复组 |
| `manifest/scripts_plan.json` | scripts 保留闭包 + 归档候选（含原因） |
| `manifest/deleted.jsonl` | 删除清单（含删除理由与 sha） |
| `manifest/moved.jsonl` | 归档清单（含理由与 sha） |
| `_scripts/` | 本次清理使用的分析/执行脚本（可复跑核对） |

## 还原

```powershell
# 全部还原
powershell -File .\archive\2026-10-21-cleanup\restore.ps1
# 只看计划
powershell -File .\archive\2026-10-21-cleanup\restore.ps1 -DryRun
# 只还原某个目录，例如 docs
powershell -File .\archive\2026-10-21-cleanup\restore.ps1 -Filter "docs\\"
```

## 确认无误后彻底腾空

归档仍在项目盘内，不会自动释放空间。确认不再需要后：

```powershell
Remove-Item -Recurse -Force .\archive\2026-10-21-cleanup\moved
```

删除清单里的文件已做等价性校验（重复文件保留副本 / 中间产物有正式版），`manifest/deleted.jsonl` 记录了每个文件的 sha，可用于对账。
