import { api } from '../io/api';
import { ConnectAccount, type ConnectStatus } from './connect';
import { Dialog } from './dialogs';
import { el, patchList, q, setDisabled, setHidden, setText } from './dom';
import { toast } from './toast';

const REGIONS: Array<[string, string]> = [['us', 'United States'], ['eu', 'Europe'], ['de', 'Germany'], ['au', 'Australia'], ['ca', 'Canada']];
const REGION_KEY = 'formpdf.netdocs.region';
const CABINET_KEY = 'formpdf.netdocs.cabinet';

interface NdItem { id: string; name: string; modified: string; checkedOut: boolean }
interface NdLink { linked: { id: string; name: string } | null; echo: { echo: boolean; id?: string }; signedIn: boolean }
export type SaveThrough = (send: (id: string, name: string) => Promise<boolean>) => Promise<boolean>;
export interface NetDocsSave { doc: string; save: SaveThrough }

const remembered = (key: string): string => { try { return localStorage.getItem(key) ?? ''; } catch { return ''; } };
const remember = (key: string, value: string): void => { try { localStorage.setItem(key, value); } catch { return; } };

class NetDocsDialog extends Dialog {
  private mode: 'open' | 'save' = 'open';
  private onOpen: (path: string) => void = () => undefined;
  private target: NetDocsSave | null = null;
  private link: NdLink | null = null;
  private seq = 0;
  private searchTimer = 0;
  private loaded = false;
  private readonly account: ConnectAccount;
  private readonly region: HTMLSelectElement;
  private readonly browse: HTMLElement;
  private readonly cabinet: HTMLSelectElement;
  private readonly search: HTMLInputElement;
  private readonly list: HTMLElement;
  private readonly empty: HTMLElement;
  private readonly saveBox: HTMLElement;
  private readonly saveText: HTMLElement;
  private readonly noteRow: HTMLElement;
  private readonly note: HTMLInputElement;
  private readonly go: HTMLButtonElement;

  constructor() {
    super('NetDocuments', 560);
    q<HTMLElement>(this.scrim, '.fs-dialog').classList.add('fs-conn-dlg');
    const where = el(`<label class="fs-conn-field"><span>Where your firm’s NetDocuments is</span><select class="fs-input">${REGIONS.map(([v, n]) => `<option value="${v}">${n}</option>`).join('')}</select></label>`);
    this.region = q<HTMLSelectElement>(where, 'select');
    this.region.value = remembered(REGION_KEY) || 'us';
    this.region.addEventListener('change', () => remember(REGION_KEY, this.region.value));
    this.account = new ConnectAccount('netdocuments', 'Sign in to NetDocuments', where);
    this.account.extra = () => ({ region: this.region.value });
    this.account.onChange = (s) => this.signed(s);
    this.browse = el(`<div class="fs-conn-browse">
<div class="fs-conn-row"><label class="fs-conn-field"><span>Cabinet</span><select class="fs-input" data-f="cabinet"></select></label></div>
<input class="fs-input fs-conn-search" type="search" placeholder="Search PDFs by name or text" aria-label="Search PDFs by name or text" spellcheck="false">
<div class="fs-conn-list" role="list"></div>
<p class="fs-note fs-conn-empty" hidden>No PDFs match in this cabinet.</p>
</div>`);
    this.cabinet = q<HTMLSelectElement>(this.browse, '[data-f="cabinet"]');
    this.search = q<HTMLInputElement>(this.browse, '.fs-conn-search');
    this.list = q(this.browse, '.fs-conn-list');
    this.empty = q(this.browse, '.fs-conn-empty');
    this.saveBox = el(`<div class="fs-conn-save"><p class="fs-dlg-text fs-conn-save-text"></p>
<label class="fs-conn-field" data-f="note"><span>Version note (optional)</span><input class="fs-input" type="text" maxlength="250" spellcheck="true"></label></div>`);
    this.saveText = q(this.saveBox, '.fs-conn-save-text');
    this.noteRow = q(this.saveBox, '[data-f="note"]');
    this.note = q<HTMLInputElement>(this.noteRow, 'input');
    this.body.append(this.account.root, this.browse, this.saveBox);
    this.button('Cancel', 'ghost', () => this.close());
    this.go = this.button('Save new version', 'primary', () => void this.act());
    this.onClose = () => { this.account.stop(); window.clearTimeout(this.searchTimer); };
    this.cabinet.addEventListener('change', () => { remember(CABINET_KEY, this.cabinet.value); this.findSoon(0); });
    this.search.addEventListener('input', () => this.findSoon(350));
    this.list.addEventListener('click', (e) => {
      const row = (e.target as HTMLElement).closest<HTMLElement>('[data-key]');
      if (row?.dataset.key && (e.target as HTMLElement).closest('button')) void this.fetch(row.dataset.key);
    });
  }

  async show(mode: 'open' | 'save', onOpen: (path: string) => void, target: NetDocsSave | null): Promise<void> {
    this.mode = mode;
    this.onOpen = onOpen;
    this.target = target;
    this.link = null;
    this.setTitle(mode === 'open' ? 'Open from NetDocuments' : 'Save to NetDocuments');
    setHidden(this.browse, mode !== 'open');
    setHidden(this.go, mode !== 'save');
    setHidden(this.saveBox, mode !== 'save');
    setHidden(this.search, mode !== 'open');
    setHidden(this.list, mode !== 'open');
    setHidden(this.empty, true);
    this.note.value = '';
    this.open(mode === 'open' ? this.search : this.go);
    if (mode === 'save' && target) {
      try { this.link = await api.get<NdLink>(`/api/netdocs/link?doc=${encodeURIComponent(target.doc)}`); } catch { this.link = null; }
      this.describe();
    }
    await this.account.refresh();
  }

