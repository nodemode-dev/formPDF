import type { ToolHost } from '../pdf/tools';
import { toast } from '../ui/toast';
import { language } from '../ui/i18n';
import { onProgress, translateApi as api, type Built, type Issue, type Language, type Model, type Progress, type Project, type Segment, type SegState, type SegmentPatch, type Suggestion, type Term, Refused } from './api';

export type What = 'project' | 'list' | 'rows' | 'current' | 'suggestions' | 'issues' | 'terms' | 'models' | 'progress' | 'built';
export type Filter = 'all' | 'todo' | 'draft' | 'done' | 'issues' | 'notes' | 'locked';
export interface TermHit { start: number; end: number; terms: Term[] }

const CHUNK = 500;
const LAST = 'fs-translate-last';
const NO_SPACES = /^(ja|zh|th)\b/;
const DONE = new Set<SegState>(['translated', 'reviewed', 'approved']);
const message = (err: unknown): string => (err instanceof Error ? err.message : String(err));

let names: Intl.DisplayNames | null = null, namesFor = '';
export function languageName(code: string, fallback = code): string {
  if (namesFor !== language()) { namesFor = language(); try { names = new Intl.DisplayNames([namesFor], { type: 'language' }); } catch { names = null; } }
  try { const n = names?.of(code); return n && n !== code ? n[0].toLocaleUpperCase(namesFor) + n.slice(1) : fallback; } catch { return fallback; }
}
export const pairName = (p: Project): string => `${languageName(p.src)} → ${languageName(p.tgt)}`;
export const fits = (m: Model, src: string, tgt: string): boolean => (m.pairs.length ? m.pairs.some(([a, b]) => (a === src || src === 'auto') && b === tgt) : !m.languages.length || ((m.languages.includes(src) || src === 'auto') && m.languages.includes(tgt)));

export class Translation {
  projects: Project[] = [];
  project: Project | null = null;
  segs: Segment[] = [];
  view: number[] = [];
  cur = -1;
  filter: Filter = 'all';
  search = '';
  issues: Issue[] = [];
  suggestions: Suggestion[] = [];
  terms: Term[] = [];
  models: Model[] = [];
  langs: Language[] = [];
  built: Built | null = null;
  progress: Progress | null = null;
  loaded = false;
  loading = false;
  ready = false;
  docKey = '';
  private readonly index = new Map<string, number>();
  private readonly byPage = new Map<number, number[]>();
  private issuesOf = new Map<string, Issue[]>();
  private termIndex = new Map<string, Term[]>();
  private termMax = 0;
  private loadSeq = 0;
  private sugSeq = 0;
  private sugTimer = 0;
  private saveTimer = 0;
  private readonly pending = new Map<string, SegmentPatch>();
  private readonly touched = new Set<string>();
  private queue: Promise<void> = Promise.resolve();

  constructor(readonly host: ToolHost, private readonly changed: (what: What, index?: number) => void) {
    onProgress((p) => { this.progress = p; this.changed('progress'); });
    window.addEventListener('pagehide', () => void this.flush());
  }

  get current(): Segment | null { return this.segs[this.cur] ?? null; }
  indexOf(id: string): number { return this.index.get(id) ?? -1; }
  issuesFor(id: string): Issue[] { return this.issuesOf.get(id) ?? []; }
  onPage(page: number): Segment[] { return (this.byPage.get(page) ?? []).map((i) => this.segs[i]); }
  counts(): { done: number; draft: number; total: number } {
    let done = 0, draft = 0;
    for (const s of this.segs) if (DONE.has(s.state)) done += 1; else if (s.state === 'draft') draft += 1;
    return { done, draft, total: this.segs.length };
  }

