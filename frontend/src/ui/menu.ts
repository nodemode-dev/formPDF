import { anyDialogOpen } from './dialogs';
import { el, q, setClass, setDisabled, setText } from './dom';
import { icon } from './icons';
import type { Commands } from './commands';
import { rootZoom } from './ui-scale';

export type MenuItem = string | '-' | SubMenu;
export interface SubMenu { label: string; items: MenuItem[] }
const isSub = (i: MenuItem): i is SubMenu => typeof i === 'object';
const MENU_SHARE = 0.75, MENU_PAD = 4, TYPE_MS = 700;
const onMac = (): boolean => /Mac/.test(navigator.platform);
const viewWide = (): number => window.innerWidth / rootZoom();
const viewTall = (): number => window.innerHeight / rootZoom();
const menuCap = (top: number): number => Math.max(0, Math.min(Math.floor(viewTall() * MENU_SHARE), Math.floor(viewTall() - top - MENU_PAD)));
const barFloor = (): number => { const r = document.querySelector('.fs-menubar')?.getBoundingClientRect(); return r && r.height > 0 ? r.bottom / rootZoom() + MENU_PAD : MENU_PAD; };

export class PopupMenu {
  readonly panel: HTMLElement;
  private readonly list: HTMLElement;
  private rows: Array<{ id: string; node: HTMLButtonElement }> = [];
  private subs: Array<{ sub: SubMenu; node: HTMLButtonElement; menu: PopupMenu }> = [];
  private seps: HTMLElement[] = [];
  private key = '';
  private openSub: PopupMenu | null = null;
  private subTop = 0;
  private floor: number | null = null;
  private back: HTMLElement | null = null;
  private typed = '';
  private typedAt = 0;
  onClose: (() => void) | null = null;

  constructor(private readonly commands: Commands, private readonly parent: PopupMenu | null = null, standalone = false) {
    this.panel = el('<div class="fs-menu" role="menu" hidden><div class="fs-menu-list" role="none"></div><div class="fs-menu-more" aria-hidden="true"><svg viewBox="0 0 12 8"><path d="M1.5 1.5 6 6l4.5-4.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg></div></div>');
    this.list = q(this.panel, '.fs-menu-list');
    document.getElementById('overlay-root')?.appendChild(this.panel);
    this.panel.addEventListener('contextmenu', (e) => e.preventDefault());
    this.list.addEventListener('scroll', () => { if (this.list.scrollTop !== this.subTop) this.closeSub(); this.showMore(); }, { passive: true });
    if (standalone) document.addEventListener('pointerdown', (e) => { if (this.isOpen && !this.contains(e.target as Node)) this.close(); }, true);
    if (standalone) window.addEventListener('keydown', (e) => { if (this.step(e) || this.escape(e)) { e.preventDefault(); e.stopImmediatePropagation(); } }, true);
  }

  items(): HTMLButtonElement[] { return Array.from(this.list.children).filter((n): n is HTMLButtonElement => n instanceof HTMLButtonElement && !n.disabled); }

  private deepest(): PopupMenu { let m: PopupMenu = this; while (m.openSub?.isOpen) m = m.openSub; return m; }

  private enter(row: HTMLElement): boolean {
    const s = this.subs.find((x) => x.node === row);
    if (!s) return false;
    this.showSub(s.menu, row);
    s.menu.items()[0]?.focus();
    return true;
  }

  private leave(): boolean {
    const p = this.parent;
    if (!p) return false;
    const row = p.subs.find((x) => x.menu === this)?.node;
    p.closeSub();
    row?.focus();
    return true;
  }

  stepBack(): boolean { return this.isOpen && this.deepest().leave(); }

  private escape(e: KeyboardEvent): boolean {
    if (e.key !== 'Escape' || !this.isOpen) return false;
    if (this.stepBack()) return true;
    const back = this.back;
    this.close();
    if (back?.isConnected) back.focus({ preventScroll: true });
    return true;
  }

