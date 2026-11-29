const http = require("node:http");
http.createServer((request, response) => {
  response.writeHead(200, {"Content-Type": "text/plain"});
  response.end("Hello from the Node containment chamber.\n");
}).listen(Number(process.env.PORT), "127.0.0.1");