  async openDoc(): Promise<void> {
    const d = this.host.doc();
    if ((d?.key ?? '') === this.docKey && (this.loaded || !d)) return;
    await this.flush();
    if ((this.host.doc()?.key ?? '') !== (d?.key ?? '')) return this.openDoc();
    const seq = ++this.loadSeq;
    this.docKey = d?.key ?? '';
    this.loaded = false;
    this.projects = [];
    this.reset(null);
    if (!d) return;
    try {
      const [projects] = await Promise.all([api.projects(d.id), this.loadModels(), this.loadLanguages()]);
      if (seq !== this.loadSeq) return;
      this.projects = projects;
    } catch (err) { if (seq === this.loadSeq) toast(message(err), 'error'); }
    if (seq !== this.loadSeq) return;
    this.loaded = true;
    let last = '';
    try { last = localStorage.getItem(LAST) ?? ''; } catch { last = ''; }
    const pick = this.projects.find((p) => p.id === last) ?? this.projects[0];
    if (pick) await this.open(pick.id); else this.changed('project');
  }

  private reset(p: Project | null): void {
    this.project = p;
    this.segs = [];
    this.view = [];
    this.cur = -1;
    this.index.clear();
    this.byPage.clear();
    this.issues = [];
    this.issuesOf = new Map();
    this.suggestions = [];
    this.terms = [];
    this.indexTerms();
    this.built = p?.built ?? null;
    for (const w of ['project', 'list', 'current', 'suggestions', 'issues', 'terms', 'built'] as const) this.changed(w);
  }

  async loadModels(): Promise<Model[]> {
    try { [this.models, this.ready] = await Promise.all([api.models(), api.ready().catch(() => false)]); } catch (err) { this.models = []; this.ready = false; toast(message(err), 'error'); }
    this.changed('models');
    return this.models;
  }

  async loadLanguages(): Promise<void> {
    if (this.langs.length) return;
    this.langs = await api.languages();
  }

  async open(id: string): Promise<void> {
    const p = this.projects.find((x) => x.id === id);
    if (!p) throw new Error(`no translation ${id}`);
    await this.flush();
    this.reset(p);
    try { localStorage.setItem(LAST, id); } catch { void 0; }
    void this.loadTerms();
    await this.load();
  }

  /** The first rows come at once and the rest follow in the background; a reload keeps the segment you are on. */
  async load(): Promise<void> {
    const p = this.project;
    if (!p) return;
    const seq = ++this.loadSeq, keep = this.current?.id ?? '';
    this.loading = true;
    this.touched.clear();
    const next: Segment[] = [];
    try {
      for (let from = 0, total = 1; from < total; from += CHUNK) {
        const got = await api.segments(p.id, from, CHUNK);
        if (seq !== this.loadSeq) return;
        for (const s of got.segments) next.push(s);
        total = got.total;
        if (!got.segments.length) break;
        if (from === 0 && !this.segs.length) { this.take(next.slice(), total); this.select(0, false); }
      }
      const fresh = this.touched.size ? next.map((s) => (this.touched.has(s.id) ? this.segs[this.indexOf(s.id)] ?? s : s)) : next;
      this.take(fresh, fresh.length);
      const at = keep ? this.indexOf(keep) : this.cur;
      if (at !== this.cur) this.cur = at;
      this.changed('current');
    } catch (err) { if (seq === this.loadSeq) toast(message(err), 'error'); } finally { if (seq === this.loadSeq) { this.loading = false; this.changed('project'); } }
  }

  private take(segs: Segment[], total: number): void {
    this.segs = segs;
    if (this.project) this.project.total = total;
    this.index.clear();
    this.byPage.clear();
    segs.forEach((s, i) => { this.index.set(s.id, i); const l = this.byPage.get(s.page); if (l) l.push(i); else this.byPage.set(s.page, [i]); });
    this.refilter();
    this.changed('project');
  }

  setFilter(filter: Filter, search = this.search): void {
    this.filter = filter;
    this.search = search;
    this.refilter();
  }

