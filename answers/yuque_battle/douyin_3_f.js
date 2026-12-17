globalThis.safefunction = (func) => {
    set_native(func, myFunction_toString_symbol, `function ${func.name || ''}() { [native code] }`)
}

// 保护定时器函数
setInterval = function setInterval(){}; safefunction(setInterval);
setTimeout = function setTimeout(){}; safefunction(setTimeout);