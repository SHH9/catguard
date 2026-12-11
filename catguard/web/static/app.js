/* CatGuard Portal — Live Zone Editor, Telemetry, Web Audio Hiss Monitor & Reports */

(() => {
  "use strict";

  const ZONE_PALETTE = ["#f59e0b", "#38bdf8", "#34d399", "#fb7185", "#fb923c"];

  const state = {
    zones: [],
    settings: null,
    status: null,
    telemetry: null,
    isDemo: false,
    demoNight: true,
    demoPatrol: false,
    browserAudio: false,
    audioCtx: null,
    lastHissSeq: -1,
    lastEventSeq: -1,

    // Interactive polygon editor
    drawMode: null, // null | "deter" | "exclude"
    draftPoints: [],
    mousePos: null,
    editVertices: false,
    draggingVertex: null, // { zoneIndex, pointIndex }

    // Modal state
    modalEventId: null,
  };

  const $ = (id) => document.getElementById(id);

  // ==================== TOAST ====================

  let toastTimer = null;
  function showToast(message) {
    const el = $("toast");
    el.textContent = message;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      el.hidden = true;
    }, 2800);
  }

  // ==================== API HELPERS ====================

  async function api(path, options = {}) {
    const res = await fetch(path, {
      headers: options.body instanceof FormData ? undefined : { "Content-Type": "application/json" },
      ...options,
    });
    if (!res.ok) {
      const txt = await res.text();
      throw new Error(txt || `HTTP ${res.status}`);
    }
    const ct = res.headers.get("content-type") || "";
    return ct.includes("application/json") ? res.json() : res.text();
  }

  // ==================== SERVER WAV + WEB AUDIO HISS PLAYER ====================

  let activeAudioEl = null;
  function playBrowserHiss(profile = "angry_cat_spit", volume = 0.85, forcePlay = false) {
    if (!forcePlay && !state.browserAudio) return;
    const vol = Math.max(0.05, Math.min(1.0, Number(volume) || 0.85));
    try {
      if (activeAudioEl) {
        activeAudioEl.pause();
      }
      const cacheBust = profile === "custom" ? `?t=${Date.now()}` : "";
      const audio = new Audio(`/api/sounds/${encodeURIComponent(profile)}.wav${cacheBust}`);
      audio.volume = vol;
      activeAudioEl = audio;
      audio.play().catch((err) => {
        console.warn("WAV playback blocked or unavailable:", err);
      });
    } catch (err) {
      console.warn("Browser hiss audio failed:", err);
    }
  }

  function encodePcmToWav(float32Samples, sampleRate) {
    const numSamples = float32Samples.length;
    const buffer = new ArrayBuffer(44 + numSamples * 2);
    const view = new DataView(buffer);
    const writeStr = (off, s) => {
      for (let i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i));
    };
    writeStr(0, "RIFF");
    view.setUint32(4, 36 + numSamples * 2, true);
    writeStr(8, "WAVE");
    writeStr(12, "fmt ");
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true); // PCM
    view.setUint16(22, 1, true); // mono
    view.setUint32(24, sampleRate, true);
    view.setUint32(28, sampleRate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    writeStr(36, "data");
    view.setUint32(40, numSamples * 2, true);

    // Normalize softly so quiet mic recordings are loud and punchy
    let peak = 0.001;
    for (let i = 0; i < numSamples; i++) {
      const a = Math.abs(float32Samples[i]);
      if (a > peak) peak = a;
    }
    const gain = Math.min(4.0, 0.92 / peak);
    let offset = 44;
    for (let i = 0; i < numSamples; i++) {
      const s = Math.max(-1, Math.min(1, float32Samples[i] * gain));
      view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
      offset += 2;
    }
    return new Blob([buffer], { type: "audio/wav" });
  }

  async function recordCustomSoundFromMic() {
    const btn = $("btn-record-mic");
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      showToast("Mic recording needs HTTPS or localhost — use Upload WAV instead.");
      return;
    }
    let stream = null;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      const ctx = new AudioCtx();
      const source = ctx.createMediaStreamSource(stream);
      const proc = ctx.createScriptProcessor(4096, 1, 1);
      const chunks = [];
      let totalLen = 0;

      proc.onaudioprocess = (ev) => {
        const ch = ev.inputBuffer.getChannelData(0);
        chunks.push(new Float32Array(ch));
        totalLen += ch.length;
      };
      source.connect(proc);
      proc.connect(ctx.destination);

      btn.disabled = true;
      btn.textContent = "Recording (2s)...";
      showToast("Recording! Make your loud hiss / clap / rattle now...");

      await new Promise((r) => setTimeout(r, 2000));

      proc.disconnect();
      source.disconnect();
      const sr = ctx.sampleRate;
      await ctx.close();

      const merged = new Float32Array(totalLen);
      let pos = 0;
      for (const c of chunks) {
        merged.set(c, pos);
        pos += c.length;
      }

      const wavBlob = encodePcmToWav(merged, sr);
      const fd = new FormData();
      fd.append("file", wavBlob, "custom.wav");
      await api("/api/sounds/custom", { method: "POST", body: fd });
      $("set-hiss-profile").value = "custom";
      showToast("Saved custom mic recording!");
      playBrowserHiss("custom", Number($("set-volume").value || 0.85), true);
      loadSettingsAndStatus();
    } catch (err) {
      showToast(`Mic recording failed: ${err.message}`);
    } finally {
      if (stream) stream.getTracks().forEach((t) => t.stop());
      btn.disabled = false;
      btn.textContent = "Record 2s via Mic";
    }
  }

  // ==================== TABS ====================

  function switchTab(tabName) {
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      const active = btn.dataset.tab === tabName;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", String(active));
    });
    document.querySelectorAll(".tab-panel").forEach((panel) => {
      const active = panel.id === `panel-${tabName}`;
      panel.hidden = !active;
      panel.classList.toggle("active", active);
    });
    if (tabName === "reports") {
      loadReportsAndClips();
    } else if (tabName === "settings") {
      loadSettingsAndStatus();
    }
  }

  // ==================== CANVAS OVERLAY & POLYGON EDITOR ====================

  const canvas = $("zone-canvas");
  const ctx = canvas.getContext("2d");

  let lastFeedAr = 0;
  function syncCanvasSize() {
    const img = $("live-stream");
    const wrap = $("viewport-wrap");
    if (img && img.naturalWidth > 0 && img.naturalHeight > 0) {
      const ar = img.naturalWidth / img.naturalHeight;
      if (Math.abs(ar - lastFeedAr) > 0.01) {
        lastFeedAr = ar;
        wrap.style.setProperty("--feed-ar", ar.toFixed(6));
      }
    }
    const rect = wrap.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    const w = Math.max(1, Math.round(rect.width * dpr));
    const h = Math.max(1, Math.round(rect.height * dpr));
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
  }

  function eventToNorm(ev) {
    const rect = canvas.getBoundingClientRect();
    return {
      x: Math.max(0, Math.min(1, (ev.clientX - rect.left) / Math.max(1, rect.width))),
      y: Math.max(0, Math.min(1, (ev.clientY - rect.top) / Math.max(1, rect.height))),
    };
  }

  function renderOverlay() {
    syncCanvasSize();
    const w = canvas.width;
    const h = canvas.height;
    const dpr = window.devicePixelRatio || 1;
    ctx.clearRect(0, 0, w, h);

    const activeZoneName = state.telemetry?.active_zone;

    // 1. Saved zones
    state.zones.forEach((zone) => {
      if (!zone.points || zone.points.length < 3) return;
      const isExclude = zone.kind === "exclude";
      const isAlert = activeZoneName && activeZoneName === zone.name && state.telemetry?.state === "deterring";
      const baseColor = isExclude ? "#94a3b8" : isAlert ? "#ef4444" : zone.color || "#f59e0b";

      ctx.save();
      ctx.beginPath();
      zone.points.forEach((p, idx) => {
        const px = p.x * w;
        const py = p.y * h;
        if (idx === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      });
      ctx.closePath();

      ctx.globalAlpha = zone.enabled ? (isAlert ? 0.28 : 0.16) : 0.05;
      ctx.fillStyle = baseColor;
      ctx.fill();

      ctx.globalAlpha = zone.enabled ? 0.92 : 0.35;
      ctx.strokeStyle = baseColor;
      ctx.lineWidth = (isAlert ? 3 : 2) * dpr;
      if (isExclude) ctx.setLineDash([7 * dpr, 5 * dpr]);
      ctx.stroke();
      ctx.setLineDash([]);

      // Zone name pill at first vertex
      const anchor = zone.points[0];
      const label = `${zone.name}${isExclude ? " (mask)" : ""}${zone.enabled ? "" : " (off)"}`;
      ctx.font = `600 ${12 * dpr}px Inter, sans-serif`;
      const tw = ctx.measureText(label).width;
      const lx = Math.max(6 * dpr, Math.min(w - tw - 16 * dpr, anchor.x * w));
      const ly = Math.max(22 * dpr, anchor.y * h - 6 * dpr);
      ctx.fillStyle = "rgba(13, 17, 22, 0.85)";
      ctx.fillRect(lx - 4 * dpr, ly - 14 * dpr, tw + 12 * dpr, 19 * dpr);
      ctx.fillStyle = baseColor;
      ctx.fillText(label, lx + 2 * dpr, ly);

      // Draggable vertex handles in edit mode
      if (state.editVertices) {
        zone.points.forEach((p) => {
          ctx.beginPath();
          ctx.arc(p.x * w, p.y * h, 6 * dpr, 0, Math.PI * 2);
          ctx.fillStyle = "#0d1116";
          ctx.fill();
          ctx.lineWidth = 2.2 * dpr;
          ctx.strokeStyle = baseColor;
          ctx.stroke();
        });
      }
      ctx.restore();
    });

    // 2. Live detections
    const dets = state.telemetry?.detections || [];
    dets.forEach((d) => {
      const [x1, y1, x2, y2] = d.bbox;
      const rx = x1 * w;
      const ry = y1 * h;
      const rw = (x2 - x1) * w;
      const rh = (y2 - y1) * h;
      const col = d.triggered ? "#ef4444" : "#10b981";

      ctx.save();
      ctx.strokeStyle = col;
      ctx.lineWidth = 2.5 * dpr;
      ctx.strokeRect(rx, ry, rw, rh);

      // Paw anchor indicator on bottom-center
      const pawX = rx + rw * 0.5;
      const pawY = ry + rh * 0.94;
      ctx.beginPath();
      ctx.arc(pawX, pawY, 4.5 * dpr, 0, Math.PI * 2);
      ctx.fillStyle = col;
      ctx.fill();

      const tag = `${d.label.toUpperCase()} ${Math.round(d.confidence * 100)}%`;
      ctx.font = `600 ${11.5 * dpr}px "JetBrains Mono", monospace`;
      const tw = ctx.measureText(tag).width;
      const ty = Math.max(18 * dpr, ry - 4 * dpr);
      ctx.fillStyle = col;
      ctx.fillRect(rx, ty - 15 * dpr, tw + 10 * dpr, 18 * dpr);
      ctx.fillStyle = "#ffffff";
      ctx.fillText(tag, rx + 5 * dpr, ty - 2 * dpr);
      ctx.restore();
    });

    // 3. In-progress draft polygon
    if (state.drawMode && state.draftPoints.length > 0) {
      const col = state.drawMode === "exclude" ? "#94a3b8" : "#f59e0b";
      ctx.save();
      ctx.beginPath();
      state.draftPoints.forEach((p, i) => {
        if (i === 0) ctx.moveTo(p.x * w, p.y * h);
        else ctx.lineTo(p.x * w, p.y * h);
      });
      if (state.mousePos) {
        ctx.lineTo(state.mousePos.x * w, state.mousePos.y * h);
      }
      ctx.strokeStyle = col;
      ctx.lineWidth = 2.2 * dpr;
      ctx.setLineDash([6 * dpr, 4 * dpr]);
      ctx.stroke();
      ctx.setLineDash([]);

      state.draftPoints.forEach((p) => {
        ctx.beginPath();
        ctx.arc(p.x * w, p.y * h, 5 * dpr, 0, Math.PI * 2);
        ctx.fillStyle = col;
        ctx.fill();
      });
      ctx.restore();
    }

    requestAnimationFrame(renderOverlay);
  }

  function enterDrawMode(kind) {
    state.editVertices = false;
    $("btn-edit-vertices").classList.remove("is-active");
    state.drawMode = kind;
    state.draftPoints = [];
    $("draw-hint").hidden = false;
    $("btn-finish-draw").hidden = false;
    $("btn-cancel-draw").hidden = false;
    $("btn-draw-deter").hidden = true;
    $("btn-draw-exclude").hidden = true;
  }

  function exitDrawMode() {
    state.drawMode = null;
    state.draftPoints = [];
    $("draw-hint").hidden = true;
    $("btn-finish-draw").hidden = true;
    $("btn-cancel-draw").hidden = true;
    $("btn-draw-deter").hidden = false;
    $("btn-draw-exclude").hidden = false;
  }

  async function finishDraftPolygon() {
    if (state.draftPoints.length < 3) {
      showToast("Add at least 3 points to complete a zone.");
      return;
    }
    const kind = state.drawMode || "deter";
    const idx = state.zones.length + 1;
    const newZone = {
      id: Math.random().toString(16).slice(2, 10),
      name: kind === "exclude" ? `Mask ${idx}` : `Surface ${idx}`,
      kind,
      enabled: true,
      color: ZONE_PALETTE[state.zones.length % ZONE_PALETTE.length],
      points: state.draftPoints.map((p) => ({ x: Number(p.x.toFixed(4)), y: Number(p.y.toFixed(4)) })),
    };
    state.zones.push(newZone);
    exitDrawMode();
    await persistZones();
    showToast(`Saved "${newZone.name}"`);
  }

  function findNearbyVertex(normPt) {
    const threshold = 0.025;
    for (let zi = 0; zi < state.zones.length; zi++) {
      const pts = state.zones[zi].points;
      for (let pi = 0; pi < pts.length; pi++) {
        const dx = pts[pi].x - normPt.x;
        const dy = pts[pi].y - normPt.y;
        if (Math.hypot(dx, dy) <= threshold) {
          return { zoneIndex: zi, pointIndex: pi };
        }
      }
    }
    return null;
  }

  canvas.addEventListener("pointerdown", async (ev) => {
    const pt = eventToNorm(ev);
    if (state.drawMode) {
      state.draftPoints.push(pt);
      return;
    }
    if (state.editVertices) {
      const hit = findNearbyVertex(pt);
      if (hit) {
        state.draggingVertex = hit;
        canvas.setPointerCapture(ev.pointerId);
      }
      return;
    }
    // In Demo Mode, clicking the live feed places the simulated cat right there!
    if (state.isDemo) {
      try {
        await api("/api/demo/move", { method: "POST", body: JSON.stringify(pt) });
      } catch (_) {}
    }
  });

  canvas.addEventListener("pointermove", (ev) => {
    const pt = eventToNorm(ev);
    state.mousePos = pt;
    if (state.draggingVertex) {
      const { zoneIndex, pointIndex } = state.draggingVertex;
      state.zones[zoneIndex].points[pointIndex] = {
        x: Number(pt.x.toFixed(4)),
        y: Number(pt.y.toFixed(4)),
      };
    }
  });

  canvas.addEventListener("pointerup", async () => {
    if (state.draggingVertex) {
      state.draggingVertex = null;
      await persistZones();
      showToast("Updated zone vertices");
    }
  });

  canvas.addEventListener("dblclick", (ev) => {
    if (state.drawMode && state.draftPoints.length >= 3) {
      ev.preventDefault();
      // Remove duplicate point added by the second click of dblclick
      if (state.draftPoints.length > 3) state.draftPoints.pop();
      finishDraftPolygon();
    }
  });

  // ==================== ZONES SIDEBAR ====================

  async function persistZones() {
    state.zones = await api("/api/zones", {
      method: "PUT",
      body: JSON.stringify(state.zones),
    });
    renderZonesList();
    refreshZoneFilterOptions();
  }

  function renderZonesList() {
    const container = $("zones-list");
    $("zone-count").textContent = `${state.zones.length} zone${state.zones.length === 1 ? "" : "s"}`;
    if (state.zones.length === 0) {
      container.innerHTML = `<p class="muted">No zones configured. Click <strong>+ Draw Deter Zone</strong> to outline a countertop or table.</p>`;
      return;
    }
    container.innerHTML = "";
    state.zones.forEach((zone, idx) => {
      const card = document.createElement("div");
      card.className = "zone-item";
      card.innerHTML = `
        <div class="zone-item-top">
          <span class="zone-swatch" style="background:${zone.kind === "exclude" ? "#94a3b8" : zone.color}"></span>
          <input class="zone-name-input" type="text" value="${escapeHtml(zone.name)}" aria-label="Zone name" />
          <label title="Enable or disable zone">
            <input type="checkbox" ${zone.enabled ? "checked" : ""} />
          </label>
        </div>
        <div class="zone-item-bottom">
          <span class="mono">${zone.kind === "exclude" ? "EXCLUSION MASK" : "DETER ZONE"} · ${zone.points.length} pts</span>
          <button type="button" class="link-btn zone-del">Delete</button>
        </div>
      `;
      const nameInput = card.querySelector(".zone-name-input");
      nameInput.addEventListener("change", async () => {
        const cleaned = nameInput.value.trim();
        if (cleaned) {
          state.zones[idx].name = cleaned;
          await persistZones();
          showToast(`Renamed zone to "${cleaned}"`);
        }
      });
      const toggle = card.querySelector('input[type="checkbox"]');
      toggle.addEventListener("change", async () => {
        state.zones[idx].enabled = toggle.checked;
        await persistZones();
      });
      card.querySelector(".zone-del").addEventListener("click", async () => {
        state.zones.splice(idx, 1);
        await persistZones();
        showToast(`Deleted "${zone.name}"`);
      });
      container.appendChild(card);
    });
  }

  function refreshZoneFilterOptions() {
    const sel = $("clip-zone-filter");
    const prev = sel.value;
    sel.innerHTML = `<option value="">All Zones</option>`;
    state.zones
      .filter((z) => z.kind === "deter")
      .forEach((z) => {
        const opt = document.createElement("option");
        opt.value = z.id;
        opt.textContent = z.name;
        sel.appendChild(opt);
      });
    sel.value = prev;
  }

  // ==================== WEBSOCKET TELEMETRY ====================

  function connectTelemetry() {
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${location.host}/api/ws`);
    ws.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data);
        handleTelemetry(data);
      } catch (_) {}
    };
    ws.onclose = () => {
      setTimeout(connectTelemetry, 1500);
    };
  }

  function handleTelemetry(t) {
    state.telemetry = t;

    $("tel-fps").textContent = Number(t.fps || 0).toFixed(1);
    $("tel-latency").textContent = `${Math.round(t.inference_ms || 0)} ms`;
    $("tel-vision").textContent = t.night_mode ? `NIGHT (${Math.round(t.ambient_luma)})` : `DAY (${Math.round(t.ambient_luma)})`;
    $("tel-rec-wrap").hidden = !t.recording;

    const wifiEl = $("tel-wifi");
    if (wifiEl) {
      const w = t.wifi || {};
      if (w.connected && w.rssi_dbm != null) {
        const pct = w.quality_pct != null ? ` (${w.quality_pct}%)` : "";
        wifiEl.textContent = `${w.rssi_dbm} dBm${pct}`;
        wifiEl.className = `mono wifi-${w.rating || "good"}`;
        $("tel-wifi-wrap").title = [w.ssid, w.interface, w.tx_bitrate, w.rating].filter(Boolean).join(" · ");
      } else {
        wifiEl.textContent = "—";
        wifiEl.className = "mono";
      }
    }

    const tempEl = $("tel-temp");
    if (tempEl) {
      if (t.soc_temp_c != null) {
        const tc = Number(t.soc_temp_c);
        tempEl.textContent = `${Math.round(tc)}°C`;
        tempEl.className = `mono ${tc >= 85 ? "wifi-weak" : tc >= 75 ? "wifi-fair" : "wifi-good"}`;
      } else {
        tempEl.textContent = "—";
        tempEl.className = "mono";
      }
    }

    if (t.camera_orientation) {
      const flipped = t.camera_orientation === "180";
      const flipBtn = $("btn-flip-180");
      if (flipBtn) {
        flipBtn.classList.toggle("is-active", flipped);
        flipBtn.textContent = flipped ? "Flip 180°: ON" : "Flip 180°";
      }
    }

    const badge = $("state-badge");
    badge.textContent = (t.state || "idle").toUpperCase();
    badge.className = `status-chip status-${t.state || "idle"}`;

    const armBtn = $("btn-arm-toggle");
    armBtn.textContent = t.armed ? "Armed" : "Disarmed";
    armBtn.classList.toggle("is-disarmed", !t.armed);

    const banner = $("alert-banner");
    const isAlert = t.state === "deterring";
    banner.hidden = !isAlert;
    if (isAlert) {
      $("alert-zone-name").textContent = t.active_zone || "Protected Surface";
    }

    // Trigger optional browser audio monitor when a new hiss fires
    if (state.lastHissSeq === -1) {
      state.lastHissSeq = t.hiss_seq;
    } else if (t.hiss_seq > state.lastHissSeq) {
      state.lastHissSeq = t.hiss_seq;
      playBrowserHiss(t.hiss_profile, t.hiss_volume);
    }

    // Refresh recent activity & clips when an event starts/finishes/attaches clip
    if (state.lastEventSeq === -1) {
      state.lastEventSeq = t.event_seq;
    } else if (t.event_seq > state.lastEventSeq) {
      state.lastEventSeq = t.event_seq;
      loadRecentEvents();
      if (!$("panel-reports").hidden) {
        loadReportsAndClips();
      }
    }
  }

  // ==================== RECENT ACTIVITY & REPORTS ====================

  async function loadRecentEvents() {
    try {
      const data = await api("/api/events?limit=6");
      const wrap = $("recent-events");
      if (!data.events.length) {
        wrap.innerHTML = `<p class="muted">No intrusions logged yet.</p>`;
        return;
      }
      wrap.innerHTML = "";
      data.events.forEach((ev) => {
        const row = document.createElement("div");
        row.className = "recent-row";
        row.innerHTML = `
          <div class="recent-meta">
            <strong>${escapeHtml(ev.zone_name)}</strong>
            <span class="muted mono">${formatTimeShort(ev.started_iso)}</span>
          </div>
          <div class="mono" style="text-align:right">
            <div>${ev.duration_s ? `${ev.duration_s.toFixed(1)}s` : "active"}</div>
            <div class="muted">${ev.clip_url ? "MP4 ready" : "logging"}</div>
          </div>
        `;
        row.addEventListener("click", () => {
          if (ev.clip_url) openClipModal(ev);
          else switchTab("reports");
        });
        wrap.appendChild(row);
      });
    } catch (_) {}
  }

  async function loadReportsAndClips() {
    const days = Number($("report-days").value || 7);
    const zoneId = $("clip-zone-filter").value;
    $("btn-export-csv").href = `/api/reports/export.csv?days=${days}`;
    $("chart-daily-label").textContent = `${days} day${days === 1 ? "" : "s"}`;

    try {
      const [report, evRes] = await Promise.all([
        api(`/api/reports?days=${days}`),
        api(`/api/events?limit=80&days=${days}${zoneId ? `&zone_id=${encodeURIComponent(zoneId)}` : ""}`),
      ]);

      $("kpi-today").textContent = report.today_count;
      $("kpi-period").textContent = report.period_count;
      $("kpi-alltime").textContent = `${report.total_all_time} all-time`;
      $("kpi-avg-dur").textContent = `${Number(report.avg_deterrence_s).toFixed(1)} s`;
      $("kpi-bursts").textContent = `${report.total_hiss_bursts} hiss bursts`;
      $("kpi-night").textContent = `${report.night_pct}%`;
      $("kpi-peak").textContent =
        report.peak_hour === null ? "Peak hour: —" : `Peak hour: ${String(report.peak_hour).padStart(2, "0")}:00`;

      drawBarChart(
        $("chart-hourly"),
        report.by_hour.map((v, h) => ({ label: h % 3 === 0 ? `${String(h).padStart(2, "0")}` : "", value: v })),
        "#f59e0b"
      );
      drawBarChart(
        $("chart-daily"),
        report.daily.map((d) => ({ label: d.date.slice(5), value: d.count })),
        "#10b981"
      );

      renderClipsGrid(evRes.events);
    } catch (err) {
      showToast(`Failed to load reports: ${err.message}`);
    }
  }

  function renderClipsGrid(events) {
    const grid = $("clips-grid");
    $("clips-count").textContent = `${events.length} event${events.length === 1 ? "" : "s"}`;
    if (!events.length) {
      grid.innerHTML = `<p class="muted">No intrusions logged in this time range.</p>`;
      return;
    }
    grid.innerHTML = "";
    events.forEach((ev) => {
      const card = document.createElement("article");
      card.className = "clip-card";
      const thumbHtml = ev.thumb_url
        ? `<img src="${ev.thumb_url}" alt="Thumbnail for ${escapeHtml(ev.zone_name)}" loading="lazy" />`
        : `<div style="display:grid;place-items:center;height:100%;color:#6c7888;font-size:12px;">Encoding clip…</div>`;

      card.innerHTML = `
        <div class="clip-thumb-wrap">
          ${thumbHtml}
          ${ev.clip_url ? `<span class="clip-play-pill">▶ Play MP4</span>` : ""}
        </div>
        <div class="clip-body">
          <div class="clip-title-row">
            <strong>${escapeHtml(ev.zone_name)}</strong>
            ${ev.night_mode ? `<span class="night-tag">NIGHT</span>` : ""}
          </div>
          <div class="clip-stats mono">
            <span>${formatTimeShort(ev.started_iso)}</span>
            <span>${ev.duration_s.toFixed(1)}s</span>
            <span>${ev.hiss_bursts} hiss</span>
            <span>${Math.round(ev.max_confidence * 100)}%</span>
          </div>
          <div class="clip-actions">
            ${ev.clip_url ? `<a class="link-btn" href="${ev.clip_url}" download>Download</a>` : `<span class="muted">No video</span>`}
            <button type="button" class="link-btn clip-del" style="color:#fca5a5">Delete</button>
          </div>
        </div>
      `;
      if (ev.clip_url) {
        card.querySelector(".clip-thumb-wrap").addEventListener("click", () => openClipModal(ev));
      }
      card.querySelector(".clip-del").addEventListener("click", async () => {
        await api(`/api/events/${ev.id}`, { method: "DELETE" });
        showToast("Deleted event & clip");
        loadReportsAndClips();
        loadRecentEvents();
      });
      grid.appendChild(card);
    });
  }

  function drawBarChart(canvasEl, items, barColor) {
    const rect = canvasEl.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    const w = Math.max(200, Math.round(rect.width * dpr));
    const h = Math.round(190 * dpr);
    canvasEl.width = w;
    canvasEl.height = h;
    const c = canvasEl.getContext("2d");
    c.clearRect(0, 0, w, h);

    const padL = 30 * dpr;
    const padR = 10 * dpr;
    const padT = 14 * dpr;
    const padB = 26 * dpr;
    const plotW = w - padL - padR;
    const plotH = h - padT - padB;
    const maxVal = Math.max(1, ...items.map((i) => i.value));

    // Horizontal reference lines
    c.strokeStyle = "rgba(255,255,255,0.06)";
    c.lineWidth = 1 * dpr;
    c.font = `500 ${10.5 * dpr}px "JetBrains Mono", monospace`;
    c.fillStyle = "#6c7888";
    for (let step = 0; step <= 2; step++) {
      const y = padT + plotH * (step / 2);
      c.beginPath();
      c.moveTo(padL, y);
      c.lineTo(w - padR, y);
      c.stroke();
      const labelVal = Math.round(maxVal * (1 - step / 2));
      c.fillText(String(labelVal), 4 * dpr, y + 3 * dpr);
    }

    if (!items.length) return;
    const slotW = plotW / items.length;
    const barW = Math.max(4 * dpr, slotW * 0.62);

    items.forEach((item, idx) => {
      const bh = (item.value / maxVal) * plotH;
      const x = padL + idx * slotW + (slotW - barW) / 2;
      const y = padT + plotH - bh;
      c.fillStyle = item.value > 0 ? barColor : "rgba(255,255,255,0.07)";
      c.fillRect(x, Math.max(padT, y), barW, Math.max(2 * dpr, bh));

      if (item.label) {
        c.fillStyle = "#98a4b3";
        c.textAlign = "center";
        c.fillText(item.label, x + barW / 2, h - 8 * dpr);
      }
    });
    c.textAlign = "left";
  }

  // ==================== CLIP MODAL ====================

  function openClipModal(ev) {
    state.modalEventId = ev.id;
    $("modal-title").textContent = `${ev.zone_name} — Intrusion #${ev.id}`;
    $("modal-meta").textContent = `${formatTimeShort(ev.started_iso)} · ${ev.duration_s.toFixed(1)}s on surface · ${ev.hiss_bursts} hiss burst(s) · ${Math.round(ev.max_confidence * 100)}%`;
    const video = $("modal-video");
    video.src = ev.clip_url;
    $("modal-download").href = ev.clip_url;
    $("clip-modal").hidden = false;
  }

  function closeClipModal() {
    const video = $("modal-video");
    video.pause();
    video.removeAttribute("src");
    video.load();
    $("clip-modal").hidden = true;
    state.modalEventId = null;
  }

  // ==================== SETTINGS & HARDWARE ====================

  async function loadSettingsAndStatus() {
    const [settings, status] = await Promise.all([api("/api/settings"), api("/api/status")]);
    state.settings = settings;
    state.status = status;

    $("set-confidence").value = settings.confidence_threshold;
    $("val-confidence").textContent = `${Math.round(settings.confidence_threshold * 100)}%`;
    $("set-confirm").value = settings.confirm_frames;
    $("val-confirm").textContent = String(settings.confirm_frames);
    $("set-trigger-mode").value = settings.trigger_mode;
    $("set-target-classes").value = settings.target_classes || "cat";
    $("set-camera-orientation").value = settings.camera_orientation || "none";
    $("btn-flip-180").classList.toggle("is-active", settings.camera_orientation === "180");
    $("set-low-light").checked = Boolean(settings.low_light_boost);

    $("set-hiss-profile").value = settings.hiss_profile;
    $("set-volume").value = settings.hiss_volume;
    $("val-volume").textContent = `${Math.round(settings.hiss_volume * 100)}%`;
    $("set-burst-interval").value = settings.burst_interval_s;
    $("set-leave-grace").value = settings.leave_grace_s;
    $("set-cooldown").value = settings.cooldown_s;
    $("set-max-hiss").value = settings.max_continuous_hiss_s;

    $("set-quiet-enabled").checked = Boolean(settings.quiet_hours_enabled);
    $("set-quiet-start").value = settings.quiet_start;
    $("set-quiet-end").value = settings.quiet_end;
    $("set-record-clips").checked = Boolean(settings.record_clips);
    $("set-preroll").value = settings.pre_roll_s;
    $("set-postroll").value = settings.post_roll_s;
    $("set-retain").value = settings.max_clips_retained;

    $("set-webhook-enabled").checked = Boolean(settings.webhook_enabled);
    $("set-webhook-url").value = settings.webhook_url || "";
    $("set-webhook-on-clear").checked = settings.webhook_on_clear !== false;
    $("set-webhook-token").value = settings.webhook_bearer_token || "";

    // Hardware diagnostics
    const meta = $("hardware-meta");
    const hw = status.hardware || {};
    const wh = status.webhook || {};
    const whSummary = !wh.enabled
      ? "Disabled"
      : wh.last_result
        ? wh.last_result.ok
          ? `Enabled (last: HTTP ${wh.last_result.status_code})`
          : `Error: ${wh.last_result.error || "failed"}`
        : wh.configured
          ? "Enabled (idle)"
          : "Enabled (no URL)";
    const wifi = status.wifi || {};
    const wifiSummary = wifi.connected && wifi.rssi_dbm != null
      ? [
          wifi.ssid,
          `${wifi.rssi_dbm} dBm (${wifi.quality_pct ?? "?"}% · ${wifi.rating || "ok"})`,
          wifi.tx_bitrate,
          wifi.interface,
        ].filter(Boolean).join(" · ")
      : "Not detected (Ethernet or host VM)";
    const rows = [
      ["Backend", hw.backend || "—"],
      ["Platform", hw.hardware || "—"],
      ["Wi-Fi Signal", wifiSummary],
      ["Camera / Source", hw.device || hw.source || "Simulated SC850SL"],
      ["Detector Engine", hw.detector_engine || "—"],
      ["AI Model", hw.model || "Simulated YOLO11n-npu1"],
      ["Frame Size", hw.frame_size || "—"],
      ["Dynamic Range", hw.hdr_mode || "—"],
      ["Audio Output", status.audio?.backend || "—"],
      ["Custom Hiss WAV", status.audio?.has_custom_sound ? "Uploaded" : "Not set"],
      ["Home Assistant Webhook", whSummary],
      ["Clip Storage", `${status.storage?.clips_mb ?? 0} MB`],
      ["Data Dir", status.storage?.data_dir || "—"],
    ];
    if (hw.axengine_error) {
      rows.push(["AXEngine Fallback", hw.axengine_error]);
    }
    meta.innerHTML = rows.map(([k, v]) => `<dt>${escapeHtml(k)}</dt><dd>${escapeHtml(String(v))}</dd>`).join("");
  }

  // ==================== UTILITIES ====================

  function escapeHtml(str) {
    return String(str).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function formatTimeShort(iso) {
    if (!iso) return "—";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    return d.toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", second: "2-digit" });
  }

  // ==================== WIRE UP EVENTS & BOOT ====================

  function wireControls() {
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });
    $("btn-goto-reports").addEventListener("click", () => switchTab("reports"));

    $("btn-browser-audio").addEventListener("click", () => {
      state.browserAudio = !state.browserAudio;
      $("browser-audio-label").textContent = `Browser Audio: ${state.browserAudio ? "On" : "Off"}`;
      $("btn-browser-audio").classList.toggle("is-active", state.browserAudio);
      if (state.browserAudio) {
        playBrowserHiss("compressed_air", 0.35);
        showToast("Browser hiss monitor enabled");
      }
    });

    $("btn-test-hiss").addEventListener("click", async () => {
      const res = await api("/api/actions/test-hiss", { method: "POST" });
      showToast(`Hiss fired (${res.profile})`);
    });

    $("btn-arm-toggle").addEventListener("click", async () => {
      const nextArmed = !(state.telemetry?.armed ?? true);
      await api(`/api/actions/arm?armed=${nextArmed}`, { method: "POST" });
      showToast(nextArmed ? "CatGuard Armed" : "CatGuard Disarmed");
    });

    // Zone drawing & editing
    $("btn-draw-deter").addEventListener("click", () => enterDrawMode("deter"));
    $("btn-draw-exclude").addEventListener("click", () => enterDrawMode("exclude"));
    $("btn-finish-draw").addEventListener("click", finishDraftPolygon);
    $("btn-cancel-draw").addEventListener("click", exitDrawMode);
    $("btn-edit-vertices").addEventListener("click", () => {
      if (state.drawMode) exitDrawMode();
      state.editVertices = !state.editVertices;
      $("btn-edit-vertices").classList.toggle("is-active", state.editVertices);
      showToast(state.editVertices ? "Drag any polygon corner to adjust" : "Finished editing vertices");
    });
    $("btn-flip-180").addEventListener("click", async () => {
      const current = state.telemetry?.camera_orientation || state.settings?.camera_orientation || "none";
      const next = current === "180" ? "none" : "180";
      try {
        const updated = await api("/api/settings", {
          method: "PATCH",
          body: JSON.stringify({ camera_orientation: next }),
        });
        state.settings = updated;
        $("set-camera-orientation").value = updated.camera_orientation;
        const flipped = updated.camera_orientation === "180";
        $("btn-flip-180").classList.toggle("is-active", flipped);
        $("btn-flip-180").textContent = flipped ? "Flip 180°: ON" : "Flip 180°";
        showToast(flipped ? "Camera rotated 180°" : "Camera restored to 0°");
      } catch (err) {
        showToast(`Flip failed: ${err.message}`);
      }
    });

    // Reports controls
    $("report-days").addEventListener("change", loadReportsAndClips);
    $("clip-zone-filter").addEventListener("change", loadReportsAndClips);
    $("btn-refresh-reports").addEventListener("click", loadReportsAndClips);
    $("btn-clear-clips").addEventListener("click", async () => {
      if (!window.confirm("Delete all recorded events and video clips?")) return;
      const res = await api("/api/events", { method: "DELETE" });
      showToast(`Cleared ${res.deleted_count ?? 0} event(s)`);
      loadReportsAndClips();
      loadRecentEvents();
    });

    // Modal
    $("btn-close-modal").addEventListener("click", closeClipModal);
    $("modal-backdrop").addEventListener("click", closeClipModal);
    $("modal-delete").addEventListener("click", async () => {
      if (!state.modalEventId) return;
      await api(`/api/events/${state.modalEventId}`, { method: "DELETE" });
      closeClipModal();
      showToast("Deleted clip");
      loadReportsAndClips();
      loadRecentEvents();
    });

    // Settings form sliders + save
    $("set-confidence").addEventListener("input", (e) => {
      $("val-confidence").textContent = `${Math.round(Number(e.target.value) * 100)}%`;
    });
    $("set-confirm").addEventListener("input", (e) => {
      $("val-confirm").textContent = String(e.target.value);
    });
    $("set-volume").addEventListener("input", (e) => {
      $("val-volume").textContent = `${Math.round(Number(e.target.value) * 100)}%`;
    });

    $("settings-form").addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const payload = {
        confidence_threshold: Number($("set-confidence").value),
        confirm_frames: Number($("set-confirm").value),
        trigger_mode: $("set-trigger-mode").value,
        target_classes: $("set-target-classes").value,
        camera_orientation: $("set-camera-orientation").value,
        low_light_boost: $("set-low-light").checked,
        hiss_profile: $("set-hiss-profile").value,
        hiss_volume: Number($("set-volume").value),
        burst_interval_s: Number($("set-burst-interval").value),
        leave_grace_s: Number($("set-leave-grace").value),
        cooldown_s: Number($("set-cooldown").value),
        max_continuous_hiss_s: Number($("set-max-hiss").value),
        quiet_hours_enabled: $("set-quiet-enabled").checked,
        quiet_start: $("set-quiet-start").value,
        quiet_end: $("set-quiet-end").value,
        record_clips: $("set-record-clips").checked,
        pre_roll_s: Number($("set-preroll").value),
        post_roll_s: Number($("set-postroll").value),
        max_clips_retained: Number($("set-retain").value),
        webhook_enabled: $("set-webhook-enabled").checked,
        webhook_url: $("set-webhook-url").value.trim(),
        webhook_on_clear: $("set-webhook-on-clear").checked,
        webhook_bearer_token: $("set-webhook-token").value.trim(),
      };
      await api("/api/settings", { method: "PATCH", body: JSON.stringify(payload) });
      showToast("Settings saved");
      loadSettingsAndStatus();
    });

    $("btn-test-webhook").addEventListener("click", async () => {
      const url = $("set-webhook-url").value.trim();
      const token = $("set-webhook-token").value.trim();
      if (!url) {
        showToast("Enter a Webhook URL first");
        return;
      }
      const btn = $("btn-test-webhook");
      btn.disabled = true;
      btn.textContent = "Testing...";
      try {
        const res = await api("/api/actions/test-webhook", {
          method: "POST",
          body: JSON.stringify({ url, bearer_token: token }),
        });
        if (res.ok) {
          showToast(`Webhook OK — HTTP ${res.status_code} (${res.latency_ms} ms)`);
        } else {
          showToast(`Webhook failed: ${res.error || "Unknown error"}`);
        }
        loadSettingsAndStatus();
      } catch (err) {
        showToast(`Webhook test failed: ${err.message}`);
      } finally {
        btn.disabled = false;
        btn.textContent = "Test Webhook";
      }
    });

    $("btn-audition-sound").addEventListener("click", async () => {
      const selected = $("set-hiss-profile").value;
      const vol = Number($("set-volume").value || 0.85);
      const res = await api(`/api/actions/test-hiss?profile=${encodeURIComponent(selected)}`, { method: "POST" });
      playBrowserHiss(res.profile, vol, true);
      showToast(`Playing: ${res.profile}`);
    });

    $("btn-record-mic").addEventListener("click", recordCustomSoundFromMic);

    $("btn-upload-wav").addEventListener("click", async () => {
      const file = $("custom-wav-input").files[0];
      if (!file) {
        showToast("Choose a .wav file first");
        return;
      }
      const fd = new FormData();
      fd.append("file", file);
      try {
        await api("/api/sounds/custom", { method: "POST", body: fd });
        $("set-hiss-profile").value = "custom";
        showToast("Uploaded custom hiss sound");
        playBrowserHiss("custom", Number($("set-volume").value || 0.85), true);
        loadSettingsAndStatus();
      } catch (err) {
        showToast(`Upload failed: ${err.message}`);
      }
    });
  }

  async function boot() {
    wireControls();
    const [zones, status] = await Promise.all([api("/api/zones"), api("/api/status")]);
    state.zones = zones;
    state.status = status;
    state.isDemo = Boolean(status.is_demo);

    $("hardware-subtitle").textContent = status.hardware?.hardware || "M5Stack LLM630 Edge Deterrent";

    renderZonesList();
    refreshZoneFilterOptions();
    loadRecentEvents();
    connectTelemetry();
    requestAnimationFrame(renderOverlay);
  }

  boot().catch((err) => {
    console.error("Boot failed:", err);
    showToast(`Portal failed to initialize: ${err.message}`);
  });
})();