  private refilter(): void {
    const q = this.search.trim().toLocaleLowerCase(), f = this.filter, out: number[] = [];
    this.segs.forEach((s, i) => {
      const on = f === 'all' || (f === 'todo' && s.state === 'new') || (f === 'draft' && s.state === 'draft') || (f === 'done' && DONE.has(s.state))
        || (f === 'issues' && this.issuesOf.has(s.id)) || (f === 'notes' && !!s.note) || (f === 'locked' && s.locked);
      if (on && (!q || s.source.toLocaleLowerCase().includes(q) || s.target.toLocaleLowerCase().includes(q))) out.push(i);
    });
    this.view = out;
    this.changed('list');
  }

  select(i: number, look = true): void {
    if (i < 0 || i >= this.segs.length) return;
    const was = this.cur;
    if (was === i) { this.changed('current', look ? 1 : 0); return; }
    if (this.pending.size) void this.flush();
    this.cur = i;
    this.suggestions = [];
    if (was >= 0) this.changed('rows', was);
    this.changed('rows', i);
    this.changed('current', look ? 1 : 0);
    this.changed('suggestions');
    window.clearTimeout(this.sugTimer);
    this.sugTimer = window.setTimeout(() => void this.suggest(), 160);
  }

  step(dir: 1 | -1, open = false): boolean {
    if (!this.view.length) return false;
    let at = this.view.indexOf(this.cur);
    if (at < 0) at = dir > 0 ? this.view.findIndex((i) => i > this.cur) - 1 : this.view.length;
    if (at < -1) at = this.view.length;
    for (let k = at + dir; k >= 0 && k < this.view.length; k += dir) {
      const s = this.segs[this.view[k]];
      if (open && (s.locked || DONE.has(s.state))) continue;
      this.select(this.view[k]);
      return true;
    }
    return false;
  }

  async suggest(): Promise<void> {
    const p = this.project, s = this.current, at = this.cur;
    if (!p || !s) return;
    const seq = ++this.sugSeq;
    const put = (list: Suggestion[], first: boolean): void => {
      if (seq !== this.sugSeq || this.current?.id !== s.id) return;
      const all = first ? [...list, ...this.suggestions] : [...this.suggestions, ...list];
      this.suggestions = all.filter((x, k) => x.target && all.findIndex((y) => y.target === x.target) === k).slice(0, 5);
      this.changed('suggestions');
    };
    await Promise.all([
      api.lookup(p.src, p.tgt, s.source, this.segs[at - 1]?.source ?? '', this.segs[at + 1]?.source ?? '').then((l) => put(l, true)).catch(() => undefined),
      s.locked || !this.hasMachine() ? undefined : api.suggest(p.id, s.id).then((l) => put(l, false)).catch(() => undefined),
    ]);
  }

  hasMachine(): boolean {
    const p = this.project;
    return !!p && p.model !== 'none' && this.ready && this.models.some((m) => m.installed && fits(m, p.src, p.tgt));
  }

  private set(i: number, body: SegmentPatch): void {
    const s = this.segs[i];
    if (!s) return;
    this.touched.add(s.id);
    Object.assign(s, body);
    this.pending.set(s.id, { ...this.pending.get(s.id), ...body });
    this.changed('rows', i);
  }

  type(text: string): void {
    const s = this.current;
    if (!s || s.locked || s.target === text) return;
    const state = text ? 'draft' : 'new', other = s.state !== state;
    this.set(this.cur, { target: text, state, origin: 'person', score: null });
    if (other) { this.changed('project'); this.changed('current', 0); }
    window.clearTimeout(this.saveTimer);
    this.saveTimer = window.setTimeout(() => void this.flush(), 600);
  }

