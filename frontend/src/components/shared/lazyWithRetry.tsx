import {
  createContext,
  lazy,
  useContext,
  type ComponentProps,
  type ComponentType,
  type LazyExoticComponent
} from 'react';

export const LazyRetryContext = createContext(0);

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export function lazyWithRetry<T extends ComponentType<any>>(
  loader: () => Promise<{ default: T }>
): ComponentType<ComponentProps<T>> {
  let resolved: T | null = null;
  let cachedGeneration = -1;
  let cachedLazy: LazyExoticComponent<T> | null = null;

  return function RetryableLazy(props: ComponentProps<T>) {
    const generation = useContext(LazyRetryContext);
    if (resolved) {
      const Resolved = resolved;
      return <Resolved {...props} />;
    }
    if (!cachedLazy || cachedGeneration !== generation) {
      cachedGeneration = generation;
      cachedLazy = lazy(() =>
        loader().then((module) => {
          resolved = module.default;
          return module;
        })
      );
    }
    const LazyComponent = cachedLazy;
    return <LazyComponent {...props} />;
  };
}
