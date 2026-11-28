import { readdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';

const root = fileURLToPath(new URL('.', import.meta.url));

function demoEntries(directory) {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const path = resolve(directory, entry.name);
    if (entry.isDirectory()) return demoEntries(path);
    return entry.isFile() && entry.name.endsWith('.html') ? [path] : [];
  });
}

export default defineConfig({
  build: {
    rollupOptions: {
      input: [resolve(root, 'index.html'), ...demoEntries(resolve(root, 'demos')).sort()],
    },
  },
});
