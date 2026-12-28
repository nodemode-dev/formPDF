import { PageLayers, place } from './overlay';
import { registerTool, type ToolHost } from '../pdf/tools';
import { reveal } from '../pdf/sections';
import { fetchBlob, pdfApi, type Rect } from '../pdf/api';
import type { PageView } from '../pdf/viewer';
import { translateApi as api, type Issue, type Model, type SegState, type Segment, type Suggestion, type Term, type Unfit } from '../translate/api';
import { NewTranslation, options, size, TermDialog } from '../translate/dialogs';
import { WindowedList } from '../translate/list';
import { locate } from '../translate/locate';
import { pairName, Translation, type Filter, type What } from '../translate/store';
import { comboOf, formatKeys, type Command } from '../ui/commands';
import { confirmAction } from '../ui/dialogs';
import { el, patchList, q, setClass, setDisabled, setHidden, setStyleVar, setText, setValue } from '../ui/dom';
import { onLanguage, t, tf } from '../ui/i18n';
import { icon } from '../ui/icons';
import { toast } from '../ui/toast';

const ROW = 54;
const SIDE_ROW = 44;
const STATES: Array<[SegState, string]> = [['new', 'Not translated'], ['draft', 'Draft'], ['translated', 'Translated'], ['reviewed', 'Reviewed'], ['approved', 'Approved']];
const FILTERS: Array<[Filter, string]> = [['all', 'All segments'], ['todo', 'Not translated'], ['draft', 'Draft'], ['done', 'Translated'], ['issues', 'With problems'], ['notes', 'With notes'], ['locked', 'Locked']];
const RULES: Record<string, string> = {
  empty: 'Translation is empty', 'same-as-source': 'Same as the source', placeholder: 'Placeholder is missing or changed', number: 'Number is different', 'term-missing': 'Term not used',
  'term-forbidden': 'Term that must not be used', 'double-space': 'Double space', 'end-punctuation': 'Different punctuation at the end', length: 'Much longer or shorter',
};
const pct = (n: number): string => `${Math.round(n * 100)}%`;
const strength = (s: Pick<Segment, 'origin' | 'score'>): string => (s.origin === 'memory' ? (s.score === null ? 'Match' : `Match ${pct(s.score)}`) : s.origin === 'machine' ? 'Machine' : s.origin === 'import' ? 'Imported' : '');
/** Already told to the person by the workbench; agents still need it. */
class Failed extends Error { constructor(why: unknown) { super(why instanceof Error ? why.message : String(why)); } }
const say = (err: unknown): void => { if (!(err instanceof Failed)) toast(err instanceof Error ? err.message : String(err), 'error'); };
const attempt = (fn: () => unknown): void => { try { const r = fn(); if (r instanceof Promise) r.catch(say); } catch (err) { say(err); } };
const btn = (cmd: string, label: string, ic: string, kind = ''): string => `<button class="fs-btn fs-btn-sm${kind}" type="button" data-cmd="${cmd}">${icon(ic, 14)}${label}</button>`;
const tool = (cmd: string, label: string, ic: string): string => `<button class="fs-icon-btn is-sm" type="button" data-cmd="${cmd}" data-label="${label}" title="${label}" aria-label="${label}">${icon(ic, 14)}</button>`;

let host: ToolHost;
let tr: Translation;
let mark: PageLayers;
let list: WindowedList;
let sideList: WindowedList;
let ask: NewTranslation | null = null;
let askTerm: TermDialog | null = null;
let shownTerms: Term[] = [];
let termQuery = '';
let busy = '';
const roots: Record<string, HTMLElement> = {};
const run = new Map<string, Command>();

const main = (): HTMLElement => roots.translate;
const bench = (): HTMLElement | null => main()?.closest<HTMLElement>('.fs-pdfwb') ?? null;
const active = (): boolean => bench()?.dataset.tab === 'translate';
const box = (): HTMLTextAreaElement => q(main(), '[data-t="target"]');

interface RowRefs { n: HTMLElement; src: HTMLElement; tgt: HTMLElement; state: HTMLElement; from: HTMLElement; lock: HTMLElement; flag: HTMLElement }
const refs = new WeakMap<HTMLElement, RowRefs>();

/** Rows are written at scrolling speed, so their few words are translated once here and the page translator passes them by. */
const words = new Map<string, string>();
function said(text: string): string {
  let out = words.get(text);
  if (out === undefined) { out = text ? t(text) : ''; words.set(text, out); }
  return out;
}

function makeRow(): HTMLElement {
  const n = el(`<div class="fs-tr-row" role="option"><span class="fs-tr-n"></span><span class="fs-tr-texts"><span class="fs-tr-src" dir="auto" data-no-i18n></span><span class="fs-tr-tgt" dir="auto" data-no-i18n></span></span><span class="fs-tr-side" data-no-i18n><span class="fs-tr-marks"><span class="fs-tr-flag">${icon('warning', 12)}</span><span class="fs-tr-lock">${icon('lock', 12)}</span><i class="fs-tr-dot"></i></span><span class="fs-tr-from"></span></span></div>`);
  refs.set(n, { n: q(n, '.fs-tr-n'), src: q(n, '.fs-tr-src'), tgt: q(n, '.fs-tr-tgt'), state: q(n, '.fs-tr-dot'), from: q(n, '.fs-tr-from'), lock: q(n, '.fs-tr-lock'), flag: q(n, '.fs-tr-flag') });
  return n;
}

function paintRow(node: HTMLElement, at: number): void {
  const i = tr.view[at], s = tr.segs[i], r = refs.get(node);
  if (!s || !r) return;
  node.dataset.i = String(i);
  if (node.id !== `fs-tr-${i}`) { node.id = `fs-tr-${i}`; node.setAttribute('aria-posinset', String(at + 1)); }
  if (node.getAttribute('aria-setsize') !== String(tr.view.length)) node.setAttribute('aria-setsize', String(tr.view.length));
  setText(r.n, String(i + 1));
  setText(r.src, s.source);
  setText(r.tgt, s.target);
  const title = said(STATES.find(([v]) => v === s.state)?.[1] ?? s.state);
  if (r.state.dataset.s !== s.state || r.state.title !== title) { r.state.dataset.s = s.state; r.state.title = title; }
  setText(r.from, said(strength(s)));
  setClass(r.lock, 'is-on', s.locked);
  setClass(r.flag, 'is-on', tr.issuesFor(s.id).length > 0);
  const on = i === tr.cur;
  setClass(node, 'is-selected', on);
  if (node.getAttribute('aria-selected') !== String(on)) node.setAttribute('aria-selected', String(on));
}

