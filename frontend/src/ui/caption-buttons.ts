import { q, setClass, setHidden, setTitle } from './dom';
import { icon } from './icons';

export const wantsCustomTitleBar = (): boolean => '__TAURI_INTERNALS__' in window && !/Mac/.test(navigator.platform);
export const onLinux = (): boolean => /Linux/.test(navigator.platform) && !/Android/.test(navigator.userAgent);

type Shell = { __FORMPDF_TITLEBAR__?: string; __TAURI_INTERNALS__?: { invoke?: (cmd: string, args?: Record<string, unknown>) => Promise<unknown> } };
const shell = (): Shell => window as unknown as Shell;

export function desktopTitlebar(): boolean {
  return onLinux() && shell().__FORMPDF_TITLEBAR__ === 'desktop';
}
export async function setDesktopTitlebar(on: boolean): Promise<void> {
  const invoke = shell().__TAURI_INTERNALS__?.invoke;
  if (!invoke || !onLinux()) return;
  const kept = await invoke('titlebar_set', { desktop: on }).catch(() => null);
  if (typeof kept === 'boolean') shell().__FORMPDF_TITLEBAR__ = kept ? 'desktop' : 'own';
}

type Win = ReturnType<typeof import('@tauri-apps/api/window').getCurrentWindow>;
const EDGES = ['north', 'south', 'east', 'west', 'north-east', 'north-west', 'south-east', 'south-west'] as const;
type Edge = typeof EDGES[number];
const direction = (edge: Edge): string => edge.split('-').map((w) => w[0].toUpperCase() + w.slice(1)).join('');

export class CaptionButtons {
  private readonly boxes: HTMLElement[] = [];
  private readonly edges: HTMLElement;
  private win: Promise<Win> | null = null;
  private on = false;
  private synced = false;
  private maximized = false;
  private shown = false;

  constructor(header: HTMLElement, private readonly wanted: () => boolean) {
    this.edges = document.createElement('div');
    this.edges.className = 'fs-resize-edges';
    this.edges.hidden = true;
    this.edges.innerHTML = EDGES.map((e) => `<div class="fs-resize-edge" data-edge="${e}"></div>`).join('');
    this.edges.addEventListener('pointerdown', (e) => {
      const edge = e.target instanceof HTMLElement ? e.target.dataset.edge as Edge | undefined : undefined;
      if (!edge || e.button !== 0) return;
      e.preventDefault();
      void this.use((w) => w.startResizeDragging(direction(edge) as Parameters<Win['startResizeDragging']>[0]));
    });
    document.body.appendChild(this.edges);
    this.add(header);
    window.addEventListener('resize', () => { if (this.on) void this.look(); });
    this.sync();
  }

  get active(): boolean { return this.on; }

  add(header: HTMLElement): void {
    const box = document.createElement('div');
    box.className = 'fs-caption';
    box.hidden = !this.on;
    box.innerHTML =
      `<button class="fs-caption-btn" type="button" data-cap="min" title="Minimize" aria-label="Minimize">${icon('capMin', 16)}</button>` +
      `<button class="fs-caption-btn" type="button" data-cap="max" title="${this.maximized ? 'Restore' : 'Maximize'}" aria-label="${this.maximized ? 'Restore' : 'Maximize'}">${icon(this.maximized ? 'capRestore' : 'capMax', 16)}</button>` +
      `<button class="fs-caption-btn is-close" type="button" data-cap="close" title="Close window" aria-label="Close window">${icon('close', 16)}</button>`;
    header.append(box);
    if ('__TAURI_INTERNALS__' in window) for (const n of header.querySelectorAll('.fs-menubar, .fs-pdfwb-doc, .fs-pdfwb-name')) n.setAttribute('data-tauri-drag-region', '');
    box.addEventListener('click', (e) => {
      const b = e.target instanceof Element ? e.target.closest<HTMLElement>('[data-cap]') : null;
      if (b) void this.act(b.dataset.cap ?? '');
    });
    this.boxes.push(box);
  }

  sync(): void {
    const want = wantsCustomTitleBar() && this.wanted();
    if (this.synced && want === this.on) return;
    const first = !this.synced;
    this.synced = true;
    this.on = want;
    for (const box of this.boxes) setHidden(box, !want);
    setHidden(this.edges, !want || this.maximized);
    setClass(document.documentElement, 'has-caption-buttons', want);
    if (first) void this.look();
    else void this.use((w) => w.setDecorations(!want)).then(() => this.look());
  }

  private async use<T>(run: (w: Win) => Promise<T>): Promise<T | undefined> {
    try {
      this.win ??= import('@tauri-apps/api/window').then((m) => m.getCurrentWindow());
      return await run(await this.win);
    } catch { return undefined; }
  }

  private async act(what: string): Promise<void> {
    if (what === 'min') await this.use((w) => w.minimize());
    else if (what === 'max') { await this.use((w) => w.toggleMaximize()); await this.look(); }
    else if (what === 'close') await this.use((w) => w.close());
  }

  private async look(): Promise<void> {
    const now = !!(await this.use((w) => w.isMaximized()));
    if (now === this.maximized && this.shown) return;
    this.maximized = now;
    this.shown = true;
    setHidden(this.edges, !this.on || now);
    for (const box of this.boxes) {
      const b = q<HTMLElement>(box, '[data-cap="max"]');
      b.innerHTML = icon(now ? 'capRestore' : 'capMax', 16);
      setTitle(b, now ? 'Restore' : 'Maximize');
      b.setAttribute('aria-label', now ? 'Restore' : 'Maximize');
    }
  }
}
