const HEADER = 'X-Formpdf-Window-Key';
const STORE = 'formpdf-window-key';
const CLAIM_STORE = 'formpdf-window-claim';
const inPage = typeof window !== 'undefined' && typeof window.fetch === 'function';
const plain: typeof fetch = inPage ? window.fetch.bind(window) : (...args: Parameters<typeof fetch>) => fetch(...args);

let key = '';
let signing: Uint8Array | null = null;

function remembered(): string {
  try { return sessionStorage.getItem(STORE) ?? ''; } catch { return ''; }
}

function remember(value: string): void {
  try { sessionStorage.setItem(STORE, value); } catch { return; }
}

function forget(name: string): void {
  try { sessionStorage.removeItem(name); } catch { return; }
}

function claimCode(): string {
  const found = /(?:^#|&)claim=([A-Za-z0-9_-]{16,})/.exec(location.hash);
  if (found) {
    try { sessionStorage.setItem(CLAIM_STORE, found[1]); } catch { void 0; }
    const rest = location.hash.replace(/(?:^#|&)claim=[A-Za-z0-9_-]+/, '').replace(/^&/, '');
    history.replaceState(history.state, '', location.pathname + location.search + (rest ? `#${rest}` : ''));
    return found[1];
  }
  try { return sessionStorage.getItem(CLAIM_STORE) ?? ''; } catch { return ''; }
}

async function keyWorks(value: string): Promise<boolean> {
  try { return (await plain('/api/window/ticket', { method: 'POST', headers: { [HEADER]: value } })).ok; } catch { return false; }
}

async function load(): Promise<void> {
  const holder = window as unknown as { __FORMPDF_WINDOW_KEY?: unknown };
  const given = holder.__FORMPDF_WINDOW_KEY;
  delete holder.__FORMPDF_WINDOW_KEY;
  if (typeof given === 'string' && given) { key = given; return; }
  const kept = remembered();
  if (kept && await keyWorks(kept)) { key = kept; return; }
  forget(STORE);
  const code = claimCode();
  if (!code) { key = ''; return; }
  try {
    const res = await plain('/api/window/key', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code }) });
    const body = res.ok ? await res.json() as { key?: unknown } : {};
    key = typeof body.key === 'string' && body.key ? body.key : '';
  } catch { key = ''; }
  forget(CLAIM_STORE);
  if (key) remember(key);
}

async function loadSigningKey(): Promise<void> {
  signing = null;
  if (!key) return;
  try {
    const res = await plain('/api/window/signing-key', { method: 'POST', headers: { [HEADER]: key } });
    const body = res.ok ? await res.json() as { key?: unknown } : {};
    if (typeof body.key !== 'string' || !body.key) return;
    const raw = atob(body.key.replace(/-/g, '+').replace(/_/g, '/') + '='.repeat((4 - (body.key.length % 4)) % 4));
    signing = Uint8Array.from(raw, (c) => c.charCodeAt(0));
  } catch { signing = null; }
}

let ready: Promise<void> = Promise.resolve();

export function loadWindowKey(): Promise<void> {
  ready = inPage ? load().then(loadSigningKey) : Promise.resolve();
  return ready;
}

function ours(input: RequestInfo | URL): boolean {
  const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url;
  try {
    const at = new URL(url, location.href);
    return at.origin === location.origin && at.pathname.startsWith('/api/');
  } catch { return false; }
}

if (inPage) {
  window.fetch = async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    if (!ours(input)) return plain(input, init);
    await ready;
    if (!key) return plain(input, init);
    const headers = new Headers(init?.headers ?? (input instanceof Request ? input.headers : undefined));
    headers.set(HEADER, key);
    return plain(input, { ...init, headers });
  };
}

export const windowKey = (): string => key;

export const signingKey = (): Uint8Array | null => signing;

export const refreshSigningKey = (): Promise<void> => loadSigningKey();

export const keyHeaders = (): Record<string, string> => (key ? { [HEADER]: key } : {});

export async function streamTicket(): Promise<string> {
  const res = await plain('/api/window/ticket', { method: 'POST', headers: keyHeaders() });
  if (!res.ok) return '';
  const body = await res.json() as { ticket?: unknown };
  return typeof body.ticket === 'string' ? body.ticket : '';
}