let sourced: { id: string; text: string; terms: Term[] } | null = null;
function paintSource(s: Segment | null): void {
  const at = q(main(), '[data-t="source"]'), text = s?.source ?? '', id = s?.id ?? '';
  if (sourced && sourced.id === id && sourced.text === text && sourced.terms === tr.terms) return;
  sourced = { id, text, terms: tr.terms };
  at.scrollTop = 0;
  shownTerms = [];
  const out: Node[] = [];
  const plain = (part: string): void => {
    let last = 0;
    for (const m of part.matchAll(/\{\d+\}/g)) {
      if (m.index > last) out.push(document.createTextNode(part.slice(last, m.index)));
      const b = el<HTMLButtonElement>('<button class="fs-tr-ph" type="button" tabindex="-1"></button>');
      b.textContent = m[0];
      b.dataset.insert = m[0];
      out.push(b);
      last = m.index + m[0].length;
    }
    if (last < part.length) out.push(document.createTextNode(part.slice(last)));
  };
  let from = 0;
  for (const h of tr.hits(text)) {
    if (h.start > from) plain(text.slice(from, h.start));
    const good = h.terms.find((t) => t.status === 'preferred') ?? h.terms.find((t) => t.status !== 'forbidden'), b = el<HTMLButtonElement>('<button class="fs-tr-term" type="button" tabindex="-1"></button>');
    b.textContent = text.slice(h.start, h.end);
    b.title = h.terms.map((t) => `${t.status === 'forbidden' ? '× ' : ''}${t.target}${t.note ? ` (${t.note})` : ''}`).join('\n');
    if (good) { b.dataset.insert = good.target; if (!shownTerms.includes(good)) shownTerms.push(good); }
    setClass(b, 'is-banned', !good);
    out.push(b);
    from = h.end;
  }
  if (from < text.length) plain(text.slice(from));
  at.replaceChildren(...out);
}

function insertText(text: string): void {
  const s = tr.current, b = box();
  if (!s) throw new Error('Choose a segment first');
  if (s.locked) throw new Error('This segment is locked');
  const from = b.selectionStart, to = b.selectionEnd;
  b.setRangeText(text, from, to, 'end');
  b.focus({ preventScroll: true });
  tr.type(b.value);
}

let marked = -1;
function paintCurrent(look: boolean): void {
  const root = main(), s = tr.current;
  setText(q(root, '[data-t="where"]'), s ? `Page ${s.page} · ${tr.cur + 1} of ${tr.segs.length}` : '');
  paintSource(s);
  const b = box();
  if (b.dataset.id !== (s?.id ?? '')) { b.dataset.id = s?.id ?? ''; b.value = s?.target ?? ''; b.scrollTop = 0; } else if (s && b.value !== s.target) b.value = s.target;
  setClass(q(root, '.fs-tr-edit'), 'is-locked', !!s?.locked);
  b.readOnly = !s || s.locked;
  const st = q<HTMLSelectElement>(root, '[data-t="state"]');
  st.value = s?.state ?? 'new';
  st.disabled = !s || s.locked;
  setText(q(root, '[data-t="from"]'), s ? strength(s) : '');
  setValue(q<HTMLInputElement>(root, '[data-t="note"]'), s?.note ?? '');
  setDisabled(q<HTMLInputElement>(root, '[data-t="note"]'), !s);
  const lock = q(root, '[data-cmd="translate-lock"]');
  setClass(lock, 'is-on', !!s?.locked);
  if (lock.getAttribute('aria-pressed') !== String(!!s?.locked)) lock.setAttribute('aria-pressed', String(!!s?.locked));
  const bad = s ? tr.issuesFor(s.id) : [];
  setText(q(root, '[data-t="problem"]'), bad.length ? RULES[bad[0].rule] ?? bad[0].message : '');
  const lister = q(root, '[data-t="list"]'), id = s ? `fs-tr-${tr.cur}` : '';
  if (lister.getAttribute('aria-activedescendant') !== id) lister.setAttribute('aria-activedescendant', id);
  const page = (s?.page ?? 0) - 1;
  mark.repaint(page === marked ? [page] : [page, marked]);
  marked = page;
  if (look) follow(s);
}

const found = new Map<number, Map<string, Rect[]>>();
let foundFor = '';
let wanted = '';
const rectsOf = (s: Segment): Rect[] => (s.rects.length ? s.rects : found.get(s.page)?.get(s.id) ?? []);

/** The engine gives a segment its page; where on the page is read from the page's own text, once for each page, when it is on screen. */
async function find(page: number): Promise<void> {
  const v = host.ctx.viewer, key = `${tr.project?.id}|${v.gen}`, pv = v.pages[page - 1];
  if (foundFor !== key) { foundFor = key; found.clear(); }
  const segs = tr.onPage(page);
  if (!pv || !segs.length || found.has(page) || segs[0].rects.length) return;
  const got = await locate(v, pv, segs);
  if (!got || foundFor !== key) return;
  found.set(page, got);
  mark.repaint([page - 1]);
  const s = tr.current;
  if (s && wanted === s.id && s.page === page) toPage(s);
}

function toPage(s: Segment): void {
  const v = host.ctx.viewer, r = rectsOf(s)[0];
  wanted = '';
  if (!r) { if (!v.pages[s.page - 1]?.visible) v.goTo(s.page); if (!found.has(s.page)) { wanted = s.id; void find(s.page); } return; }
  const node = v.host.querySelector<HTMLElement>('.fs-tr-here'), seen = v.scroller.getBoundingClientRect();
  if (node) { const b = node.getBoundingClientRect(); if (b.height && b.top >= seen.top + 8 && b.bottom <= seen.bottom - 8 && b.left >= seen.left && b.left < seen.right) return; }
  v.scrollToPoint(s.page - 1, r.x + r.w / 2, r.y);
}

function follow(s: Segment | null): void {
  const at = tr.view.indexOf(tr.cur);
  if (at >= 0) list.ensure(at);
  if (s && active()) toPage(s);
}

