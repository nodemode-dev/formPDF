import { api } from '../io/api';
import { events, type EngineEvent } from '../io/events';
import { keyHeaders } from '../io/window-key';
import { fetchBlob, type Rect } from '../pdf/api';
import { t, tf } from '../ui/i18n';

export type SegState = 'new' | 'draft' | 'translated' | 'reviewed' | 'approved';
export type Origin = 'machine' | 'memory' | 'person' | 'import';
export interface Segment { id: string; source: string; target: string; state: SegState; origin: Origin | ''; score: number | null; note: string; locked: boolean; page: number; rects: Rect[] }
export type SegmentPatch = Partial<Pick<Segment, 'target' | 'state' | 'origin' | 'score' | 'note' | 'locked'>>;
export interface Project { id: string; doc: string; name: string; src: string; tgt: string; model: string; total: number; built: Built | null }
export interface Language { code: string; name: string }
export interface Model { id: string; title: string; summary: string; licence: string; size: number; pairs: Array<[string, string]>; languages: string[]; recommended: boolean; installed: boolean }
export interface Issue { id: string; rule: string; message: string }
export interface Suggestion { target: string; source: string; origin: 'machine' | 'memory'; score: number | null }
export interface Term { id: string; source: string; target: string; note: string; status: 'preferred' | 'allowed' | 'forbidden'; also: string[]; more: Raw }
/** One row under the copy: a place where the text did not fit, or, with `said`, something else to know about the copy. */
export interface Unfit { id: string; page: number; text: string; said?: boolean }
export interface Built { id: string; name: string; misses: number; unfit: Unfit[] }
export interface Progress { job: string; kind: string; about: string; done: number; total: number }

type Raw = Record<string, unknown>;
const ROOT = '/api/translate';
const enc = encodeURIComponent;
const str = (v: unknown): string => (typeof v === 'string' ? v : typeof v === 'number' ? String(v) : '');
const num = (v: unknown): number => (typeof v === 'number' && Number.isFinite(v) ? v : 0);
const score = (v: unknown): number | null => (typeof v === 'number' ? v : null);
const list = (v: unknown, key: string): Raw[] => (Array.isArray(v) ? v : Array.isArray((v as Raw | null)?.[key]) ? (v as Raw)[key] : []) as Raw[];
const query = (o: Record<string, string | number | undefined>): string => Object.entries(o).filter(([, v]) => v !== undefined && v !== '').map(([k, v]) => `${k}=${enc(String(v))}`).join('&');

const rect = (r: unknown): Rect => (Array.isArray(r) ? { x: num(r[0]), y: num(r[1]), w: num(r[2]), h: num(r[3]) } : { x: num((r as Raw)?.x), y: num((r as Raw)?.y), w: num((r as Raw)?.w), h: num((r as Raw)?.h) });
const segment = (r: Raw): Segment => ({
  id: str(r.id), source: str(r.source), target: str(r.target), state: (str(r.state) || 'new') as SegState, origin: str(r.origin) as Origin | '',
  score: score(r.score), note: str(r.note), locked: r.locked === true, page: num(r.page) || 1, rects: Array.isArray(r.rects) ? r.rects.map(rect) : [],
});
const strings = (v: unknown): string[] => (Array.isArray(v) ? v.map(str).filter(Boolean) : []);
const said = (r: Raw): Unfit[] => {
  const left = strings(r.untranslated), row = (text: string, page = 0, id = ''): Unfit => ({ id, page, text, said: true });
  return [
    ...(left.length ? [row(tf('Not translated: {0}', String(left.length)), 0, left[0])] : []),
    ...list(r, 'kept').map((k) => row(tf('Put at the end of its sentence: {0}', str(k.text)), num(k.page), strings(k.segments)[0] ?? '')),
    ...(num(r.signaturesLeftOut) ? [row(tf('Signatures left out: {0}', String(r.signaturesLeftOut)))] : []),
    ...(str(r.missing) ? [row(tf('No font here draws: {0}', str(r.missing)))] : []),
    ...list(r, 'notes').map((n) => row(t(str(n.text)), num(n.page))),
  ];
};
const project = (raw: Raw): Project => {
  const r = (raw.project ?? raw) as Raw, b = r.built as Raw | null | undefined;
  return {
    id: str(r.id), doc: str(r.doc), name: str(r.name), src: str(r.src), tgt: str(r.tgt), model: str(r.model), total: num((r.counts as Raw | undefined)?.total),
    built: b?.doc ? { id: str(b.doc), name: str(b.name), misses: num(b.misfits), unfit: said(b) } : null,
  };
};
const term = (r: Raw): Term => ({
  id: str(r.id), source: str(r.source), target: str(r.target), note: str(r.note), status: (str(r.status) || 'preferred') as Term['status'], also: strings(r.source_forms),
  more: { case: r.case, forms: r.forms, source_forms: r.source_forms, definition: r.definition, subject: r.subject },
});
const model = (r: Raw): Model => ({
  id: str(r.id), title: str(r.title ?? r.name) || str(r.id), summary: str(r.summary), licence: str(r.licence ?? r.license), size: num(r.size),
  pairs: (Array.isArray(r.pairs) ? r.pairs : []) as Array<[string, string]>, languages: (Array.isArray(r.languages) ? r.languages : []) as string[], recommended: r.recommended === true, installed: r.installed === true,
});

