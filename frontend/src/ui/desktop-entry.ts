import { toast } from './toast';

export interface MenuEntry { outcome: string; appimage: boolean; enabled: boolean; path: string }

let known: MenuEntry | null = null;

async function invoke<T>(cmd: string, args?: Record<string, unknown>): Promise<T | null> {
  if (!('__TAURI_INTERNALS__' in window) || !/Linux/.test(navigator.userAgent)) return null;
  try {
    const core = await import('@tauri-apps/api/core');
    return await core.invoke<T>(cmd, args);
  } catch {
    return null;
  }
}

export const menuEntry = (): MenuEntry | null => known;

export async function setMenuEntry(on: boolean): Promise<void> {
  await invoke('desktop_entry_set', { on });
  known = (await invoke<MenuEntry>('desktop_entry_status')) ?? known;
}

export async function startMenuEntry(): Promise<void> {
  known = await invoke<MenuEntry>('desktop_entry_status');
  if (known?.outcome !== 'added') return;
  toast('FormPDF was added to your applications menu. You can remove it now or turn this off at any time in Preferences.', 'info', 15000,
    { label: 'Remove', run: () => void setMenuEntry(false) });
}
