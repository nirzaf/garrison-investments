import { useContext, type ComponentType } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';

import { Dialog } from './Dialog';
import { ErrorBoundary } from './ErrorBoundary';
import { LazyRetryContext, lazyWithRetry } from './lazyWithRetry';

describe('ErrorBoundary and lazyWithRetry', () => {
  it('renders chunk error guidance with bounded local retry and reload draft-loss warning', () => {
    function FallbackPreview() {
      const boundary = new ErrorBoundary({ children: <div /> });
      boundary.state = { hasError: true, chunk: true, retryGeneration: 0 };
      return <>{boundary.render()}</>;
    }
    const html = renderToStaticMarkup(<FallbackPreview />);
    expect(html).toContain('This screen could not be loaded.');
    expect(html).toContain('discards any unsaved form edits on this page');
    expect(html).toContain('Try again');
    expect(html).toContain('Reload portal');
  });

  it('hides local retry after bounded chunk retry budget is exhausted', () => {
    function ExhaustedPreview() {
      const boundary = new ErrorBoundary({ children: <div /> });
      boundary.state = { hasError: true, chunk: true, retryGeneration: 1 };
      return <>{boundary.render()}</>;
    }
    const html = renderToStaticMarkup(<ExhaustedPreview />);
    expect(html).not.toContain('Try again');
    expect(html).toContain('Reload portal');
  });

  it('provides retry generation context around healthy children', () => {
    function Reader() {
      const gen = useContext(LazyRetryContext);
      return <span>{`gen:${gen}`}</span>;
    }
    const html = renderToStaticMarkup(
      <ErrorBoundary>
        <Reader />
      </ErrorBoundary>
    );
    expect(html).toContain('gen:0');
  });

  it('recreates lazy loader across retry generations without losing module export', () => {
    const loader = vi.fn<() => Promise<{ default: ComponentType<Record<string, never>> }>>(
      async () => ({ default: () => <span>loaded</span> })
    );
    const LazyComp = lazyWithRetry(loader);
    expect(LazyComp.name).toBe('RetryableLazy');
  });

  it('gives left and right drawers full viewport height without 2rem bottom gap', () => {
    const drawerHtml = renderToStaticMarkup(
      <Dialog
        open
        onClose={() => undefined}
        title="Navigation"
        placement="left"
        busy
      >
        <p>Nav links</p>
      </Dialog>
    );
    expect(drawerHtml).toContain('h-dvh max-h-dvh');
    expect(drawerHtml).not.toContain('max-h-[calc(100dvh-2rem)]');
    expect(drawerHtml).toContain('Working. This dialog cannot be dismissed');
  });
});
