Object.defineProperty(document, Symbol.toStringTag, {
    value: 'HTMLDocument',
    configurable: true,
    writable: true
});

Object.defineProperty(navigator, Symbol.toStringTag, {
    value: 'Navigator',
    configurable: true,
    writable: true
});