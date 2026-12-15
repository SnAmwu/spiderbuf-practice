# frida-mod —— 魔改 frida（反检测）

自己拉设备端标准版 frida 17.15.3，等长替换检测特征串后重签部署。**不下第三方 pre-modded 版**（网上多为阉割/特征没改干净）。

> **v2（2026-08）**：v1 只改 ~10 个线程名/路径，644 处含 `frida` 的串里绝大部分没动，被 metasec 系扫内存照样抓。v2 引入【定向替换 + 保护区间 + 全量替换】，把 agent/server 内部的 frida/Frida/gum/GLib 特征串等长清掉，同时用保护表把 host↔device 协议串原样保留。
>
> **P2 协议改名（2026-09-22）**：`re.frida.*`/`/re/frida/*`/`frida:rpc`/`FridaAgentSession`/`frida_agent_main` 五组 host↔device 协议串**等长改名**（→ `re.corea.*` 等）并同步打 host `_frida.pyd`+`core.py`（`patch_host_protocol.py`），杀 mach 端口名/D-Bus 路径/内存扫协议串三个旗舰向量。protect 表缩到只剩 `frida-2.0` 部署目录。
>
> **P3 全源码（2026-09-22）**：server 基线从官方 std 换成**自编译源码版**（GH Actions frida@17.15.3 + backtracer patch + level2 + P2，抽 thin arm64），daemon 身份换 `/var/jb/usr/sbin/coreservd` + `re.coreload.svc2`。根因实证：源码 server 装旧路径必 SIGKILL（LastExitStatus=9，路径/label 键强杀），新路径即活。金丝雀 11 向量 EXPOSED 1（仅 tcp 端口=P4 部署形态）。

## 病根复盘（为什么 v1 还是被检测）

扫 `frida-agent.dylib.orig`：含 `frida` 的独立串 **644 个**（v1 只动了 ~10）。残留重灾：
- `Frida*` GObject 类型名 860 处（`FridaSession`/`FridaDevice`/`FridaControlService*`…）→ 内存扫描命中
- `_frida_*` / `frida_server_*` C 函数名 hundreds → 内存扫描命中
- `gum`/`Gum` 1296/858、`glib`/`GLib` 252/16 → GumJS/GLib 引擎特征（正常 App 无）
- `gum-js-loop` 线程名（头号特征，v1 已改）
- 编译进二进制的 frida-core 源码路径（`subprojects/frida-core/...`）→ DWARF/调试串

符号表/导出已 strip（无 `_frida_*`/`_gum_*` 导出），所以特征集中在 **`__cstring` 段**，等长替换即可。

## 文件

| 文件 | 说明 |
|---|---|
| `frida-server.orig` / `frida-agent.dylib.orig` | patch 输入基线（17.15.3）。**agent=自编译源码版**（backtracer cloak patch）；**server.orig=官方 std** 仅作回滚锚——现役 server 由 `frida-build/artifact-installed` 生成 |
| `frida-server.src.patched` / `frida-server.src.thin.patched` | 源码 server + level2 + P2 改名（thin=抽 arm64 切片，`_p3_thin.py` 生成）|
| `frida-server.patched.std-rename-ok` | 官方 std + level2 + P2 的可用回滚锚 |
| `frida-server.entitlements.plist` | 原 server 的 entitlements（重签回填用，23KB 平台级权限）|
| `patch_frida.py` | **v3** 魔改脚本：定向 + **协议改名** + 保护区间 + 全量替换 → `*.patched` |
| `patch_host_protocol.py` | **P2 host 侧**配套：`_frida.pyd` 5 组裸串 + `core.py` 2 处字面量等长改名（`--revert` 回滚）；两端不同批 = RPC 断 |
| `verify_rpc.py` | P2/P3 判官：connect→spawn→inject→send/recv→rpc.exports→kill 全链路冒烟 |
| `deploy_frida.py` | 重签 + 部署：server=`coreservd` daemon `re.coreload.svc2`@27045；agent=`coreservice.dylib` |
| `canary/` | 11 向量检测回归金丝雀 + runner + 报告（判官：EXPOSED 数）|
| `svc-bypass/` | P1：svc #0x80 指令层反反调试（内嵌汇编 ptrace/sysctl 直调目标用）|
| `frida-build/` | level3 源码重编仓库（GH Actions 产物 + backtracer patch + stealth js）|
| `device-current/` | 从设备拉回的"当前实际在跑"版本（对比分析用）|
| `analysis/` | Mach-O 结构/特征串/导出分析脚本与报告 |

## v3 patch 机制（patch_frida.py）

### 执行顺序（避免冲突）

1. **定向替换**（所有 level）：线程名/进程名/daemon/agent 文件名/目录等"特定串"→ 不含 frida 的目标。
2. **协议改名**（所有 level，P2）：`frida:rpc`→`corea:rpc`、`FridaAgentSession`→`CoreaAgentSession`、`frida_agent_main`→`corea_agent_main`、`re.frida.`→`re.corea.`、`/re/frida/`→`/re/corea/` 五组等长替换。**host 侧必须同步**（`patch_host_protocol.py` 打 `_frida.pyd`+`core.py`），单边 = RPC 断。
3. **全量替换**（level≥2）：剩余 `frida`/`Frida`/`FRIDA` 子串等长替换，**保护区间跳过** `frida-2.0` 部署目录（协议串已改名，天然不被命中）。
4. **全量 gum/GLib**（level≥3）：额外清 `gum`/`Gum`/`glib`/`Glib`/`GLib` + `gmain`/`gdbus` 线程名。

