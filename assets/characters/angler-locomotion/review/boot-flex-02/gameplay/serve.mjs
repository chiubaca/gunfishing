// No repo browsing or preview until a matching capture bundle exists.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { createReadStream, readFileSync, statSync } from 'node:fs';
import { createServer } from 'node:http';

const [sha, portArg, mode, ...extra] = process.argv.slice(2);
assert.ok(/^[0-9a-f]{64}$/.test(sha ?? '') && !extra.length && (mode === undefined || mode === '--private'));
const port = Number(portArg ?? 5188);
assert.ok(Number.isInteger(port) && port > 0 && port <= 65535);
const ipv4 = mode === '--private' ? '127.0.0.1' : execFileSync('tailscale', ['ip', '-4'], { encoding: 'utf8' }).trim();
assert.ok(/^\d+\.\d+\.\d+\.\d+$/.test(ipv4), 'Missing Tailscale IPv4');
const root = `./evidence-${sha}`;
const control = '../../boot-flex-01/candidate/live-flex/candidate.webm';
const read = path => readFileSync(new URL(path, import.meta.url));
const evidence = JSON.parse(read(`${root}/validation.json`));
assert.ok(!evidence.dry);
assert.equal(evidence.candidateSHA, sha);
assert.equal(createHash('sha256').update(read(control)).digest('hex'), evidence.movieSHA);
const prefix = '/boot-flex-02/';
const routes = new Map([
  ['', ['./index.html', 'text/html; charset=utf-8']],
  ['viewer.js', ['./viewer.js', 'text/javascript; charset=utf-8']],
  ['riverside.js', ['../../boot-flex-01/gameplay/viewer.js', 'text/javascript; charset=utf-8']],
  ['b.webm', [control, 'video/webm']],
  ['candidate.webm', [`${root}/candidate/candidate.webm`, 'video/webm']],
  ...['sprint', 'run'].map(name => [`${name}.webm`, [`${root}/native/${name}.webm`, 'video/webm']]),
  ...['sprint', 'run'].map(name => [`native-${name}-filmstrip.jpg`, [`${root}/native-${name}-filmstrip.jpg`, 'image/jpeg']]),
  ...['run', 'sprint', 'cast'].map(name => [`riverside-${name}.png`, [`${root}/riverside-${name}.png`, 'image/png']]),
  ...Object.entries({ sprint: [4, 10], run: [3, 11] }).flatMap(([clip, frames]) => frames.flatMap(f =>
    ['3q', 'rear', 'side'].map(view => {
      const name = `${clip}-f${f}-${view}.png`;
      return [name, [`${root}/native/${name}`, 'image/png']];
    }))),
  ['validation.json', [`${root}/validation.json`, 'application/json']],
].map(([route, [path, type]]) => {
  const file = new URL(path, import.meta.url);
  return [prefix + route, { file, type, size: statSync(file).size }];
}));
createServer((req, res) => {
  if (!['GET', 'HEAD'].includes(req.method)) return res.writeHead(405, { Allow: 'GET, HEAD' }).end();
  const value = routes.get(req.url.split('?', 1)[0]);
  if (!value) return res.writeHead(404).end();
  const { file, type, size } = value;
  const headers = {
    'Content-Type': type, 'Accept-Ranges': 'bytes', 'Cache-Control': 'no-cache',
    'X-Content-Type-Options': 'nosniff',
    'Content-Security-Policy': "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; img-src 'self' data:; media-src 'self'; frame-ancestors 'none'; base-uri 'none'",
  };
  let start = 0, end = size - 1;
  const range = req.headers.range;
  if (range) {
    const match = /^bytes=(\d*)-(\d*)$/.exec(range);
    if (match?.[1]) {
      start = Number(match[1]);
      if (match[2]) end = Math.min(end, Number(match[2]));
    } else if (match?.[2]) start = Math.max(0, size - Number(match[2]));
    if (!match || !(match[1] || match[2]) || start > end || start >= size)
      return res.writeHead(416, { 'Content-Range': `bytes */${size}` }).end();
    headers['Content-Range'] = `bytes ${start}-${end}/${size}`;
  }
  headers['Content-Length'] = end - start + 1;
  res.writeHead(range ? 206 : 200, headers);
  if (req.method === 'HEAD') return res.end();
  const stream = createReadStream(file, { start, end });
  stream.on('error', () => res.destroy());
  res.on('close', () => stream.destroy());
  stream.pipe(res);
}).listen(port, ipv4, () => console.log(`http://${ipv4}:${port}${prefix}`));
