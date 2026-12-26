import type { Rect } from '../pdf/api';
import type { PageView, Viewer } from '../pdf/viewer';
import type { Segment } from './api';

const CODE = /\{\d+\}/g;
const skip = (ch: string): boolean => /[\s\u00ad-]/.test(ch);

/** Text with spaces, line ends and hyphens left out, and where each kept character was: a sentence on the page is cut into lines and pieces the segment does not have. */
function squeeze(text: string): { text: string; at: number[] } {
  let out = '';
  const at: number[] = [];
  for (let i = 0; i < text.length; i += 1) if (!skip(text[i])) { out += text[i]; at.push(i); }
  return { text: out, at };
}

/** Finds the page's segments in its text, in order, so a sentence that is there twice is found in its own place. */
export async function locate(viewer: Viewer, pv: PageView, segs: Segment[]): Promise<Map<string, Rect[]> | null> {
  const layer = pv.text;
  if (!layer || !segs.length) return null;
  const divs = layer.textDivs, pt = await viewer.pageText(pv.index);
  if (pv.text !== layer || !divs.length) return null;
  const whole = squeeze(pt.text), out = new Map<string, Rect[]>(), next = new Map<string, number>(), range = document.createRange();
  let last = 0;
  for (const s of segs) {
    const want = squeeze(s.source.replace(CODE, '')).text;
    if (!want) continue;
    let from = whole.text.indexOf(want, Math.max(last, next.get(want) ?? 0));
    if (from < 0) from = whole.text.indexOf(want, next.get(want) ?? 0);
    if (from < 0) continue;
    last = from + want.length;
    next.set(want, last);
    const start = whole.at[from], end = whole.at[last - 1] + 1, rects: Rect[] = [];
    for (let i = 0; i < pt.starts.length; i += 1) {
      const s0 = pt.starts[i], s1 = s0 + pt.lens[i];
      if (s1 <= start || s0 >= end) continue;
      const node = divs[i]?.firstChild;
      if (!node || node.nodeType !== Node.TEXT_NODE) continue;
      const len = node.textContent?.length ?? 0;
      range.setStart(node, Math.min(len, Math.max(0, start - s0)));
      range.setEnd(node, Math.min(len, Math.max(0, end - s0)));
      for (const r of Array.from(range.getClientRects())) {
        if (r.width < 0.5 || r.height < 0.5) continue;
        const a = viewer.toPage(pv, r.left, r.top), b = viewer.toPage(pv, r.right, r.bottom), box = { x: Math.min(a.x, b.x), y: Math.min(a.y, b.y), w: Math.abs(b.x - a.x), h: Math.abs(b.y - a.y) }, was = rects[rects.length - 1];
        if (was && Math.abs(was.y - box.y) < box.h / 2 && box.x >= was.x) { const right = Math.max(was.x + was.w, box.x + box.w), low = Math.max(was.y + was.h, box.y + box.h); was.y = Math.min(was.y, box.y); was.w = right - was.x; was.h = low - was.y; } else rects.push(box);
      }
    }
    if (rects.length) out.set(s.id, rects);
  }
  return out;
}