function paintPage(index: number, layer: HTMLElement): void {
  const s = tr.current, rects = s && s.page === index + 1 ? rectsOf(s) : [];
  while (layer.children.length > rects.length) layer.lastElementChild?.remove();
  rects.forEach((r, k) => {
    const n = (layer.children[k] as HTMLElement | undefined) ?? layer.appendChild(el('<div class="fs-tr-here"></div>'));
    place(n, r.x - 2, r.y - 1, r.w + 4, r.h + 2);
  });
}

function paintProject(): void {
  const root = main(), p = tr.project, c = tr.counts();
  setClass(root, 'is-empty', tr.loaded && !p);
  setClass(root, 'is-waiting', !tr.loaded);
  options(q<HTMLSelectElement>(root, '[data-t="project"]'), tr.projects.map((x) => [x.id, pairName(x)]), p?.id ?? '');
  setDisabled(q<HTMLSelectElement>(root, '[data-t="project"]'), !tr.projects.length);
  setText(q(root, '[data-t="done"]'), p ? `${c.done} of ${p.total} translated` : '');
  setStyleVar(q(root, '.fs-tr-bar'), '--done', c.total ? String(c.done / Math.max(1, p?.total ?? 0)) : '0');
  if (p) { const b = box(); if (b.lang !== p.tgt) b.lang = p.tgt; q(root, '[data-t="source"]').lang = p.src; }
  syncButtons();
}

function paintSuggestions(): void {
  const at = q(main(), '[data-t="sugs"]');
  const items = tr.suggestions.map((s, k) => ({ s, k }));
  const paint = (n: HTMLElement, { s, k }: { s: Suggestion; k: number }): void => {
    setText(q(n, 'kbd'), formatKeys(`Alt+${k + 1}`));
    setText(q(n, '.fs-tr-sug-text'), s.target);
    setText(q(n, '.fs-tr-from'), strength(s));
    n.dataset.n = String(k + 1);
  };
  patchList(at, items, { key: ({ k }) => String(k), create: (x) => { const n = el('<button class="fs-tr-sug" type="button"><kbd data-no-i18n></kbd><span class="fs-tr-sug-text" dir="auto" data-no-i18n></span><span class="fs-tr-from"></span></button>'); paint(n, x); return n; }, update: paint });
  setClass(q(main(), '[data-t="nosugs"]'), 'is-off', items.length > 0 || !tr.current);
}

const sideRow = (): HTMLElement => el(`<button class="fs-tr-item" type="button" tabindex="-1"><span class="fs-row-title"></span><span class="fs-row-sub" data-no-i18n></span></button>`);

function paintIssues(): void {
  const root = roots['translate-checks'];
  sideList.setCount(tr.issues.length);
  setText(q(root, '[data-t="count"]'), String(tr.issues.length));
  const n = q(root, '[data-t="none"]');
  setText(n, checked === tr.project?.id && !!checked ? 'No problems found.' : 'Not checked yet.');
  setHidden(n, tr.issues.length > 0);
}
let checked = '';

function paintBuilt(): void {
  const root = roots['translate-files'], b = tr.built;
  setClass(q(root, '[data-t="copy"]'), 'is-off', !b);
  setText(q(root, '[data-t="copyname"]'), b ? b.name : '');
  setText(q(root, '[data-t="fit"]'), !b ? '' : b.misses ? `Places where the text did not fit: ${b.misses}` : 'All the text fits.');
  const paint = (n: HTMLElement, u: Unfit): void => { setText(q(n, '.fs-row-title'), u.page ? `Page ${u.page}` : u.text); setText(q(n, '.fs-row-sub'), u.page ? u.text : ''); n.title = u.said ? u.text : ''; n.dataset.id = u.id; };
  patchList(q(root, '[data-t="unfit"]'), (b?.unfit ?? []).slice(0, 500), { key: (u) => `${u.page}|${u.id}${u.said ? `|${u.text}` : ''}`, create: (u) => { const n = sideRow(); n.tabIndex = 0; paint(n, u); return n; }, update: paint });
}

function paintTerms(): void {
  const root = roots['translate-terms'], ask2 = termQuery.trim().toLocaleLowerCase();
  const got = ask2 ? tr.terms.filter((t) => t.source.toLocaleLowerCase().includes(ask2) || t.target.toLocaleLowerCase().includes(ask2)) : tr.terms;
  const paint = (n: HTMLElement, t: Term): void => {
    setText(q(n, '.fs-row-title'), t.source);
    setText(q(n, '.fs-row-sub'), t.note ? `${t.target} (${t.note})` : t.target);
    setClass(n, 'is-banned', t.status === 'forbidden');
  };
  patchList(q(root, '[data-t="terms"]'), got.slice(0, 200), {
    key: (t) => t.id || `${t.source}|${t.target}`,
    create: (t) => { const n = el(`<div class="fs-row fs-tool-row"><button class="fs-tr-termrow" type="button" data-t="edit"><span class="fs-row-title" dir="auto" data-no-i18n></span><span class="fs-row-sub" dir="auto" data-no-i18n></span></button><span class="fs-tool-acts"><button class="fs-icon-btn is-sm" type="button" data-t="drop" title="Delete term" aria-label="Delete term">${icon('delete', 14)}</button></span></div>`); paint(n, t); return n; },
    update: paint,
  });
  setText(q(root, '[data-t="count"]'), String(tr.terms.length));
  setHidden(q(root, '[data-t="none"]'), got.length > 0);
}

function paintModels(): void {
  const paint = (n: HTMLElement, m: Model): void => {
    const p = tr.progress?.kind === 'install' && tr.progress.about === m.id ? tr.progress : null;
    setText(q(n, '.fs-row-title'), m.title);
    setText(q(n, '.fs-row-sub'), [m.licence, size(m.size)].filter(Boolean).join(' · '));
    n.title = m.summary;
    const b = q<HTMLButtonElement>(n, 'button');
    setText(b, m.installed ? 'Remove' : p ? 'Stop' : 'Install');
    setClass(q(n, '.fs-tr-bar'), 'is-on', !!p);
    setStyleVar(q(n, '.fs-tr-bar'), '--done', p?.total ? String(p.done / p.total) : '0');
  };
  patchList(q(roots['translate-models'], '[data-t="models"]'), tr.models, {
    key: (m) => m.id,
    create: (m) => { const n = el('<div class="fs-row fs-tr-modelrow"><span class="fs-row-main"><span class="fs-row-title" data-no-i18n></span><span class="fs-row-sub" data-no-i18n></span></span><button class="fs-btn fs-btn-sm" type="button" data-t="model"></button><div class="fs-tr-bar"><i></i></div></div>'); paint(n, m); return n; },
    update: paint,
  });
  ask?.sync();
}

