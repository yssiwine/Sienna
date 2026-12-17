// Inlines src/core.js and src/main.js into src/ui.html and writes index.html.
// Usage: node build.js
const fs = require('fs');
const path = require('path');
const src = p => fs.readFileSync(path.join(__dirname, 'src', p), 'utf8');
let html = src('ui.html');
html = html.replace('/*CORE*/', () => src('core.js')).replace('/*MAIN*/', () => src('main.js'));
fs.writeFileSync(path.join(__dirname, 'index.html'), html);
console.log('built index.html', html.length, 'bytes');
