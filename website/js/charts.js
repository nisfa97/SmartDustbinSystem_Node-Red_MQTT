/* Lightweight dependency-free SVG charts for Analytics. */

window.DustbinCharts = (function () {
  function renderDailyChart(container, dailyRows) {
    if (!dailyRows || !dailyRows.length) {
      container.innerHTML = '<p class="muted small">No activity recorded in the last 7 days yet.</p>';
      return;
    }
    const maxVal = Math.max(
      1,
      ...dailyRows.map((d) => Number(d.auto_count || 0) + Number(d.manual_count || 0))
    );
    const w = 420;
    const h = 190;
    const padB = 34;
    const padT = 16;
    const usableH = h - padB - padT;
    const slotW = w / dailyRows.length;
    const barW = Math.min(34, slotW * 0.56);

    const bars = dailyRows
      .map((d, i) => {
        const autoC = Number(d.auto_count || 0);
        const manC = Number(d.manual_count || 0);
        const autoH = (autoC / maxVal) * usableH;
        const manH = (manC / maxVal) * usableH;
        const x = i * slotW + (slotW - barW) / 2;
        const yAuto = h - padB - autoH;
        const yMan = yAuto - manH;
        const label = String(d.day || "").slice(5);
        return `
          <rect x="${x.toFixed(1)}" y="${yAuto.toFixed(1)}" width="${barW.toFixed(1)}" height="${autoH.toFixed(1)}" rx="3" fill="#22c55e"></rect>
          <rect x="${x.toFixed(1)}" y="${yMan.toFixed(1)}" width="${barW.toFixed(1)}" height="${manH.toFixed(1)}" rx="3" fill="#38bdf8"></rect>
          <text x="${(x + barW / 2).toFixed(1)}" y="${(yMan - 4).toFixed(1)}" text-anchor="middle" font-size="10" fill="currentColor">${autoC + manC}</text>
          <text x="${(x + barW / 2).toFixed(1)}" y="${h - 12}" text-anchor="middle" font-size="10" fill="#94a3b8">${label}</text>
        `;
      })
      .join("");

    container.innerHTML = `
      <svg viewBox="0 0 ${w} ${h}" width="100%" height="${h}" role="img" aria-label="7 day lid openings chart">
        <line x1="8" y1="${h - padB}" x2="${w - 8}" y2="${h - padB}" stroke="#334155" stroke-width="1"></line>
        ${bars}
      </svg>`;
  }

  function renderSplitChart(container, autoCount, manualCount) {
    const a = Number(autoCount || 0);
    const m = Number(manualCount || 0);
    const total = a + m;
    if (total === 0) {
      container.innerHTML = '<p class="muted small">No openings recorded yet.</p>';
      return;
    }
    const autoPct = Math.round((a / total) * 100);
    const manPct = 100 - autoPct;

    container.innerHTML = `
      <div style="width:100%;display:flex;flex-direction:column;gap:14px;">
        <div style="display:flex;height:26px;border-radius:999px;overflow:hidden;border:1px solid var(--border);">
          <div style="width:${autoPct}%;background:#22c55e;" title="Automatic: ${autoPct}%"></div>
          <div style="width:${manPct}%;background:#38bdf8;" title="Manual/Override: ${manPct}%"></div>
        </div>
        <div style="display:flex;justify-content:space-between;font-size:0.9rem;">
          <span><strong style="color:#22c55e;">●</strong> Automatic: <strong>${a}</strong> (${autoPct}%)</span>
          <span><strong style="color:#38bdf8;">●</strong> Manual: <strong>${m}</strong> (${manPct}%)</span>
        </div>
      </div>`;
  }

  return { renderDailyChart, renderSplitChart };
})();
