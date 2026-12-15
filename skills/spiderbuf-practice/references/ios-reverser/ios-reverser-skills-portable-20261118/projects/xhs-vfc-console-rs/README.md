# xhs-vfc-console

完整可运行包：Web 控制台 + `local-vfc` + XVM S1 算法。  


## 启动

需要：macOS、Python 3、已编好的 `bin/vfc-console` 与 `bin/local-vfc`（已放进本包）。

```bash
./run-web.sh
```

浏览器打开：http://127.0.0.1:8787

重编算法客户端：

```bash
cargo build --release -p local-vfc
cp target/release/local-vfc bin/local-vfc
```

重编控制台：

```bash
(cd web && go build -o ../bin/vfc-console .)
```

## 含什么

| 路径 | 作用 |
|---|---|
| `bin/vfc-console` | 控制台，监听 127.0.0.1:8787 |
| `bin/local-vfc` | 发码 / 验码 / 注册 / 探测 |
| `crates/signing-core` | mua / sig / nsig / shield / S1 外壳 |
| `crates/bootstrap-engine` | AS 请求体 |
| `scripts/` + `capture/` + `binary_analysis/` | XVM S1 worker 与字节码 |

`data/` 是空的，跑起来才会写票和日志。
