import { setStyleVar } from '../ui/dom';

const SPARE = 6;

/** A list of same-height rows that keeps only the rows in view, plus a few, in the page. Row n always lives in slot n % pool, so scrolling by one row patches one node. */
export class WindowedList {
  private readonly slots: HTMLElement[] = [];
  private readonly shown: number[] = [];
  private count = 0;
  private height = 0;

  constructor(readonly scroller: HTMLElement, private readonly tall: HTMLElement, private readonly rowH: number, private readonly create: () => HTMLElement, private readonly paint: (node: HTMLElement, index: number) => void) {
    scroller.addEventListener('scroll', () => this.place(false), { passive: true });
    new ResizeObserver(() => { this.height = scroller.clientHeight; this.place(false); }).observe(scroller);
  }

  setCount(n: number): void {
    if (n !== this.count) { this.count = n; setStyleVar(this.tall, 'height', `${n * this.rowH}px`); }
    this.place(true);
  }

  /** Paints again whatever is in view, or only row `index` when it is. */
  refresh(index?: number): void {
    if (index === undefined) { this.place(true); return; }
    const at = this.shown.indexOf(index);
    if (at >= 0) this.paint(this.slots[at], index);
  }

  ensure(index: number): void {
    if (index < 0) return;
    const top = index * this.rowH, view = this.height || this.scroller.clientHeight, s = this.scroller.scrollTop;
    if (top < s) this.scroller.scrollTop = Math.max(0, top - this.rowH);
    else if (top + this.rowH > s + view) this.scroller.scrollTop = top + 2 * this.rowH - view;
    this.place(false);
  }

  private place(all: boolean): void {
    if (!this.height) return;
    const need = Math.ceil(this.height / this.rowH) + SPARE;
    if (this.slots.length < need) {
      this.slots.forEach((n) => { n.hidden = true; });
      this.shown.fill(-1);
      while (this.slots.length < need) { const n = this.create(); n.hidden = true; this.tall.appendChild(n); this.slots.push(n); this.shown.push(-1); }
    }
    const pool = this.slots.length;
    const from = Math.max(0, Math.min(Math.floor(this.scroller.scrollTop / this.rowH) - SPARE / 2, this.count - pool));
    for (let i = from; i < from + pool; i += 1) {
      const slot = i % pool, node = this.slots[slot], on = i < this.count;
      if (!on) { if (!node.hidden) node.hidden = true; this.shown[slot] = -1; continue; }
      if (this.shown[slot] === i && !all) continue;
      if (this.shown[slot] !== i) { node.style.transform = `translateY(${i * this.rowH}px)`; this.shown[slot] = i; }
      if (node.hidden) node.hidden = false;
      this.paint(node, i);
    }
  }
}