  step(e: KeyboardEvent): boolean {
    if (!this.isOpen || e.ctrlKey || e.metaKey || e.altKey) return false;
    const cur = this.deepest(), items = cur.items(), at = items.findIndex((n) => n === document.activeElement);
    const go = (i: number): true => { if (items.length) items[(i + items.length) % items.length].focus(); return true; };
    if (e.key === 'ArrowDown') return go(at + 1);
    if (e.key === 'ArrowUp') return go(at < 0 ? -1 : at - 1);
    if (e.key === 'Home') return go(0);
    if (e.key === 'End') return go(-1);
    if (e.key === 'ArrowRight') return at >= 0 && cur.enter(items[at]);
    if (e.key === 'ArrowLeft') return cur.leave();
    if ((e.key === 'Enter' || e.key === ' ') && at >= 0) { if (!cur.enter(items[at])) items[at].click(); return true; }
    if (e.key.length !== 1 || !/\S/.test(e.key) || e.shiftKey) return false;
    const now = performance.now(), key = e.key.toLowerCase(), word = now - this.typedAt < TYPE_MS ? this.typed + key : key;
    this.typed = word;
    this.typedAt = now;
    const from = word.length === 1 ? at + 1 : Math.max(0, at);
    const hit = items.map((_, k) => items[(from + k) % items.length]).find((n) => (n.querySelector('.fs-menu-label')?.textContent ?? '').trim().toLowerCase().startsWith(word));
    hit?.focus();
    return true;
  }

  get isOpen(): boolean { return !this.panel.hidden; }

  contains(t: Node): boolean { return this.panel.contains(t) || !!this.openSub?.contains(t); }

  setItems(items: MenuItem[]): void {
    const key = `${JSON.stringify(items)}|${items.filter((i) => typeof i === 'string' && !!this.commands.get(i)).length}`;
    if (key === this.key) return;
    this.key = key;
    this.closeSub();
    for (const s of this.subs) s.menu.panel.remove();
    this.list.textContent = '';
    this.rows = [];
    this.subs = [];
    this.seps = [];
    this.panel.classList.toggle('has-checks', items.some((i) => typeof i === 'string' && i !== '-' && !!this.commands.get(i)?.checked));
    for (const item of items) {
      if (item === '-') { const s = el('<div class="fs-menu-sep"></div>'); this.seps.push(s); this.list.appendChild(s); continue; }
      if (isSub(item)) {
        const node = el<HTMLButtonElement>(`<button class="fs-menu-item fs-menu-sub" role="menuitem" aria-haspopup="menu" type="button"><span class="fs-menu-check"></span><span class="fs-menu-label"></span><span class="fs-menu-keys">${icon('chevronRight', 12)}</span></button>`);
        setText(q(node, '.fs-menu-label'), item.label);
        const menu = new PopupMenu(this.commands, this);
        menu.setItems(item.items);
        node.addEventListener('pointerenter', () => this.showSub(menu, node));
        node.addEventListener('click', () => this.showSub(menu, node));
        this.subs.push({ sub: item, node, menu });
        this.list.appendChild(node);
        continue;
      }
      const cmd = this.commands.get(item);
      if (!cmd) continue;
      const node = el<HTMLButtonElement>(`<button class="fs-menu-item" role="menuitem" type="button" data-cmd="${item}"><span class="fs-menu-check">${icon('check', 14)}</span><span class="fs-menu-label"></span><span class="fs-menu-keys"></span></button>`);
      setText(q(node, '.fs-menu-keys'), this.commands.keyLabel(cmd));
      node.addEventListener('pointerenter', () => this.closeSub());
      node.addEventListener('click', () => { this.root().close(); this.commands.run(item); });
      this.rows.push({ id: item, node });
      this.list.appendChild(node);
    }
    if (this.isOpen) this.showMore();
  }

  private root(): PopupMenu { let m: PopupMenu = this; while (m.parent) m = m.parent; return m; }

  private showSub(menu: PopupMenu, row: HTMLElement): void {
    if (this.openSub === menu && menu.isOpen) return;
    this.closeSub();
    this.openSub = menu;
    this.subTop = this.list.scrollTop;
    setClass(row, 'is-open', true);
    menu.onClose = () => setClass(row, 'is-open', false);
    const r = row.getBoundingClientRect();
    menu.openBeside(r);
  }

  private closeSub(): void {
    const s = this.openSub;
    this.openSub = null;
    s?.close();
  }

