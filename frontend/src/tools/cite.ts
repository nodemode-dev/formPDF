import { api } from '../io/api';
import type { PageTool } from '../pdf/annotate';
import { pdfApi, type Derived } from '../pdf/api';
import { registerTool, type ToolHost } from '../pdf/tools';
import type { Command, CommandParam } from '../ui/commands';
import { Dialog } from '../ui/dialogs';
import { el, patchList, q, setDisabled, setHidden, setText } from '../ui/dom';
import { CITE_EVENT, CITE_SAYS, citeStatus, formciteDialog, type CiteStatus } from '../ui/formcite';
import { language, tf } from '../ui/i18n';
import { icon } from '../ui/icons';
import { toast } from '../ui/toast';
import { letGo, selectText, writeRuns, writingAt } from './content';
import type { Run } from './richtext';

interface LibItem { id: string; title: string; creators?: string; year?: number | null; container_title?: string | null }
interface Styles { common: string[]; styles: string[]; locales: string[]; locale: string }
interface Locator { locator: string; label: string }
type Changed = Derived & { changed: number; citations: number; bibliographies: number; style: string; locale: string };

const STYLE_KEY = 'formpdf.cite.style';
const LOCALE_KEY = 'formpdf.cite.locale';
const BUSY = 'Working on the citations';
const LABELS:Array<[string, string]> = [['page', 'Page'], ['chapter', 'Chapter'], ['section', 'Section'], ['figure', 'Figure']];
const remembered = (key: string, fallback: string): string => { try { return localStorage.getItem(key) || fallback; } catch { return fallback; } };
const remember = (key: string, value: string): void => { try { localStorage.setItem(key, value); } catch { return; } };
const said = (err: unknown): string => (err instanceof Error ? err.message : String(err));

let rootEl: HTMLElement | null = null;
let hostRef: ToolHost | null = null;
let status: CiteStatus | null = null;
let asked = false;
let styles: Styles | null = null;
let seenDoc = '';
let known = { citations: 0, bibliographies: 0 };
let place = { x: 0, y: 0 };

const picked = (which: string): string => rootEl?.querySelector<HTMLSelectElement>(`[data-c="${which}"]`)?.value ?? '';
const styleNow = (): string => picked('style') || remembered(STYLE_KEY, 'apa');
const localeNow = (): string => picked('locale') || remembered(LOCALE_KEY, 'en-US');

const styleName = (id: string): string => (id.length <= 4 ? id.toUpperCase() : id.split('-').map((w) => (w.length > 3 || w === id ? w[0].toUpperCase() + w.slice(1) : w)).join(' '));

function localeName(code: string): string {
  try { return new Intl.DisplayNames([language()], { type: 'language' }).of(code) ?? code; } catch { return code; }
}

function fillSelect(sel: HTMLSelectElement, rows: Array<[string, string]>, value: string): void {
  const all = rows.some(([v]) => v === value) ? rows : [[value, value] as [string, string], ...rows];
  patchList(sel, all, {
    key: ([v]) => v,
    create: ([v, name]) => { const o = document.createElement('option'); o.value = v; o.textContent = name; return o; },
    update: (n, [, name]) => setText(n, name),
  });
  if (sel.value !== value) sel.value = value;
}

function paintChoices(style: string, locale: string): void {
  if (!rootEl) return;
  const s = styles;
  const first = s?.common ?? [], rest = (s?.styles ?? []).filter((x) => !first.includes(x));
  fillSelect(q<HTMLSelectElement>(rootEl, '[data-c="style"]'), [...first, ...rest].map((x) => [x, styleName(x)]), style);
  fillSelect(q<HTMLSelectElement>(rootEl, '[data-c="locale"]'), (s?.locales ?? []).map((x) => [x, localeName(x)]), locale);
}

async function check(): Promise<CiteStatus | null> {
  asked = true;
  try { status = await citeStatus(); } catch { status = null; asked = false; }
  if (status?.state === 'ready' && !styles) {
    try { styles = await api.get<Styles>('/api/cite/styles'); } catch { styles = null; }
    paintChoices(styleNow(), localeNow());
  }
  sync();
  return status;
}

async function ready(): Promise<boolean> {
  const s = await check();
  if (s?.state === 'ready') return true;
  if (s && s.state !== 'unpaired' && s.state !== 'revoked') toast(CITE_SAYS[s.state] ?? s.say, 'error');
  else formciteDialog();
  return false;
}

