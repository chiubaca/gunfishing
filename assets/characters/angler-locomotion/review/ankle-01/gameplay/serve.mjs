// Explicit evidence routes only. No directory mounts or repo browsing.
import { execFileSync } from 'node:child_process';
import { createServer } from 'node:http';
import { createReadStream, statSync } from 'node:fs';

const prefix = '/ankle-01/';
const host = execFileSync('tailscale', ['ip', '-4'], { encoding: 'utf8' }).trim();
if (!/^\d+\.\d+\.\d+\.\d+$/.test(host)) throw Error('No Tailscale IPv4');
const port = Number(process.argv[2] ?? 5186);
const assets = new Map([
  ['', ['./index.html', 'text/html; charset=utf-8']],
  ['viewer.js', ['./viewer.js', 'text/javascript; charset=utf-8']],
  ['rough.webm', ['../../rough-01/gameplay/candidate.webm', 'video/webm']],
  ['ankle.webm', ['../candidate/live-ankle/candidate.webm', 'video/webm']],
  ...['walk-run-witnesses.jpg', 'run-witnesses.jpg', 'opposite-swing.jpg', 'idle-coverage.jpg',
    'gap-survey.png', 'gap-t0316.png'].map(name =>
      [name, [`../candidate/${name}`, name.endsWith('.png') ? 'image/png' : 'image/jpeg']]),
].map(([route, [path, type]]) => {
  const file = new URL(path, import.meta.url);
  return [prefix + route, { file, type, size: statSync(file).size }];
}));

createServer((req, res) => {
  if (!['GET', 'HEAD'].includes(req.method)) {
    res.writeHead(405, { Allow: 'GET, HEAD' }).end();
    return;
  }
  const asset = assets.get(req.url.split('?', 1)[0]);
  if (!asset) {
    res.writeHead(404).end();
    return;
  }
  const { file, type, size } = asset;
  const headers = {
    'Content-Type': type, 'Accept-Ranges': 'bytes', 'Cache-Control': 'no-cache',
    'X-Content-Type-Options': 'nosniff',
    'Content-Security-Policy': "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; img-src 'self' data:; media-src 'self'; frame-ancestors 'none'; base-uri 'none'",
  };
  let start = 0, end = size - 1;
  const range = req.headers.range;
  if (range) {
    const match = /^bytes=(\d*)-(\d*)$/.exec(range);
    if (match) {
      if (match[1]) {
        start = Number(match[1]);
        if (match[2]) end = Math.min(end, Number(match[2]));
      } else start = Math.max(0, size - Number(match[2]));
    }
    if (!match || start > end || start >= size) {
      res.writeHead(416, { ...headers, 'Content-Range': `bytes */${size}` }).end();
      return;
    }
    headers['Content-Range'] = `bytes ${start}-${end}/${size}`;
  }
  headers['Content-Length'] = end - start + 1;
  res.writeHead(range ? 206 : 200, headers);
  if (req.method === 'HEAD') res.end();
  else {
    const stream = createReadStream(file, { start, end });
    stream.on('error', () => res.destroy());
    res.on('close', () => stream.destroy());
    stream.pipe(res);
  }
}).listen(port, host, () => console.log(`http://${host}:${port}${prefix}`));
