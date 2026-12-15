# xxx_python

这是 `xxx` Go 包的纯 Python 转换版。业务请求、设备指纹、签名算法和六步 iOS 设备注册流程按当前 Go 实现迁移。

数据库功能已禁用：`run_service()` 会直接返回，所有 `database` 方法都会抛出 `DatabaseDisabledError`，不会连接 Redis 或其他数据库。原目录 `xxx` 不会被修改。

## 安装

在 `1111` 目录执行：

```powershell
python -m pip install -r .\xxx_python\requirements.txt
```

## 补全数据.json

`数据.json` 是账户数组，不是完整的 `device_info`。补全过程为：

1. 为一行账户调用远程 `/device/register`，取得一套完整设备字段。
2. 保留注册得到的 `idfv/did/hmac/gid/mua_s/mua_u/xy_did/hardware`。
3. 用该行账户覆盖 `sid/user_id/data_ctry/holder_ctry/fingerprint.id_token/fingerprint.user_token`。
4. 将结果写到新文件，不覆盖原始 `数据.json`。

先只注册一条验证：

```powershell
python -B -m xxx_python.enrich_accounts ".\数据.json" `
  --output ".\数据_补全.json"
```

默认每次只新增一条，并在每条成功后原子写盘。再次执行同一命令会校验已有内容，然后从下一行断点续跑。已有行若与源文件的账户字段不一致，脚本会停止，不会继续注册。

确认首条结果后，显式处理所有剩余记录：

```powershell
python -B -m xxx_python.enrich_accounts ".\数据.json" `
  --output ".\数据_补全.json" `
  --all --delay 1
```

代理会原样传给注册接口，例如：

```powershell
python -B -m xxx_python.enrich_accounts ".\数据.json" `
  --output ".\数据_补全.json" `
  --proxy "socks5://user:pass@127.0.0.1:1080"
```

不要把 `--output` 指向 `数据.json`。`--all` 会为所有剩余账户调用真实注册接口，应在单条检查通过后再使用。

## 调用远程 iOS 签名

签名接口不用于补全设备数据。它根据某一次业务请求的完整参数动态返回 `x-mini-mua/x-mini-sig/x-mini-nsig/x-mini-s1/shield`：

```python
import json
from pathlib import Path

from xxx_python import XhsServerClient

devices = json.loads(Path("数据_补全.json").read_text(encoding="utf-8"))
device_info = devices[0]

client = XhsServerClient(timeout=30)
signature_headers = client.sign_ios(
    device_info=device_info,
    path="/api/sns/v1/user/login/account_info/unbind",
    method="POST",
    query="",
    body="type=qq",
    xy_common_params="实际的 xy-common-params 值",
    xy_platform_info="实际的 xy-platform-info 值",
    xy_direction="61",
    xy_scene="point=9236&fs=0",
    version="9.33.4",
    build="9334802",
)
```

`xy_common_params` 和 `xy_platform_info` 必须传实际请求值，不能把字段名本身当作值。每当 `path/method/query/body` 改变时，都应重新签名。

远程签名服务会收到完整 `device_info`，其中包含 session 和 token。只应在你信任该服务并确认其数据处理方式后使用；程序不会把签名响应写回 `数据_补全.json`。

## 首页、Metrics 和 T2

`test_homefeed()` 请求首页并取得笔记及追踪字段。`test_metrics_report()` 成功后，Go 流程使用首页响应里的 `track_id_mix_rank/ubtsecret/track_info` 进行后续采集上报；这些追踪字段不是 Metrics 响应生成的，远程 `/sign/ios` 也不是 T2 数据来源。

```python
from xxx_python import test_homefeed, test_metrics_report

device_json = json.dumps(device_info, ensure_ascii=False, separators=(",", ":"))
homefeed_json = test_homefeed("note_id", device_json, "127.0.0.1:1080")
test_metrics_report("note_id", "author_id", device_json, "127.0.0.1:1080")
```

手动测试补全文件时，在 `1111` 目录设置代理。默认命令只检查首页是否把目标笔记放在第一条，不执行 Metrics 或 T2：

```powershell
$env:XHS_PROXY = "user:pass@ip:port"
python -B -m xxx_python.run_note "6a6c7867000000002500b7df" `
  --devices ".\数据_补全.json" --limit 9
```

首页检查全部通过后，显式执行每台设备一次 Metrics，并在 Metrics 成功后使用首页追踪字段执行一次 T2：

```powershell
python -B -m xxx_python.run_note "6a6c7867000000002500b7df" `
  --devices ".\数据_补全.json" --limit 9 `
  --full-flow --metrics-per-device 1
```

命令按顺序处理设备，默认只处理 1 台，示例通过 `--limit 9` 显式选择 9 台，每台间隔 1 秒。`--full-flow` 不会使用 Metrics 响应构造 T2；T2 仍使用首页返回的 `track_id_mix_rank/ubtsecret/track_info`。T2 底层与 Go 一样不判断 HTTP 状态，日志中的 `t2_responses` 只表示收到响应。代理不会打印到正常日志中。

## 验证

测试全部使用 mock，不访问真实接口：

```powershell
python -B -m unittest discover -s .\xxx_python\tests -v
```

主要模块：

- `remote_api.py`：远程设备注册与 iOS 签名客户端。
- `enrich_accounts.py`：账户文件校验、设备合并、断点续跑和源文件保护。
- `device_generator.py`：本地设备生成与六步注册流程。
- `device_fp.py`：硬件映射、注册指纹和画像指纹。
- `xhs_request.py`：App 请求编码、请求头和签名组合。
- `mini_sig.py`、`mini_s1.py`、`mini_mua.py`、`shield.py`：签名算法。
- `eye_service.py`：`test_homefeed`、`test_metrics_report`、`metrics_report_collect`。
- `run_note.py`：无数据库的有限设备手动测试入口。
- `upload_batch.py`：链接解析和批量任务输入。
- `database_disabled.py`：数据库禁用桩。

## Concurrent execution

Batch network work is controlled by `concurrency` and defaults to `1` for backwards compatibility. Increase it gradually for the capacity of the proxy and remote service:

```powershell
python -B -m xxx_python.run_note "6a6c7867000000002500b7df" `
  --devices ".\鏁版嵁_琛ュ叏.json" --limit 9 --concurrency 4 --delay 0

python -B -m xxx_python.enrich_accounts ".\鏁版嵁.json" `
  --output ".\鏁版嵁_琛ュ叏.json" --all --concurrency 4 --delay 0
```

The Python APIs `run_note_batch`, `enrich_account_file`, and `batch_upload_tasks` accept the same `concurrency` keyword. Results remain in input order; account enrichment writes the resume file in that order after each completed registration.