function paintProgress(): void {
  const p = tr.progress, on = !!p && p.kind !== 'install' && p.kind !== 'read';
  setText(q(main(), '[data-t="busy"]'), on && p.total ? `${p.done} of ${p.total}` : '');
  setClass(q(main(), '[data-cmd="translate-stop"]'), 'is-on', on);
  paintModels();
}

function changed(what: What, index?: number): void {
  if (!main()) return;
  switch (what) {
    case 'project': paintProject(); return;
    case 'list': {
      list.setCount(tr.view.length);
      setHidden(q(main(), '[data-t="nothing"]'), tr.view.length > 0 || !tr.segs.length);
      return;
    }
    case 'rows': {
      const at = index === undefined ? -1 : tr.view.length === tr.segs.length ? index : tr.view.indexOf(index);
      if (at >= 0) list.refresh(at);
      return;
    }
    case 'current': paintCurrent(index === 1); return;
    case 'suggestions': paintSuggestions(); return;
    case 'issues': paintIssues(); return;
    case 'terms': paintTerms(); return;
    case 'models': paintModels(); return;
    case 'progress': paintProgress(); return;
    case 'built': paintBuilt();
  }
}

let buttons: HTMLButtonElement[] = [];
function syncButtons(): void {
  const wb = bench();
  if (!wb || !roots['translate-models']) return;
  if (!buttons.length) buttons = Array.from(wb.querySelectorAll<HTMLButtonElement>('[data-cmd^="translate-"]'));
  for (const b of buttons) {
    const c = run.get(b.dataset.cmd ?? '');
    setDisabled(b, !!c?.enabled && !c.enabled());
    const label = b.dataset.label, keys = c?.keys?.[0];
    if (!label || !keys) continue;
    const title = `${t(label)} (${formatKeys(keys)})`;
    if (b.title !== title) b.title = title;
  }
}

function pickFile(accept: string): Promise<File | null> {
  return new Promise((done) => {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = accept;
    input.onchange = () => done(input.files?.[0] ?? null);
    input.addEventListener('cancel', () => done(null));
    input.click();
  });
}

function show(id: string): HTMLElement {
  host.setTab('translate');
  const root = roots[id];
  reveal(root);
  return root;
}

async function work<T>(label: string, fn: () => Promise<T>): Promise<T | undefined> {
  if (busy) throw new Error('Wait for the work in progress to finish');
  busy = label;
  syncButtons();
  let failed: unknown;
  try {
    const got = await host.ctx.run(label, async () => { try { return await fn(); } catch (err) { failed = err; throw err; } });
    if (failed) throw new Failed(failed);
    return got;
  } finally { busy = ''; syncButtons(); }
}

const stem = (): string => (host.doc()?.name ?? 'document').replace(/\.pdf$/i, '');
const need = (): NonNullable<Translation['project']> => { if (!tr.project) throw new Error('Start a translation first'); return tr.project; };
const goId = (id: string): void => {
  const i = tr.indexOf(id);
  if (i < 0) throw new Error(`no segment ${id}`);
  if (tr.filter !== 'all' && !tr.view.includes(i)) resetFilter();
  tr.select(i);
};

function resetFilter(): void {
  q<HTMLSelectElement>(main(), '[data-t="filter"]').value = 'all';
  q<HTMLInputElement>(main(), '[data-t="search"]').value = '';
  tr.setFilter('all', '');
}

const brief = (s: Segment | null): unknown => (s ? { id: s.id, number: tr.indexOf(s.id) + 1, page: s.page, source: s.source, target: s.target, state: s.state, origin: s.origin, score: s.score, note: s.note, locked: s.locked } : null);
const here = (): unknown => ({ segment: brief(tr.current), suggestions: tr.suggestions, terms: shownTerms, problems: tr.current ? tr.issuesFor(tr.current.id) : [] });

