export type HelpRect = { left: number; top: number; right: number; bottom: number };
export type HelpSize = { width: number; height: number };
export const safeGutter = 8;
const gap = 8;

export function overlaps(a: HelpRect, b: HelpRect): boolean {
  return a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
}

export function positionHelp(
  anchor: HelpRect,
  size: HelpSize,
  viewport: HelpRect,
  avoid: readonly HelpRect[]
): { left: number; top: number } | undefined {
  const left = viewport.left + safeGutter;
  const top = viewport.top + safeGutter;
  const right = viewport.right - safeGutter;
  const bottom = viewport.bottom - safeGutter;
  if (size.width > right - left || size.height > bottom - top || !overlaps(anchor, viewport))
    return;
  const alignedLeft = Math.max(left, Math.min(right - size.width, anchor.right - size.width));
  const alignedTop = Math.max(top, Math.min(bottom - size.height, anchor.top));
  const before = [anchor.left - gap - size.width, alignedTop];
  const after = [anchor.right + gap, alignedTop];
  const leftSpace = anchor.left - left;
  const rightSpace = right - anchor.right;
  const sides = leftSpace > rightSpace ? [before, after] : [after, before];
  for (const [x, y] of [
    [alignedLeft, anchor.top - gap - size.height],
    [alignedLeft, anchor.bottom + gap],
    ...sides
  ]) {
    const bounds = { left: x, right: x + size.width, top: y, bottom: y + size.height };
    if (
      x >= left &&
      y >= top &&
      bounds.right <= right &&
      bounds.bottom <= bottom &&
      !avoid.some((candidate) => overlaps(candidate, bounds))
    )
      return { left: x, top: y };
  }
}