  /** Saves in the order things were typed, one request at a time, and keeps what could not be saved for the next try. */
  flush(): Promise<void> {
    window.clearTimeout(this.saveTimer);
    const p = this.project;
    if (!p || !this.pending.size) return this.queue;
    const todo = [...this.pending];
    this.pending.clear();
    this.queue = this.queue.then(async () => {
      let failed = '';
      await Promise.all(todo.map(async ([sid, body]) => {
        try {
          const all = await api.patch(p.id, sid, body);
          if (this.project?.id !== p.id) return;
          for (const got of all) {
            const i = this.indexOf(got.id), s = this.segs[i];
            if (!s || this.pending.has(got.id)) continue;
            const other = s.target !== got.target, mine = got.state === 'draft' && !other;
            Object.assign(s, { target: got.target, state: got.state, origin: mine ? s.origin : got.origin, score: mine ? s.score : got.score, note: got.note, locked: got.locked });
            this.touched.add(got.id);
            this.changed('rows', i);
            if (other && i === this.cur) this.changed('current', 0);
          }
          if (all.length > 1) this.changed('project');
        } catch (err) { if (this.project?.id === p.id && !(err instanceof Refused)) this.pending.set(sid, { ...body, ...this.pending.get(sid) }); failed = message(err); }
      }));
      if (failed) toast(failed, 'error');
    });
    return this.queue;
  }

  private need(edit = true): Segment {
    const s = this.current;
    if (!s) throw new Error('Choose a segment first');
    if (edit && s.locked) throw new Error('This segment is locked');
    return s;
  }

  write(text: string, by: Partial<Pick<Segment, 'origin' | 'score'>> = {}): void {
    this.need();
    this.set(this.cur, { target: text, state: text ? 'draft' : 'new', origin: by.origin || 'person', score: by.score ?? null });
    this.changed('project');
    this.changed('current', 0);
    void this.flush();
  }

  confirm(): void {
    const s = this.need();
    if (!s.target.trim()) throw new Error('Type a translation first');
    this.set(this.cur, { target: s.target, state: DONE.has(s.state) ? s.state : 'translated' });
    this.changed('project');
    if (!this.step(1, true)) this.changed('current', 0);
    void this.flush();
  }

  setState(state: SegState): void { this.need(); this.set(this.cur, { state }); this.changed('project'); this.changed('current', 0); void this.flush(); }
  setNote(note: string): void { if (this.need(false).note === note) return; this.set(this.cur, { note }); this.changed('current', 0); void this.flush(); }
  toggleLock(): boolean { const s = this.need(false); void this.flush(); this.set(this.cur, { locked: !s.locked }); this.changed('current', 0); void this.flush(); return s.locked; }
  copySource(): void { this.write(this.need().source); }

  use(n: number): Suggestion {
    const s = this.suggestions[n - 1];
    if (!s) throw new Error('There is no suggestion with that number');
    this.write(s.target, { origin: s.origin, score: s.score });
    return s;
  }

  async create(src: string, tgt: string, model: string): Promise<Project> {
    if (!src || !tgt || src === tgt) throw new Error('Choose two different languages');
    const id = await this.host.ctx.flush();
    const d = this.host.doc();
    if (!d) throw new Error('Open a PDF first');
    const p = await api.create({ doc: id ?? d.id, src, tgt, model });
    this.projects = [p, ...this.projects.filter((x) => x.id !== p.id)];
    this.loaded = true;
    await this.open(p.id);
    return p;
  }

  private mustHave(): Project { if (!this.project) throw new Error('Start a translation first'); return this.project; }

  /** Saves what was typed and, when the PDF was edited since, reads it again; what is translated is kept. */
  async fresh(): Promise<void> {
    const p = this.mustHave();
    await this.flush();
    const id = await this.host.ctx.flush() ?? this.host.doc()?.id ?? '';
    if (!id || id === p.doc) return;
    Object.assign(p, await api.create({ doc: id, src: p.src, tgt: p.tgt, model: '' }), { built: p.built });
    if (this.project?.id === p.id) await this.load();
  }

  async pretranslate(memory: boolean, machine: boolean): Promise<Record<string, unknown>> {
    const p = this.mustHave();
    await this.fresh();
    let why = '';
    try { ({ why } = await api.pretranslate(p.id, { memory, machine })); } finally { this.progress = null; this.changed('progress'); if (this.project?.id === p.id) await this.load(); }
    if (why && machine) toast(why, 'error');
    return { ...this.counts(), ...(why ? { why } : {}) };
  }

