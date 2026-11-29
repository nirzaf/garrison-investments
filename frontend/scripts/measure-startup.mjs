import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { gzipSync } from 'node:zlib';

const frontendDir = fileURLToPath(new URL('..', import.meta.url));
const outDir = mkdtempSync(join(tmpdir(), 'garrison-startup-measure-'));

try {
  execFileSync(
    'npx',
    ['vite', 'build', '--outDir', outDir, '--emptyOutDir', '--manifest'],
    { cwd: frontendDir, stdio: 'pipe', encoding: 'utf8' }
  );

  const manifestPath = join(outDir, '.vite', 'manifest.json');
  const manifest = JSON.parse(readFileSync(manifestPath, 'utf8'));

  function measureEntry(entryKey) {
    const seen = new Set();
    const stack = [entryKey];
    let rawBytes = 0;
    let gzipBytes = 0;
    const files = [];
    const dynamicFiles = new Set();

    while (stack.length > 0) {
      const key = stack.pop();
      if (!key || seen.has(key)) continue;
      seen.add(key);
      const chunk = manifest[key];
      if (!chunk) continue;
      if (chunk.file && chunk.file.endsWith('.js')) {
        const fullPath = resolve(outDir, chunk.file);
        const buf = readFileSync(fullPath);
        rawBytes += buf.length;
        gzipBytes += gzipSync(buf).length;
        files.push({ key, file: chunk.file, raw: buf.length, gzip: gzipSync(buf).length });
      }
      for (const imp of chunk.imports ?? []) stack.push(imp);
      for (const dyn of chunk.dynamicImports ?? []) {
        const d = manifest[dyn];
        if (d?.file) dynamicFiles.add(d.file);
      }
    }
    return {
      entryKey,
      staticJsCount: files.length,
      rawBytes,
      gzipBytes,
      files: files.sort((a, b) => b.raw - a.raw),
      dynamicImportsCount: dynamicFiles.size,
      totalDistBytes: statSync(manifestPath).size
    };
  }

  const entries = Object.keys(manifest).filter((k) => manifest[k]?.isEntry);
  const report = {
    measuredAt: new Date().toISOString(),
    entries: entries.map(measureEntry),
    supportChunks: Object.entries(manifest)
      .filter(([k]) => k.includes('SupportLoginPage') || k.endsWith('App.tsx'))
      .map(([k, v]) => {
        const fullPath = resolve(outDir, v.file);
        const buf = readFileSync(fullPath);
        return { key: k, file: v.file, raw: buf.length, gzip: gzipSync(buf).length };
      })
  };
  console.log(JSON.stringify(report, null, 2));
} finally {
  rmSync(outDir, { recursive: true, force: true });
}
