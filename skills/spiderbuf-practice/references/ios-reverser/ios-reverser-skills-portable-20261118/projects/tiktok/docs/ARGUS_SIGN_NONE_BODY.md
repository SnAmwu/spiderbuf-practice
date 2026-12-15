结论：None 不参与签名

文件：projects/tiktok/scripts/tk_replay_run.py
行号：56
代码：r = api.sign(URL, None)

文件：.venv/Lib/site-packages/frida/core.py
行号：228
代码：raw_args = args
摘要：第二个参数不是 bytes，留在 JSON 参数列表里。

文件：.venv/Lib/site-packages/frida/core.py
行号：351
代码：raw_message = json.dumps(message)
摘要：None 写成 JSON null。

文件：projects/tiktok/hooks/tk_oracle_block.js
行号：53
代码：var p = paramsJson ? nsDict(JSON.parse(paramsJson)) : m0(cls('NSDictionary'), sel('dictionary'));
摘要：paramsJson 为假时走 else；else 不读取 paramsJson。

文件：projects/tiktok/hooks/tk_oracle_block.js
行号：55
代码：var ret = invokeFn(blk, urlObj, p);
摘要：invokeFn 的参数是 blk、urlObj、p，没有 paramsJson。

这不是纯算交付。
