import { Dialog } from '../ui/dialogs';
import { el, q, setClass, setDisabled, setHidden, setStyleVar, setText } from '../ui/dom';
import type { Model } from './api';
import { fits, languageName, type Translation } from './store';

export const size = (n: number): string => (n >= 1e9 ? `${(n / 1e9).toFixed(1)} GB` : n >= 1e6 ? `${Math.round(n / 1e6)} MB` : n ? `${Math.max(1, Math.round(n / 1e3))} KB` : '');
const failed = (err: unknown): string => (err instanceof Error ? err.message : String(err));

export function options(sel: HTMLSelectElement, items: Array<[string, string]>, value: string): void {
  const key = items.map((i) => i.join('\t')).join('\n');
  if (sel.dataset.items !== key) {
    sel.dataset.items = key;
    sel.replaceChildren(...items.map(([v, l]) => { const o = document.createElement('option'); o.value = v; o.textContent = l; return o; }));
  }
  if (sel.value !== value) sel.value = value;
}

export class NewTranslation extends Dialog {
  private readonly src = el<HTMLSelectElement>('<select aria-label="From"></select>');
  private readonly tgt = el<HTMLSelectElement>('<select aria-label="To"></select>');
  private readonly model = el<HTMLSelectElement>('<select aria-label="Model"></select>');
  private readonly card = el(`<div class="fs-tr-model"><p class="fs-note fs-tr-model-sum"></p><div class="fs-tr-model-facts"><span class="fs-badge" data-t="licence" data-no-i18n></span><span class="fs-badge" data-t="size" data-no-i18n></span><span class="fs-badge" data-t="state"></span><button class="fs-btn fs-btn-sm" type="button" data-t="install">Install</button></div><div class="fs-tr-bar"><i></i></div><p class="fs-note fs-tr-err" role="status"></p></div>`);
  private readonly start: HTMLButtonElement;
  private installing = '';
  private chosen = '';

  constructor(private readonly tr: Translation) {
    super('New translation', 480);
    this.scrim.querySelector('.fs-dialog')?.classList.add('fs-tr-new');
    this.field('From', this.src);
    this.field('To', this.tgt);
    this.field('Model', this.model);
    this.body.appendChild(this.card);
    this.button('Cancel', 'ghost', () => this.close());
    this.start = this.button('Start translation', 'primary', () => void this.create());
    for (const s of [this.src, this.tgt]) s.addEventListener('change', () => this.sync());
    this.model.addEventListener('change', () => { this.chosen = this.model.value; this.sync(); });
    q(this.card, '[data-t="install"]').addEventListener('click', () => void this.install());
  }

  async show(): Promise<void> {
    this.say('');
    this.open(this.tgt);
    try { await Promise.all([this.tr.loadLanguages(), this.tr.loadModels()]); } catch (err) { this.say(failed(err)); }
    const langs = this.tr.langs.map((l): [string, string] => [l.code, languageName(l.code, l.name)]).sort((a, b) => a[1].localeCompare(b[1]));
    const ui = (document.documentElement.lang || 'en').slice(0, 2), has = (c: string): boolean => langs.some(([v]) => v === c);
    options(this.src, [['auto', 'Detect the language'], ...langs], this.src.value || 'auto');
    options(this.tgt, langs, this.tgt.value || (has(ui) ? ui : has('en') ? 'en' : langs[0]?.[0] ?? ''));
    this.sync();
  }

  private picked(): Model | null { return this.tr.models.find((m) => m.id === this.model.value) ?? null; }

