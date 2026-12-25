/* Smart Dustbin custom web application controller. */

(function () {
  const $ = (id) => document.getElementById(id);

  const state = {
    device: {
      device_id: "smartdustbin-001",
      device_name: "Smart Dustbin",
      online: false,
      mode: "AUTO",
      manual_override: false,
      effective_state: "AUTO",
      lid_state: "CLOSED",
      led_state: false,
      distance: null,
      detected: false,
      close_delay: 3,
      detection_distance: 20,
      servo_open_angle: 90,
      servo_close_angle: 0,
      config_version: 1,
      wifi_connected: false,
      mqtt_connected: false,
      last_seen: null,
    },
    settings: null,
    historyTab: "activity",
    historyPage: 1,
    historyLimit: 15,
    wsConnected: false,
    commandBusy: false,
  };

  const ACTIVITY_TYPES = [
    "AUTO_LID_OPEN",
    "AUTO_LID_CLOSE",
    "MANUAL_LID_OPEN",
    "MANUAL_LID_CLOSE",
    "MODE_CHANGED",
    "OVERRIDE_ACTIVATED",
    "OVERRIDE_DEACTIVATED",
  ];
  const SYSTEM_TYPES = [
    "DEVICE_ONLINE",
    "DEVICE_OFFLINE",
    "CONFIG_SYNC_FAILED",
  ];

  // Theme setup
  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("smartdustbin_theme", theme);
    $("themeIcon").textContent = theme === "dark" ? "☀" : "☾";
    $("themeLabel").textContent = theme === "dark" ? "Light" : "Dark";
  }

  function toast(message, kind = "info") {
    const el = document.createElement("div");
    el.className = `toast toast-${kind}`;
    el.textContent = message;
    $("toastContainer").appendChild(el);
    setTimeout(() => el.remove(), 3500);
  }

  function formatDate(iso) {
    if (!iso) return "Never";
    const d = new Date(iso.endsWith("Z") || iso.includes("T") ? iso : iso.replace(" ", "T") + "Z");
    return isNaN(d.getTime()) ? String(iso) : d.toLocaleString();
  }

  // Render Dashboard
  function renderDevice() {
    const d = state.device;
    const online = Boolean(d.online);

    $("deviceName").textContent = d.device_name || "Smart Dustbin";
    $("deviceIdText").textContent = d.device_id || "smartdustbin-001";
    $("infoDeviceId").textContent = d.device_id || "smartdustbin-001";
    $("infoCfgVersion").textContent = `v${d.config_version || 1}`;

    const onlineBadge = $("onlineBadge");
    onlineBadge.textContent = online ? "Device: Online" : "Device: Offline";
    onlineBadge.className = `pill ${online ? "pill-ok" : "pill-off"}`;

    $("offlineBanner").classList.toggle("hidden", online);

    // Effective mode badge (never conflate mode with lid position)
    const eff = d.effective_state || (d.mode === "MANUAL" ? "MANUAL" : (d.manual_override ? "AUTO_OVERRIDE" : "AUTO"));
    const modeBadge = $("modeBadge");
    modeBadge.textContent = eff.replace("_", " ");
    modeBadge.className = `badge ${eff === "AUTO" ? "badge-auto" : (eff === "AUTO_OVERRIDE" ? "badge-override" : "badge-manual")}`;

    // Override notice
    const showOverride = d.mode === "AUTO" && Boolean(d.manual_override);
    $("overrideBanner").classList.toggle("hidden", !showOverride);
    if (showOverride) {
      $("overrideDetail").textContent = `Lid manually held ${d.lid_state}. Click "Return to Auto" to resume ultrasonic control.`;
    }

    // Lid visual & LED
    const isOpen = d.lid_state === "OPEN";
    $("binLidGroup").classList.toggle("open", isOpen);
    $("svgLedDot").classList.toggle("on", Boolean(d.led_state));
    $("lidStateText").textContent = d.lid_state || "UNKNOWN";
    $("ledText").textContent = d.led_state ? "ON" : "OFF";
    $("closeDelayText").textContent = `${d.close_delay ?? 3} s`;
    $("wifiText").textContent = d.wifi_connected ? "Connected" : "Disconnected";
    $("mqttText").textContent = d.mqtt_connected ? "Connected" : "Disconnected";
    $("lastSeenText").textContent = d.last_seen
      ? `${online ? "Updated" : "Last seen"}: ${formatDate(d.last_seen)}`
      : "Waiting for telemetry...";

    // Ultrasonic distance
    const dist = d.distance;
    const threshold = Number(d.detection_distance ?? 20);
    $("distanceValue").textContent = (dist !== null && dist !== undefined) ? Number(dist).toFixed(1) : "--";
    const pct = (dist !== null && dist !== undefined) ? Math.min(100, Math.max(0, Number(dist))) : 0;
    const bar = $("distanceBar");
    bar.style.width = `${pct}%`;
    bar.classList.toggle("detected", Boolean(d.detected));
    $("thresholdMark").style.left = `${Math.min(100, Math.max(0, threshold))}%`;
    $("thresholdLabel").textContent = `Trigger ≤ ${threshold} cm`;

    const detBadge = $("detectBadge");
    detBadge.textContent = d.detected ? "Object Detected" : "Clear";
    detBadge.className = `badge ${d.detected ? "badge-auto" : "badge-muted"}`;

    // Mode buttons
    $("btnModeAuto").classList.toggle("active", d.mode === "AUTO");
    $("btnModeManual").classList.toggle("active", d.mode === "MANUAL");

    // Disable live control commands when offline or busy
    const disableCtrl = !online || state.commandBusy;
    $("btnModeAuto").disabled = disableCtrl;
    $("btnModeManual").disabled = disableCtrl;
    $("btnLidOpen").disabled = disableCtrl;
    $("btnLidClose").disabled = disableCtrl;
    $("btnReturnAuto").disabled = disableCtrl || (!d.manual_override && d.mode === "AUTO");
    $("btnBannerRelease").disabled = disableCtrl;
  }

  function renderSettings(cfg) {
    if (!cfg) return;
    state.settings = cfg;
    $("cfgDistance").value = cfg.detection_distance;
    $("cfgDelay").value = cfg.close_delay;
    $("cfgOpenAngle").value = cfg.servo_open_angle;
    $("cfgCloseAngle").value = cfg.servo_close_angle;
    $("infoCfgVersion").textContent = `v${cfg.config_version || 1}`;

    const sync = $("syncBadge");
    const s = cfg.sync_status || "PENDING";
    sync.textContent = s;
    sync.className = `badge ${s === "SYNCED" ? "badge-auto" : (s === "REJECTED" ? "badge-err" : "badge-warn")}`;
    sync.title = cfg.last_error || "";
  }

  // Send command wrapper with debounce & feedback
  async function runCommand(fn, successMsg) {
    if (!state.device.online) {
      toast("Device is offline. Command was not sent.", "err");
      return;
    }
    state.commandBusy = true;
    renderDevice();
    try {
      await fn();
      $("ackBadge").textContent = "Awaiting ESP32 ACK...";
      toast(successMsg, "info");
    } catch (err) {
      toast(err.message || "Command failed", "err");
    } finally {
      setTimeout(() => {
        state.commandBusy = false;
        renderDevice();
      }, 350);
    }
  }

  // Load initial data
  async function loadStatus() {
    try {
      const res = await window.DustbinAPI.getStatus();
      if (res && res.data) {
        state.device = Object.assign({}, state.device, res.data);
        renderDevice();
      }
    } catch (err) {
      state.device.online = false;
      renderDevice();
    }
  }

  async function loadSettings() {
    try {
      const res = await window.DustbinAPI.getSettings();
      if (res && res.data) renderSettings(res.data);
    } catch (_) {}
  }

  // History
  function populateTypeFilter() {
    const sel = $("filterType");
    const types = state.historyTab === "activity" ? ACTIVITY_TYPES : SYSTEM_TYPES;
    sel.innerHTML = '<option value="">All events</option>' +
      types.map((t) => `<option value="${t}">${t.replace(/_/g, " ")}</option>`).join("");
  }

  async function loadHistory() {
    const head = $("historyHead");
    const body = $("historyBody");
    const params = { page: state.historyPage, limit: state.historyLimit };
    if ($("filterFrom").value) params.from = $("filterFrom").value;
    if ($("filterTo").value) params.to = $("filterTo").value;
    if ($("filterType").value) params.event_type = $("filterType").value;

    const isAct = state.historyTab === "activity";
    head.innerHTML = isAct
      ? "<tr><th>Time</th><th>Event</th><th>Mode</th><th>Lid</th><th>Description</th></tr>"
      : "<tr><th>Time</th><th>Event</th><th>Description</th></tr>";

    try {
      const res = isAct
        ? await window.DustbinAPI.getHistory(params)
        : await window.DustbinAPI.getEvents(params);
      const items = (res && res.data && res.data.items) || [];
      if (!items.length) {
        body.innerHTML = `<tr><td colspan="${isAct ? 5 : 3}" class="muted center">No records found.</td></tr>`;
      } else {
        body.innerHTML = items.map((row) => isAct
          ? `<tr>
               <td>${formatDate(row.created_at)}</td>
               <td><code>${row.event_type}</code></td>
               <td>${row.operating_mode}</td>
               <td>${row.lid_state}</td>
               <td>${row.description}</td>
             </tr>`
          : `<tr>
               <td>${formatDate(row.created_at)}</td>
               <td><code>${row.event_type}</code></td>
               <td>${row.description}</td>
             </tr>`
        ).join("");
      }
      $("pageLabel").textContent = `Page ${state.historyPage}`;
      $("btnPrevPage").disabled = state.historyPage <= 1;
      $("btnNextPage").disabled = items.length < state.historyLimit;
    } catch (err) {
      body.innerHTML = `<tr><td colspan="${isAct ? 5 : 3}" class="inline-err center">Failed to load: ${err.message}</td></tr>`;
    }
  }

  // Analytics
  async function loadAnalytics() {
    try {
      const res = await window.DustbinAPI.getStats();
      const s = (res && res.data) || {};
      $("statToday").textContent = s.openings_today ?? 0;
      $("statWeek").textContent = s.openings_week ?? 0;
      $("statAuto").textContent = s.auto_openings ?? 0;
      $("statManual").textContent = s.manual_openings ?? 0;
      $("statEventsWeek").textContent = `${s.system_events_week ?? 0} system events (7d)`;
      window.DustbinCharts.renderDailyChart($("chartDaily"), s.daily || []);
      window.DustbinCharts.renderSplitChart($("chartSplit"), s.auto_openings, s.manual_openings);
    } catch (err) {
      toast("Failed to load analytics: " + err.message, "err");
    }
  }

  // Navigation
  function switchView(viewName) {
    document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
    document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
    $(`view-${viewName}`).classList.add("active");
    document.querySelector(`.nav-btn[data-view="${viewName}"]`).classList.add("active");
    if (viewName === "history") loadHistory();
    if (viewName === "analytics") loadAnalytics();
    if (viewName === "settings") loadSettings();
  }

  // WebSocket hooks
  function setupWebSocket() {
    window.DustbinWS.on("open", () => {
      state.wsConnected = true;
      const b = $("wsBadge");
      b.textContent = "WS: Live";
      b.className = "pill pill-ok";
      loadStatus();
    });

    window.DustbinWS.on("close", () => {
      state.wsConnected = false;
      const b = $("wsBadge");
      b.textContent = "WS: Reconnecting";
      b.className = "pill pill-warn";
    });

    window.DustbinWS.on("message", (msg) => {
      if (!msg || !msg.type) return;
      if (msg.type === "status" && msg.payload) {
        state.device = Object.assign({}, state.device, msg.payload);
        renderDevice();
      } else if (msg.type === "distance" && msg.payload) {
        state.device.distance = msg.payload.distance;
        state.device.detected = Boolean(msg.payload.detected);
        state.device.online = true;
        renderDevice();
      } else if (msg.type === "availability" && msg.payload) {
        state.device.online = Boolean(msg.payload.online);
        state.device.last_seen = msg.payload.last_seen || state.device.last_seen;
        if (!state.device.online) {
          state.device.wifi_connected = false;
          state.device.mqtt_connected = false;
        }
        renderDevice();
      } else if (msg.type === "settings" && msg.payload) {
        renderSettings(msg.payload);
      } else if (msg.type === "ack" && msg.payload) {
        const ack = msg.payload;
        $("ackBadge").textContent = `${ack.type}: ${ack.status}`;
        toast(
          `${ack.type} ${ack.status}: ${ack.message || ""}`,
          ack.status === "APPLIED" ? "ok" : (ack.status === "REJECTED" ? "err" : "info")
        );
        if (ack.type === "CONFIG") loadSettings();
      }
    });

    window.DustbinWS.connect();
  }

  // Bind DOM events
  function bindEvents() {
    document.querySelectorAll(".nav-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });

    $("themeToggle").addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme") || "dark";
      applyTheme(current === "dark" ? "light" : "dark");
    });

    $("btnModeAuto").addEventListener("click", () =>
      runCommand(() => window.DustbinAPI.setMode("AUTO"), "Switching to Automatic Mode...")
    );
    $("btnModeManual").addEventListener("click", () =>
      runCommand(() => window.DustbinAPI.setMode("MANUAL"), "Switching to Manual Mode...")
    );
    $("btnLidOpen").addEventListener("click", () =>
      runCommand(() => window.DustbinAPI.commandLid("OPEN"), "Sending Open command...")
    );
    $("btnLidClose").addEventListener("click", () =>
      runCommand(() => window.DustbinAPI.commandLid("CLOSE"), "Sending Close command...")
    );
    $("btnReturnAuto").addEventListener("click", () =>
      runCommand(() => window.DustbinAPI.commandOverride("RELEASE"), "Returning to Automatic control...")
    );
    $("btnBannerRelease").addEventListener("click", () =>
      runCommand(() => window.DustbinAPI.commandOverride("RELEASE"), "Returning to Automatic control...")
    );

    // History tabs & pagination
    $("tabActivity").addEventListener("click", () => {
      state.historyTab = "activity";
      state.historyPage = 1;
      $("tabActivity").classList.add("active");
      $("tabEvents").classList.remove("active");
      populateTypeFilter();
      loadHistory();
    });
    $("tabEvents").addEventListener("click", () => {
      state.historyTab = "events";
      state.historyPage = 1;
      $("tabEvents").classList.add("active");
      $("tabActivity").classList.remove("active");
      populateTypeFilter();
      loadHistory();
    });
    $("btnApplyFilter").addEventListener("click", () => { state.historyPage = 1; loadHistory(); });
    $("btnPrevPage").addEventListener("click", () => { if (state.historyPage > 1) { state.historyPage--; loadHistory(); } });
    $("btnNextPage").addEventListener("click", () => { state.historyPage++; loadHistory(); });

    // Settings form
    $("settingsForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = $("settingsError");
      errBox.classList.add("hidden");

      const cfg = {
        detection_distance: Number($("cfgDistance").value),
        close_delay: Number($("cfgDelay").value),
        servo_open_angle: Math.round(Number($("cfgOpenAngle").value)),
        servo_close_angle: Math.round(Number($("cfgCloseAngle").value)),
      };

      if (cfg.servo_open_angle === cfg.servo_close_angle) {
        errBox.textContent = "Servo open and close angles must be different.";
        errBox.classList.remove("hidden");
        return;
      }

      try {
        const res = await window.DustbinAPI.saveSettings(cfg);
        if (res && res.data) renderSettings(res.data);
        toast(
          res.device_online
            ? "Settings saved. Waiting for ESP32 confirmation..."
            : "Settings saved as PENDING (will sync when ESP32 reconnects).",
          "ok"
        );
      } catch (err) {
        errBox.textContent = err.message;
        errBox.classList.remove("hidden");
      }
    });

    $("btnSaveApiBase").addEventListener("click", () => {
      const updated = window.DustbinAPI.setBaseUrl($("cfgApiBase").value);
      $("cfgApiBase").value = updated;
      toast(`Backend URL set to ${updated}`, "info");
      window.DustbinWS.reconnect();
      loadStatus();
      loadSettings();
    });
  }

  // Init
  applyTheme(localStorage.getItem("smartdustbin_theme") || "dark");
  $("cfgApiBase").value = window.DustbinAPI.getBaseUrl();
  populateTypeFilter();
  bindEvents();
  renderDevice();
  loadStatus();
  loadSettings();
  setupWebSocket();

  // Browser connectivity events (never queue offline commands)
  window.addEventListener("offline", () => {
    state.device.online = false;
    renderDevice();
    toast("Browser offline. Live controls disabled.", "err");
  });
  window.addEventListener("online", () => {
    toast("Network restored. Reconnecting...", "info");
    loadStatus();
    window.DustbinWS.reconnect();
  });

  // Register PWA Service Worker
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("service-worker.js").catch((err) => {
        console.warn("Service worker registration failed:", err);
      });
    });
  }
})();
