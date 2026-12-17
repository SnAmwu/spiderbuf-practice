function main() {
    // 1. 构造请求参数
    const params = {
        cursor_score: "",
        num: 31,
        refresh_type: 1,
        note_index: 10,
        // ...其他参数
    };
    
    // 2. 生成参数字符串
    const paramStr = `/api/sns/web/v1/homefeed${JSON.stringify(params)}`;
    
    // 3. 计算MD5
    const md5 = CryptoJS.MD5(paramStr).toString();
    
    // 4. 生成签名
    const signature = window.mnsv2(paramStr, md5);
    
    // 5. 构造X-S头部
    const x_s = "XYS_" + b64Encode(encodeUtf8(JSON.stringify({
        x0: "4.2.1",
        x1: "xhs-pc-web",
        x2: "Windows",
        x3: signature,
        x4: 'object'
    })));
    
    return {
        "X-s": x_s
    };
}