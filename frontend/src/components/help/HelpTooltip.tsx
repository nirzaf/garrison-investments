import { Info } from 'lucide-react';
import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from 'react';

import { selectTooltip } from '../../guidance/selectors';
import type { HelpId } from '../../guidance/registry';
import type { HelpEntry } from '../../guidance/types';
import { useGuidance } from './guidanceContext';
import { positionHelp, safeGutter } from './positionHelp';
import { tooltipTiming } from './tooltipTiming';

export function HelpTooltip({
  topic,
  authorized = true,
  reserve = false
}: {
  topic: HelpId;
  authorized?: boolean;
  reserve?: boolean;
}) {
  const { portal, eligibility } = useGuidance(authorized);
  const entry = selectTooltip(topic, eligibility);
  if (!entry || !portal)
    return reserve ? <span className="help-info-trigger invisible" aria-hidden="true" /> : null;
  return <Tooltip key={`${portal.viewKey}:${topic}`} entry={entry} own={portal.setActiveTooltip} />;
}

function place(anchor: HTMLButtonElement, box: HTMLDivElement) {
  const visual = window.visualViewport;
  const left = visual?.offsetLeft ?? 0;
  const top = visual?.offsetTop ?? 0;
  const width = visual?.width ?? document.documentElement.clientWidth;
  const height = visual?.height ?? document.documentElement.clientHeight;
  box.style.maxWidth = `${Math.max(0, width - 2 * safeGutter)}px`;
  const viewport = { left, top, right: left + width, bottom: top + height };
  const avoid = Array.from(document.querySelectorAll('[data-help-avoid]'))
    .filter((control) => control.getClientRects().length)
    .map((control) => control.getBoundingClientRect());
  const focused = document.activeElement;
  if (focused !== anchor && focused?.matches('input, select, textarea, [contenteditable]')) {
    avoid.push(focused.getBoundingClientRect());
  }
  const position = positionHelp(
    anchor.getBoundingClientRect(),
    { width: box.offsetWidth, height: box.offsetHeight },
    viewport,
    avoid
  );
  if (!position) return false;
  box.style.left = `${position.left}px`;
  box.style.top = `${position.top}px`;
  box.style.visibility = 'visible';
  return true;
}