function commands(): Command[] {
  const on = (): boolean => !!tr?.project, seg = (): boolean => !!tr?.current, why = (): string => (tr?.project ? 'Choose a segment first' : 'Start a translation first');
  const all: Command[] = [
    {
      id: 'translate-new', label: 'New translation…', words: ['translate this pdf', 'language'], enabled: () => !!host.doc(), why: () => 'Open a PDF first', mutates: true,      params: { source: { type: 'string', description: 'language code of the PDF, such as en' }, target: { type: 'string', description: 'language code to translate to, such as de' }, model: { type: 'string', description: 'id of an installed model; left out, memory and terms only' } },
      run: async (p) => {
        show('translate');
        if (p?.source && p.target) return tr.create(String(p.source), String(p.target), String(p.model ?? ''));
        ask ??= new NewTranslation(tr);
        void ask.show();
        return null;
      },
    },
    { id: 'translate-next', label: 'Next segment', keys: ['Alt+Down'], enabled: on, why, run: () => { tr.step(1); return here(); } },
    { id: 'translate-previous', label: 'Previous segment', keys: ['Alt+Up'], enabled: on, why, run: () => { tr.step(-1); return here(); } },
    { id: 'translate-next-open', label: 'Next segment to translate', keys: ['Alt+Shift+Down'], enabled: on, why, run: () => { if (!tr.step(1, true)) toast('No more segments to translate.'); return here(); } },
    {
      id: 'translate-go', label: 'Go to segment', enabled: on, why, params: { number: { type: 'integer', min: 1, description: 'its number in the list' }, id: { type: 'string', description: 'or its id' } },
      run: (p) => { show('translate'); if (p?.id) goId(String(p.id)); else if (p?.number) { const s = tr.segs[Number(p.number) - 1]; if (!s) throw new Error(`no segment ${p.number}`); goId(s.id); } else q<HTMLElement>(main(), '[data-t="list"]').focus(); return here(); },
    },
    {
      id: 'translate-segments', label: 'Segments', enabled: on, why,      params: { from: { type: 'integer', min: 1 }, count: { type: 'integer', min: 1, max: 500 }, state: { type: 'string', enum: FILTERS.map(([v]) => v) }, text: { type: 'string', description: 'only segments with this text' } },
      run: (p) => {
        if (p?.state || p?.text !== undefined) setFilter((p?.state as Filter) ?? tr.filter, p?.text === undefined ? tr.search : String(p.text));
        const from = Number(p?.from ?? 1) - 1;
        return { total: tr.view.length, segments: tr.view.slice(from, from + Number(p?.count ?? 50)).map((i) => brief(tr.segs[i])) };
      },
    },
    {
      id: 'translate-write', label: 'Write translation', enabled: seg, why, mutates: true,      params: { text: { type: 'string', description: 'the translation; keep {1}, {2} as they are' }, id: { type: 'string', description: 'segment id; the current one when left out' }, confirm: { type: 'boolean' } },
      run: (p) => { if (p?.id) goId(String(p.id)); if (typeof p?.text === 'string') { tr.write(p.text); if (p.confirm) tr.confirm(); } else box().focus(); return here(); },
    },
    { id: 'translate-confirm', label: 'Confirm and go on', keys: ['Mod+Enter'], enabled: seg, why, mutates: true, run: () => { attemptConfirm(); return here(); } },
    { id: 'translate-copy-source', label: 'Copy source', keys: ['Alt+Shift+C'], enabled: seg, why, mutates: true, run: () => { tr.copySource(); caretEnd(); } },
    { id: 'translate-insert-suggestion', label: 'Insert suggestion', keys: ['Alt+1'], enabled: seg, why, mutates: true, params: { number: { type: 'integer', min: 1, max: 5 } }, run: (p) => { const s = tr.use(Number(p?.number ?? 1)); caretEnd(); return s; } },
    { id: 'translate-insert-term', label: 'Insert term', keys: ['Alt+Shift+I'], enabled: seg, why, mutates: true, params: { number: { type: 'integer', min: 1 } }, run: (p) => { if (!shownTerms.length) throw new Error('No terms in this segment'); const t = shownTerms[(p?.number ? Number(p.number) - 1 : termTurn()) % shownTerms.length]; insertText(t.target); return t; } },
    { id: 'translate-lock', label: 'Lock segment', keys: ['Alt+Shift+L'], enabled: seg, why, checked: () => !!tr?.current?.locked, mutates: true, run: () => ({ locked: tr.toggleLock() }) },
    { id: 'translate-state', label: 'Set segment state', enabled: seg, why, mutates: true, params: { state: { type: 'string', enum: STATES.map(([v]) => v), required: true } }, run: (p) => { if (p?.state) tr.setState(p.state as SegState); else q<HTMLElement>(main(), '[data-t="state"]').focus(); return here(); } },
    { id: 'translate-note', label: 'Note on this segment', keys: ['Alt+Shift+N'], enabled: seg, why, mutates: true, params: { text: { type: 'string' } }, run: (p) => { show('translate'); if (typeof p?.text === 'string') tr.setNote(p.text); else q<HTMLElement>(main(), '[data-t="note"]').focus(); } },
    {
      id: 'translate-filter', label: 'Search segments', keys: ['Alt+Shift+S'], enabled: on, why, params: { text: { type: 'string' }, state: { type: 'string', enum: FILTERS.map(([v]) => v) } },
      run: (p) => { show('translate'); if (p?.text !== undefined || p?.state) { setFilter((p?.state as Filter) ?? tr.filter, String(p?.text ?? tr.search)); return { shown: tr.view.length }; } const s = q<HTMLInputElement>(main(), '[data-t="search"]'); s.focus(); s.select(); return null; },
    },
    {
      id: 'translate-pretranslate', label: 'Pretranslate', enabled: () => on() && !busy, why: () => busy || why(), mutates: true, params: { memory: { type: 'boolean' }, machine: { type: 'boolean' } },
      run: async (p) => { const got = await work('Pretranslate', () => tr.pretranslate(p?.memory !== false, p?.machine !== false)); return got; },
    },
    {
      id: 'translate-check', label: 'Check translation', enabled: () => on() && !busy, why: () => busy || why(),      run: async () => { const got = await work('Check translation', () => tr.check()); if (got) { checked = need().id; show('translate-checks'); paintIssues(); } return { problems: got }; },
    },
    { id: 'translate-stop', label: 'Stop', enabled: () => !!tr?.progress, run: () => tr.stop() },
    { id: 'translate-next-problem', label: 'Next problem', keys: ['Alt+Shift+P'], enabled: () => !!tr?.issues.length, why: () => 'No problems found.', run: () => { const at = tr.issues.findIndex((i) => tr.indexOf(i.id) > tr.cur); goId(tr.issues[Math.max(0, at)].id); return here(); } },
    {
      id: 'translate-build', label: 'Build translated copy', enabled: () => on() && !busy, why: () => busy || why(),      run: async () => { show('translate-files'); return work('Build translated copy', () => tr.build()); },
    },
    { id: 'translate-open-copy', label: 'Open the translated copy', enabled: () => !!tr?.built, why: () => 'Build the translated copy first', risky: true, run: () => { if (tr.built) host.open(tr.built.id); } },
    { id: 'translate-save-copy', label: 'Save the translated copy…', enabled: () => !!tr?.built, why: () => 'Build the translated copy first', risky: true, run: () => { const b = tr.built; return b ? host.ctx.deliver(() => fetchBlob(pdfApi.fileUrl(b.id)),b.name || `${stem()}-${need().tgt}.pdf`) : null; } },
    { id: 'translate-export-xliff', label: 'Export XLIFF…', enabled: on, why, words: ['bilingual file'], run: async () => { const p = need(); await tr.flush(); await host.ctx.deliver(() => api.exportXliff(p.id), `${stem()}-${p.src}-${p.tgt}.xlf`); } },
    { id: 'translate-import-xliff', label: 'Import XLIFF…', enabled: on, why, words: ['bilingual file'], mutates: true, run: async () => { const p = need(), f = await pickFile('.xlf,.xliff,.xml'); if (f) await work('Import', async () => { await tr.fresh(); const left = await api.importXliff(p.id, f); await tr.load(); if (left) toast(tf('Imported {0}. Segments left out: {1}', f.name, String(left)), 'info', 9000); else toast(`Imported ${f.name}`); }); } },
    { id: 'translate-export-tmx', label: 'Export memory (TMX)…', enabled: on, why, words: ['translation memory'], run: async () => { const p = need(); await tr.flush(); await host.ctx.deliver(() => api.exportTmx(p.src, p.tgt), `memory-${p.src}-${p.tgt}.tmx`); } },
    { id: 'translate-import-tmx', label: 'Import memory (TMX)…', enabled: on, why, words: ['translation memory'], mutates: true, run: async () => { const p = need(), f = await pickFile('.tmx,.xml'); if (f) await work('Import', async () => { await api.importTmx(f, p.src, p.tgt); await tr.suggest(); toast(`Imported ${f.name}`); }); } },
    { id: 'translate-terms', label: 'Terms', enabled: on, why, words: ['glossary', 'term base'], run: () => { q<HTMLElement>(show('translate-terms'), 'input').focus(); return { terms: tr.terms }; } },
    {
      id: 'translate-add-term', label: 'Add term…', keys: ['Alt+Shift+A'], enabled: on, why, mutates: true, params: { source: { type: 'string' }, target: { type: 'string' }, note: { type: 'string' }, forbidden: { type: 'boolean', description: 'true for a translation that must not be used' } },
      run: async (p) => {
        if (p?.source && p.target) return tr.saveTerm({ source: String(p.source), target: String(p.target), note: String(p.note ?? ''), status: p.forbidden ? 'forbidden' : 'preferred' });
        const picked = selectedIn('[data-t="source"]'), b = box(), t = b.value.slice(b.selectionStart, b.selectionEnd);
        askTerm ??= new TermDialog(tr);
        askTerm.show({ source: picked, target: t });
        return null;
      },
    },
    { id: 'translate-export-terms', label: 'Export terms (TBX)…', enabled: on, why, run: async () => { const p = need(); await host.ctx.deliver(() => api.exportTerms(p.src, p.tgt), `terms-${p.src}-${p.tgt}.tbx`); } },
    { id: 'translate-import-terms', label: 'Import terms (TBX or CSV)…', enabled: on, why, mutates: true, run: async () => { const p = need(), f = await pickFile('.tbx,.csv,.xml'); if (f) await work('Import', async () => { await api.importTerms(f, p.src, p.tgt); await tr.loadTerms(); toast(`Imported ${f.name}`); }); } },
    { id: 'translate-models', label: 'Translation models', enabled: () => !!host.doc(), words: ['install model', 'download'], run: async () => { show('translate-models'); return { models: await tr.loadModels() }; } },
    { id: 'translate-install-model', label: 'Install a translation model', enabled: () => !!host.doc(), risky: true, params: { id: { type: 'string', required: true, description: 'model id, from translate-models' } }, run: async (p) => { show('translate-models'); if (p?.id) await tr.install(String(p.id)); return { models: tr.models }; } },
    { id: 'translate-remove-model', label: 'Remove a translation model', enabled: () => !!host.doc(), risky: true, params: { id: { type: 'string', required: true, description: 'model id, from translate-models' } }, run: async (p) => { show('translate-models'); if (p?.id) await tr.removeModel(String(p.id)); return { models: tr.models }; } },
    { id: 'translate-delete-term', label: 'Delete term', enabled: on, why, mutates: true, risky: true, params: { id: { type: 'string', required: true, description: 'term id, from translate-terms' } }, run: async (p) => { show('translate-terms'); if (p?.id) await tr.deleteTerm(String(p.id)); } },
    {
      id: 'translate-delete', label: 'Delete translation', enabled: () => on() && !busy, why: () => busy || why(), mutates: true, risky: true,      run: async (p) => { const x = need(); if (p === undefined && !(await confirmAction('Delete translation', pairName(x), 'Delete', true))) return null; await tr.removeProject(); return { deleted: x.id }; },
    },
  ];
  for (const c of all) {
    const go = c.run;
    c.group = 'Translate';
    c.words = [...(c.words ?? []), 'translate', 'translation'];
    c.run = (p) => (p === undefined ? attempt(() => go()) : go(p));
    run.set(c.id, c);
  }
  return all;
}