  openAt(x: number, y: number): void {
    if (this.panel.hidden) { const a = document.activeElement; this.back = a instanceof HTMLElement && a !== document.body && !this.panel.contains(a) ? a : null; }
    this.floor = barFloor();
    this.refresh();
    this.panel.style.visibility = 'hidden';
    this.panel.hidden = false;
    this.panel.style.maxHeight = `${menuCap(this.floor)}px`;
    this.list.scrollTop = 0;
    const w = this.panel.offsetWidth, h = this.panel.offsetHeight;
    const z = rootZoom(), px = x / z, py = y / z;
    const fitsRight = px + w <= viewWide() - 4, fitsBelow = py + h <= viewTall() - 4;
    const left = Math.max(4, Math.min(fitsRight ? px : px - w, viewWide() - w - 4));
    const top = Math.max(this.floor, Math.min(fitsBelow ? py : py - h, viewTall() - h - 4));
    this.panel.style.left = `${Math.round(left)}px`;
    this.panel.style.top = `${Math.round(top)}px`;
    this.showMore(true);
    this.panel.style.visibility = '';
  }

  openUnder(clientX: number, clientY: number): void {
    const x = clientX / rootZoom(), y = clientY / rootZoom();
    this.floor = y;
    this.refresh();
    this.panel.style.visibility = 'hidden';
    this.panel.hidden = false;
    this.panel.style.maxHeight = `${menuCap(y)}px`;
    this.list.scrollTop = 0;
    const w = this.panel.offsetWidth;
    const left = Math.max(MENU_PAD, Math.min(x, viewWide() - w - MENU_PAD));
    this.panel.style.left = `${Math.round(left)}px`;
    this.panel.style.top = `${Math.round(y)}px`;
    this.showMore(true);
    this.panel.style.visibility = '';
  }

  private openBeside(row: DOMRect): void {
    this.refresh();
    this.panel.style.visibility = 'hidden';
    this.panel.hidden = false;
    const floor = this.root().floor, pad = MENU_PAD;
    this.panel.style.maxHeight = floor === null ? '' : `${menuCap(floor)}px`;
    this.list.scrollTop = 0;
    const w = this.panel.offsetWidth, h = this.panel.offsetHeight;
    const z = rootZoom(), right = row.right / z - 2, left = row.left / z - w + 2;
    const x = right + w <= viewWide() - pad ? right : Math.max(pad, left);
    const y = Math.max(floor ?? pad, Math.min(row.top / z - pad, viewTall() - h - pad));
    this.panel.style.left = `${Math.round(x)}px`;
    this.panel.style.top = `${Math.round(y)}px`;
    this.showMore(true);
    this.panel.style.visibility = '';
  }

  private showMore(instant = false): void {
    const l = this.list;
    const more = this.root().floor !== null && !this.panel.hidden && l.scrollHeight - l.clientHeight - l.scrollTop > 1;
    if (instant) setClass(this.panel, 'no-fade', true);
    setClass(this.panel, 'has-more', more);
    if (instant) { void getComputedStyle(this.panel.lastElementChild ?? this.panel).opacity; setClass(this.panel, 'no-fade', false); }
  }

  private refresh(): void {
    for (const r of this.rows) {
      const cmd = this.commands.get(r.id);
      if (!cmd) continue;
      setText(q(r.node, '.fs-menu-label'), this.commands.label(cmd));
      setDisabled(r.node, !this.commands.enabled(cmd));
      setClass(r.node, 'is-checked', !!cmd.checked?.());
    }
  }

  close(): void {
    this.closeSub();
    if (this.panel.hidden) return;
    this.panel.hidden = true;
    this.onClose?.();
  }
}

export interface MenuDef { label: string; items: MenuItem[] | (() => MenuItem[]) }

const itemsOf = (def: MenuDef): MenuItem[] => (typeof def.items === 'function' ? def.items() : def.items);

export class MenuBar {
  private readonly menus: Array<{ btn: HTMLButtonElement; menu: PopupMenu; def: MenuDef }> = [];
  private openIndex = -1;
  private readonly foldBtn: HTMLButtonElement;
  private readonly foldMenu: PopupMenu;
  private returnTo: HTMLElement | null = null;
  private barBack: HTMLElement | null = null;
  private altLone = false;

