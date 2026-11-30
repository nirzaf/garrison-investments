import { execFileSync } from 'node:child_process';
import { mkdtempSync, readdirSync, readFileSync, rmSync, statSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { gzipSync } from 'node:zlib';

const frontendDir = fileURLToPath(new URL('..', import.meta.url));
const require = createRequire(import.meta.url);
const priorDist = process.argv.length === 4 && process.argv[2] === '--dist' ? resolve(process.argv[3]) : undefined;
if (process.argv.length > 2 && !priorDist) throw new Error('Usage: node scripts/measure-startup.mjs [--dist BUILD_DIRECTORY]');
const outDir = priorDist ?? mkdtempSync(join(tmpdir(), 'garrison-startup-measure-'));

function distributionBytes(directory) {
  return readdirSync(directory, { withFileTypes: true }).reduce((bytes, entry) => {
    const path = join(directory, entry.name);
    if (entry.isDirectory()) return bytes + distributionBytes(path);
    return bytes + (entry.isFile() ? statSync(path).size : 0);
  }, 0);
}

try {
  if (!priorDist) {
    const packagePath = require.resolve('vite/package.json');
    const bin = JSON.parse(readFileSync(packagePath, 'utf8')).bin.vite;
    execFileSync(process.execPath, [resolve(dirname(packagePath), bin), 'build', '--outDir', outDir, '--emptyOutDir', '--manifest'],
      { cwd: frontendDir, stdio: 'pipe', encoding: 'utf8' });
  }

  const manifestPath = join(outDir, '.vite', 'manifest.json');
  const manifest = JSON.parse(readFileSync(manifestPath, 'utf8'));
  const fileSizes = new Map();

  function staticClosure(roots) {
    const seen = new Set();
    const files = new Set();
    const dynamicEntries = new Set();
    const stack = [...roots];
    while (stack.length) {
      const key = stack.pop();
      if (seen.has(key)) continue;
      seen.add(key);
      const chunk = manifest[key];
      if (!chunk) throw new Error(`Missing manifest entry ${key}`);
      if (chunk.file.endsWith('.js')) files.add(chunk.file);
      stack.push(...(chunk.imports ?? []));
      for (const dynamic of chunk.dynamicImports ?? []) dynamicEntries.add(dynamic);
    }
    return { files, dynamicEntries };
  }

  function measureFiles(paths) {
    const files = [...paths].map((file) => {
      if (!fileSizes.has(file)) {
        const data = readFileSync(join(outDir, file));
        fileSizes.set(file, { file, raw: data.length, gzip: gzipSync(data).length });
      }
      return fileSizes.get(file);
    }).sort((a, b) => b.raw - a.raw || a.file.localeCompare(b.file));
    return { staticJsCount: files.length, rawBytes: files.reduce((sum, file) => sum + file.raw, 0),
      gzipBytes: files.reduce((sum, file) => sum + file.gzip, 0), files };
  }

  function portalClosure(portalRoot) {
    const startup = staticClosure(['index.html', portalRoot]);
    const routes = new Map();
    const stack = [...startup.dynamicEntries];
    while (stack.length) {
      const route = stack.pop();
      if (routes.has(route) || route === portalRoot) continue;
      // The root manifest advertises both hosts. Traverse only the selected host.
      if (route === 'src/BusinessPortal.tsx' || route === 'src/pages/admin/SupportLoginPage.tsx') continue;
      const lazy = staticClosure([route]);
      routes.set(route, measureFiles([...lazy.files].filter((file) => !startup.files.has(file))));
      stack.push(...lazy.dynamicEntries);
    }
    return { ...measureFiles(startup.files), lazyEntries: Object.fromEntries([...routes].sort(([a], [b]) => a.localeCompare(b))) };
  }

  const report = {
    measuredAt: new Date().toISOString(),
    totalDistBytes: distributionBytes(outDir),
    manifestBytes: statSync(manifestPath).size,
    entries: Object.keys(manifest).filter((key) => manifest[key].isEntry).map((entryKey) => {
      const entry = staticClosure([entryKey]);
      return { entryKey, ...measureFiles(entry.files), dynamicImportsCount: entry.dynamicEntries.size };
    }),
    business: portalClosure('src/BusinessPortal.tsx'),
    support: portalClosure('src/pages/admin/SupportLoginPage.tsx')
  };
  console.log(JSON.stringify(report, null, 2));
} finally {
  if (!priorDist) rmSync(outDir, { recursive: true, force: true });
}
