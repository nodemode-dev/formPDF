import { api } from '../io/api';
import { androidSave, onAndroid } from '../io/android';
import { signedUrl } from '../io/signed-url';
import { keyHeaders } from '../io/window-key';
import { record } from './recorder';

const rec = <T>(action: string, args: unknown) => (res: T): T => { record(action, args); return res; };

export interface PageSize { w: number; h: number; rotate: number }
export interface OutlineItem { title: string; page: number | null; level: number }
export interface PdfInfo {
  bytes: number; encrypted: boolean; locked: boolean; pages: number; sizes: PageSize[]; outline: OutlineItem[]; fields: number;
  title?: string; author?: string; subject?: string; keywords?: string; creator?: string; producer?: string; created?: string | null; modified?: string | null;
  version?: string; id?: string; name?: string; key?: string; path?: string | null; protected?: boolean; savePath?: string; signed?: boolean;
}
export interface Opened { id: string; name: string; pages: number; info: PdfInfo; key: string; path?: string | null }
export class Conflict extends Error {}
export interface Derived { from?: string; id: string; pages: number;bytes: number; images?: number; before?: number; after?: number }
export interface Identity { id?: string; label?: string; name: string; email: string; org: string; issuer: string; selfSigned: boolean; from: string; to: string; fingerprint: string; der?: string }
export interface SigEntry {
  index: number; field: string; verdict: 'valid' | 'unknown' | 'invalid'; says: string[]; signer?: Identity; time?: string; timestamped?: boolean;
  reason: string; location: string; certified: number; end: number; coversAll: boolean;
}
export interface SigRequestPerson { order: number; name: string; email: string; field: string; state: 'signed' | 'next' | 'waiting'; verdict?: string; signedBy?: string; time?: string }
export interface SigReport { signatures: SigEntry[]; empty: Array<{ field: string; tooltip: string }>; request: { signers: SigRequestPerson[]; message: string; next: SigRequestPerson | null; done: boolean } | null }
export interface ScanDevice { id: string; name: string; kind: 'network' | 'usb'; address?: string }
export interface ScanCaps { device: string; name: string; sources: string[]; dpis: number[]; color: boolean; gray: boolean }
export interface ScanRequest { device?: string; address?: string; source: string; dpi: number; color: boolean; ocr: boolean; into?: string; name?: string }
export interface RecentItem { key: string; id: string; name: string; pages: number; opened: number; path?: string }
export type FieldType = 'text' | 'checkbox' | 'radio' | 'choice' | 'button' | 'signature';
export interface Field { name: string; type: FieldType; page: number; x: number; y: number; w: number; h: number; value: string; readonly: boolean; required: boolean; multiline: boolean; on?: string; options?: string[]; labels?: string[]; maxLen?: number; tooltip?: string; format?: string; scripts?: { calculate?: string; format?: string; keystroke?: string; validate?: string }; calcOrder?: number }
export type NewFieldType = 'text' | 'multiline' | 'checkbox' | 'radio' | 'dropdown' | 'listbox' | 'date' | 'signature';
export interface NewField {
  id: string; type: NewFieldType; page: number; x: number; y: number; w: number; h: number; name: string; tooltip: string; required: boolean; readonly: boolean;
  value: string; checked: boolean; options: string[]; export: string; dateFormat: string; fontSize: number; align: 'left' | 'center' | 'right';
}
export interface StampSpec { label: string; sub?: string; shape: 'box' | 'tag' | 'mark'; mark?: 'check' | 'cross'; name: string }
export interface ReflowRun { text: string; bold: boolean; italic: boolean }
export interface ReflowBlock { kind: 'para' | 'heading' | 'table'; text?: string; size?: number; align?: string; level?: number; list?: boolean; runs?: ReflowRun[]; rows?: string[][] }
export interface ReflowPage { page: number; blocks: ReflowBlock[] }
export interface HiddenItem { key: string; label: string; count: number; note: string }
export type ChangeKind = 'inserted' | 'deleted' | 'changed' | 'page-added' | 'page-removed' | 'picture';
export interface CompareChange { id: number; kind: ChangeKind; page: number | null; other: number | null; at?: number; before: string; after: string; rects: Rect[] }
export interface CompareResult {
  summary: { pages: number; otherPages: number; added: number; removed: number; changed: number; same: number; pictures: number; words: { inserted: number; deleted: number; changed: number } };
  changes: CompareChange[]; truncated: boolean;
}
export interface CreateOptions { page: 'fit' | 'a4' | 'letter'; margin: number; orientation: 'auto' | 'portrait' | 'landscape'; name?: string }
export interface ImageItem { page: number; id: string; w: number; h: number; mime: string; bytes: number; name: string; url: string }
export interface TableItem { page: number; header: string[]; rows: string[][] }
export interface Rect { x: number; y: number; w: number; h: number }
export type Pt = [number, number];
export type AnnotKind = 'highlight' | 'underline' | 'strikeout' | 'squiggly' | 'note' | 'freetext' | 'callout' | 'ink' | 'rect' | 'ellipse' | 'line' | 'arrow' | 'polygon' | 'polyline' | 'cloud' | 'image' | 'reply' | 'stamp';
export type Status = 'none' | 'accepted' | 'rejected' | 'completed' | 'cancelled';
export interface Reply { id: string; text: string }
export interface Target { index: number; nm?: string }
export interface Annot {
  id: string; page: number; kind: AnnotKind; color: string; opacity?: number; width?: number; rot?: number; flatten?: boolean; fill?: string;
  rects?: Rect[]; points?: Pt[]; paths?: Pt[][]; x?: number; y?: number; w?: number; h?: number; text?: string; size?: number; image?: string; quote?: string;
  replies?: Reply[]; status?: Status; target?: Target; stamp?: StampSpec;
}
export interface Area extends Rect { id: string; page: number; white?: boolean; origin?: 'find'; by?: string; match?: string }
export interface RedactEntry { page: number; kind: 'text' | 'picture' | 'shape' | 'comment' | 'link' | 'field' | 'item' | 'page'; text: string; box: Rect | null }
export type Redacted = Derived & { areas?: number; log?: RedactEntry[]; logMore?: number }
export interface PdfComment {
  page: number; index: number; nm: string; kind: string; label: string; text: string; author: string; date: string; color: string; rect: Rect;
  replies: Array<{ text: string; author: string; date: string }>; status: Status; statusBy: string;
}
export interface Band { left?: string; center?: string; right?: string }
export interface HeaderFooter {
  header: Band; footer: Band; size: number; color: string; font: 'sans' | 'serif' | 'mono'; margins: { top: number; bottom: number; left: number; right: number };
  pages?: string; start: number; apply: 'all' | 'odd' | 'even'; bates?: { prefix: string; start: number; digits: number }; date?: string;
}
export interface Margins { l: number; t: number; r: number; b: number }
export type Preset = 'email' | 'phone' | 'card' | 'date';
export interface FindBody { query?: string; regex?: boolean; preset?: Preset; caseSensitive?: boolean; wholeWord?: boolean; pages?: string }
export interface Match { page: number; text: string; before: string; after: string; context: string; rects: Rect[] }
export type OrganizePage = { src: string; page: number; rotate: number } | { blank: true; w?: number; h?: number };
export interface DraftWork {
  annots: Annot[]; areas: Area[]; fields: Record<string, string>;
  forms: { drafts: NewField[]; renames: Array<[string, string]>; deletes: string[] } | null;
  pages: Array<{ src: string; page: number; rotate: number; blank?: boolean; w: number; h: number; base: number; from?: string }> | null;
}
export interface Draft { id: string; name: string; at: number; work: DraftWork }

