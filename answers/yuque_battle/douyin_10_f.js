function get_environment(proxy_array) {
    const createProxyHandler = (objName) => ({
        get(target, property, receiver) {
            const value = Reflect.get(target, property, receiver)
            console.log(`[GET] 对象: ${objName}, 属性: ${String(property)}`)
            return value
        },
        set(target, property, value, receiver) {
            console.log(`[SET] 对象: ${objName}, 属性: ${String(property)}`)
            return Reflect.set(target, property, value, receiver)
        }
    })
    
    proxy_array.forEach((objName) => {
        try {
            let obj = objName in window ? window[objName] : {}
            window[objName] = new Proxy(obj, createProxyHandler(objName))
        } catch (e) {
            console.error(`处理 ${objName} 时出错:`, e)
        }
    })
}