/** The engine said no, so sending the same thing again would not help. */
export class Refused extends Error {}

async function send<T>(method: string, url: string, body?: unknown): Promise<T> {
  const form = body instanceof FormData;
  const res = await fetch(url, { method, headers: { ...(form || body === undefined ? {} : { 'Content-Type': 'application/json' }), ...keyHeaders() }, body: form ? body : body === undefined ? undefined : JSON.stringify(body) });
  if (!res.ok) {
    const got = await res.json().catch(() => ({})) as { detail?: unknown };
    const why = typeof got.detail === 'string' ? got.detail : res.statusText || String(res.status);
    throw res.status >= 400 && res.status < 500 ? new Refused(why) : new Error(why);
  }
  return await res.json().catch(() => ({})) as T;
}

function file(f: File): FormData {
  const fd = new FormData();
  fd.append('file', f, f.name);
  return fd;
}

const waiting = new Map<string, { done: (v: Raw) => void; fail: (e: Error) => void }>();
const ended = new Map<string, EngineEvent>();
let progress: (p: Progress) => void = () => undefined;
export const onProgress = (fn: (p: Progress) => void): void => { progress = fn; };

function heard(e: EngineEvent): void {
  const job = str(e.job);
  if (e.state === 'running') { progress({ job, kind: str(e.kind), about: str(e.model ?? e.project), done: num(e.done), total: num(e.total) }); return; }
  const w = waiting.get(job);
  if (!w) { ended.set(job, e); if (ended.size > 32) ended.delete(ended.keys().next().value as string); return; }
  waiting.delete(job);
  if (e.state === 'failed') w.fail(new Error(str(e.text))); else w.done((e.result ?? {}) as Raw);
}
events.on('translate.job', heard);
/** After a lost connection an end may have gone by unheard, so the jobs still waited for are asked about. */
events.on('resync', () => { for (const [id, w] of waiting) void api.get<Raw>(`${ROOT}/jobs/${enc(id)}`).then((j) => heard({ ...j, type: 'translate.job' }), (err: Error) => { waiting.delete(id); w.fail(err); }); });

/** Long work answers at once with a job, and its end comes as an event, which can be here before the answer. */
async function long(p: Promise<Raw>): Promise<Raw> {
  const res = await p, job = str(res.job);
  if (!job) return res;
  return new Promise((done, fail) => {
    waiting.set(job, { done, fail });
    const had = res.state && res.state !== 'running' ? { ...res, type: 'translate.job' } as EngineEvent : ended.get(job);
    if (had) { ended.delete(job); heard(had); }
  });
}

const at = (id: string): string => `${ROOT}/projects/${enc(id)}`;