const base = (id: string): string => `/api/pdf/${encodeURIComponent(id)}`;
const q = (pages?: string): string => (pages && pages.trim() ? `?pages=${encodeURIComponent(pages.trim())}` : '');

async function form<T>(url: string, fd: FormData): Promise<T> {
  const res = await fetch(url, { method: 'POST', body: fd, headers: keyHeaders() });
  if (!res.ok) {
    let detail = res.statusText;
    try { const body = await res.json() as { detail?: string }; if (body.detail) detail = body.detail; } catch { detail = `${res.status} ${res.statusText}`; }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const pdfApi = {
  open(file: File | Blob, name: string): Promise<Opened> {
    const fd = new FormData();
    fd.append('file', file, name);
    return form<Opened>('/api/pdf/open', fd);
  },
  openPath: (path: string) => api.post<Opened>('/api/pdf/open-path', { path }),
  info: (id: string) => api.get<PdfInfo>(`${base(id)}/info`),
  recent: () => api.get<{ items: RecentItem[] }>('/api/pdf/recent'),
  forget: (key: string) => api.post<{ ok: boolean }>('/api/pdf/recent/forget', { key }),
  keepDraft: (id: string, slot: string, work: DraftWork) => api.post<{ name: string }>(`${base(id)}/draft`, { slot, work }),
  findDraft: (id: string, slot: string) => api.post<{ draft: Draft | null }>(`${base(id)}/draft/find`, { slot }),
  dropDraft: (name: string) => api.post<{ ok: boolean }>('/api/pdf/draft/drop', { name }),
  fileUrl: (id: string, download = false) => signedUrl(`${base(id)}/file${download ? '?download=1' : ''}`),
  async act<T>(id: string, name: string, body: Record<string, unknown> = {}): Promise<T> {
    const res = await fetch(`${base(id)}/act/${encodeURIComponent(name)}`, { method: 'POST', headers: { 'Content-Type': 'application/json', ...keyHeaders() }, body: JSON.stringify(body) });
    if (!res.ok) { let d = res.statusText; try { d = ((await res.json()) as { detail?: string }).detail ?? d; } catch { d = `${res.status} ${res.statusText}`; } throw new Error(d); }
    const out = await res.json() as T;
    if (out && typeof out === 'object' && 'id' in out && !('text' in out) && !['run_list', 'edit_structure', 'sign', 'import_xfdf', 'insert_citation', 'insert_bibliography', 'update_citations'].includes(name)) record(name, body);
    return out;
  },
  async actFile(id: string, name: string, body: Record<string, unknown> = {}): Promise<{ blob: Blob; name: string }> {
    const res = await fetch(`${base(id)}/act/${encodeURIComponent(name)}`, { method: 'POST', headers: { 'Content-Type': 'application/json', ...keyHeaders() }, body: JSON.stringify(body) });
    if (!res.ok) { let d = res.statusText; try { d = ((await res.json()) as { detail?: string }).detail ?? d; } catch { d = `${res.status} ${res.statusText}`; } throw new Error(d); }
    const m = /filename="([^"]+)"/.exec(res.headers.get('Content-Disposition') ?? '');
    return { blob: await res.blob(), name: m?.[1] ?? name };
  },
  renderUrl: (id: string, page: number, scale: number) => signedUrl(`${base(id)}/render/${page}?scale=${scale.toFixed(3)}`),
  previewUrl: (id: string, page: number, scale: number) => signedUrl(`${base(id)}/render/${page}?scale=${scale.toFixed(3)}&fmt=jpg`),
  zipUrl: (id: string, scale: number, pages?: string) => `${base(id)}/pages.zip?scale=${scale}${pages && pages.trim() ? `&pages=${encodeURIComponent(pages.trim())}` : ''}`,
  xlsxUrl: (id: string, pages?: string) => `${base(id)}/tables.xlsx${q(pages)}`,
  text: (id: string, pages?: string) => api.get<{ pages: Array<{ page: number; text: string }> }>(`${base(id)}/text${q(pages)}`),
  images: (id: string, pages?: string) => api.get<{ images: ImageItem[] }>(`${base(id)}/images${q(pages)}`).then((r) => ({ ...r, images: r.images.map((i) => ({ ...i, url: signedUrl(i.url) })) })),
  tables: (id: string, pages?: string) => api.get<{ tables: TableItem[] }>(`${base(id)}/tables${q(pages)}`),
  fields: (id: string) => api.get<{ fields: Field[] }>(`${base(id)}/fields`),
  fill: (id: string, values: Record<string, string>, flatten: boolean) => api.post<Derived>(`${base(id)}/fields`, { values, flatten }),
  annotate: (id: string, annotations: Annot[], flatten = false) => api.post<Derived>(`${base(id)}/annotate`, { annotations, flatten }),
  organize: (id: string, pages: OrganizePage[]) => api.post<Derived>(`${base(id)}/organize`, { pages }),
  merge: (ids: string[]) => api.post<Derived>('/api/pdf/merge', { ids }),
  split: (id: string, ranges: string[]) => api.post<{ ids: string[]; parts: Array<{ id: string; range: string; name: string; pages: number }> }>(`${base(id)}/split`, { ranges }),
  protect: (id: string, body: { password: string; owner?: string; permissions: Record<string, boolean> }) => api.post<Derived>(`${base(id)}/protect`, body),
  unlock: (id: string, password: string) => api.post<Derived>(`${base(id)}/unlock`, { password }),
  redact: (id: string, areas: Area[], look: { color?: string; overlay?: string; mode?: 'content' | 'raster' } = {}) => api.post<Redacted>(`${base(id)}/redact`, {
    areas: areas.map(({ origin: _o, by: _b, match: _m, ...a }) => (a.white ? { ...a, color: '#FFFFFF', overlay: '' } : a)), ...look }),
  metadata: (id: string, body: { title?: string; author?: string; subject?: string; keywords?: string; strip?: boolean }) => api.post<Derived>(`${base(id)}/metadata`, body).then(rec('metadata', body)),
  compress: (id: string, quality: number) => api.post<Derived>(`${base(id)}/compress`, { quality }).then(rec('compress', { quality })),
  pageNumbers: (id: string, body: { position: string; start: number; format: string; size?: number }) => api.post<Derived>(`${base(id)}/page-numbers`, body).then(rec('page_numbers', body)),
  watermark: (id: string, body: { text: string; opacity: number; angle: number; size: number; color: string }) => api.post<Derived>(`${base(id)}/watermark`, body).then(rec('watermark', body)),
  headerFooter: (id: string, body: HeaderFooter) => api.post<Derived>(`${base(id)}/header-footer`, body).then(rec('header_footer', body)),
  crop: (id: string, body: { box?: Rect; margins?: Margins; auto?: boolean; pages?: string }) => api.post<Derived & { cropped: number }>(`${base(id)}/crop`, body).then(rec('crop', body)),
  find: (id: string, body: FindBody) => api.post<{ matches: Match[]; count: number; pages: number; truncated: boolean }>(`${base(id)}/find`, body),
  comments: (id: string) => api.get<{ comments: PdfComment[] }>(`${base(id)}/comments`),
  redactionLog: (id: string) => api.get<{ before: string; entries: Array<Omit<RedactEntry, 'text'> & { chars: number }>; more: number; none?: boolean }>(`${base(id)}/redaction-log`),
  identities: () => api.get<{ identities: Identity[]; trusted: Identity[] }>('/api/identities'),
  makeIdentity: (body: { name: string; email: string; org: string; password: string }) => api.post<Identity>('/api/identities', body),
  importIdentity(file: File, password: string): Promise<Identity> {
    const fd = new FormData();
    fd.append('file', file, file.name);
    fd.append('password', password);
    return form<Identity>('/api/identities/import', fd);
  },
  deleteIdentity: (id: string) => fetch(`/api/identities/${encodeURIComponent(id)}`, { method: 'DELETE', headers: keyHeaders() }).then(() => undefined),
  trust: (der: string) => api.post<{ fingerprint: string }>('/api/trust', { der }),
  untrust: (fp: string) => fetch(`/api/trust/${encodeURIComponent(fp)}`, { method: 'DELETE', headers: keyHeaders() }).then(() => undefined),
  signedVersionUrl: (id: string, index: number) => `${base(id)}/signatures/${index}/revision`,
  joinCopy(id: string, file: File): Promise<Derived> {
    const fd = new FormData();
    fd.append('file', file, file.name);
    return form<Derived>(`${base(id)}/request/join`, fd);
  },
  scanDevices: () => api.get<{ devices: ScanDevice[] }>('/api/scan/devices'),
  scanCaps: (body: { device?: string; address?: string }) => api.post<ScanCaps>('/api/scan/capabilities', body),
  scan: <T = Opened | Derived>(body: ScanRequest) => api.post<T & { scanned: number }>('/api/scan/run', body),
  pptxUrl: (id: string, pages?: string, text = true) => `${base(id)}/pptx?text=${text ? 1 : 0}${pages && pages.trim() ? `&pages=${encodeURIComponent(pages.trim())}` : ''}`,
  async save(id: string, path: string, replace = false): Promise<{ path: string; bytes: number }> {
    const res = await fetch(`${base(id)}/save`, { method: 'POST', headers: { 'Content-Type': 'application/json', ...keyHeaders() }, body: JSON.stringify({ path, replace }) });
    if (!res.ok) { let d = res.statusText; try { d = ((await res.json()) as { detail?: string }).detail ?? d; } catch { d = `${res.status} ${res.statusText}`; } throw res.status === 409 ? new Conflict(d) : new Error(d); }
    return res.json() as Promise<{ path: string; bytes: number }>;
  },
  kept: (id: string) => api.post<{ ok: boolean }>(`${base(id)}/kept`, {}),
  newerOnDisk: (id: string) => api.post<{ path: string | null }>('/api/pdf/recent/newer', { id }),
  reflow: (id: string, pages: string) => api.get<{ pages: ReflowPage[]; total: number; body: number }>(`${base(id)}/reflow${q(pages)}`),
  docxUrl: (id: string, pages?: string) => `${base(id)}/docx${q(pages)}`,
  hidden: (id: string) => api.get<{ items: HiddenItem[] }>(`${base(id)}/hidden`),
  sanitize: (id: string, remove: string[]) => api.post<Derived & { removed: string[]; flattened: number }>(`${base(id)}/sanitize`, { remove }).then(rec('sanitize', { remove })),
  form: (id: string, body: { create: Array<Omit<NewField, 'id'>>; rename: Record<string, string>; delete: string[] }) => api.post<Derived & { created: number; renamed: number; deleted: number }>(`${base(id)}/form`, body),
  compare: (id: string, other: string, opts: { otherIsNewer: boolean; pictures: boolean }) => api.post<CompareResult>(`${base(id)}/compare`, { other, ...opts }),
  create(files: File[], opts: CreateOptions): Promise<Opened> {
    const fd = new FormData();
    for (const f of files) fd.append('files', f, f.name);
    fd.append('page', opts.page);
    fd.append('margin', String(opts.margin));
    fd.append('orientation', opts.orientation);
    fd.append('name', opts.name ?? '');
    return form<Opened>('/api/pdf/create', fd);
  },
  write(blob: Blob, name: string, path = ''): Promise<{ path: string; bytes: number }> {
    const fd = new FormData();
    fd.append('file', blob, name);
    fd.append('name', name);
    fd.append('path', path);
    return form('/api/pdf/write', fd);
  },
};

