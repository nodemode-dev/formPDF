const HELD = ['button', 'input', 'label', 'select'].join();
const FOCUSABLE = ['button', 'input', 'select', 'textarea', 'a[href]', '[tabindex]'].join();
const REACH_X = 48, REACH_Y = 44;

interface Spot { x: number; y: number }

export function railKeys(nav: HTMLElement, show: (section: string) => void): void {
  nav.setAttribute('aria-orientation', 'vertical');
  nav.addEventListener('keydown', (e) => {
    if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(e.key)) return;
    e.preventDefault();
    const tabs = (Array.from(nav.children) as HTMLElement[]).filter((b) => !b.hidden);
    const at = tabs.findIndex((b) => b === document.activeElement);
    const next = e.key === 'Home' ? tabs[0] : e.key === 'End' ? tabs[tabs.length - 1] : tabs[(at + (e.key === 'ArrowDown' ? 1 : tabs.length - 1)) % tabs.length];
    if (!next?.dataset.section) return;
    show(next.dataset.section);
    next.focus();
  });
}

export function keepInside(scrim: HTMLElement, frame: HTMLElement, close: () => void): void {
  scrim.addEventListener('keydown', (e) => {
    if ((e.metaKey || e.ctrlKey) && !e.altKey && !e.shiftKey && e.key === ',') { e.preventDefault(); close(); return; }
    if (e.key !== 'Tab') return;
    const items = Array.from(frame.querySelectorAll<HTMLElement>(FOCUSABLE)).filter((n) => n.tabIndex >= 0 && n.offsetParent !== null && !n.matches(':disabled'));
    const first = items[0], last = items[items.length - 1];
    if (!first || !last) return;
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });
}

export function movable(frame: HTMLElement, head: HTMLElement, key: string): () => void {
  let at: Spot = { x: 0, y: 0 };
  let kept: Spot = { x: 0, y: 0 };
  try {
    const s = JSON.parse(localStorage.getItem(key) ?? 'null') as Partial<Spot> | null;
    if (typeof s?.x === 'number' && typeof s.y === 'number') kept = { x: s.x, y: s.y };
  } catch { kept = { x: 0, y: 0 }; }
  const place = (x: number, y: number): void => {
    const r = frame.getBoundingClientRect();
    if (!r.width) return;
    const left = r.left - at.x, top = r.top - at.y;
    at = {
      x: Math.min(Math.max(x, REACH_X - r.width - left), window.innerWidth - REACH_X - left),
      y: Math.min(Math.max(y, -top), window.innerHeight - REACH_Y - top),
    };
    frame.style.translate = at.x || at.y ? `${at.x}px ${at.y}px` : '';
  };
  head.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || (e.target instanceof Element && e.target.closest(HELD))) return;
    const from = { ...at }, sx = e.clientX, sy = e.clientY;
    head.setPointerCapture(e.pointerId);
    const move = (ev: PointerEvent): void => place(from.x + ev.clientX - sx, from.y + ev.clientY - sy);
    const up = (): void => {
      head.removeEventListener('pointermove', move);
      head.removeEventListener('pointerup', up);
      head.removeEventListener('pointercancel', up);
      kept = at;
      try { localStorage.setItem(key, JSON.stringify(at)); } catch { return; }
    };
    head.addEventListener('pointermove', move);
    head.addEventListener('pointerup', up);
    head.addEventListener('pointercancel', up);
  });
  window.addEventListener('resize', () => place(at.x, at.y));
  return () => place(kept.x, kept.y);
}