async function readDoc(host: ToolHost): Promise<void> {
  const d = host.doc();
  if (!d || d.id === seenDoc) return;
  seenDoc = d.id;
  try {
    const got = await api.get<{ style: string; locale: string; citations: number; bibliographies: number }>(`/api/cite/spans?doc=${encodeURIComponent(d.id)}`);
    if (host.doc()?.id !== d.id) return;
    known = { citations: got.citations, bibliographies: got.bibliographies };
    if (got.style) paintChoices(got.style, got.locale || localeNow());
  } catch { known = { citations: 0, bibliographies: 0 }; }
  sync();
}

function sync(): void {
  const root = rootEl;
  if (!root) return;
  const doc = !!hostRef?.doc(), on = status?.state === 'ready', cited = known.citations + known.bibliographies > 0;
  setText(q(root, '[data-c="note"]'), !status || on ? 'Cite from your FormCite library. Citations stay linked, so the bibliography can change style and language later.' : CITE_SAYS[status.state] ?? status.say);
  setHidden(q(root, '[data-c="connect"]'), !status || on);
  for (const b of ['insert', 'bibliography', 'bibpage', 'find', 'add']) setDisabled(q<HTMLButtonElement>(root, `[data-c="${b}"]`), !doc);
  setDisabled(q<HTMLButtonElement>(root, '[data-c="update"]'), !doc || !cited);
}

async function change(host: ToolHost, name: string, body: Record<string, unknown>, busy: string, label: string, quiet = false): Promise<Changed | null> {
  const d = host.doc();
  if (!d) return null;
  if (!quiet) letGo();
  let out: Changed | null = null;
  await host.ctx.run(busy, async () => {
    try {
      const id = await host.ctx.flush() ?? d.id;
      const res = await pdfApi.act<Changed>(id, name, body);
      out = res;
      known = { citations: res.citations, bibliographies: res.bibliographies };
      if (name === 'update_citations' && !res.changed) { if (!quiet) toast('Every citation is up to date.'); return; }
      await host.ctx.commit(res, label);
      remember(STYLE_KEY, res.style);
      remember(LOCALE_KEY, res.locale);
    } catch (err) { toast(said(err), 'error'); }
  });
  sync();
  return out;
}

const look = (): { style: string; locale: string } => ({ style: styleNow(), locale: localeNow() });

function clickTool(host: ToolHost, hint: string, done: (page: number, x: number, y: number) => Promise<unknown>): PageTool {
  return {
    hint,
    down: (pv, p) => { place = { x: p.x, y: p.y }; const page = pv.index + 1; host.useTool(null); void done(page, place.x, place.y).then(() => selectText(host)); },
    key: (e) => { if (e.key !== 'Escape') return false; host.useTool(null); selectText(host); return true; },
  };
}

class CiteDialog extends Dialog {
  private readonly input = el<HTMLInputElement>('<input class="fs-input fs-conn-search" type="search" placeholder="Search your FormCite library" aria-label="Search your FormCite library" spellcheck="false">');
  private readonly list = el('<div class="fs-conn-list" role="list"></div>');
  private readonly empty = el('<p class="fs-note fs-conn-empty" hidden>No item in your FormCite library matches.</p>');
  private readonly shown = el('<p class="fs-cite-preview" aria-live="polite" data-no-i18n></p>');
  private readonly asComment = el<HTMLInputElement>('<input type="checkbox">');
  private readonly commentRow = el('<label class="fs-check"><span>Place it as a comment instead of page text</span></label>');
  private readonly go: HTMLButtonElement;
  private host: ToolHost | null = null;
  private results: LibItem[] = [];
  private readonly chosen = new Map<string, LibItem>();
  private readonly where = new Map<string, Locator>();
  private runs: Run[] = [];
  private timer = 0;
  private seq = 0;
  private drawn = 0;
  private asked = '';