### 保护表（仅剩部署依赖）

- `frida-2.0`（部署目录，deploy 装 `/usr/lib/frida-2.0`，server 据此加载）

> 协议串走"改名"而非"保护"：两端等长同步替换后通信无损，且这些串不再含 frida 子串——mach 服务名探测（`bootstrap_look_up("re.frida.AgentSession17")`）/D-Bus 路径扫/内存串扫全部落空。金丝雀 `mach_ports`/`mem_scan` 双 hidden 实证。

### 三档

| level | 内容 | frida 残留(agent) | gum/GLib | 风险 |
|---|---|---|---|---|
| `--level 1` | 仅定向（= v1 行为，已 e2e 验证）| 253 | 1296/252 | 低（回退用）|
| `--level 2`（默认）| 定向 + 全量 frida/Frida/FRIDA | **82**（全在协议串）| 1296/252 未动 | 低（清最大检测面）|
| `--level 3` | level2 + 全量 gum/Gum/glib/GLib + gmain/gdbus | 82 | **0/0** | 中（GumJS 引擎符号全改，需 e2e 验证）|

**建议**：先部署 level2 验证功能 + 实测检测；若 metasec 仍扫到 gum/GLib，再上 level3。

## 定向替换明细（等长，null 边界 / 裸串）

| 原串 | 替换 | 作用 |
|---|---|---|
| `gum-js-loop` | `ios-ui-loop` | frida JS 线程名（头号检测特征）|
| `pool-spawner` / `pool-frida` | `pool-workerq` / `pool-corea` | 线程池 |
| `frida-main-loop` | `system-mainloop` | 主循环线程 |
| `frida-server` | `systemagentd` | server 进程/日志名 |
| `frida-helper` | `system-hlper` | helper |
| `re.frida.server` | `re.coreload.svc` | launchd/daemon label |
| `frida-1.0` | `frida-2.0` | agent 加载目录（部署隔离；含 frida → 全量阶段保护）|
| `FridaAgent` | `CoreServic` | LC_ID_DYLIB install name（null 边界=不碰 FridaAgentSession 协议）|
| `frida-agent.dylib` | `coreservice.dylib` | agent 文件名（裸串）|
| `FridaScript` | `SystemScrpt` | script 引擎 GObject 类型名前缀（内部，非协议）|
| `frida-agent` | `core-agentd` | agent 内版本串 |

## 用法

```bash
# 1. 生成魔改产物（基于干净的 .orig 标准版，不继承旧 patch）
python patch_frida.py                  # 默认 level 2
python patch_frida.py --level 3        # 全量含 gum/GLib（需 e2e 验证）
python patch_frida.py --scan           # 只扫描 .orig 残留特征，不改文件

# 2. 部署（rootless /var/jb/ + 公钥免密；先确保设备越狱已激活、SSH 可达）
python deploy_frida.py --deploy
python deploy_frida.py --revert        # 清魔改产物，原 frida 不受影响
python deploy_frida.py --test          # 连魔改版(27045) spawn+inject 验证
```

## 部署隔离（rootless，绝不弄坏现有 frida）

| | 现有（原版，不动） | 魔改版（现役，2026-09-22 P3 起） |
|---|---|---|
| server | `/var/jb/usr/sbin/frida-server` | `/var/jb/usr/sbin/coreservd` |
| agent | `/var/jb/usr/lib/frida-1.0/frida-agent.dylib` | `/var/jb/usr/lib/frida-2.0/coreservice.dylib` |
| 端口 | 27042 | **27045** |
| daemon | `re.frida.server` | `re.coreload.svc2`（旧名 systemagentd/re.coreload.svc 已废弃）|

**连魔改版**（不是 USB 默认，要显式连）：`tidevice relay 27045 27045` 后 `frida.add_remote_device('127.0.0.1:27045')`。

### ⚠ 路径键强杀（P3 根因，别再踩）

源码自编译 server 装 `/var/jb/usr/sbin/systemagentd`（旧名）+ label `re.coreload.svc` 必 SIGKILL（`LastExitStatus=9`，launchd 无日志，amfid 静默）；**同一二进制**换新路径+新 label 即活。判据实验：fat 切片结构/entitlements/签名全排除（A1-A3+thin T1），唯一变量是路径+label。怀疑 Dopamine 按路径查表注入 entitlements/校验。**教训：换 server 内容必须同时换部署路径与 label**（deploy_frida.py 已固化 coreservd/svc2，换下一版 server 时再轮换，如 coreservd2/svc3）。

## 已知遗留 / 后续

- **tcp 端口 27045/22 暴露**：canary 唯一 EXPOSED 向量，属 P4 部署形态（监听端口可被 localhost 扫描发现）。缓解=按需启停 daemon 或换高端口；不改协议。
- **dyld 路径含 `frida-2.0`**：部署目录名保留（deploy 依赖）。可选增强：改成无 frida 目录名（同步改 deploy + patch 的 `frida-1.0` 映射），代价是 deploy/revert 路径全改。
- **binary 内 daemon label 串 `re.coreload.svc`**：patch 的 `re.frida.server→re.coreload.svc` 等长映射与现役 plist label（svc2）不一致，仅影响 server 自安装 daemon 场景，运行时无消费，无害。
- **P4 待办**：部署形态收口（按需启停/端口轮换/高端口）+ 源码 server 线程名 gmain/gdbus 在 gum 层根治（现靠 stealth v2 的 task_threads/pthread_getname 过滤）。