  private describe(): void {
    const l = this.link;
    const kind = l?.linked ? 'version' : l?.echo.echo ? 'echo' : 'new';
    setText(this.saveText, kind === 'version' ? 'This PDF came from NetDocuments. Saving adds a new version there and makes it the official one.'
      : kind === 'echo' ? 'This PDF was opened through ndOffice. formpdf saves it in place and checks it back in to NetDocuments.'
        : 'Add it to a NetDocuments cabinet as a new document.');
    setHidden(this.noteRow, kind !== 'version');
    setHidden(this.browse, kind !== 'new');
    setHidden(this.search, true);
    setHidden(this.list, true);
    setHidden(this.empty, true);
    setText(this.go, kind === 'version' ? 'Save new version' : kind === 'echo' ? 'Check in' : 'Add to NetDocuments');
  }

  private signed(s: ConnectStatus): void {
    const on = s.ready && s.signedIn;
    setDisabled(this.cabinet, !on);
    setDisabled(this.search, !on);
    setDisabled(this.go, !on);
    if (on && !this.loaded) void this.cabinets();
    else if (on && this.mode === 'open') this.findSoon(0);
    if (!on) { this.loaded = false; patchList(this.list, [], { key: () => '', create: () => el('<div></div>'), update: () => undefined }); setHidden(this.empty, true); }
  }

  private async cabinets(): Promise<void> {
    this.loaded = true;
    try {
      const got = await api.get<{ cabinets: Array<{ id: string; name: string }> }>('/api/netdocs/cabinets');
      const want = remembered(CABINET_KEY);
      patchList(this.cabinet, got.cabinets, {
        key: (c) => c.id,
        create: (c) => { const o = document.createElement('option'); o.value = c.id; o.textContent = c.name; return o; },
        update: (n, c) => setText(n, c.name),
      });
      if (got.cabinets.some((c) => c.id === want)) this.cabinet.value = want;
      if (this.mode === 'open') this.findSoon(0);
    } catch (err) {
      this.loaded = false;
      toast(err instanceof Error ? err.message : String(err), 'error');
    }
  }

  private findSoon(ms: number): void {
    window.clearTimeout(this.searchTimer);
    if (this.mode !== 'open') return;
    this.searchTimer = window.setTimeout(() => void this.find(), ms);
  }

  private async find(): Promise<void> {
    if (!this.cabinet.value) return;
    const mine = ++this.seq;
    try {
      const got = await api.get<{ items: NdItem[] }>(`/api/netdocs/search?cabinet=${encodeURIComponent(this.cabinet.value)}&q=${encodeURIComponent(this.search.value.trim())}`);
      if (mine !== this.seq) return;
      patchList(this.list, got.items, {
        key: (i) => i.id,
        create: (i) => {
          const row = el(`<div class="fs-conn-item" role="listitem"><span class="fs-conn-item-name"></span><span class="fs-note fs-conn-item-when"></span><button class="fs-btn fs-btn-sm" type="button">Open</button></div>`);
          this.fill(row, i);
          return row;
        },
        update: (n, i) => this.fill(n, i),
      });
      setHidden(this.empty, got.items.length > 0);
    } catch (err) {
      if (mine === this.seq) toast(err instanceof Error ? err.message : String(err), 'error');
    }
  }

  private fill(row: HTMLElement, i: NdItem): void {
    setText(q(row, '.fs-conn-item-name'), i.name);
    setText(q(row, '.fs-conn-item-when'), i.modified.slice(0, 10));
    const name = q(row, '.fs-conn-item-name');
    if (name.title !== i.name) name.title = i.name;
  }

  private async fetch(id: string): Promise<void> {
    const row = this.list.querySelector<HTMLElement>(`[data-key="${CSS.escape(id)}"]`);
    const b = row?.querySelector<HTMLButtonElement>('button');
    if (b) setDisabled(b, true);
    try {
      const got = await api.post<{ path: string }>('/api/netdocs/fetch', { id });
      this.close();
      this.onOpen(got.path);
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), 'error');
    } finally {
      if (b) setDisabled(b, false);
    }
  }

  private async act(): Promise<void> {
    const target = this.target;
    if (!target) return;
    const kind = this.link?.linked ? 'version' : this.link?.echo.echo ? 'echo' : 'new';
    const destination = this.cabinet.value;
    if (kind === 'new' && !destination) return;
    setDisabled(this.go, true);
    const note = this.note.value.trim();
    const ok = await target.save(async (id) => {
      if (kind === 'new') {
        await api.post('/api/netdocs/upload', { doc: id, destination });
        toast('Added to NetDocuments');
        return true;
      }
      const got = await api.post<{ how: string; id: string }>('/api/netdocs/save', { doc: id, note });
      if (got.how === 'version') toast('Saved a new version in NetDocuments');
      else if (got.how === 'checkin') toast('Checked in to NetDocuments');
      else toast('Saved in place. ndOffice cannot tell formpdf which document this is, so check it in from ndOffice’s Activity Center: right-click it and choose Check In.', 'info', 15000);
      return true;
    });
    setDisabled(this.go, false);
    if (ok) this.close();
  }
}

let dialog: NetDocsDialog | null = null;

export function netdocsOpen(onOpen: (path: string) => void): void {
  dialog ??= new NetDocsDialog();
  void dialog.show('open', onOpen, null);
}

export function netdocsSave(target: NetDocsSave): void {
  dialog ??= new NetDocsDialog();
  void dialog.show('save', () => undefined, target);
}
