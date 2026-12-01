import { describe, expect, it, vi } from 'vitest';
import { overlaps, positionHelp } from './positionHelp';
import { tooltipTiming } from './tooltipTiming';

const rect = (left: number, top: number, width: number, height: number) => ({
  left,
  top,
  right: left + width,
  bottom: top + height
});

describe('tooltip positioning', () => {
  it.each([
    [8, 8],
    [268, 8],
    [268, 590],
    [8, 590],
    [128, 330]
  ])('fits inside the gutters at (%s, %s)', (x, y) => {
    const anchor = rect(x, y, 44, 44);
    const size = { width: 240, height: 92 };
    const position = positionHelp(anchor, size, rect(0, 0, 320, 640), []);
    expect(position).toBeDefined();
    const result = rect(position!.left, position!.top, size.width, size.height);
    expect(result.left).toBeGreaterThanOrEqual(8);
    expect(result.right).toBeLessThanOrEqual(312);
    expect(result.top).toBeGreaterThanOrEqual(8);
    expect(result.bottom).toBeLessThanOrEqual(632);
    expect(overlaps(anchor, result)).toBe(false);
  });

  it('honors visual viewport offsets and skips the preferred position when obstructed', () => {
    const viewport = rect(50, 100, 320, 480);
    const anchor = rect(130, 300, 44, 44);
    const size = { width: 170, height: 60 };
    expect(positionHelp(anchor, size, viewport, [])).toEqual({ left: 58, top: 232 });
    expect(positionHelp(anchor, size, viewport, [rect(58, 240, 200, 55)])).toEqual({
      left: 58,
      top: 352
    });
  });

  it('falls back when every safe position is blocked or the anchor scrolls away', () => {
    const viewport = rect(0, 0, 320, 140);
    const anchor = rect(135, 48, 44, 44);
    expect(positionHelp(anchor, { width: 225, height: 75 }, viewport, [])).toBeUndefined();
    expect(
      positionHelp(rect(10, -80, 30, 30), { width: 160, height: 32 }, viewport, [])
    ).toBeUndefined();
  });

  it('cancels a short hover and opens at 200 ms, with a 100 ms crossing grace', () => {
    vi.useFakeTimers();
    try {
      const timer = tooltipTiming();
      const show = vi.fn();
      const close = vi.fn();
      timer.hover(show);
      vi.advanceTimersByTime(199);
      timer.leave(close);
      vi.advanceTimersByTime(99);
      expect(show).not.toHaveBeenCalled();
      expect(close).not.toHaveBeenCalled();
      timer.cancel();
      timer.hover(show);
      vi.advanceTimersByTime(200);
      expect(show).toHaveBeenCalledTimes(1);
      timer.leave(close);
      vi.advanceTimersByTime(100);
      expect(close).toHaveBeenCalledTimes(1);
      expect(vi.getTimerCount()).toBe(0);
    } finally {
      vi.useRealTimers();
    }
  });
});
