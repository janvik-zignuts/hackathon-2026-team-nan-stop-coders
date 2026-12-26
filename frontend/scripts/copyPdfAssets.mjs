// The PDF viewer loads these at run time: image decoders (scanned pages), character maps and standard fonts.
// Copied from the installed package before `dev` and `build`, so they always match its version.
import { cpSync, rmSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const target = join(root, 'public', 'pdfjs');

rmSync(target, { recursive: true, force: true });
for (const folder of ['wasm', 'cmaps', 'standard_fonts']) {
  cpSync(join(root, 'node_modules', 'pdfjs-dist', folder), join(target, folder), { recursive: true });
}
