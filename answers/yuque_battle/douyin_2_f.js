const $toString = Function.toString
const myFunction_toString_symbol = Symbol('('.concat('', ')_', (Math.random() + '').toString(36)))

const myToString = function() {
    return ((typeof this === 'function' && this[myFunction_toString_symbol]) || $toString.call(this))
}

function set_native(func, key, value) {
    Object.defineProperty(func, key, {
        enumerable: false,
        configurable: true,
        writable: true,
        value: value
    })
}

// 重写Function.prototype.toString
delete Function.prototype['toString']
set_native(Function.prototype, 'toString', myToString)