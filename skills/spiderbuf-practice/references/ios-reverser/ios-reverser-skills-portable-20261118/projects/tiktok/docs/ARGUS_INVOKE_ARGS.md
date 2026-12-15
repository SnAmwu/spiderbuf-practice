# invokeFn 实参（只读 tk_oracle_block.js）

依据只有 `projects/tiktok/hooks/tk_oracle_block.js` 全文（65 行）。未改该文件，未跑脚本，未连设备。

全文件只有一处调用，在 `rpc.exports.sign` 第 55 行：

```text
var ret = invokeFn(blk, urlObj, p);
```

`invokeFn` 在 `ensure` 第 44 行取自块对象偏移 16 处的函数指针，类型为三个 `pointer` 入参、返回 `pointer`：

```text
invokeFn = new NativeFunction(blk.add(16).readPointer(), 'pointer', ['pointer','pointer','pointer']);
```

`signTwice`（第 58–62 行）只调用两次 `this.sign(url, paramsJson)`，组参与第 55 行相同，没有第二条组参路径。

## blk

第 36 行初始化为 `null`。`ensure` 里赋值：

- 第 40 行：`mgr = m0(cls('TTNetworkManager'), sel('shareInstance'))`，即 `[TTNetworkManager shareInstance]`。`m0`（第 7 行）是两参数 `objc_msgSend`（receiver、selector）。
- 第 42 行：`blk = m0(mgr, sel('addSecurityFactorBlock'))`，即对该实例发送无参 `addSecurityFactorBlock`。

第 55 行把这个 `blk` 原样作为 `invokeFn` 的第一个参数。

## urlObj

`sign` 的第一个形参是 `url`（第 50 行）。第 52 行：

```text
var urlObj = m1(cls('NSURL'), sel('URLWithString:'), nsstr(url));
```

`nsstr`（第 14 行）用 `stringWithUTF8String:` 把 JS 字符串做成 `NSString`。`m1`（第 8 行）是三参数 `objc_msgSend`。因此 `urlObj` 是 `[NSURL URLWithString:]`，字符串就是 RPC 传入的 `url`。

## p

第 53 行：

```text
var p = paramsJson ? nsDict(JSON.parse(paramsJson)) : m0(cls('NSDictionary'), sel('dictionary'));
```

`paramsJson` 是 `sign` 的第二个形参（第 50 行）。

- `paramsJson` 为真：`JSON.parse(paramsJson)` 交给 `nsDict`（第 28–33 行）。`nsDict` 先取 `[NSMutableDictionary dictionary]`，再对解析对象的每个可枚举键 `k` 调用 `setObject:forKey:`。键是 `nsstr(k)`，值是 `nsstr(String(obj[k]))`。本文件没有写死任何键名或值字面量。能看出的字段只有变量：键 `k`，值 `String(obj[k])`。
- `paramsJson` 为假：`p = [NSDictionary dictionary]`。这一支在本文件里没有 `setObject`，因此没有字段。

## body

在全文检索 `body`、`HTTPBody`、`postData`、`NSData`，均无匹配。第 55 行三个实参只有 `blk`、`urlObj`、`p`。没有另一路读取 HTTP body 再送进同一次 `invokeFn`。

同文件没有 body 读取。

这不是纯算交付。