function attemptConfirm(): void { tr.confirm(); box().focus({ preventScroll: true }); caretEnd(); }
function caretEnd(): void { const b = box(); if (active()) b.focus({ preventScroll: true }); b.setSelectionRange(b.value.length, b.value.length); }
let turn = { id: '', n: 0 };
function termTurn(): number { const id = tr.current?.id ?? ''; if (turn.id !== id) turn = { id, n: 0 }; return turn.n++; }
function selectedIn(sel: string): string { const s = getSelection(); return s && s.anchorNode && q(main(), sel).contains(s.anchorNode) ? s.toString().trim() : ''; }
function setFilter(f: Filter, text: string): void {
  q<HTMLSelectElement>(main(), '[data-t="filter"]').value = f;
  const s = q<HTMLInputElement>(main(), '[data-t="search"]');
  if (s.value !== text) s.value = text;
  tr.setFilter(f, text);
  q(main(), '[data-t="list"]').scrollTop = 0;
  const at = tr.view.indexOf(tr.cur);
  if (at >= 0) list.ensure(at);
}

function wire(root: HTMLElement): void {
  root.addEventListener('click', (e) => {
    const c = (e.target as HTMLElement).closest<HTMLButtonElement>('[data-cmd]'), cmd = c && run.get(c.dataset.cmd ?? '');
    if (cmd) attempt(() => cmd.run());
  });
}

