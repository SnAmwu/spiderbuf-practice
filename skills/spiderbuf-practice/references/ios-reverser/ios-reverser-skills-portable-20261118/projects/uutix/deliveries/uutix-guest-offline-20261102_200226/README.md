# UUTIX 游客公开内容离线验收包

这是第一阶段四头验收包的补充，不替换、不改写原包。Python 3.10+，仅标准库，无pip安装、仓库外样本或设备依赖。

## 入口

python -B <本包绝对路径>/verify_offline.py

从任何工作目录执行，先核manifest，再运行本包全部合成/mocked测试和两份公开entity fixture离线回放。默认在本包下新建唯一verification_runs目录保存日志；可用 --evidence-dir <全新绝对目录> 另存。安装Python级network/process/device audit guard，不是OS防火墙或恶意原生代码沙箱。

python -B <本包绝对路径>/scripts/uutix_guest_read.py

默认仅dry-run，不发送。验收入口不传--send、不打开网络、不重做2026-11-02真实请求。不要为复验再发两次GET；原真实run已封账。

scripts/uutix_guest_verify.py 用于只读核验完整原run，--run-dir 指向实际本地证据目录。包内不含原run全部TLS/worker/wire证据，所以不能把fixtures目录当原run传入；原run不属于本包离线测试依赖。该核验器复核已有TLS记录，不重新握手，也不声称提供独立TLS证人。

## 输入契约

仅既定公开tabs/catalog两个GET，固定host及headers/query封闭清单。不得加入UUID/Token/Authorization/Cookie/trace。catalog region来自同run新tabs的最小启用规范正数字符串，且showRegionTab=true；sender只支持不超过6位region，超界停止。

响应需完整单连接、无redirect、HTTP200、JSON Content-Type、整数code200及精确success=true。regionTab为规范正数字符串到bool的对象；catalog每项为对象、正整数projectId、非空name。空目录schema有效但不算取得内容。

每步最多一次连接/GET，无failover/重试、Cookie jar或连接复用。15秒owned-worker硬限；累计header/chunk/trailer行64KiB、entity及解压1MiB。错误/未知尝试消耗槽位，不自动补身份签名。

## 真实历史结果与fixture边界

2026-11-02当前主机上下文的2个游客GET通过：tabs选择region1，下游第一页18条目录全项满足schema。见evidence/LIVE_SUMMARY.json。这是已发生结果，不是本包离线重测得到的新业务成功，也不证明目录已取全。

fixtures保留这次真实请求及公开entity逐字节副本和源hash，不含response headers、Cookie、Token或原始captures/IPA。entity是HTTP framing移除后的内容，不得冒充完整原始HTTP wire。离线回放只复核字节、query绑定和schema，不能证明当前服务器仍然返回相同内容。

完整原run内wire是TLS解密后实际交给HTTP解析器的字节，不是重建headers、加密TLS包或全连接流量。身份消费、签名强制性、独立新身份、跨端点/版本及长期稳定性未证；IP/TLS/CDN/潜在服务器态未隔离。

evidence/PRECOMMIT.json的历史绝对source_path仅来源锚点，不是运行依赖。不把公开目录可读外推为服务器从不识别身份或签名已完整还原。

## 完整性

SOURCE_MANIFEST.json逐文件hash不包含自身；ZIP外层hash在原项目artifact。检查提供完整性，不声称签名认证。真机及原四头交付均未被本包修改。
