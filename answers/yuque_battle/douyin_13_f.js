function get_ab(params) {
    xhr = new XMLHttpRequest()
    xhr.bdmsInvokeList = [
        { args: ['GET', params, true] },
        { args: ['Accept', 'application/json, text/plain, */*'] }
    ]
    xhr.invokeList = [
        { name: 'addEventListener', args: ['load', null] },
        { name: 'addEventListener', args: ['error', null] }
    ]
    xhr.send(null)
    return window.a_bogus
}