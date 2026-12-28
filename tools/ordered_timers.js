/**
 * Run timers without a delay in the order they were set.
 *
 * Home Assistant waits on one whenever it has loaded some of its texts. When
 * two of them end the other way around, it goes on without the first texts,
 * and what they label stays blank.
 */
(() => {
  const { setTimeout, clearTimeout } = window;
  const waiting = new Map();

  window.setTimeout = (callback, delay, ...args) => {
    if (delay) return setTimeout(callback, delay, ...args);
    const id = setTimeout(() => {
      // Those set before this one go first, whose own timers then have nothing left to do
      while (waiting.has(id)) {
        const [first, run] = waiting.entries().next().value;
        waiting.delete(first);
        try {
          run();
        } catch (error) {
          reportError(error);
        }
      }
    });
    waiting.set(id, () => callback(...args));
    return id;
  };

  window.clearTimeout = (id) => {
    waiting.delete(id);
    clearTimeout(id);
  };
})();
