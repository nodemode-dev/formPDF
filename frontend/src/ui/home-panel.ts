import { q, setClass } from './dom';

const MIN = 180, MAX = 420, DEFAULT = 232, COLLAPSE = 120;
const WIDTH = 'formpdf.homeNav', HIDDEN = 'formpdf.homeNavHidden';

export function homePanel(root: HTMLElement): void {
  const bar = q<HTMLElement>(root, '.fs-home-resizer'), nav = q<HTMLElement>(root, '.fs-home-nav');
  const hideBtn = q<HTMLElement>(root, '.fs-home-nav-hide'), showBtn = q<HTMLElement>(root, '.fs-home-nav-show');
  let width = DEFAULT;
  const paint = (w: number): void => {
    width = Math.round(Math.max(MIN, Math.min(MAX, w)));
    const px = `${width}px`;
    if (root.style.getPropertyValue('--fs-home-nav-w') === px) return;
    root.style.setProperty('--fs-home-nav-w', px);
    bar.setAttribute('aria-valuenow', String(width));
  };
  const save = (): void => {
    try {
      localStorage.setItem(WIDTH, `${width}px`);
      localStorage.setItem(HIDDEN, root.classList.contains('is-nav-hidden') ? '1' : '0');
    } catch { return; }
  };
  const hide = (on: boolean): void => { setClass(root, 'is-nav-hidden', on); save(); };
  try {
    const kept = parseFloat(localStorage.getItem(WIDTH) ?? '');
    if (Number.isFinite(kept)) paint(kept);
    setClass(root, 'is-nav-hidden', localStorage.getItem(HIDDEN) === '1');
  } catch { width = DEFAULT; }
  hideBtn.addEventListener('click', () => { hide(true); showBtn.focus({ preventScroll: true }); });
  showBtn.addEventListener('click', () => { hide(false); hideBtn.focus({ preventScroll: true }); });
  bar.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    bar.setPointerCapture(e.pointerId);
    const x0 = e.clientX, start = nav.getBoundingClientRect().width || width;
    setClass(bar, 'is-dragging', true);
    const end = (): void => {
      setClass(bar, 'is-dragging', false);
      bar.removeEventListener('pointermove', move);
      bar.removeEventListener('pointerup', end);
      bar.removeEventListener('pointercancel', end);
      save();
    };
    const move = (ev: PointerEvent): void => {
      const raw = start + ev.clientX - x0;
      if (raw >= COLLAPSE) { paint(raw); return; }
      paint(start);
      end();
      hide(true);
    };
    bar.addEventListener('pointermove', move);
    bar.addEventListener('pointerup', end);
    bar.addEventListener('pointercancel', end);
  });
  bar.addEventListener('dblclick', () => { paint(DEFAULT); save(); });
  bar.addEventListener('keydown', (e) => {
    const step = e.shiftKey ? 32 : 8;
    const to = e.key === 'ArrowRight' ? width + step : e.key === 'ArrowLeft' ? width - step : e.key === 'Home' ? MIN : e.key === 'End' ? MAX : e.key === 'Enter' ? DEFAULT : NaN;
    if (Number.isNaN(to)) return;
    e.preventDefault();
    paint(to);
    save();
  });
}
