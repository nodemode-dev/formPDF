import { pdfApi } from '../pdf/api';

interface Host {
  save(token: string, path: string, name: string, mime: string): void;
  share(token: string, path: string, name: string, mime: string): void;
  print(token: string, path: string, name: string): void;
  termuxState?(): string;
  termuxAllow?(token: string): void;
  termuxCheck?(token: string, names: string): void;
  termuxRun?(token: string, program: string): void;
}

export interface TermuxState { installed: boolean; permission: boolean }
export interface TermuxCheck { ok: boolean; found: string[]; error: string }

type Settle = (label: string | null) => void;

const host = (): Host | null => (window as unknown as { FormpdfAndroid?: Host }).FormpdfAndroid ?? null;
const waiting = new Map<string, Settle>();
let seq = 0;

(window as unknown as { __formpdfAndroidDone?: (token: string, label: string) => void }).__formpdfAndroidDone = (token, label) => {
  const settle = waiting.get(token);
  waiting.delete(token);
  settle?.(label || null);
};

export const onAndroid = (): boolean => host() !== null;

async function hand(blob: Blob, name: string, call: (h: Host, token: string, path: string) => void): Promise<string | null> {
  const h = host();
  if (!h) return null;
  const { path } = await pdfApi.write(blob, name);
  const token = `a${++seq}`;
  return new Promise<string | null>((settle) => {
    waiting.set(token, settle);
    call(h, token, path);
  });
}

export const androidSave = (blob: Blob, name: string, mime = ''): Promise<string | null> =>
  hand(blob, name, (h, token, path) => h.save(token, path, name, mime || blob.type || 'application/octet-stream'));

export const androidShare = (blob: Blob, name: string, mime = ''): Promise<string | null> =>
  hand(blob, name, (h, token, path) => h.share(token, path, name, mime || blob.type || 'application/octet-stream'));

function ask(call: (h: Host, token: string) => void): Promise<string | null> {
  const h = host();
  if (!h) return Promise.resolve(null);
  const token = `a${++seq}`;
  return new Promise<string | null>((settle) => {
    waiting.set(token, settle);
    call(h, token);
  });
}

export function termuxState(): TermuxState {
  try { return JSON.parse(host()?.termuxState?.() ?? '{}') as TermuxState; } catch { return { installed: false, permission: false }; }
}

export const termuxAllow = (): Promise<boolean> => ask((h, token) => h.termuxAllow?.(token)).then((said) => said === 'yes');

export async function termuxCheck(names: string[]): Promise<TermuxCheck> {
  const said = await ask((h, token) => h.termuxCheck?.(token, names.join(' ')));
  try { return JSON.parse(said ?? '') as TermuxCheck; } catch { return { ok: false, found: [], error: '' }; }
}

export const termuxRun = (program: string): Promise<boolean> => ask((h, token) => h.termuxRun?.(token, program)).then((said) => said === 'ok');

export const androidPrint = (blob: Blob, name: string): Promise<string | null> =>
  hand(blob, name, (h, token, path) => h.print(token, path, name));