function mountMain(root: HTMLElement, h: ToolHost): void {
  roots.translate = root;
  host = h;
  tr = new Translation(h, changed);
  mark = new PageLayers('translate', paintPage);
  const lister = q(root, '[data-t="list"]');
  list = new WindowedList(lister, q(root, '.fs-tr-tall'), ROW, makeRow, paintRow);
  wire(root);
  lister.addEventListener('click', (e) => { const n = (e.target as HTMLElement).closest<HTMLElement>('.fs-tr-row'); if (!n) return; tr.select(Number(n.dataset.i)); box().focus({ preventScroll: true }); });
  lister.addEventListener('keydown', (e) => {
    const page = Math.max(1, Math.floor(lister.clientHeight / ROW) - 1), at = tr.view.indexOf(tr.cur), last = tr.view.length - 1;
    const to = e.altKey || e.ctrlKey || e.metaKey ? -1 : e.key === 'ArrowDown' ? at + 1 : e.key === 'ArrowUp' ? at - 1 : e.key === 'PageDown' ? at + page : e.key === 'PageUp' ? at - page : e.key === 'Home' ? 0 : e.key === 'End' ? last : -2;
    if (e.key === 'Enter' && !e.ctrlKey && !e.metaKey) { e.preventDefault(); e.stopPropagation(); box().focus(); return; }
    if (e.altKey || e.ctrlKey || e.metaKey || to === -2) return;
    e.preventDefault();
    e.stopPropagation();
    if (last >= 0) tr.select(tr.view[Math.max(0, Math.min(last, to))]);
  });
  box().addEventListener('input', () => tr.type(box().value));
  box().addEventListener('blur', () => void tr.flush());
  root.addEventListener('keydown', (e) => {
    const m = /^Alt\+([2-5])$/.exec(comboOf(e));
    if (m) { e.preventDefault(); e.stopPropagation(); if (tr.suggestions[Number(m[1]) - 1]) attempt(() => { tr.use(Number(m[1])); caretEnd(); }); }
  });
  q(root, '[data-t="source"]').addEventListener('mousedown', (e) => { if ((e.target as HTMLElement).closest('[data-insert]')) e.preventDefault(); });
  q(root, '[data-t="source"]').addEventListener('click', (e) => { const b = (e.target as HTMLElement).closest<HTMLElement>('[data-insert]'); if (b) attempt(() => insertText(b.dataset.insert ?? '')); });
  q(root, '[data-t="sugs"]').addEventListener('click', (e) => { const b = (e.target as HTMLElement).closest<HTMLElement>('.fs-tr-sug'); if (b) attempt(() => { tr.use(Number(b.dataset.n)); caretEnd(); }); });
  q(root, '[data-t="state"]').addEventListener('change', (e) => attempt(() => tr.setState((e.target as HTMLSelectElement).value as SegState)));
  q(root, '[data-t="project"]').addEventListener('change', (e) => attempt(() => tr.open((e.target as HTMLSelectElement).value)));
  q(root, '[data-t="filter"]').addEventListener('change', (e) => setFilter((e.target as HTMLSelectElement).value as Filter, tr.search));
  const note = q<HTMLInputElement>(root, '[data-t="note"]');
  note.addEventListener('change', () => attempt(() => tr.setNote(note.value.trim())));
  note.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); box().focus(); } });
  const search = q<HTMLInputElement>(root, '[data-t="search"]');
  let timer = 0;
  search.addEventListener('input', () => { window.clearTimeout(timer); timer = window.setTimeout(() => setFilter(tr.filter, search.value), 120); });
  search.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && search.value) { e.preventDefault(); e.stopPropagation(); setFilter(tr.filter, ''); return; }
    if (e.key === 'ArrowDown' || e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); if (tr.view.length) { if (!tr.view.includes(tr.cur)) tr.select(tr.view[0]); lister.focus(); } }
  });
  h.ctx.viewer.host.addEventListener('click', async (e) => {
    if (!active() || getSelection()?.toString()) return;
    const v = h.ctx.viewer, pv = v.pageAtClient(e.clientX, e.clientY);
    if (!pv) return;
    const p = v.toPage(pv, e.clientX, e.clientY);
    await find(pv.index + 1);
    const hit = tr.onPage(pv.index + 1).find((s) => rectsOf(s).some((r) => p.x >= r.x - 2 && p.x <= r.x + r.w + 2 && p.y >= r.y - 2 && p.y <= r.y + r.h + 2));
    if (hit) goId(hit.id);
  });
  onLanguage(() => { words.clear(); list.refresh(); paintProject(); paintModels(); });
}

registerTool({
  id: 'translate', tab: 'translate', title: 'Segments',
  section: () => `<div class="fs-tr-start"><strong>Translate</strong><p class="fs-note">Every sentence becomes a segment. You translate beside the page, with help from a memory, your terms and a model on this computer. The original stays as it is.</p>${btn('translate-new', 'New translation', 'plus', ' fs-btn-primary')}</div>
<div class="fs-tr-work">
<div class="fs-tr-top"><select data-t="project" aria-label="Translation"></select>${tool('translate-new', 'New translation', 'plus')}${tool('translate-delete', 'Delete translation', 'delete')}</div>
<div class="fs-tr-count"><span data-t="done"></span><span class="fs-tr-busy"><span data-t="busy" role="status"></span><button class="fs-tr-stop" type="button" data-cmd="translate-stop">Stop</button></span></div><div class="fs-tr-bar is-on"><i></i></div>
<div class="fs-tr-find"><label class="fs-search">${icon('search', 14)}<input type="search" data-t="search" placeholder="Search segments" aria-label="Search segments" spellcheck="false"></label><select data-t="filter" aria-label="State">${FILTERS.map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}</select></div>
<div class="fs-tr-list" data-t="list" role="listbox" aria-label="Segments" tabindex="0"><div class="fs-tr-tall" role="presentation"></div></div><p class="fs-note fs-tr-nothing" data-t="nothing" hidden>No segments match.</p>
<div class="fs-tr-edit">
<div class="fs-tr-head"><span data-t="where"></span><span class="fs-tr-problem" data-t="problem"></span><span class="fs-tr-from" data-t="from"></span>${tool('translate-previous', 'Previous segment', 'chevronUp')}${tool('translate-next', 'Next segment', 'chevronDown')}${tool('translate-lock', 'Lock segment', 'lock')}</div>
<div class="fs-tr-source" data-t="source" dir="auto" data-no-i18n></div>
<textarea class="fs-input fs-tr-target" data-t="target" dir="auto" aria-label="Translation" spellcheck="true"></textarea>
<div class="fs-tr-acts"><button class="fs-btn fs-btn-sm fs-btn-primary" type="button" data-cmd="translate-confirm" data-label="Confirm and go on" title="Confirm and go on">${icon('check', 14)}Confirm</button><select data-t="state" aria-label="State">${STATES.map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}</select>${tool('translate-copy-source', 'Copy source', 'duplicate')}${tool('translate-insert-term', 'Insert term', 'pageInsert')}${tool('translate-add-term', 'Add term', 'plus')}</div>
<div class="fs-tr-sugbox"><div class="fs-tr-sugs" data-t="sugs" role="group" aria-label="Suggestions"></div><p class="fs-note" data-t="nosugs">No suggestions for this segment.</p></div>
<input class="fs-input" type="text" data-t="note" placeholder="Note on this segment" aria-label="Note on this segment" dir="auto">
</div></div>`,
  mount: mountMain,
  enter: () => void tr.openDoc(),
  sync: (_root, h) => { if ((h.doc()?.key ?? '') !== tr.docKey) { if (active() || !h.doc()) void tr.openDoc(); } syncButtons(); },
  page: (pv) => mark?.mount(pv),
  text: (pv: PageView) => { if (active() && tr.project) void find(pv.index + 1); },
  commands: (h) => { host = h; return commands(); },
});

