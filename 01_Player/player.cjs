#!/usr/bin/env node
const http = require('node:http')
const { readFileSync } = require('node:fs')
const { join } = require('node:path')

const page = readFileSync(join(__dirname, 'index.html'))
const server = http.createServer((req, res) => {
  if (req.headers.host !== `127.0.0.1:${server.address().port}` ||
      !['/', '/index.html'].includes(req.url) ||
      !['GET', 'HEAD'].includes(req.method)) {
    res.writeHead(404).end()
    return
  }
  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Content-Length': page.length,
    'Cache-Control': 'no-store',
    'Cross-Origin-Resource-Policy': 'same-origin',
    'X-Frame-Options': 'DENY'
  })
  res.end(page)
})
server.listen(0, '127.0.0.1', () => {
  console.log(`http://127.0.0.1:${server.address().port}/`)
})
