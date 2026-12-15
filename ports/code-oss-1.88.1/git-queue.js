// Shared by all repositories in this Git extension host. Acquire before
// spawning, release on close (including spawn errors and cancellation).
const bb10GitSlot = (() => {
  let active = 0;
  const waiting = [];
  function dispatch() {
    if (active >= 2 || !waiting.length) return;
    active++;
    const grant = waiting.shift();
    const release = () => {
      active--;
      dispatch();
    };
    grant((start) => {
      let child;
      try {
        child = start();
      } catch (error) {
        release();
        throw error;
      }
      child.once('close', release);
      return child;
    });
  }
  return () => new Promise(resolve => {
    waiting.push(resolve);
    dispatch();
  });
})();
