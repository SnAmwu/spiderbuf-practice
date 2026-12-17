// 全局对象模拟
window = watch(global, "globalThis");
self = window;
globalThis = self;

// 浏览器环境模拟
Navigator = function() {};
Location = function() {};
Storage = function() {};
Screen = function() {};
HTMLHtmlElement = function() {};
HTMLBodyElement = function() {};
HTMLDocument = function() {};