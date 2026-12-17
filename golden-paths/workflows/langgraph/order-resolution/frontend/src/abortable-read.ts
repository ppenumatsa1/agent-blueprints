// Allow scale-from-zero startup without retrying authenticated reads.
export const studioReadTimeoutMs = 60_000;

/** Also bounds adapters that do not settle when their AbortSignal is cancelled. */
export function abortableRead<T>(promise: Promise<T>, signal: AbortSignal): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const aborted = () => reject(new Error("Read cancelled or timed out."));
    if (signal.aborted) {
      void promise.catch(() => undefined);
      aborted();
      return;
    }
    signal.addEventListener("abort", aborted, { once: true });
    promise.then(resolve, reject).finally(() => signal.removeEventListener("abort", aborted));
  });
}
