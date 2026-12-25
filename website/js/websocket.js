/* Auto-reconnecting WebSocket client for real-time updates. */

window.DustbinWS = (function () {
  const BACKOFF = [1500, 3000, 6000, 10000, 15000];
  let socket = null;
  let retryIdx = 0;
  let timer = null;
  let manuallyClosed = false;
  let listeners = { open: [], close: [], message: [] };

  function emit(type, data) {
    (listeners[type] || []).forEach((fn) => {
      try { fn(data); } catch (e) { console.error(e); }
    });
  }

  function scheduleReconnect() {
    if (manuallyClosed || timer) return;
    const delay = BACKOFF[Math.min(retryIdx, BACKOFF.length - 1)];
    retryIdx = Math.min(retryIdx + 1, BACKOFF.length - 1);
    timer = setTimeout(() => {
      timer = null;
      connect();
    }, delay);
  }

  function connect() {
    disconnect(false);
    manuallyClosed = false;
    const url = window.DustbinAPI.getWsUrl();
    try {
      socket = new WebSocket(url);
    } catch (_) {
      emit("close");
      scheduleReconnect();
      return;
    }

    socket.onopen = () => {
      retryIdx = 0;
      emit("open");
    };

    socket.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        emit("message", msg);
      } catch (_) {
        // Ignore malformed payloads
      }
    };

    socket.onclose = () => {
      socket = null;
      emit("close");
      scheduleReconnect();
    };

    socket.onerror = () => {
      try { socket && socket.close(); } catch (_) {}
    };
  }

  function disconnect(permanent = true) {
    manuallyClosed = permanent;
    if (timer) {
      clearTimeout(timer);
      timer = null;
    }
    if (socket) {
      try { socket.onclose = null; socket.close(); } catch (_) {}
      socket = null;
    }
  }

  return {
    connect,
    reconnect: () => connect(),
    disconnect,
    on: (type, fn) => {
      if (listeners[type]) listeners[type].push(fn);
    },
  };
})();
