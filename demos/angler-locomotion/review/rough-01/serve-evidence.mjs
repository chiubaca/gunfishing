import { execFileSync } from 'node:child_process';
import { createReadStream } from 'node:fs';
import { lstat } from 'node:fs/promises';
import { createServer } from 'node:http';
import { fileURLToPath } from 'node:url';

const host = execFileSync('tailscale', ['ip', '-4'], { encoding: 'utf8' }).trim();
if (!/^\d{1,3}(\.\d{1,3}){3}$/.test(host)) throw Error('No Tailscale IPv4');
const port = Number(process.argv[2] ?? 8127);
const root = new URL('../../../../assets/characters/angler-locomotion/review/rough-01/gameplay/', import.meta.url);
// Only human review artifacts, never the project, candidate GLB, or directory indexes.
const evidence = {
  '/compare.html': 'text/html; charset=utf-8',
  '/baseline.webm': 'video/webm',
  '/candidate.webm': 'video/webm',
  '/ab-sheet.jpg': 'image/jpeg',
  '/ab-cast-sheet.jpg': 'image/jpeg',
};
createServer(async (req, res) => {
  const path = req.url;
  if (!Object.hasOwn(evidence, path)) return res.writeHead(404).end();
  if (!['GET', 'HEAD'].includes(req.method)) return res.writeHead(405, { Allow: 'GET, HEAD' }).end();
  const file = fileURLToPath(new URL(path.slice(1), root));
  const stat = await lstat(file).catch(() => null);
  if (!stat?.isFile()) return res.writeHead(404).end();
  let start = 0, end = stat.size - 1;
  const range = req.headers.range;
  if (range) {
    const parsed = /^bytes=(\d*)-(\d*)$/.exec(range);
    if (parsed?.[1]) {
      start = Number(parsed[1]);
      if (parsed[2]) end = Math.min(end, Number(parsed[2]));
    } else if (parsed?.[2]) start = Math.max(0, stat.size - Number(parsed[2]));
    if (!parsed || !parsed[1] && !parsed[2] || start > end) {
      return res.writeHead(416, { 'Content-Range': `bytes */${stat.size}` }).end();
    }
  }
  res.writeHead(range ? 206 : 200, {
    'Content-Type': evidence[path], 'Accept-Ranges': 'bytes', 'Content-Length': end - start + 1,
    'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
    ...(range ? { 'Content-Range': `bytes ${start}-${end}/${stat.size}` } : {}),
  });
  if (req.method === 'HEAD') return res.end();
  const stream = createReadStream(file, { start, end });
  res.on('close', () => stream.destroy());
  stream.on('error', (error) => res.destroy(error)).pipe(res);
}).listen(port, host, () => console.log(`http://${host}:${port}/compare.html`));
