import { androidPrint, onAndroid } from '../io/android';
import { el } from '../ui/dom';
import { syncScale } from '../ui/ui-scale';
import { isTauri } from './api';
import { openDocument } from './viewer';

type Run = <T>(label: string, fn: () => Promise<T>) => Promise<T | undefined>;

let busy = false;

export async function printBlob(blob: Blob, run: Run): Promise<void> {
  if (busy) return;
  if (onAndroid()) {
    await run('Preparing to print', () => androidPrint(blob, 'formpdf-print.pdf'));
    return;
  }
  busy = true;
  const urls: string[] = [];
  const host = el('<div class="fs-pdf-print" aria-hidden="true"></div>');
  const style = document.createElement('style');
  try {
    await run('Preparing to print', async () => {
      const doc = await openDocument(new Uint8Array(await blob.arrayBuffer()));
      const sheets = new Map<string, string>();
      for (let i = 1; i <= doc.numPages; i++) {
        const page = await doc.getPage(i);
        const base = page.getViewport({ scale: 1 });
        const w = Math.round(base.width * 100), h = Math.round(base.height * 100);
        const sheet = `${w}x${h}`;
        if (!sheets.has(sheet)) sheets.set(sheet, `fs-sheet-${sheets.size}`);
        const viewport = page.getViewport({ scale: Math.min(200 / 72, 4200 / Math.max(base.width, base.height)) });
        const canvas = document.createElement('canvas');
        canvas.width = Math.floor(viewport.width);
        canvas.height = Math.floor(viewport.height);
        await page.render({ canvas, viewport, intent: 'print' }).promise;
        const out = await new Promise<Blob | null>((r) => canvas.toBlob(r, 'image/jpeg', 0.92));
        canvas.width = 0;
        if (!out) continue;
        const url = URL.createObjectURL(out);
        urls.push(url);
        const img = el<HTMLImageElement>(`<img alt="" src="${url}" style="width: ${(w - 1) / 100}pt; height: ${(h - 1) / 100}pt; page: ${sheets.get(sheet)}">`);
        host.appendChild(img);
      }
      await doc.cleanup();
      await doc.loadingTask.destroy();
      const rules = [...sheets].map(([sheet, name]) => {
        const [w, h] = sheet.split('x').map(Number);
        return { name, size: [w, h].map((v) => String(v / 100) + 'pt').join(' ') };
      });
      style.textContent = (rules[0] ? `@page { size: ${rules[0].size}; margin: 0; }\n` : '') + rules.map((r) => `@page ${r.name} { size: ${r.size}; margin: 0; }`).join('\n');
      document.head.appendChild(style);
      document.body.appendChild(host);
      await Promise.all(Array.from(host.querySelectorAll('img')).map((img) => img.decode().catch(() => undefined)));
    });
    if (!host.isConnected) return;
    document.documentElement.classList.add('fs-printing-pdf');
    if (isTauri()) {
      const done = new Promise<void>((r) => { window.addEventListener('afterprint', () => r(), { once: true }); window.setTimeout(r, 30000); });
      const core = await import('@tauri-apps/api/core');
      const view = (await import('@tauri-apps/api/webview')).getCurrentWebview();
      const scale = await syncScale();
      if (scale !== 1) await view.setZoom(1).catch(() => undefined);
      try {
        await core.invoke('print_window', { label: 'main' }).catch(() => window.print());
        await done;
      } finally {
        if (scale !== 1) await view.setZoom(scale).catch(() => undefined);
      }
    } else window.print();
  } finally {
    document.documentElement.classList.remove('fs-printing-pdf');
    host.remove();
    style.remove();
    for (const u of urls) URL.revokeObjectURL(u);
    busy = false;
  }
}
