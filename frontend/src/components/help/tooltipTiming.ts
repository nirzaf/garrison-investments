export function tooltipTiming() {
  let timer: ReturnType<typeof setTimeout> | undefined;
  function cancel() {
    clearTimeout(timer);
    timer = undefined;
  }
  function schedule(callback: () => void, delay: number) {
    cancel();
    timer = setTimeout(() => {
      timer = undefined;
      callback();
    }, delay);
  }
  return {
    cancel,
    hover: (callback: () => void) => schedule(callback, 200),
    leave: (callback: () => void) => schedule(callback, 100)
  };
}
