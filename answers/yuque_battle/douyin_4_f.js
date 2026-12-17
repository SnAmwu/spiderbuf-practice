document = {
    createElement: function(tag) {
        if (tag == 'span') return span
        if (tag == 'canvas') return canvas
        return {}
    },
    documentElement: {},
    createEvent: function(){},
    addEventListener: function(){},
    all: {}
}