  constructor(host: HTMLElement, commands: Commands, defs: MenuDef[]) {
    defs.forEach((def, i) => {
      const btn = el<HTMLButtonElement>('<button class="fs-menu-btn" type="button" aria-haspopup="menu"></button>');
      btn.textContent = def.label;
      btn.dataset.menu = def.label.toLowerCase();
      host.appendChild(btn);
      const menu = new PopupMenu(commands);
      menu.setItems(itemsOf(def));
      menu.onClose = () => {
        if (this.openIndex !== i) return;
        this.openIndex = -1;
        setClass(btn, 'is-open', false);
        this.giveBack(!!document.activeElement?.closest('.fs-menu'));
      };
      btn.addEventListener('pointerdown', (e) => { if (e.button !== 0) return; e.preventDefault(); if (this.openIndex === i) this.close(); else this.open(i); });
      btn.addEventListener('pointerenter', () => { if (this.openIndex >= 0 && this.openIndex !== i) this.open(i); });
      this.menus.push({ btn, menu, def });
    });
    this.foldBtn = el<HTMLButtonElement>(`<button class="fs-menu-btn fs-menu-fold" type="button" aria-haspopup="menu" title="Main menu" aria-label="Main menu">${icon('menuBars', 16)}</button>`);
    host.appendChild(this.foldBtn);
    this.foldMenu = new PopupMenu(commands);
    this.foldMenu.onClose = () => { setClass(this.foldBtn, 'is-open', false); this.giveBack(!!document.activeElement?.closest('.fs-menu')); };
    this.foldBtn.addEventListener('pointerdown', (e) => { if (e.button !== 0) return; e.preventDefault(); if (this.foldMenu.isOpen) this.close(); else this.openFold(); });
    this.foldBtn.addEventListener('click', (e) => { if (e.detail === 0 && !this.foldMenu.isOpen) this.openFold(); });
    document.addEventListener('pointerdown', (e) => {
      const t = e.target as Node;
      if (this.foldMenu.isOpen && !this.foldMenu.contains(t) && !this.foldBtn.contains(t)) this.close();
      if (this.openIndex < 0) return;
      const m = this.menus[this.openIndex];
      if (!m.menu.contains(t) && !m.btn.contains(t)) this.close();
    }, true);
    window.addEventListener('blur', () => { this.close(); this.altOff(); });
    window.addEventListener('resize', () => this.close());
    document.addEventListener('keydown', (e) => { if (!e.defaultPrevented && this.key(e)) { e.preventDefault(); e.stopPropagation(); } }, true);
    document.addEventListener('keyup', (e) => this.altUp(e), true);
    document.addEventListener('pointerdown', () => this.altOff(), true);
    document.addEventListener('pointermove', (e) => { if (e.buttons) this.altLone = false; }, { capture: true, passive: true });
  }

  get isOpen(): boolean { return this.openIndex >= 0 || this.foldMenu.isOpen; }

  private altOff(): void {
    this.altLone = false;
    setClass(document.documentElement, 'is-menu-mnemonics', false);
  }

  private shown(btn: HTMLElement | undefined): boolean { return !!btn && btn.getClientRects().length > 0 && !btn.closest('[inert]') && !document.querySelector('.fs-home:not([hidden])'); }

  private first(): HTMLButtonElement | null {
    const btn = this.menus[0]?.btn;
    return this.shown(btn) ? btn : this.shown(this.foldBtn) ? this.foldBtn : null;
  }

  private altUp(e: KeyboardEvent): void {
    if (e.key !== 'Alt') return;
    const lone = this.altLone, btn = this.first();
    this.altOff();
    if (!lone || e.defaultPrevented || this.isOpen || anyDialogOpen() || !btn) return;
    e.preventDefault();
    const from = document.activeElement;
    if (!(from instanceof HTMLElement) || !from.closest('.fs-menu-btn')) this.barBack = from instanceof HTMLElement ? from : null;
    btn.focus();
  }

  private byLetter(ch: string): boolean {
    const i = this.menus.findIndex((m) => (m.btn.textContent ?? '').trim().charAt(0).toLowerCase() === ch.toLowerCase());
    if (i < 0 || !this.shown(this.menus[i].btn)) return false;
    this.open(i, true);
    return true;
  }