  constructor() {
    super('Insert citation', 600);
    q<HTMLElement>(this.scrim, '.fs-dialog').classList.add('fs-conn-dlg');
    this.scrim.dataset.keepsText = '';
    this.commentRow.prepend(this.asComment);
    this.body.append(this.input, this.list, this.empty, this.shown, this.commentRow);
    this.button('Cancel', 'ghost', () => this.close());
    this.go = this.button('Place on the page', 'primary', () => this.insert());
    this.onClose = () => window.clearTimeout(this.timer);
    this.input.addEventListener('input', () => this.findSoon(250));
    this.list.addEventListener('change', (e) => this.edited(e.target as HTMLElement));
    this.list.addEventListener('input', (e) => { if ((e.target as HTMLElement).matches('[data-l="text"]')) this.edited(e.target as HTMLElement); });
  }

  show(host: ToolHost): void {
    this.host = host;
    this.chosen.clear();
    this.where.clear();
    this.runs = [];
    this.asked = '';
    this.input.value = '';
    this.asComment.checked = false;
    const inText = writingAt() !== null;
    setText(this.go, inText ? 'Insert in the text' : 'Place on the page');
    setHidden(this.commentRow, inText);
    setText(this.shown, '');
    setDisabled(this.go, true);
    this.paint();
    this.open(this.input);
    this.findSoon(0);
  }

  private findSoon(ms: number): void {
    window.clearTimeout(this.timer);
    this.timer = window.setTimeout(() => void this.find(), ms);
  }

  private async find(): Promise<void> {
    const mine = ++this.seq;
    try {
      const got = await api.get<{ items: LibItem[] }>(`/api/cite/search?q=${encodeURIComponent(this.input.value.trim())}&limit=40`);
      if (mine !== this.seq) return;
      this.results = got.items;
      this.paint();
      setHidden(this.empty, this.results.length > 0);
    } catch (err) { if (mine === this.seq) toast(said(err), 'error'); }
  }

  private paint(): void {
    const rows = [...Array.from(this.chosen.values()).filter((c) => !this.results.some((r) => r.id === c.id)), ...this.results];
    patchList(this.list, rows, {
      key: (r) => r.id,
      create: (r) => {
        const n = el(`<div class="fs-conn-item fs-cite-item" role="listitem"><label class="fs-check fs-cite-pick"><input type="checkbox" data-l="on"><span class="fs-cite-words" data-no-i18n><span class="fs-cite-title"></span><span class="fs-note fs-cite-by"></span></span></label><select class="fs-tool-unit" data-native data-l="label" aria-label="Where in the source">${LABELS.map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}</select><input class="fs-input fs-cite-loc" type="text" data-l="text" aria-label="Where in the source" spellcheck="false" maxlength="80"></div>`);
        this.fill(n, r);
        return n;
      },
      update: (n, r) => this.fill(n, r),
    });
  }

  private fill(n: HTMLElement, r: LibItem): void {
    const on = this.chosen.has(r.id);
    setText(q(n, '.fs-cite-title'), r.title);
    setText(q(n, '.fs-cite-by'), [r.creators, r.year, r.container_title].filter(Boolean).join(' · '));
    const box = q<HTMLInputElement>(n, '[data-l="on"]');
    if (box.checked !== on) box.checked = on;
    const at = this.where.get(r.id), text = q<HTMLInputElement>(n, '[data-l="text"]'), label = q<HTMLSelectElement>(n, '[data-l="label"]');
    if (document.activeElement !== text && text.value !== (at?.locator ?? '')) text.value = at?.locator ?? '';
    if (label.value !== (at?.label ?? 'page')) label.value = at?.label ?? 'page';
    for (const c of [text, label]) c.classList.toggle('is-off', !on);
    setDisabled(text, !on);
    setDisabled(label, !on);
  }

  private edited(t: HTMLElement): void {
    const row = t.closest<HTMLElement>('[data-key]'), id = row?.dataset.key ?? '';
    const item = this.chosen.get(id) ?? this.results.find((r) => r.id === id);
    if (!row || !item) return;
    if (t.matches('[data-l="on"]')) { if ((t as HTMLInputElement).checked) this.chosen.set(id, item); else this.chosen.delete(id); }
    this.where.set(id, { locator: q<HTMLInputElement>(row, '[data-l="text"]').value, label: q<HTMLSelectElement>(row, '[data-l="label"]').value });
    this.fill(row, item);
    const now = JSON.stringify([Array.from(this.chosen.keys()), this.locators()]);
    if (now === this.asked) return;
    this.asked = now;
    void this.preview();
  }

  private locators(): Record<string, Locator> {
    const out: Record<string, Locator> = {};
    for (const [id, at] of this.where) if (this.chosen.has(id) && at.locator.trim()) out[id] = { locator: at.locator.trim(), label: at.label };
    return out;
  }