export const translateApi = {
  ready: async (): Promise<boolean> => ((await api.get<{ machine?: { ready?: boolean } }>(`${ROOT}/status`)).machine?.ready ?? false),
  languages: async (): Promise<Language[]> => list(await api.get(`${ROOT}/languages`), 'languages').map((r) => ({ code: str(r.id ?? r.code), name: str(r.name) })),
  models: async (): Promise<Model[]> => list(await api.get(`${ROOT}/models`), 'models').map(model),
  install: (id: string) => long(send<Raw>('POST', `${ROOT}/models/${enc(id)}/install`, {})),
  stop: (job: string) => send<Raw>('DELETE', `${ROOT}/jobs/${enc(job)}`),
  removeModel: (id: string) => send<Raw>('DELETE', `${ROOT}/models/${enc(id)}`),
  projects: async (doc: string): Promise<Project[]> => list(await api.get(`${ROOT}/projects?${query({ doc })}`), 'projects').map(project),
  create: async (body: { doc: string; src: string; tgt: string; model: string }): Promise<Project> => project(await long(send<Raw>('POST', `${ROOT}/projects`, body))),
  removeProject: (id: string) => send<Raw>('DELETE', at(id)),
  segments: async (id: string, from: number, count: number): Promise<{ total: number; segments: Segment[] }> => {
    const got = await api.get<Raw>(`${at(id)}/segments?${query({ from, count })}`), segs = list(got, 'segments').map(segment);
    return { total: num(got.total) || from + segs.length, segments: segs };
  },
  /** The segment as saved, then the others that took the same translation because they say the same. */
  patch: async (id: string, sid: string, body: SegmentPatch): Promise<Segment[]> => {
    const got = await send<Raw>('PATCH', `${at(id)}/segments/${enc(sid)}`, body);
    return [got, ...list(got, 'also')].filter((r) => typeof r.source === 'string').map(segment);
  },
  pretranslate: async (id: string, body: { memory: boolean; machine: boolean }): Promise<{ why: string }> => ({ why: str((await long(send<Raw>('POST', `${at(id)}/pretranslate`, body))).why) }),
  check: async (id: string): Promise<Issue[]> => list(await long(send<Raw>('POST', `${at(id)}/check`, {})), 'issues').map((r) => ({ id: str(r.id), rule: str(r.rule), message: str(r.message) })),
  build: async (id: string): Promise<Built> => {
    const r = await long(send<Raw>('POST', `${at(id)}/build`, {}));
    const unfit = list(r, 'misfits').map((u) => ({ id: str(Array.isArray(u.segments) ? u.segments[0] : u.id), page: num(u.page), text: str(u.text) }));
    return { id: str(r.id), name: str(r.name), misses: unfit.length, unfit: [...said(r), ...unfit] };
  },
  lookup: async (src: string, tgt: string, text: string, before: string, after: string): Promise<Suggestion[]> => list(await api.get(`${ROOT}/memory/lookup?${query({ src, tgt, text })}&before=${enc(before)}&after=${enc(after)}`), 'matches')
    .map((r) => ({ target: str(r.target), source: str(r.source), origin: 'memory' as const, score: score(r.score) })),
  suggest: async (id: string, sid: string): Promise<Suggestion[]> => list(await send('POST', `${at(id)}/segments/${enc(sid)}/suggest`, {}), 'suggestions')
    .map((r) => ({ target: str(r.target), source: '', origin: r.origin === 'memory' ? 'memory' as const : 'machine' as const, score: score(r.score) })),
  terms: async (src: string, tgt: string): Promise<Term[]> => list(await api.get(`${ROOT}/terms?${query({ src, tgt })}`), 'terms').map(term),
  saveTerm: async (src: string, tgt: string, { id, source, target, note, status, more }: Partial<Term>): Promise<Term> => term(await send<Raw>('POST', `${ROOT}/terms`, { ...more, id, source, target, note, status, src, tgt })),
  deleteTerm: (id: string) => send<Raw>('DELETE', `${ROOT}/terms/${enc(id)}`),
  importTerms: (f: File, src: string, tgt: string) => send<Raw>('POST', `${ROOT}/terms/import?${query({ src, tgt })}`, file(f)),
  exportTerms: (src: string, tgt: string) => fetchBlob(`${ROOT}/terms/export?${query({ src, tgt })}`),
  exportXliff: (id: string) => fetchBlob(`${at(id)}/xliff`),
  importXliff: async (id: string, f: File): Promise<number> => list(await send<Raw>('POST', `${at(id)}/xliff`, file(f)), 'skipped').length,
  exportTmx: (src: string, tgt: string) => fetchBlob(`${ROOT}/memory/tmx?${query({ src, tgt })}`),
  importTmx: (f: File, src: string, tgt: string) => send<Raw>('POST', `${ROOT}/memory/tmx?${query({ src, tgt })}`, file(f)),
};
