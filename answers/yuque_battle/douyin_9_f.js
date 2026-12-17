window.CefSharp = {
    isMock: true,
    BindObjectAsync: function() { return Promise.resolve(); }
};

window.eoapi = {
    mock: true,
    invoke: function() { console.log('eoapi mock called'); }
};