// Demo fixture only: the README maintainer never executes this file.
const http = require('node:http');
const port = process.env.PORT || 3000;
http.createServer((req, res) => {
  res.writeHead(200, { 'Content-Type': 'application/json' });
  res.end(JSON.stringify({ status: 'ok', mode: process.env.APP_MODE || 'development' }));
}).listen(port);