  sync(): void {
    const { models, progress } = this.tr, src = this.src.value, tgt = this.tgt.value;
    const usable = models.filter((m) => fits(m, src, tgt)).sort((a, b) => Number(b.installed) - Number(a.installed) || Number(b.recommended) - Number(a.recommended));
    const value = usable.some((m) => m.id === this.chosen) || this.chosen === 'none' ? this.chosen : usable[0]?.id ?? 'none';
    options(this.model, [...usable.map((m): [string, string] => [m.id, m.title]), ['none', 'No model, memory and terms only']], value);
    const m = this.picked(), busy = !!m && this.installing === m.id;
    setText(q(this.card, '.fs-tr-model-sum'), m ? m.summary : 'You translate by hand, with help from the memory and the terms.');
    setText(q(this.card, '[data-t="licence"]'), m?.licence ?? '');
    setText(q(this.card, '[data-t="size"]'), m ? size(m.size) : '');
    setText(q(this.card, '[data-t="state"]'), m?.installed ? 'Installed' : busy ? 'Installing' : 'Not installed');
    for (const b of Array.from(this.card.querySelectorAll('.fs-badge'))) setClass(b, 'is-off', !m || !b.textContent);
    const btn = q<HTMLButtonElement>(this.card, '[data-t="install"]');
    setClass(btn, 'is-off', !m || m.installed);
    setDisabled(btn, !m || m.installed || !!this.installing);
    const p = progress?.kind === 'install' && progress.about === m?.id ? progress : null;
    setClass(q(this.card, '.fs-tr-bar'), 'is-on', busy);
    setStyleVar(q(this.card, '.fs-tr-bar'), '--done', p?.total ? String(p.done / p.total) : '0');
    setDisabled(this.start, !src || !tgt || src === tgt);
    if (src && src === tgt) this.say('Choose two different languages'); else if (this.said === 'Choose two different languages') this.say('');
  }

  private said = '';
  private say(text: string): void { this.said = text; setText(q(this.card, '.fs-tr-err'), text); }

  private async install(): Promise<void> {
    const m = this.picked();
    if (!m || this.installing) return;
    this.installing = m.id;
    this.say('');
    this.sync();
    try { await this.tr.install(m.id); } catch (err) { this.say(failed(err)); }
    this.installing = '';
    this.sync();
  }

  private async create(): Promise<void> {
    const m = this.model.value === 'none' ? '' : this.model.value;
    setDisabled(this.start, true);
    try { await this.tr.create(this.src.value, this.tgt.value, m); this.close(); } catch (err) { this.say(failed(err)); } finally { setDisabled(this.start, false); }
  }
}

export class TermDialog extends Dialog {
  private readonly src = el<HTMLInputElement>('<input class="fs-input" type="text" spellcheck="false" dir="auto">');
  private readonly tgt = el<HTMLInputElement>('<input class="fs-input" type="text" spellcheck="false" dir="auto">');
  private readonly note = el<HTMLInputElement>('<input class="fs-input" type="text" spellcheck="false" dir="auto">');
  private readonly banned = el('<label class="fs-check"><input type="checkbox"><span>Do not use this translation</span></label>');
  private readonly err = el('<p class="fs-note fs-tr-err" role="status"></p>');
  private readonly labels: HTMLElement[];
  private id = '';

  constructor(private readonly tr: Translation) {
    super('Add term', 420);
    this.labels = [this.field('From', this.src), this.field('To', this.tgt)].map((f) => q(f, 'span'));
    this.field('Note', this.note);
    this.body.append(this.banned, this.err);
    this.button('Cancel', 'ghost', () => this.close());
    const ok = this.button('Save', 'primary', () => void this.save());
    this.body.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); ok.click(); } });
  }

  show(t: { id?: string; source?: string; target?: string; note?: string; status?: string } = {}): void {
    const p = this.tr.project;
    if (!p) throw new Error('Start a translation first');
    this.id = t.id ?? '';
    this.setTitle(this.id ? 'Edit term' : 'Add term');
    setText(this.labels[0], languageName(p.src));
    setText(this.labels[1], languageName(p.tgt));
    this.src.value = t.source ?? '';
    this.tgt.value = t.target ?? '';
    this.note.value = t.note ?? '';
    q<HTMLInputElement>(this.banned, 'input').checked = t.status === 'forbidden';
    setText(this.err, '');
    setHidden(this.err, false);
    this.open(this.src.value ? this.tgt : this.src);
  }

  private async save(): Promise<void> {
    try {
      await this.tr.saveTerm({ ...(this.id ? { id: this.id } : {}), source: this.src.value, target: this.tgt.value, note: this.note.value.trim(), status: q<HTMLInputElement>(this.banned, 'input').checked ? 'forbidden' : 'preferred' });
      this.close();
    } catch (err) { setText(this.err, failed(err)); }
  }
}