  private async preview(): Promise<void> {
    const mine = ++this.drawn;
    setDisabled(this.go, true);
    if (!this.chosen.size) { this.runs = []; setText(this.shown, ''); return; }
    const at = writingAt();
    try {
      const got = await api.post<{ text: string; runs: Run[] }>('/api/cite/preview', { doc: this.host?.doc()?.id ?? '', ids: Array.from(this.chosen.keys()), locators: this.locators(), ...look(), ...(at ?? {}) });
      if (mine !== this.drawn) return;
      this.runs = got.runs;
      setText(this.shown, got.text);
      setDisabled(this.go, false);
    } catch (err) { if (mine === this.drawn) { this.runs = []; setText(this.shown, ''); toast(said(err), 'error'); } }
  }

  private insert(): void {
    const host = this.host;
    if (!host || !this.runs.length) return;
    const runs = this.runs, body = { ids: Array.from(this.chosen.keys()), locators: this.locators(), ...look(), placement: this.asComment.checked ? 'comment' : 'text' };
    const inText = writingAt() !== null;
    this.close();
    if (inText) { writeRuns(runs); return; }
    host.setTab('edit');
    host.useTool(clickTool(host, 'Click where the citation goes. Esc ends.', (page, x, y) => change(host, 'insert_citation', { ...body, page, x, y }, BUSY, 'Insert citation')));
  }
}

let dialog: CiteDialog | null = null;

async function insertCitation(host: ToolHost, params?: Record<string, unknown>): Promise<unknown> {
  if (Array.isArray(params?.ids)) return change(host, 'insert_citation', { ...look(), page: host.ctx.viewer.currentPage(), ...params }, BUSY, 'Insert citation');
  if (!await ready()) return null;
  dialog ??= new CiteDialog();
  dialog.show(host);
  return null;
}

async function insertBibliography(host: ToolHost, params?: Record<string, unknown>): Promise<unknown> {
  if (params && (params.new_page === true || params.x !== undefined)) return change(host, 'insert_bibliography', { ...look(), page: host.ctx.viewer.currentPage(), ...params }, BUSY, 'Insert bibliography');
  if (!await ready()) return null;
  if (!known.citations) { toast('There are no citations in this PDF yet'); return null; }
  host.setTab('edit');
  host.useTool(clickTool(host, 'Click where the bibliography goes. Esc ends.', (page, x, y) => change(host, 'insert_bibliography', { ...look(), page, x, y }, BUSY, 'Insert bibliography')));
  return null;
}

const update = (host: ToolHost, params?: Record<string, unknown>, quiet = false): Promise<Changed | null> => change(host, 'update_citations', { ...look(), ...params }, BUSY, 'Update citations', quiet);

async function library(host: ToolHost, add: boolean): Promise<unknown> {
  const d = host.doc();
  if (!d || !await ready()) return null;
  return host.ctx.run(BUSY, async () => {
    try {
      if (!add) {
        const { found } = await api.get<{ found: { item: LibItem; by: string } | null }>(`/api/cite/library?doc=${encodeURIComponent(d.id)}`);
        toast(found ? tf('This PDF is in your FormCite library: {0}', found.item.title) : 'This PDF is not in your FormCite library.');
        return found;
      }
      const got = await api.post<{ added: boolean; item: LibItem }>('/api/cite/library', { doc: d.id });
      toast(got.added ? tf('Added to your FormCite library: {0}. FormCite keeps the record; attach the file to it there.', got.item.title) : tf('This PDF is in your FormCite library: {0}', got.item.title), 'info', 7000);
      return got;
    } catch (err) { toast(said(err), 'error'); return null; }
  });
}

const S: CommandParam = { type: 'string' }, N: CommandParam = { type: 'number' };
const needsDoc = (host: ToolHost) => (): boolean => !!host.doc();

