# 离线工具入口（只按缺口读取）

工具操作真源仍为ios-recon矩阵；本页只写输入/输出、契约和调用位置，不重复版本清单。历史命令/旧helper名字不是当前API，先核源码与元数据，不为补工具自行连接设备或安装。

## 1. 主机预检，不加载候选库

```powershell
.venv/Scripts/python.exe -B -I -S tools/inspect_host_toolchain.py --group all
```

或后续正常加载新MCP后：`ios_diagnostics(action="host_toolchain", filter="core")`（filter=`core|analysis|all`）。仅查项目`.venv/Lib/site-packages` metadata、声明与固定源码locator；不import候选包、不扫PATH/进程/端口/设备、不执行版本命令，不自动修复。

- distribution的present/version只是完整metadata扫描的观察；不完整单匹配为unknown/version=null；多份不按mtime票选。module/script只是static_present/static_missing/unknown。所有runtime_validated保持false。
- `requirements.txt`是MCP基础声明；`requirements-analysis.txt`是可选分析依赖，并非完整环境lock。报告仅核声明覆盖，不求解版本约束/安装。PyYAML在本轮项目venv仍缺，原系统格式校验器不等于项目依赖已装。
- 无Frida/tidevice时本CLI仍可用；完整ios-device server启动仍需它原有第三方依赖，不能从host分支推出MCP可在损坏环境启动。

## 2. 已有Mach-O与解密候选核对

先把示例中的占位换成已有文件，不以此采样或启动App：

```powershell
# 只读header/LC，不要求三方库；此模式明确不算整文件SHA
.venv/Scripts/python.exe -B -I -S tools/inspect_macho.py inspect "projects/<target>/ipa/Target" --no-sha256
# 默认流式读整文件SHA；--output只能选不存在的新路径，不写输入
.venv/Scripts/python.exe -B -I -S tools/inspect_macho.py inspect "projects/<target>/ipa/Target"
.venv/Scripts/python.exe -B -I -S tools/inspect_macho.py compare "projects/<target>/ipa/Original" "projects/<target>/ipa/Candidate"
```

MCP：`ios_diagnostics(action="macho_inspect", input_path="projects/<target>/ipa/Target")`；或`macho_compare`加`compare_path`。MCP只接受项目内普通本地文件且不写output_path；CLI接受显式本地文件。最大每文件2GiB/32 slices、每slice 4096 LC/4MiB LC字节，CLI报告256KiB、MCP包装128KiB，超限命名错误，不静默缩成成功。

- 支持thin32/64与FAT32/64的大小端；逐slice核当前LC、CPU/UUID、segment filesize/vmsize、crypt与签名/版本范围。segment映射只认file-backed范围，zero-fill拒绝；SG_HIGHVM明确E_UNSUPPORTED，不伪支持。
- fileoff/cryptoff均为slice-relative；宿主文件位置加slice_file_base。vmaddr为文件声明地址，不含ASLR slide，不是运行PID内存地址。旧MusicallyCore固定SEGS不能代替当前头。
- compare核结构/UUID/CPU与原加密区间、cryptid允许差异之外的字节相等；原加密区间必须有变化、候选标0。**这些都不证明真实明文**；仍须ios-unpack的来源、范围字节与原加密区间静态验收。
- 输入必须由调用者保证稳定。stat和header复读只是启发式；已实证快速同尺寸body写可漏检。hash/差异只对应本次读到的流，不是原子/不可变快照；不要对活跃输出验收或为了冻结而锁写现有会话文件。
- 不反汇编、不验CMS/签名信任、不解析section内容/符号/重定位或IPA Zip，不加载二进制。不能因cryptid=0、Exit0或compare通过宣称完整脱壳。

## 3. 已有能力，先路由别再造

- Foundation UID/对象图已有[归档工具](offline-keyed-archive.md)，不是通用Mach-O或SQLite导出器。
- SSL JSONL已有[PDD离线流解析](../../../../projects/pdd/scripts/parse_flows.py)。先核输入为`tag=ssl`、dir W/R、ssl连接、_b64字节及total/cap/ALPN/_ts等；不是任意HAR/PCAP/其它Hook JSON的通用入口。复用时显式输入与`--art-dir`新目录，不使用默认最新PDD抓包/默认产物路径。h2需hpack，热HPACK/缺帧/截断仍是观察盲区，不能为补上下文自动冷启动。
- syslog/crash_list/PCAP采集已有有界`ios_diagnostics`，不手写旧版同步pymobiledevice3 async watcher；PCAP保存不等于离线业务流解析。
- SSH公共入口是`ios_ssh`，没有`connect.get_ssh()`。旧部署模块和目标脚本不作为公共helper；缺命令需在当前允许的设备检查中另核command存在性/stderr/退出状态，主机预检不输出设备“已装”。

持续Hook生命周期、隔离worker取消和binary留证不由这两个检查器承担，转[受控Hook契约](../../ios-dynamic/references/frida-owned-runtime.md)；任意RPC调用管理、其它设备API强取消和远端撤销仍不外推，不把工具数当算法还原。