  private key(e: KeyboardEvent): boolean {
    const n = this.menus.length;
    if (e.key === 'Alt') {
      if (!e.repeat && !onMac() && !this.isOpen && !anyDialogOpen() && !e.ctrlKey && !e.metaKey && !e.shiftKey && this.first()) {
        this.altLone = true;
        setClass(document.documentElement, 'is-menu-mnemonics', true);
      }
      return false;
    }
    this.altLone = false;
    if (this.isOpen) {
      const bar = this.openIndex >= 0, menu = bar ? this.menus[this.openIndex].menu : this.foldMenu;
      if (menu.step(e)) return true;
      if (e.ctrlKey || e.metaKey || e.altKey) return false;
      if (bar && e.key === 'ArrowRight') { this.open((this.openIndex + 1) % n, true); return true; }
      if (bar && e.key === 'ArrowLeft') { this.open((this.openIndex + n - 1) % n, true); return true; }
      if (e.key === 'Escape') { if (!menu.stepBack()) this.close(); return true; }
      if (e.key === 'Tab') { this.close(); return true; }
      return false;
    }
    const first = this.first();
    if (!first || anyDialogOpen() || e.ctrlKey || e.metaKey || e.shiftKey) return false;
    if (e.altKey) return !onMac() && /^Key[A-Z]$/.test(e.code) && this.byLetter(e.code.slice(3));
    if (e.key === 'F10') { if (first === this.foldBtn) this.openFold(true); else this.open(0, true); return true; }
    const fold = document.activeElement === this.foldBtn, at = this.menus.findIndex((m) => m.btn === document.activeElement);
    if (at < 0 && !fold) return false;
    if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(e.key)) { if (fold) this.openFold(true); else this.open(at, true); return true; }
    if (e.key === 'Escape') {
      const back = this.barBack;
      this.barBack = null;
      if (back?.isConnected && back !== document.body) back.focus(); else (document.activeElement as HTMLElement).blur();
      return true;
    }
    if (fold) return false;
    const focus = (i: number): true => { this.menus[(i + n) % n].btn.focus(); return true; };
    if (e.key === 'ArrowRight') return focus(at + 1);
    if (e.key === 'ArrowLeft') return focus(at - 1);
    if (e.key === 'Home') return focus(0);
    if (e.key === 'End') return focus(-1);
    return e.key.length === 1 && this.byLetter(e.key);
  }

  private keepFocus(keyboard: boolean): void {
    const from = document.activeElement;
    this.returnTo ??= keyboard && from instanceof HTMLElement && !from.closest('.fs-menu') ? from : null;
  }

  private giveBack(inside: boolean): void {
    const back = this.returnTo;
    this.returnTo = null;
    if (inside && back?.isConnected) back.focus({ preventScroll: true });
  }

  private openFold(keyboard = false): void {
    this.close();
    this.keepFocus(keyboard);
    this.foldMenu.setItems(this.menus.map((m) => ({ label: m.def.label, items: itemsOf(m.def) })));
    const b = this.foldBtn.getBoundingClientRect();
    setClass(this.foldBtn, 'is-open', true);
    this.foldMenu.openUnder(b.left, b.bottom + 4);
    if (keyboard) this.foldMenu.items()[0]?.focus();
  }

  open(i: number, keyboard = false): void {
    this.shut();
    this.keepFocus(keyboard);
    const m = this.menus[i];
    m.menu.setItems(itemsOf(m.def));
    const b = m.btn.getBoundingClientRect();
    this.openIndex = i;
    setClass(m.btn, 'is-open', true);
    m.menu.openUnder(b.left, b.bottom + 4);
    if (keyboard) m.menu.items()[0]?.focus();
  }

  close(): void {
    const inside = !!document.activeElement?.closest('.fs-menu');
    this.shut();
    this.giveBack(inside);
  }

  private shut(): void {
    this.foldMenu.close();
    if (this.openIndex < 0) return;
    const m = this.menus[this.openIndex];
    this.openIndex = -1;
    setClass(m.btn, 'is-open', false);
    m.menu.close();
  }
}
