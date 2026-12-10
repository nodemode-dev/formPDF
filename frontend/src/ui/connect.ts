import { api } from '../io/api';
import { el, q, setHidden, setText } from './dom';
import { tf } from './i18n';
import { toast } from './toast';

export interface ConnectStatus {
  service: string;
  title: string;
  ready: boolean;
  why: string;
  signedIn: boolean;
  user: { name?: string; email?: string; region?: string; account?: string };
  redirect: string;
}

export class ConnectAccount {
  readonly root: HTMLElement;
  status: ConnectStatus | null = null;
  onChange: (s: ConnectStatus) => void = () => undefined;
  extra: () => { [key: string]: string } = () => ({});
  private waitState = '';
  private timer = 0;
  private readonly why: HTMLElement;
  private readonly out: HTMLElement;
  private readonly wait: HTMLElement;
  private readonly link: HTMLElement;
  private readonly signedIn: HTMLElement;

  constructor(private readonly service: string, signInLabel: string, before: HTMLElement | null = null) {
    this.root = el(`<div class="fs-conn-account">
<p class="fs-note fs-conn-why" hidden></p>
<div class="fs-conn-row fs-conn-out" hidden><span class="fs-conn-grow"></span><button class="fs-btn fs-btn-primary" type="button" data-cx="signin"></button></div>
<div class="fs-conn-row fs-conn-wait" hidden><span class="fs-note fs-conn-grow" data-w="wait">Waiting for you to sign in in your browser…</span><span class="fs-note fs-conn-grow" data-w="link" hidden>The browser did not open.</span><a class="fs-btn fs-conn-link" target="_blank" rel="noopener" hidden>Open the sign-in page</a><button class="fs-btn fs-btn-ghost" type="button" data-cx="cancel">Cancel</button></div>
<div class="fs-conn-row fs-conn-in" hidden><span class="fs-conn-grow fs-conn-who"></span><button class="fs-btn fs-btn-ghost" type="button" data-cx="signout">Sign out</button></div>
</div>`);
    this.why = q(this.root, '.fs-conn-why');
    this.out = q(this.root, '.fs-conn-out');
    this.wait = q(this.root, '.fs-conn-wait');
    this.link = q(this.root, '.fs-conn-link');
    this.signedIn = q(this.root, '.fs-conn-in');
    setText(q(this.root, '[data-cx="signin"]'), signInLabel);
    if (before) q(this.out, '.fs-conn-grow').appendChild(before);
    this.root.addEventListener('click', (e) => {
      const b = (e.target as HTMLElement).closest<HTMLElement>('[data-cx]');
      if (b?.dataset.cx === 'signin') void this.signIn();
      else if (b?.dataset.cx === 'cancel') void this.cancel();
      else if (b?.dataset.cx === 'signout') void this.signOut();
    });
  }

  async refresh(): Promise<ConnectStatus | null> {
    try {
      this.apply(await api.get<ConnectStatus>(`/api/connect/${this.service}/status`));
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), 'error');
    }
    return this.status;
  }

  stop(): void {
    window.clearTimeout(this.timer);
    if (this.waitState) void api.post(`/api/connect/signin/${encodeURIComponent(this.waitState)}/cancel`).catch(() => undefined);
    this.waitState = '';
  }

  private apply(s: ConnectStatus): void {
    this.status = s;
    setText(this.why, s.why);
    setHidden(this.why, s.ready);
    setHidden(this.out, !s.ready || s.signedIn || !!this.waitState);
    setHidden(this.wait, !this.waitState);
    setHidden(this.signedIn, !s.signedIn);
    const who = s.user.name || s.user.email || s.title;
    setText(q(this.root, '.fs-conn-who'), [tf('Signed in as {0}', who), s.user.region || s.user.account || ''].filter(Boolean).join(' · '));
    this.onChange(s);
  }

  private async signIn(): Promise<void> {
    try {
      const got = await api.post<{ state: string; url: string; opened: boolean }>(`/api/connect/${this.service}/signin`, this.extra());
      this.waitState = got.state;
      if ((this.link as HTMLAnchorElement).href !== got.url) (this.link as HTMLAnchorElement).href = got.url;
      setHidden(this.link, got.opened);
      setHidden(q(this.wait, '[data-w="link"]'), got.opened);
      setHidden(q(this.wait, '[data-w="wait"]'), !got.opened);
      if (this.status) this.apply(this.status);
      this.poll();
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), 'error');
    }
  }

  private poll(): void {
    window.clearTimeout(this.timer);
    this.timer = window.setTimeout(async () => {
      if (!this.waitState) return;
      let now: { state: string; error: string };
      try { now = await api.get(`/api/connect/signin/${encodeURIComponent(this.waitState)}`); } catch { this.poll(); return; }
      if (now.state === 'waiting') { this.poll(); return; }
      this.waitState = '';
      if (now.error) toast(now.error, 'error');
      await this.refresh();
    }, 1500);
  }

  private async cancel(): Promise<void> {
    this.stop();
    await this.refresh();
  }

  private async signOut(): Promise<void> {
    try { await api.post(`/api/connect/${this.service}/signout`); } catch (err) { toast(err instanceof Error ? err.message : String(err), 'error'); }
    await this.refresh();
  }
}
