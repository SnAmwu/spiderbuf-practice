# R212 出生链采证与决策（2026-10-19 06:00–06:06）

> 执行：device-capture，GO token `LEAD-APPROVED-R212-FRESH-BIRTH`；唯一 1 次 wipe，未自动恢复。
> 证据：`artifacts/r212_fresh_birth/captures/run_20261019_055957/`、`FRESH_BIRTH_REPORT.md`、`RESTORE.md`、`backup/backup_20261019_060005/`。

## 1. 结果

- 备份：容器 tar.gz 5,082 B / 15 members / sha256 `9ce88857…`；
- wipe：06:00:09，`wipe_attempts=1`（脚本拒绝第二次）；容器 20 KB/3 文件 → 仅 metadata + 空骨架；
- **出生链 13 条**（spawn，120s）：`/clean` 200、`/r`×3 200、**`/cad` 200（1231 B，sha256 `0e45c5b9…`）**、**`/o` 200 + 316 B 响应（o_316=True）**、`/n` 200、`/call` 200、`client/cold2` 200、**晚到 `/r` 812 B @ +21.5s**；
- **`client/init` 未观察到**（[NOT-OBSERVED]，原因未定：可能被 dav `/n`/`/call` 响应替代、或捕获窗口/时序遗漏——列为开放问题）；
- DC/ATT 真实调用：token **2257 B**、attestation **5348 B**；`att_call=7/att_result=2/class_call=7`；
- Keychain `-34018`×48、entitlements absent（与 R205 重签基线一致）；
- 伴随面：出生链结束后 companion attach `TransportError: timeout`（非致命）→ Cronet/SLS/`/sa` `[NOT-OBSERVED]`；
- App 保持新游客运行（PID 14367），无崩溃。

## 2. Lead 决策

1. **不恢复容器**：保留新游客状态。理由：备份仅含容器（20 KB/3 文件），Keychain/IDFV/entitlements 本就不在备份范围；恢复收益低、且当前状态更接近"新游客"。备份与 `RESTORE.md` 留档，如需回滚可按文档手动执行（先停 App）。
2. 本次为"半新身份"实验（只清容器），结论不可外推为"完整新设备"。
3. `client/init` 缺失记为开放问题：若后续需要，单独设计一次 spawn 窗口更长的采证（不阻塞当前路线）。

## 3. 与 R208 暖身份链的差异（[RAW]）

| 项 | R208（暖身份） | R212（wipe 后 spawn） |
|---|---|---|
| `/clean` / `/r`×3 | 有 | 有 |
| `/cad` 200 | 1231 B | 1231 B（sha 不同） |
| `/o` + 316 B | 有 | 有 |
| `/n` `/call` | 有 | 有 |
| `client/init` | 有 | **未观察到** |
| 晚到 `/r` 812 B | 有 | 有 |
| DC/ATT | 2257 B / 5349 B | 2257 B / 5348 B |

## 4. 下一步

- R213 smoke（527302399）正在执行；R209-2（22+ 复验）设计中（r209-harness）。
- 若需要完整"新设备出生链"，下一轮再做：更长 spawn 窗口 + companion 二次 attach 的容错重试（本次 attach 超时）。