  async removeProject(): Promise<void> {
    const p = this.mustHave();
    this.pending.clear();
    await this.queue;
    await api.removeProject(p.id);
    this.projects = this.projects.filter((x) => x.id !== p.id);
    if (this.projects[0]) await this.open(this.projects[0].id); else { this.loadSeq += 1; this.reset(null); }
  }

  async check(): Promise<Issue[]> {
    const p = this.mustHave();
    await this.fresh();
    const got = await api.check(p.id);
    if (this.project?.id !== p.id) return got;
    this.issues = got;
    this.issuesOf = new Map();
    for (const i of got) { const l = this.issuesOf.get(i.id); if (l) l.push(i); else this.issuesOf.set(i.id, [i]); }
    if (this.filter === 'issues') this.refilter(); else this.changed('list');
    this.changed('issues');
    this.changed('current', 0);
    return got;
  }

  async build(): Promise<Built> {
    const p = this.mustHave();
    await this.fresh();
    let got: Built;
    try { got = await api.build(p.id); } finally { this.progress = null; this.changed('progress'); }
    if (!got.id) return got;
    p.built = got;
    if (this.project?.id === p.id) { this.built = got; this.changed('built'); }
    return got;
  }

  async loadTerms(): Promise<void> {
    const p = this.project;
    if (!p) return;
    try {
      const got = await api.terms(p.src, p.tgt);
      if (this.project?.id !== p.id) return;
      this.terms = got.sort((a, b) => a.source.localeCompare(b.source));
    } catch (err) { toast(message(err), 'error'); return; }
    this.indexTerms();
    this.changed('terms');
    this.changed('current', 0);
  }

  private indexTerms(): void {
    this.termIndex = new Map();
    this.termMax = 0;
    for (const x of this.terms) for (const word of [x.source, ...x.also]) {
      const k = word.trim().toLocaleLowerCase();
      if (!k) continue;
      const l = this.termIndex.get(k);
      if (l) l.push(x); else this.termIndex.set(k, [x]);
      this.termMax = Math.max(this.termMax, k.length);
    }
  }

  /** Where the source text holds a term, the longest first; whole words, except in languages written without spaces. */
  hits(text: string): TermHit[] {
    if (!this.termIndex.size || !this.project) return [];
    const low = text.toLocaleLowerCase(), free = NO_SPACES.test(this.project.src), out: TermHit[] = [];
    if (low.length !== text.length) return [];
    const word = /[\p{L}\p{N}]/u, edge = (i: number): boolean => free || i <= 0 || i >= low.length || !word.test(low[i - 1]) || !word.test(low[i]);
    for (let i = 0; i < low.length; i += 1) {
      if (!edge(i)) continue;
      for (let n = Math.min(this.termMax, low.length - i); n > 0; n -= 1) {
        if (!edge(i + n)) continue;
        const terms = this.termIndex.get(low.slice(i, i + n));
        if (terms) { out.push({ start: i, end: i + n, terms }); i += n - 1; break; }
      }
    }
    return out;
  }

  async saveTerm(x: Partial<Term>): Promise<Term> {
    const p = this.mustHave();
    if (!x.source?.trim() || !x.target?.trim()) throw new Error('A term needs both words');
    const got = await api.saveTerm(p.src, p.tgt, { ...x, source: x.source.trim(), target: x.target.trim() });
    await this.loadTerms();
    return got;
  }

  async deleteTerm(id: string): Promise<void> { await api.deleteTerm(id); await this.loadTerms(); }

  async install(id: string): Promise<void> {
    try { await api.install(id); } finally { this.progress = null; this.changed('progress'); }
    const got = await this.loadModels();
    if (!got.some((m) => m.id === id && m.installed)) return;
    void this.suggest();
    toast('The model is installed.');
  }

  async stop(): Promise<void> { if (this.progress) await api.stop(this.progress.job); }

  async removeModel(id: string): Promise<void> { await api.removeModel(id); await this.loadModels(); }
}