registerTool({
  id: 'translate-checks', tab: 'translate', title: 'Checks',
  section: () => `<div class="fs-pdfwb-btns">${btn('translate-check', 'Check translation', 'find', ' fs-btn-primary')}${btn('translate-next-problem', 'Next problem', 'chevronDown')}</div>
<div class="fs-pdfwb-subhead">Problems <span class="fs-badge is-count" data-t="count">0</span></div><div class="fs-tr-side-list" data-t="issues" tabindex="0" role="group" aria-label="Problems"><p class="fs-note" data-t="none">Not checked yet.</p><div class="fs-tr-tall" role="presentation"></div></div>`,
  mount: (root) => {
    roots['translate-checks'] = root;
    wire(root);
    const at = q(root, '[data-t="issues"]');
    sideList = new WindowedList(at, q(root, '.fs-tr-tall'), SIDE_ROW, sideRow, (n, i) => {
      const x: Issue | undefined = tr.issues[i];
      if (!x) return;
      const s = tr.segs[tr.indexOf(x.id)];
      n.dataset.id = x.id;
      setText(q(n, '.fs-row-title'), RULES[x.rule] ?? x.message);
      setText(q(n, '.fs-row-sub'), s ? `${tr.indexOf(x.id) + 1} · ${s.target || s.source}` : x.message);
    });
    at.addEventListener('click', (e) => { const id = (e.target as HTMLElement).closest<HTMLElement>('[data-id]')?.dataset.id; if (id) attempt(() => { goId(id); show('translate'); box().focus({ preventScroll: true }); requestAnimationFrame(() => list.ensure(tr.view.indexOf(tr.cur))); }); });
  },
});

registerTool({
  id: 'translate-terms', tab: 'translate', title: 'Terms',
  section: () => `<label class="fs-search">${icon('search', 14)}<input type="search" placeholder="Search terms" aria-label="Search terms" spellcheck="false"></label><div class="fs-pdfwb-btns">${btn('translate-add-term', 'Add term', 'plus', ' fs-btn-primary')}${btn('translate-import-terms', 'Import', 'upload')}${btn('translate-export-terms', 'Export', 'download')}</div>
<div class="fs-pdfwb-subhead">Terms <span class="fs-badge is-count" data-t="count">0</span></div><div class="fs-list" data-t="terms"></div><p class="fs-note" data-t="none">No terms here. A term is marked in the source and checked in the translation.</p>`,
  mount: (root) => {
    roots['translate-terms'] = root;
    wire(root);
    q<HTMLInputElement>(root, 'input').addEventListener('input', (e) => { termQuery = (e.target as HTMLInputElement).value; paintTerms(); });
    q(root, '[data-t="terms"]').addEventListener('click', (e) => {
      const t = e.target as HTMLElement, key = t.closest<HTMLElement>('[data-key]')?.dataset.key, x = tr.terms.find((y) => (y.id || `${y.source}|${y.target}`) === key);
      if (!x) return;
      if (t.closest('[data-t="drop"]')) attempt(async () => { if (await confirmAction('Delete term', `${x.source} → ${x.target}`, 'Delete', true)) await tr.deleteTerm(x.id); });
      else if (t.closest('[data-t="edit"]')) { askTerm ??= new TermDialog(tr); askTerm.show(x); }
    });
  },
});

registerTool({
  id: 'translate-files', tab: 'translate', title: 'Copy and files',
  section: () => `<p class="fs-note">Makes a new PDF with the translations in place of the text. The original stays as it is.</p><div class="fs-pdfwb-btns">${btn('translate-build', 'Build translated copy', 'pdf', ' fs-btn-primary')}</div>
<div class="fs-tr-copy is-off" data-t="copy"><strong data-t="copyname" data-no-i18n></strong><p class="fs-note" data-t="fit"></p><div class="fs-pdfwb-btns">${btn('translate-open-copy', 'Open', 'folderOpen')}${btn('translate-save-copy', 'Save As', 'save')}</div></div><div class="fs-list fs-tr-unfit" data-t="unfit"></div>
<div class="fs-pdfwb-subhead">XLIFF</div><p class="fs-note">All segments with their translations, for another translation program.</p><div class="fs-pdfwb-btns">${btn('translate-export-xliff', 'Export', 'download')}${btn('translate-import-xliff', 'Import', 'upload')}</div>
<div class="fs-pdfwb-subhead">TMX</div><p class="fs-note">The memory: what was translated before, in these two languages.</p><div class="fs-pdfwb-btns">${btn('translate-export-tmx', 'Export', 'download')}${btn('translate-import-tmx', 'Import', 'upload')}</div>`,
  mount: (root) => {
    roots['translate-files'] = root;
    wire(root);
    q(root, '[data-t="unfit"]').addEventListener('click', (e) => { const id = (e.target as HTMLElement).closest<HTMLElement>('[data-id]')?.dataset.id; if (id) attempt(() => { goId(id); show('translate'); }); });
  },
});

registerTool({
  id: 'translate-models', tab: 'translate', title: 'Models',
  section: () => `<p class="fs-note">A model runs on this computer. Your text is not sent anywhere; only the model itself is downloaded.</p><div class="fs-list" data-t="models"></div>`,
  mount: (root) => {
    roots['translate-models'] = root;
    q(root, '[data-t="models"]').addEventListener('click', (e) => {
      const t = e.target as HTMLElement, m = tr.models.find((x) => x.id === t.closest<HTMLElement>('[data-key]')?.dataset.key);
      if (!m || !t.closest('[data-t="model"]')) return;
      attempt(async () => { if (tr.progress?.about === m.id) await tr.stop(); else if (!m.installed) await tr.install(m.id); else if (await confirmAction('Remove a translation model',m.title, 'Remove', true)) await tr.removeModel(m.id); });
    });
  },
});