export const isTauri = (): boolean => '__TAURI_INTERNALS__' in window;

export type SaveTarget = { kind: 'path'; path: string } | { kind: 'handle'; handle: FileSystemFileHandleLike; name: string } | { kind: 'download' };
export interface FileSystemFileHandleLike { name: string; createWritable(): Promise<{ write(data: Blob): Promise<void>; close(): Promise<void> }> }
type SavePicker = (o: { suggestedName: string; types?: Array<{ description: string; accept: Record<string, string[]> }> }) => Promise<FileSystemFileHandleLike>;

const MIME: Record<string, string> = { pdf: 'application/pdf', docx: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', pptx: 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
  xlsx: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', html: 'text/html', rtf: 'application/rtf', zip: 'application/zip', csv: 'text/csv', json: 'application/json', xfdf: 'application/vnd.adobe.xfdf', png: 'image/png', jpg: 'image/jpeg' };
const KIND: Record<string, string> = { pdf: 'PDF document', docx: 'Word document', pptx: 'PowerPoint presentation', xlsx: 'Excel workbook', html: 'Web page', rtf: 'Rich text', zip: 'Zip archive', csv: 'CSV file', json: 'JSON file', xfdf: 'XFDF comments', png: 'PNG picture', jpg: 'JPEG picture' };

export async function chooseSave(name: string, defaultDir = ''): Promise<SaveTarget | null> {
  const ext = (name.match(/\.([a-z0-9]+)$/i)?.[1] ?? '').toLowerCase();
  if (isTauri()) {
    const core = await import('@tauri-apps/api/core');
    const options = { title: 'Save as', defaultPath: defaultDir ? `${defaultDir.replace(/[\\/]+$/, '')}/${name}` : name, ...(ext ? { filters: [{ name: KIND[ext] ?? ext.toUpperCase(), extensions: [ext] }] } : {}) };
    try {
      const path = await core.invoke<string | null>('plugin:dialog|save', { options });
      return path ? { kind: 'path', path } : null;
    } catch {
      return { kind: 'download' };
    }
  }
  const picker = (window as unknown as { showSaveFilePicker?: SavePicker }).showSaveFilePicker;
  if (picker) {
    try {
      const handle = await picker({ suggestedName: name, ...(ext && MIME[ext] ? { types: [{ description: KIND[ext] ?? ext.toUpperCase(), accept: { [MIME[ext]]: [`.${ext}`] } }] } : {}) });
      return { kind: 'handle', handle, name: handle.name };
    } catch (e) {
      if (e instanceof DOMException && e.name === 'AbortError') return null;
      return { kind: 'download' };
    }
  }
  return { kind: 'download' };
}

async function blobOf(data: Blob | string): Promise<Blob> {
  return typeof data === 'string' ? fetch(data).then(async (r) => {
    if (!r.ok) { let detail = `${r.status} ${r.statusText}`; try { detail = ((await r.json()) as { detail?: string }).detail ?? detail; } catch { return Promise.reject(new Error(detail)); } throw new Error(detail); }
    return r.blob();
  }) : data;
}

export type Deliverable = Blob | string | (() => Promise<Blob | string>);
export class Quiet extends Error {}

export async function fetchBlob(url: string): Promise<Blob> {
  return blobOf(url);
}

export async function writeTo(target: SaveTarget, data: Deliverable, name: string): Promise<string> {
  const blob = await blobOf(typeof data === 'function' ? await data() : data);
  if (target.kind === 'path') return (await pdfApi.write(blob, name, target.path)).path;
  if (target.kind === 'handle') {
    const w = await target.handle.createWritable();
    await w.write(blob);
    await w.close();
    return target.name;
  }
  if (onAndroid()) {
    const saved = await androidSave(blob, name, MIME[(name.match(/\.([a-z0-9]+)$/i)?.[1] ?? '').toLowerCase()]);
    if (saved === null) throw new Quiet();
    return saved;
  }
  download(blob, name);
  return name;
}

export async function deliver(data: Deliverable, name: string): Promise<string | null> {
  const target = await chooseSave(name);
  if (!target) return null;
  return writeTo(target, data, name);
}

function download(blob: Blob, name: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.rel = 'noopener';
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 30000);
}