function Tooltip({
  entry,
  own
}: {
  entry: HelpEntry;
  own: (next: (() => void) | null, previous?: () => void) => void;
}) {
  const id = useId();
  const anchor = useRef<HTMLButtonElement>(null);
  const popup = useRef<HTMLDivElement>(null);
  const inline = useRef<HTMLDivElement>(null);
  const [timing] = useState(tooltipTiming);
  const [open, setOpen] = useState(false);
  const [fallback, setFallback] = useState(false);
  const pointer = useRef('');
  const keyboardFocus = useRef(false);
  const supported = typeof HTMLElement.prototype.showPopover === 'function';

  const hide = useCallback(() => {
    timing.cancel();
    const box = popup.current;
    if (supported && box?.matches(':popover-open')) {
      box.style.visibility = 'hidden';
      box.hidePopover();
    }
    setOpen(false);
    setFallback(false);
  }, [supported, timing]);

  function show() {
    const trigger = anchor.current;
    const box = popup.current;
    if (!supported || !trigger?.getClientRects().length || !box?.isConnected) return false;
    if (box.matches(':popover-open')) return true;
    box.showPopover();
    if (!place(trigger, box)) {
      box.hidePopover();
      return false;
    }
    own(hide);
    setOpen(true);
    return true;
  }

  useEffect(() => timing.cancel, [timing]);
  useLayoutEffect(() => {
    if (!open && !fallback) return;
    const trigger = anchor.current!;
    const box = popup.current!;
    const dialog = trigger.closest('dialog');
    let frame: number | undefined;
    const update = () => {
      if (frame !== undefined) return;
      frame = requestAnimationFrame(() => {
        frame = undefined;
        if (!place(trigger, box)) hide();
      });
    };
    const visual = window.visualViewport;
    const observer = open ? new ResizeObserver(update) : undefined;
    observer?.observe(trigger);
    observer?.observe(box);
    const visibleAnchor = open
      ? new IntersectionObserver(([entry]) => {
          if (!entry?.isIntersecting) hide();
        })
      : undefined;
    visibleAnchor?.observe(trigger);
    if (open) {
      window.addEventListener('resize', update);
      window.addEventListener('scroll', update, { capture: true, passive: true });
      visual?.addEventListener('scroll', update);
      visual?.addEventListener('resize', update);
    }
    function dismiss(event: Event) {
      if (event instanceof KeyboardEvent) {
        if (
          event.key !== 'Escape' ||
          (fallback &&
            !anchor.current?.contains(document.activeElement) &&
            !inline.current?.contains(document.activeElement))
        )
          return;
        event.preventDefault();
        event.stopPropagation();
      } else if (
        event.target instanceof Node &&
        (trigger.contains(event.target) ||
          box.contains(event.target) ||
          inline.current?.contains(event.target))
      ) {
        return;
      }
      hide();
    }
    document.addEventListener('pointerdown', dismiss, true);
    document.addEventListener('keydown', dismiss, true);
    dialog?.addEventListener('close', hide);
    return () => {
      if (frame !== undefined) cancelAnimationFrame(frame);
      observer?.disconnect();
      visibleAnchor?.disconnect();
      window.removeEventListener('scroll', update, true);
      window.removeEventListener('resize', update);
      visual?.removeEventListener('scroll', update);
      visual?.removeEventListener('resize', update);
      document.removeEventListener('pointerdown', dismiss, true);
      document.removeEventListener('keydown', dismiss, true);
      dialog?.removeEventListener('close', hide);
      own(null, hide);
    };
  }, [open, fallback, hide, own]);

  function leave() {
    timing.leave(() => {
      if (
        !keyboardFocus.current &&
        !popup.current?.matches(':hover') &&
        !anchor.current?.matches(':hover')
      )
        hide();
    });
  }

  return (
    <div className="inline-flex max-w-full flex-wrap items-center gap-1">
      <button
        ref={anchor}
        type="button"
        className="help-info-trigger"
        aria-label={`About ${entry.label}`}
        aria-describedby={id}
        aria-controls={!supported || fallback ? `${id}-inline` : undefined}
        aria-expanded={!supported || fallback ? fallback : undefined}
        onPointerDown={(event) => {
          pointer.current = event.pointerType;
          timing.cancel();
        }}
        onPointerEnter={(event) => {
          if (event.pointerType === 'mouse') timing.hover(show);
        }}
        onPointerLeave={(event) => {
          if (event.pointerType === 'mouse') leave();
        }}
        onFocus={(event) => {
          keyboardFocus.current =
            pointer.current !== 'touch' && event.currentTarget.matches(':focus-visible');
          if (keyboardFocus.current) show();
        }}
        onBlur={() => {
          pointer.current = '';
          keyboardFocus.current = false;
          leave();
        }}
        onClick={() => {
          timing.cancel();
          if (fallback || (supported && popup.current?.matches(':popover-open'))) hide();
          else if (!show()) {
            own(hide);
            setFallback(true);
          }
        }}
      >
        <Info size={16} aria-hidden="true" />
      </button>
      <div
        ref={popup}
        id={id}
        role="tooltip"
        tabIndex={-1}
        popover={supported ? 'manual' : undefined}
        hidden={!supported}
        className="help-tooltip"
        onPointerEnter={timing.cancel}
        onPointerLeave={leave}
      >
        {entry.text}
      </div>
      {fallback && (
        <div
          ref={inline}
          id={`${id}-inline`}
          role="region"
          aria-label={entry.label}
          className="help-disclosure w-full"
        >
          {entry.text}
        </div>
      )}
    </div>
  );
}
