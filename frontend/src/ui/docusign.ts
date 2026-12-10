import { api } from '../io/api';
import { ConnectAccount, type ConnectStatus } from './connect';
import { Dialog } from './dialogs';
import { el, patchList, q, setDisabled, setHidden, setText, setValue } from './dom';
import { t, tf } from './i18n';
import { toast } from './toast';

interface Place { name: string; kind: 'sign' | 'date' | 'initial'; page: number }
interface Envelope { id: string; name: string; status: string; sent: number }
interface Person { key: string; name: string; email: string }
export interface DocuSignSend { ready: () => Promise<string | null>; name: string; open: (path: string) => void }

const STATUS: { [status: string]: string } = { created: 'Draft', sent: 'Sent', delivered: 'Opened', signed: 'Signed', completed: 'Completed', declined: 'Declined', voided: 'Voided' };
const EMAIL = /^[^@\s<>"]+@[^@\s<>"]+\.[^@\s<>"]+$/;
const err = (e: unknown): string => (e instanceof Error ? e.message : String(e));

class SendDialog extends Dialog {
  private target: DocuSignSend | null = null;
  private doc: string | null = null;
  private people: Person[] = [];
  private places: Place[] = [];
  private chosen = new Map<string, number>();
  private picked = new Set<string>();
  private seq = 0;
  private readonly account: ConnectAccount;
  private readonly list: HTMLElement;
  private readonly subject: HTMLInputElement;
  private readonly message: HTMLTextAreaElement;
  private readonly how: HTMLSelectElement;
  private readonly placesBox: HTMLElement;
  private readonly placesList: HTMLElement;
  private readonly none: HTMLElement;
  private readonly go: HTMLButtonElement;

  constructor() {
    super('Send for signature with DocuSign', 600);
    q<HTMLElement>(this.scrim, '.fs-dialog').classList.add('fs-conn-dlg');
    this.account = new ConnectAccount('docusign', 'Sign in to DocuSign');
    this.account.onChange = (s) => this.signed(s);
    const form = el(`<div class="fs-conn-browse">
<div class="fs-conn-row"><span class="fs-conn-grow fs-conn-label">Signers</span><button class="fs-btn fs-btn-sm" type="button" data-ds="add">Add a signer</button></div>
<div class="fs-conn-people"></div>
<label class="fs-conn-field"><span>Subject</span><input class="fs-input" type="text" maxlength="100" data-ds="subject"></label>
<label class="fs-conn-field"><span>Message (optional)</span><textarea class="fs-input fs-conn-message" rows="2" maxlength="2000" data-ds="message"></textarea></label>
<label class="fs-conn-field"><span>Where people sign</span><select class="fs-input" data-ds="how"><option value="here">Place the signature fields here</option><option value="docusign">Place them in DocuSign</option></select></label>
<div class="fs-conn-places"><div class="fs-conn-list is-short" role="list"></div><p class="fs-note fs-conn-there" hidden>DocuSign opens in your browser with this PDF. Place the fields there and press Send.</p><p class="fs-note fs-conn-empty" hidden>This PDF has no signature fields yet. Add them in Prepare form, or choose to place them in DocuSign.</p></div>
</div>`);
    this.list = q(form, '.fs-conn-people');
    this.subject = q<HTMLInputElement>(form, '[data-ds="subject"]');
    this.message = q<HTMLTextAreaElement>(form, '[data-ds="message"]');
    this.how = q<HTMLSelectElement>(form, '[data-ds="how"]');
    this.placesBox = q(form, '.fs-conn-places');
    this.placesList = q(this.placesBox, '.fs-conn-list');
    this.none = q(this.placesBox, '.fs-conn-empty');
    this.body.append(this.account.root, form);
    this.button('Cancel', 'ghost', () => this.close());
    this.go = this.button('Send for signature', 'primary', () => void this.send());
    this.onClose = () => this.account.stop();
    q(form, '[data-ds="add"]').addEventListener('click', () => this.add());
    this.how.addEventListener('change', () => this.mode());
    this.list.addEventListener('input', (e) => {
      const input = e.target as HTMLInputElement;
      const row = input.closest<HTMLElement>('[data-key]');
      const person = this.people.find((p) => p.key === row?.dataset.key);
      if (!person) return;
      if (input.dataset.f === 'name') person.name = input.value;
      else person.email = input.value;
      this.drawPlaces();
    });
    this.list.addEventListener('click', (e) => {
      if (!(e.target as HTMLElement).closest('[data-ds="remove"]')) return;
      const key = (e.target as HTMLElement).closest<HTMLElement>('[data-key]')?.dataset.key;
      if (this.people.length < 2) return;
      this.people = this.people.filter((p) => p.key !== key);
      this.drawPeople();
    });
    this.placesList.addEventListener('change', (e) => {
      const select = e.target as HTMLSelectElement;
      const name = select.closest<HTMLElement>('[data-key]')?.dataset.key;
      if (name) { this.chosen.set(name, Number(select.value)); this.picked.add(name); }
    });
  }

  async show(target: DocuSignSend): Promise<void> {
    this.target = target;
    this.doc = null;
    this.places = [];
    this.chosen.clear();
    this.picked.clear();
    if (!this.people.length) this.add(false);
    setValue(this.subject, tf('Please sign: {0}', target.name.replace(/\.pdf$/i, '')));
    this.drawPeople();
    this.mode();
    this.open(q<HTMLInputElement>(this.list, 'input'));
    const mine = ++this.seq;
    const id = await target.ready();
    if (mine !== this.seq || !this.isOpen) return;
    this.doc = id;
    if (id) {
      try { this.places = (await api.get<{ places: Place[] }>(`/api/docusign/places?doc=${encodeURIComponent(id)}`)).places; } catch { this.places = []; }
    }
    if (mine !== this.seq) return;
    if (!this.places.length && this.how.value === 'here') setValue(this.how, 'docusign');
    this.mode();
    await this.account.refresh();
  }

  private add(draw = true): void {
    this.people.push({ key: `p${Date.now().toString(36)}${this.people.length}`, name: '', email: '' });
    if (draw) { this.drawPeople(); q<HTMLInputElement>(this.list.lastElementChild as HTMLElement, 'input').focus(); }
  }

  private drawPeople(): void {
    const fill = (n: HTMLElement, p: Person): void => { setValue(q<HTMLInputElement>(n, '[data-f="name"]'), p.name); setValue(q<HTMLInputElement>(n, '[data-f="email"]'), p.email); };
    patchList(this.list, this.people, {
      key: (p) => p.key,
      create: (p) => {
        const n = el(`<div class="fs-conn-row fs-conn-person"><input class="fs-input" type="text" data-f="name" placeholder="Name" aria-label="Name" maxlength="100"><input class="fs-input" type="email" data-f="email" placeholder="Email" aria-label="Email" maxlength="100"><button class="fs-btn fs-btn-ghost fs-btn-sm" type="button" data-ds="remove">Remove</button></div>`);
        fill(n, p);
        return n;
      },
      update: fill,
    });
    for (const b of Array.from(this.list.querySelectorAll<HTMLButtonElement>('[data-ds="remove"]'))) setDisabled(b, this.people.length < 2);
    this.drawPlaces();
  }

  private mode(): void {
    const here = this.how.value === 'here';
    setHidden(this.placesList, !here);
    setHidden(q(this.placesBox, '.fs-conn-there'), here);
    setText(this.go, here ? 'Send for signature' : 'Continue in DocuSign');
    this.drawPlaces();
  }

  private drawPlaces(): void {
    const fill = (n: HTMLElement, f: Place): void => {
        setText(q(n, '.fs-conn-item-name'), f.name);
        setText(q(n, '.fs-conn-item-when'), `${t(f.kind === 'date' ? 'Date signed' : f.kind === 'initial' ? 'Initials' : 'Signature')} · ${tf('Page {0}', String(f.page))}`);
        const select = q<HTMLSelectElement>(n, 'select');
        while (select.options.length < this.people.length) select.appendChild(document.createElement('option'));
        while (select.options.length > this.people.length) select.lastElementChild?.remove();
        Array.from(select.options).forEach((o, i) => {
          if (o.value !== String(i + 1)) o.value = String(i + 1);
          setText(o, `${tf('Signer {0}', String(i + 1))}${this.people[i]?.name.trim() ? `: ${this.people[i].name.trim()}` : ''}`);
        });
        const signs = this.places.filter((p) => p.kind === 'sign');
        const guess = f.kind === 'sign' ? (signs.indexOf(f) % Math.max(1, this.people.length)) + 1 : 1;
        const want = Math.min(this.picked.has(f.name) ? this.chosen.get(f.name) ?? guess : guess, this.people.length);
        this.chosen.set(f.name, want);
        if (select.value !== String(want)) select.value = String(want);
    };
    patchList(this.placesList, this.places, {
      key: (f) => f.name,
      create: (f) => {
        const n = el('<div class="fs-conn-item" role="listitem"><span class="fs-conn-item-name"></span><span class="fs-note fs-conn-item-when"></span><select class="fs-input fs-conn-who" aria-label="Signer"></select></div>');
        fill(n, f);
        return n;
      },
      update: fill,
    });
    setHidden(this.none, this.places.length > 0 || this.doc === null || this.how.value !== 'here');
  }

  private signed(s: ConnectStatus): void {
    setDisabled(this.go, !(s.ready && s.signedIn));
  }

  private async send(): Promise<void> {
    const target = this.target;
    if (!target) return;
    const people = this.people.map((p) => ({ name: p.name.trim(), email: p.email.trim() }));
    const bad = people.findIndex((p) => !p.name || !EMAIL.test(p.email));
    if (bad >= 0) { toast(tf('Signer {0} needs a name and an email address.', String(bad + 1)), 'error'); return; }
    const here = this.how.value === 'here';
    if (here && !this.places.length) { toast('This PDF has no signature fields yet. Add them in Prepare form, or choose to place them in DocuSign.', 'error'); return; }
    setDisabled(this.go, true);
    try {
      const id = this.doc ?? await target.ready();
      if (!id) return;
      const got = await api.post<{ envelopeId: string; status: string; opened?: boolean; url?: string }>('/api/docusign/send', {
        doc: id, subject: this.subject.value, message: this.message.value, signers: people, placement: here ? 'here' : 'docusign',
        places: here ? this.places.map((f) => ({ name: f.name, signer: this.chosen.get(f.name) ?? 1 })) : [],
      });
      this.close();
      if (here) toast('Sent for signature with DocuSign');
      else if (got.opened) toast('DocuSign opened in your browser. Place the fields there and press Send.', 'info', 9000);
      else if (got.url) window.open(got.url, '_blank', 'noopener');
    } catch (e) {
      toast(err(e), 'error');
    } finally {
      setDisabled(this.go, !(this.account.status?.ready && this.account.status.signedIn));
    }
  }
}

class EnvelopesDialog extends Dialog {
  private opener: (path: string) => void = () => undefined;
  private seq = 0;
  private readonly account: ConnectAccount;
  private readonly list: HTMLElement;
  private readonly none: HTMLElement;

  constructor() {
    super('DocuSign envelopes', 600);
    q<HTMLElement>(this.scrim, '.fs-dialog').classList.add('fs-conn-dlg');
    this.account = new ConnectAccount('docusign', 'Sign in to DocuSign');
    this.account.onChange = (s) => { if (s.signedIn) void this.load(); };
    const box = el('<div class="fs-conn-browse"><div class="fs-conn-list" role="list"></div><p class="fs-note fs-conn-empty" hidden>No envelopes sent from formpdf yet.</p></div>');
    this.list = q(box, '.fs-conn-list');
    this.none = q(box, '.fs-conn-empty');
    this.body.append(this.account.root, box);
    this.button('Refresh', 'ghost', () => void this.load());
    this.button('Close', 'primary', () => this.close());
    this.onClose = () => this.account.stop();
    this.list.addEventListener('click', (e) => {
      const b = (e.target as HTMLElement).closest<HTMLButtonElement>('button');
      const id = b?.closest<HTMLElement>('[data-key]')?.dataset.key;
      if (b && id) void this.act(b, id);
    });
  }

  async show(onOpen: (path: string) => void): Promise<void> {
    this.opener = onOpen;
    this.open();
    await this.account.refresh();
  }

  private async load(): Promise<void> {
    const mine = ++this.seq;
    try {
      const got = await api.get<{ envelopes: Envelope[] }>('/api/docusign/envelopes');
      if (mine !== this.seq) return;
      const fill = (n: HTMLElement, e: Envelope): void => {
          setText(q(n, '.fs-conn-item-name'), e.name);
          setText(q(n, '.fs-conn-item-when'), `${t(STATUS[e.status] ?? e.status)} · ${new Date(e.sent * 1000).toLocaleDateString()}`);
          const b = q<HTMLButtonElement>(n, 'button');
          b.dataset.do = e.status === 'completed' ? 'signed' : e.status === 'created' ? 'edit' : '';
          setText(b, e.status === 'completed' ? 'Open signed copy' : 'Continue in DocuSign');
          setHidden(b, !b.dataset.do);
      };
      patchList(this.list, got.envelopes, {
        key: (e) => e.id,
        create: (e) => {
          const n = el('<div class="fs-conn-item" role="listitem"><span class="fs-conn-item-name"></span><span class="fs-note fs-conn-item-when"></span><button class="fs-btn fs-btn-sm" type="button"></button></div>');
          fill(n, e);
          return n;
        },
        update: fill,
      });
      setHidden(this.none, got.envelopes.length > 0);
    } catch (e) {
      if (mine === this.seq) toast(err(e), 'error');
    }
  }

  private async act(b: HTMLButtonElement, id: string): Promise<void> {
    setDisabled(b, true);
    try {
      if (b.dataset.do === 'signed') {
        const got = await api.post<{ path: string }>('/api/docusign/signed', { envelopeId: id });
        this.close();
        this.opener(got.path);
      } else if (b.dataset.do === 'edit') {
        const got = await api.post<{ url: string; opened: boolean }>('/api/docusign/edit', { envelopeId: id });
        if (got.opened) toast('DocuSign opened in your browser. Place the fields there and press Send.', 'info', 9000);
        else window.open(got.url, '_blank', 'noopener');
      }
    } catch (e) {
      toast(err(e), 'error');
    } finally {
      setDisabled(b, false);
    }
  }
}

let sendDlg: SendDialog | null = null;
let listDlg: EnvelopesDialog | null = null;

export function docusignSend(target: DocuSignSend): void {
  sendDlg ??= new SendDialog();
  void sendDlg.show(target);
}

export function docusignEnvelopes(onOpen: (path: string) => void): void {
  listDlg ??= new EnvelopesDialog();
  void listDlg.show(onOpen);
}
