import { Component, type ReactNode } from 'react';
import { Button } from './Button';
import { LazyRetryContext } from './lazyWithRetry';

type ErrorBoundaryState = {
  hasError: boolean;
  chunk: boolean;
  retryGeneration: number;
};

const MAX_LOCAL_CHUNK_RETRIES = 1;

export class ErrorBoundary extends Component<{ children: ReactNode }, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false, chunk: false, retryGeneration: 0 };

  static getDerivedStateFromError(error: unknown): Partial<ErrorBoundaryState> {
    return {
      hasError: true,
      chunk:
        error instanceof Error &&
        /dynamically imported module|loading chunk|module script|preload css/i.test(error.message)
    };
  }

  private handleLocalRetry = () => {
    this.setState((current) => ({
      hasError: false,
      chunk: false,
      retryGeneration: current.retryGeneration + 1
    }));
  };

  render() {
    if (this.state.hasError) {
      const offline = typeof navigator !== 'undefined' && navigator.onLine === false;
      const canRetryLocally =
        !this.state.chunk || this.state.retryGeneration < MAX_LOCAL_CHUNK_RETRIES;

      return (
        <div
          role="alert"
          className="alert-error rounded-lg border border-theme-status-error-border px-4 py-6 text-sm"
        >
          <p>
            {this.state.chunk && offline
              ? 'This screen is not available offline.'
              : 'This screen could not be loaded.'}
          </p>
          {this.state.chunk ? (
            <p className="mt-2 text-xs">
              Reloading fetches the latest portal bundle and discards any unsaved form edits on this page.
            </p>
          ) : null}
          <div className="mt-3 flex flex-wrap gap-2">
            {canRetryLocally ? (
              <Button variant={this.state.chunk ? 'secondary' : 'primary'} onClick={this.handleLocalRetry}>
                Try again
              </Button>
            ) : null}
            {this.state.chunk ? (
              <Button onClick={() => window.location.reload()}>Reload portal</Button>
            ) : null}
          </div>
        </div>
      );
    }

    return (
      <LazyRetryContext.Provider value={this.state.retryGeneration}>
        {this.props.children}
      </LazyRetryContext.Provider>
    );
  }
}
