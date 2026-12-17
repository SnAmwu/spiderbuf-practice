
# WASM 是什么？
## 一句话理解

---

## 它到底是干嘛的？
音视频处理图像编辑游戏引擎加密解密大量数学计算逆向里常见的复杂算法校验这时候就轮到 WASM出场了。

把 C / C++ / Rust 等语言编译成浏览器能跑的格式执行效率比纯 JS 更高体积小，加载快适合做高性能模块
---

## 你可以把它想象成什么？
### 通俗比喻JS：项目经理，话很多，协调能力强WASM：技术大牛，不爱说话，但活干得飞快所以现实里常常是：
JS 负责页面交互WASM 负责核心计算也就是经典程序员分工：

---

## WASM 长什么样？

---

## 为什么很多网站喜欢用 WASM？

### 1. 快

### 2. 难看懂

### 3. 可复用现有代码

---

## 在 JS 逆向里，WASM 常出现在哪？
参数加密签名生成哈希计算关键校验逻辑风控逻辑的一部分也就是说：

先快乐扣 JS觉得今天稳了突然发现 WebAssembly.instantiate(...)心里一凉
---

## WASM 和 JS 的关系

JS = 主控WASM = 高性能插件JS 调用 WASM，WASM 算完再把结果返回给 JS。

```plain
页面交互 -> JS -> 调 wasm -> wasm 计算 -> 返回结果 -> JS 发请求
```

---

## WASM 的缺点

### 1. 不好调试

### 2. 开发门槛高

### 3. 逆向分析更费劲

---

## 小白记忆版

### 1.

### 2.

### 3.

### 4.

---

## 最后总结

# 为什么要这样设计，而不是直接 return？

JS 有自己的变量系统Wasm 有自己的线性内存它们之间传复杂数据，不像普通 JS 函数那样方便
---

## 在普通 JS 里

```plain
function add(a, b) {
  return a + b;
}
```
调用：

```plain
const x = add(1, 2);
```
这很自然，因为 JS 自己知道怎么处理数字、字符串、对象。

---

## 但在 Wasm 里

整数指针内存地址它不擅长直接返回 JS 里的复杂对象。

一个字符串一段二进制数据或者“成功/失败 + 数据 + 错误信息”这种复合结果这时候最常见的办法就是：

### 方式一：直接返回一个简单值

### 方式二：调用方先给一块内存，函数把结果写进去

---

# 为什么是在 Wasm 内存里，不是在 JS 内存里？

JS 的变量放在 JS 引擎管理的世界里Wasm 的数据放在 Wasm 自己的内存里Wasm 最方便操作的是自己的内存地址所以只能这样：
JS 先在 Wasm 内存里申请一块地方把地址传给 Wasm 函数Wasm 函数把结果写进去JS 再从 Wasm 内存里读出来，转换成 JS 能懂的数据
---

# 这 16 字节里到底放了什么？

```plain
const retPtr = readInt32(resultPtr + 0);   // 返回值地址
const retLen = readInt32(resultPtr + 4);   // 返回值长度
const errObj = readInt32(resultPtr + 8);   // 错误对象
const hasErr = readInt32(resultPtr + 12);  // 是否有错
```
这可以理解成一个“返回结果结构体”：

```plain
struct Result {
    int retPtr;
    int retLen;
    int errObj;
    int hasErr;
};
```
总共 4 个 int32：
4 字节4 字节4 字节4 字节加起来正好 16 字节。

---

# 一个更形象的例子

```plain
"abc123"
```
那它可能会这样做：

### 第一步：真正的字符串内容放到 Wasm 某处内存

```plain
5000: 'a'
5001: 'b'
5002: 'c'
5003: '1'
5004: '2'
5005: '3'
```

### 第二步：把“字符串在哪”和“长度是多少”写到 resultPtr
1000 ~ 1003：5000 （retPtr）1004 ~ 1007：6 （retLen）1008 ~ 1011：0 （errObj）1012 ~ 1015：0 （hasErr）然后 JS 再读取：

```plain
retPtr = 5000
retLen = 6
hasErr = 0
```
于是知道：

---

# 如果失败呢？
retPtr = 0retLen = 0errObj = 某个错误对象索引hasErr = 1JS 读完后：

```plain
if (hasErr) {
    throw getError(errObj);
}
```
于是就抛异常了。

---

# 所以这段代码本质是在干嘛？

### 1. JS 先在 Wasm 世界里申请一块“结果表格”
```plain
const resultPtr = allocStack(16);
```

### 2. 调用 Wasm 函数，让它把执行结果填进去
```plain
_.signtool_sign(resultPtr, ...)
```

### 3. JS 再从这张“结果表格”里读出内容
```plain
const retPtr = readInt32(resultPtr + 0);
...
```

### 4. 根据读取到的信息判断成功还是失败成功：去 Wasm 内存拿真正返回值失败：取错误对象并抛异常