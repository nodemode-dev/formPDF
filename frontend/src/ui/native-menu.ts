import type { Commands } from './commands';
import type { MenuDef, MenuItem as MenuSpec } from './menu';
import { t } from './i18n';

export const wantsNativeMenus = (): boolean => '__TAURI_INTERNALS__' in window && /Mac/.test(navigator.platform);

export function accelerator(combo: string | undefined): string | null {
  if (!combo) return null;
  const parts = combo.endsWith('++') ? [...combo.slice(0, -2).split('+'), 'Plus'] : combo.split('+');
  const names: Record<string, string> = { Mod: 'CmdOrCtrl', Alt: 'Alt', Shift: 'Shift', Ctrl: 'Ctrl', '=': '=', '-': '-', '[': '[', ']': ']', ',': ',', '.': '.', '/': '/', Delete: 'Delete', Backspace: 'Backspace', Escape: 'Escape', Enter: 'Enter', Tab: 'Tab', Space: 'Space', Plus: 'Plus' };
  const out: string[] = [];
  for (const p of parts) {
    if (names[p]) out.push(names[p]);
    else if (/^[A-Za-z0-9]$/.test(p)) out.push(p.toUpperCase());
    else if (/^F([1-9]|1[0-2])$/.test(p)) out.push(p);
    else return null;
  }
  return out.join('+');
}

type Api = typeof import('@tauri-apps/api/menu');

const TEXT_EDITS: Record<string, string> = { 'pdf-undo': 'undo', 'pdf-redo': 'redo' };
const NOT_TEXT = new Set(['button', 'checkbox', 'radio', 'range', 'color', 'file', 'submit', 'reset', 'image']);

export function textFieldFocused(): boolean {
  const a = document.activeElement;
  if (a instanceof HTMLTextAreaElement) return !a.readOnly && !a.disabled;
  if (a instanceof HTMLInputElement) return !NOT_TEXT.has(a.type) && !a.readOnly && !a.disabled;
  return a instanceof HTMLElement && a.isContentEditable;
}

interface Live { id: string; text: string; enabled?: boolean; checked?: boolean; item: { setEnabled(on: boolean): Promise<void>; setChecked?(on: boolean): Promise<void>; setText?(text: string): Promise<void> } }

export class NativeMenus {
  private items: Live[] = [];
  private building = false;
  private again = false;
  private stateTimer = 0;

  constructor(private readonly commands: Commands, private readonly menus: () => MenuDef[]) {
    for (const ev of ['pointerup', 'keyup', 'focusin', 'focusout'] as const) window.addEventListener(ev, () => { if (this.items.length) this.refresh(); }, { passive: true });
  }

  async build(): Promise<void> {
    if (this.building) { this.again = true; return; }
    this.building = true;
    try {
      const api: Api = await import('@tauri-apps/api/menu');
      const items: Live[] = [];
      const make = async (spec: MenuSpec): Promise<unknown> => {
        if (spec === '-') return api.PredefinedMenuItem.new({ item: 'Separator' });
        if (typeof spec === 'object') return api.Submenu.new({ text: t(spec.label), items: (await Promise.all(spec.items.map(make))).filter(Boolean) as never[] });
        const cmd = this.commands.get(spec);
        if (!cmd) return null;
        const text = t(this.commands.label(cmd)), acc = accelerator(cmd.keys?.[0]);
        const opts = { text, enabled: this.enabled(spec), action: () => {
          for (const live of this.items) if (live.id === spec) delete live.checked;
          const edit = TEXT_EDITS[spec];
          if (edit && textFieldFocused()) void import('@tauri-apps/api/core').then((m) => m.invoke('text_edit', { action: edit })).catch(() => { document.execCommand(edit); });
          else this.commands.run(spec);
          this.refresh();
        } };
        let item;
        if (cmd.checked) {
          const copts = { ...opts, checked: !!cmd.checked() };
          try { item = await api.CheckMenuItem.new(acc ? { ...copts, accelerator: acc } : copts); } catch { item = await api.CheckMenuItem.new(copts); }
        } else {
          try { item = await api.MenuItem.new(acc ? { ...opts, accelerator: acc } : opts); } catch { item = await api.MenuItem.new(opts); }
        }
        items.push({ id: spec, text, item });
        return item;
      };
      const top = [];
      top.push(await api.Submenu.new({ text: 'formpdf', items: [
        await api.PredefinedMenuItem.new({ item: { About: { name: 'formpdf', copyright: 'Copyright 2026 NodeAgentc, Inc. Apache-2.0', license: 'Apache-2.0' } }, text: t('About formpdf') }),
        await api.PredefinedMenuItem.new({ item: 'Separator' }),
        ...(this.commands.get('pdf-preferences') ? [await make('pdf-preferences')] : []),
        await api.PredefinedMenuItem.new({ item: 'Separator' }),
        await api.PredefinedMenuItem.new({ item: 'Hide' }),
        await api.MenuItem.new({ id: 'app-quit', text: 'Quit formpdf', accelerator: 'CmdOrCtrl+Q', action: () => void import('@tauri-apps/api/window').then((m) => m.getCurrentWindow().close()) }),
      ] as never[] }));
      for (const def of this.menus()) {
        const list = typeof def.items === 'function' ? def.items() : def.items;
        const made = (await Promise.all(list.map(make))).filter(Boolean) as unknown[];
        if (def.label === 'Edit') {
          made.push(await api.PredefinedMenuItem.new({ item: 'Separator' }));
          for (const item of ['Cut', 'Copy', 'Paste', 'SelectAll'] as const) made.push(await api.PredefinedMenuItem.new({ item }));
        }
        top.push(await api.Submenu.new({ text: t(def.label), items: made as never[] }));
      }
      const menu = await api.Menu.new({ items: top as never[] });
      await menu.setAsAppMenu();
      this.items = items;
    } finally {
      this.building = false;
      if (this.again) { this.again = false; void this.build(); }
    }
  }

  private enabled(id: string): boolean {
    if (TEXT_EDITS[id] && textFieldFocused()) return true;
    const cmd = this.commands.get(id);
    return !!cmd && this.commands.enabled(cmd);
  }

  refresh(): void {
    if (this.stateTimer) return;
    this.stateTimer = window.setTimeout(() => {
      this.stateTimer = 0;
      for (const live of this.items) {
        const cmd = this.commands.get(live.id);
        if (!cmd) continue;
        const enabled = this.enabled(live.id);
        if (live.enabled !== enabled) {
          live.enabled = enabled;
          void live.item.setEnabled(enabled).catch(() => { delete live.enabled; });
        }
        const checked = cmd.checked ? !!cmd.checked() : undefined;
        if (checked !== undefined && live.item.setChecked && live.checked !== checked) {
          live.checked = checked;
          void live.item.setChecked(checked).catch(() => { delete live.checked; });
        }
        const text = t(this.commands.label(cmd));
        if (text !== live.text && live.item.setText) { live.text = text; void live.item.setText(text).catch(() => undefined); }
      }
    }, 150);
  }
}
