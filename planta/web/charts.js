// Minimal canvas strip charts (no external libraries, works offline).

function setupCanvas(canvas) {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const rect = canvas.getBoundingClientRect();
  const w = Math.max(1, rect.width);
  const h = Math.max(1, rect.height);
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
  }
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  return { ctx, w, h };
}

export class StripChart {
  // series: [{ key, color, width }], bands: [{ from, to, color }]
  constructor(canvas, { series, min, max, windowS = 15, unit = '', bands = [], autoMax = false }) {
    Object.assign(this, { canvas, series, min, max, windowS, unit, bands, autoMax });
  }

  draw(points) {
    const { ctx, w, h } = setupCanvas(this.canvas);
    const left = 34;
    const right = w - 6;
    const top = 6;
    const bottom = h - 18;
    if (!points.length) return;
    const tEnd = points[points.length - 1].t;
    const tStart = tEnd - this.windowS;
    let max = this.max;
    if (this.autoMax) {
      for (const p of points) for (const s of this.series) max = Math.max(max, p[s.key] * 1.1);
      max = Math.ceil(max / 50) * 50;
    }
    const x = (t) => left + ((t - tStart) / this.windowS) * (right - left);
    const y = (v) => bottom - ((v - this.min) / (max - this.min)) * (bottom - top);

    for (const band of this.bands) {
      ctx.fillStyle = band.color;
      ctx.fillRect(left, y(band.to), right - left, y(band.from) - y(band.to));
    }
    ctx.strokeStyle = 'rgba(148, 178, 204, 0.08)';
    ctx.fillStyle = 'rgba(129, 147, 163, 0.8)';
    ctx.font = '10px ui-monospace, monospace';
    ctx.lineWidth = 1;
    ctx.textAlign = 'right';
    for (let i = 0; i <= 4; i++) {
      const v = this.min + ((max - this.min) * i) / 4;
      ctx.beginPath(); ctx.moveTo(left, y(v)); ctx.lineTo(right, y(v)); ctx.stroke();
      ctx.fillText(v.toFixed(0), left - 4, y(v) + 3);
    }
    ctx.textAlign = 'center';
    for (let t = Math.ceil(tStart / 5) * 5; t <= tEnd; t += 5) {
      ctx.fillText(`${t.toFixed(0)} s`, x(t), h - 4);
    }
    ctx.save();
    ctx.beginPath(); ctx.rect(left, top, right - left, bottom - top); ctx.clip();
    for (const s of this.series) {
      ctx.strokeStyle = s.color;
      ctx.lineWidth = s.width ?? 1.6;
      ctx.beginPath();
      let started = false;
      for (const p of points) {
        if (p.t < tStart - 0.2) continue;
        const px = x(p.t);
        const py = y(Math.max(this.min, Math.min(max, p[s.key])));
        if (!started) { ctx.moveTo(px, py); started = true; } else ctx.lineTo(px, py);
      }
      ctx.stroke();
    }
    ctx.restore();
  }
}

// TSC1 inter-arrival bars: target T = 10 ms, late threshold 15 ms.
export function drawDeadline(canvas, intervals) {
  const { ctx, w, h } = setupCanvas(canvas);
  const maxMs = 30;
  const left = 4;
  const bottom = h - 4;
  const y = (ms) => bottom - (Math.min(ms, maxMs) / maxMs) * (h - 10);
  ctx.fillStyle = 'rgba(251, 191, 36, 0.10)';
  ctx.fillRect(left, y(maxMs), w - left, y(15) - y(maxMs));
  const n = 60;
  const bw = (w - left) / n;
  const start = Math.max(0, intervals.length - n);
  for (let i = start; i < intervals.length; i++) {
    const ms = intervals[i];
    const xx = left + (i - start + (n - (intervals.length - start))) * bw;
    ctx.fillStyle = ms > 15 ? '#ff4d5e' : ms > 11.5 ? '#fbbf24' : '#a3e635';
    ctx.fillRect(xx + 1, y(ms), Math.max(1, bw - 2), bottom - y(ms));
  }
  ctx.strokeStyle = 'rgba(230, 238, 245, 0.6)';
  ctx.setLineDash([4, 4]);
  ctx.beginPath(); ctx.moveTo(left, y(10)); ctx.lineTo(w, y(10)); ctx.stroke();
  ctx.strokeStyle = 'rgba(255, 77, 94, 0.7)';
  ctx.beginPath(); ctx.moveTo(left, y(15)); ctx.lineTo(w, y(15)); ctx.stroke();
  ctx.setLineDash([]);
  ctx.fillStyle = 'rgba(230, 238, 245, 0.7)';
  ctx.font = '9px ui-monospace, monospace';
  ctx.fillText('10 ms', w - 34, y(10) - 3);
  ctx.fillStyle = 'rgba(255, 154, 165, 0.9)';
  ctx.fillText('15 ms', w - 34, y(15) - 3);
}
