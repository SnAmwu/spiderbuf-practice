// 示例请求参数
const apiPath = '/api/sns/web/v1/homefeed';
const params = {
    cursor_score: "1.7524207749900007E9",
    num: 20,
    refresh_type: 1,
    category: "homefeed.food_v3",
    // ...其他参数
};

// 生成签名
function generateXSign(apiPath, params) {
    // 1. 构造参数字符串
    const paramStr = apiPath + JSON.stringify(params);
    
    // 2. 计算MD5
    const md5 = CryptoJS.MD5(paramStr).toString();
    
    // 3. 调用mnsv2算法
    const signature = window.mnsv2(paramStr, md5);
    
    // 4. 构造X-S头部
    const x_s = "XYS_" + b64Encode(encodeUtf8(JSON.stringify({
        x0: "4.2.1",
        x1: "xhs-pc-web",
        x2: "Windows",
        x3: signature,
        x4: 'object'
    })));
    
    return x_s;
}

// 使用示例
const xSign = generateXSign(apiPath, params);
console.log('生成的X-S签名:', xSign);