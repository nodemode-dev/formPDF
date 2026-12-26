import { api } from '../io/api';
import { Dialog } from './dialogs';
import { el, q, setDisabled, setHidden, setText } from './dom';
import { tf } from './i18n';
import { toast } from './toast';

export interface CiteStatus { state: 'ready' | 'unpaired' | 'revoked' | 'stopped' | 'missing'; say: string; scope: string | null; waiting: boolean; library?: string; items?: number }

export const CITE_EVENT = 'fs-formcite';
/** The engine's own sentences for each state, kept here too so the window can translate them. */
export const CITE_SAYS: Record<string, string> = {
  missing: 'FormCite is not installed on this computer. Install it, open it once, then connect.',
  stopped: 'FormCite is not running. Open FormCite, then try again.',
  unpaired: 'FormCite is not connected yet. Connect it in Preferences, Plugins, FormCite.',
  revoked: 'FormCite no longer accepts formpdf\'s connection. Connect again in Preferences, Plugins, FormCite.',
  readonly: 'FormCite lets formpdf read only. Connect again and allow adding to the library.',
  gone: 'An item cited here is not in the FormCite library that is open now. Open the library it came from in FormCite.',
};
const INTRO = 'Connect to cite from your FormCite library. FormCite asks you to approve it.';
const ENDED:Record<string, string> = { denied: 'FormCite did not approve formpdf.', expired: 'Nobody approved formpdf in FormCite in time. Connect again.' };

export const citeStatus = (): Promise<CiteStatus> => api.get<CiteStatus>('/api/cite/status');

export class FormCiteAccount {
  readonly root: HTMLElement;
  private timer = 0;
  private waiting = false;
  private status: CiteStatus | null = null;
  private readonly say: HTMLElement;
  private readonly out: HTMLElement;
  private readonly wait: HTMLElement;
  private readonly on: HTMLElement;
  private readonly write: HTMLInputElement;
  private readonly go: HTMLButtonElement;

  constructor() {
    this.root = el(`<div class="fs-conn-account fs-cite-account">
<p class="fs-note fs-conn-why" aria-live="polite"></p>
<div class="fs-conn-row" data-w="out"><label class="fs-check fs-conn-grow"><input type="checkbox" checked><span>Allow formpdf to add items to the library</span></label><button class="fs-btn fs-btn-primary" type="button" data-cx="pair">Connect</button></div>
<div class="fs-conn-row" data-w="wait" hidden><span class="fs-note fs-conn-grow">Approve FormPDF in FormCite, under Connections.</span><button class="fs-btn fs-btn-ghost" type="button" data-cx="cancel">Cancel</button></div>
<div class="fs-conn-row" data-w="on" hidden><span class="fs-conn-grow"></span><button class="fs-btn fs-btn-ghost" type="button" data-cx="off">Disconnect</button></div>
</div>`);
    this.say = q(this.root, '.fs-conn-why');
    this.out = q(this.root, '[data-w="out"]');
    this.wait = q(this.root, '[data-w="wait"]');
    this.on = q(this.root, '[data-w="on"]');
    this.write = q<HTMLInputElement>(this.out, 'input');
    this.go = q<HTMLButtonElement>(this.out, 'button');
    this.root.addEventListener('click', (e) => {
      const what = (e.target as HTMLElement).closest<HTMLElement>('[data-cx]')?.dataset.cx;
      if (what === 'pair') void this.pair();
      else if (what === 'cancel') void this.cancel();
      else if (what === 'off') void this.off();
    });
  }

  async refresh(): Promise<void> {
    try { this.paint(await citeStatus()); } catch (err) { toast(err instanceof Error ? err.message : String(err), 'error'); }
  }

  stop(): void {
    window.clearTimeout(this.timer);
    this.waiting = false;
  }

  private paint(s: CiteStatus): void {
    this.status = s;
    if (s.waiting && !this.waiting) { this.waiting = true; this.poll(); }
    const ready = s.state === 'ready', paired = s.scope !== null && s.state !== 'revoked';
    const say = ready ? tf('Connected to the library {0}', s.library ?? '') : s.state === 'unpaired' ? INTRO : CITE_SAYS[s.state] ?? s.say;
    setText(this.say, say);
    const held = this.root.contains(document.activeElement);
    setHidden(this.out, paired || this.waiting);
    setDisabled(this.go, s.state === 'missing');
    setHidden(this.wait, !this.waiting);
    setHidden(this.on, !paired || this.waiting);
    if (held) this.root.querySelector<HTMLElement>('[data-w]:not([hidden]) button:not(:disabled)')?.focus();
    document.dispatchEvent(new CustomEvent<CiteStatus>(CITE_EVENT, { detail: s }));
  }

  private async pair(): Promise<void> {
    if (this.waiting) return;
    try {
      await api.post('/api/cite/pair', { write: this.write.checked });
      this.waiting = true;
      if (this.status) this.paint(this.status);
      this.poll();
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), 'error');
      await this.refresh();
    }
  }

  private poll(): void {
    window.clearTimeout(this.timer);
    this.timer = window.setTimeout(async () => {
      if (!this.waiting) return;
      let now: { status: string };
      try { now = await api.get('/api/cite/pair'); } catch { this.poll(); return; }
      if (now.status === 'pending') { this.poll(); return; }
      this.waiting = false;
      if (ENDED[now.status]) toast(ENDED[now.status], 'error');
      await this.refresh();
    }, 1500);
  }

  private async cancel(): Promise<void> {
    this.stop();
    await api.post('/api/cite/pair/cancel').catch(() => undefined);
    await this.refresh();
  }

  private async off(): Promise<void> {
    try { await api.post('/api/cite/unpair'); } catch (err) { toast(err instanceof Error ? err.message : String(err), 'error'); }
    await this.refresh();
  }
}

class FormCiteDialog extends Dialog {
  private readonly account = new FormCiteAccount();
  constructor() {
    super('Connect to FormCite', 520);
    this.body.append(this.account.root);
    this.button('Done', 'primary', () => this.close());
    this.onClose = () => this.account.stop();
  }
  show(): void {
    this.open();
    void this.account.refresh();
  }
}

let dialog: FormCiteDialog | null = null;
export function formciteDialog(): void {
  dialog ??= new FormCiteDialog();
  dialog.show();
}