registerTool({
  id: 'cite',
  tab: 'edit',
  title: 'Citations',
  words: ['cite', 'citation', 'bibliography', 'references', 'formcite', 'sources'],
  section: () => `<p class="fs-note fs-tool-note" data-c="note"></p>
<div class="fs-pdfwb-btns"><button class="fs-btn fs-btn-sm" type="button" data-c="connect" hidden>${icon('link', 14)}Connect to FormCite…</button></div>
<label class="fs-field is-stack fs-tool-field"><span>Citation style</span><select class="fs-input" data-c="style" data-no-i18n></select></label>
<label class="fs-field is-stack fs-tool-field"><span>Citation language</span><select class="fs-input" data-c="locale" data-no-i18n></select></label>
<div class="fs-pdfwb-btns"><button class="fs-btn fs-btn-sm" type="button" data-c="insert">${icon('bookCover', 14)}Insert citation…</button><button class="fs-btn fs-btn-sm" type="button" data-c="bibliography">${icon('bulletList', 14)}Insert bibliography</button><button class="fs-btn fs-btn-sm" type="button" data-c="bibpage">${icon('pageInsert', 14)}Bibliography on a new page</button><button class="fs-btn fs-btn-sm" type="button" data-c="update">${icon('refresh', 14)}Update citations</button></div>
<div class="fs-pdfwb-btns"><button class="fs-btn fs-btn-sm fs-btn-ghost" type="button" data-c="find">${icon('find', 14)}Find this PDF in FormCite</button><button class="fs-btn fs-btn-sm fs-btn-ghost" type="button" data-c="add">${icon('add', 14)}Add this PDF to FormCite</button></div>`,
  mount: (root, host) => {
    rootEl = root;
    hostRef = host;
    root.dataset.keepsText = '';
    paintChoices(remembered(STYLE_KEY, 'apa'), remembered(LOCALE_KEY, 'en-US'));
    root.addEventListener('pointerdown', (e) => { if (writingAt() && (e.target as HTMLElement).closest('button')) e.preventDefault(); });
    root.addEventListener('click', (e) => {
      const b = (e.target as HTMLElement).closest<HTMLButtonElement>('button[data-c]');
      if (!b || b.disabled) return;
      const what = b.dataset.c;
      if (what === 'connect') formciteDialog();
      else if (what === 'insert') void insertCitation(host);
      else if (what === 'bibliography') void insertBibliography(host);
      else if (what === 'bibpage') void insertBibliography(host, { new_page: true });
      else if (what === 'update') void update(host);
      else if (what === 'find' || what === 'add') void library(host, what === 'add');
    });
    document.addEventListener(CITE_EVENT, (e) => {
      const next = (e as CustomEvent<CiteStatus>).detail;
      if (next.state === 'ready' && !styles) { void check(); return; }
      status = next;
      sync();
    });
    document.addEventListener('fs-insert-citation', () => void insertCitation(host));
    document.addEventListener('fs-cites-changed',() => void update(host, {}, true));
    sync();
  },
  enter: (host) => { if (!asked) void check(); void readDoc(host); },
  sync: (root, host) => {
    if (!host.doc()) { seenDoc = ''; known = { citations: 0, bibliographies: 0 }; } else if (!root.closest<HTMLElement>('.fs-pdfwb-pane')?.hidden) void readDoc(host);
    sync();
  },
  commands: (host): Command[] => [
    { id: 'tool-cite', label: 'Insert citation…', enabled: needsDoc(host), mutates: true, params: { ids: { type: 'array' }, locators: { type: 'object' }, style: S, locale: S, page: N, x: N, y: N, w: N, size: N, placement: { type: 'string', enum: ['text', 'comment'] } }, run: (p) => insertCitation(host, p) },
    { id: 'tool-bibliography', label: 'Insert bibliography', enabled: needsDoc(host), mutates: true, params: { new_page: { type: 'boolean' }, title: S, style: S, locale: S, page: N, x: N, y: N, w: N, size: N }, run: (p) => insertBibliography(host, p) },
    { id: 'tool-bibliography-page', label: 'Bibliography on a new page', enabled: needsDoc(host), mutates: true, run: () => insertBibliography(host, { new_page: true }) },
    { id: 'tool-cite-update', label: 'Update citations', enabled: needsDoc(host), mutates: true, params: { style: S, locale: S }, run: (p) => update(host, p) },
    { id: 'tool-cite-find', label: 'Find this PDF in FormCite', enabled: needsDoc(host), run: () => library(host, false) },
    { id: 'tool-cite-add', label: 'Add this PDF to FormCite', enabled: needsDoc(host), mutates: true, run: () => library(host, true) },
    { id: 'formcite-connect', label: 'Connect to FormCite…', group: 'Tools', run: () => formciteDialog() },
  ],
});
