// CAN bus lane: plant node on the left, ECU node on the right. Every frame
// counted by the backend spawns a packet travelling along CAN_H (plant → ECU)
// or CAN_L (ECU → plant), so rates and gaps are visible at a glance.

const KINDS = {
  HRW: { color: '#22d3ee', dir: 1, label: 'HRW' },
  EEC1: { color: '#a78bfa', dir: 1, label: 'EEC1' },
  EBC2: { color: '#60a5fa', dir: 1, label: 'EBC2' },
  TSC1: { color: '#a3e635', dir: -1, label: 'TSC1' },
  'TC STAT': { color: '#fbbf24', dir: -1, label: 'STAT' },
};
const TRAVEL_S = 0.9;

export class BusLane {
  constructor(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.packets = [];
    this.lastCounts = null;
    this.rates = {};
    this.state = null;
    this.time = 0;
    this.resize();
    new ResizeObserver(() => this.resize()).observe(canvas);
  }

  resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const rect = this.canvas.getBoundingClientRect();
    this.w = Math.max(1, rect.width);
    this.h = Math.max(1, rect.height);
    this.canvas.width = Math.round(this.w * dpr);
    this.canvas.height = Math.round(this.h * dpr);
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  setState(state) {
    this.state = state;
    const counts = state.frame_counts || {};
    const now = performance.now() / 1000;
    if (this.lastCounts) {
      for (const [name, count] of Object.entries(counts)) {
        const delta = count - (this.lastCounts[name] || 0);
        if (delta <= 0 || !KINDS[name]) continue;
        // one visual packet per update and kind; the rate label shows the truth
        this.packets.push({ name, born: now, n: delta });
      }
    }
    this.rates = state.frame_rates || {};
    this.lastCounts = { ...counts };
  }

  draw() {
    const ctx = this.ctx;
    const { w, h } = this;
    ctx.clearRect(0, 0, w, h);
    const s = this.state;
    if (!s) return;
    const now = performance.now() / 1000;
    const nodeW = Math.min(170, w * 0.24);
    const x0 = nodeW + 18;
    const x1 = w - nodeW - 18;
    const yH = h * 0.40;
    const yL = h * 0.66;
    const hardware = s.connected?.can;

    // bus wires with termination resistors
    ctx.lineWidth = 2;
    ctx.strokeStyle = 'rgba(34, 211, 238, 0.35)';
    ctx.beginPath(); ctx.moveTo(x0 - 18, yH); ctx.lineTo(x1 + 18, yH); ctx.stroke();
    ctx.strokeStyle = 'rgba(163, 230, 53, 0.30)';
    ctx.beginPath(); ctx.moveTo(x0 - 18, yL); ctx.lineTo(x1 + 18, yL); ctx.stroke();
    ctx.font = '600 9px ui-monospace, monospace';
    ctx.fillStyle = 'rgba(129, 147, 163, 0.9)';
    ctx.textAlign = 'center';
    ctx.fillText(`CAN 500 kbit/s · J1939 · carga ${s.can_stats.bus_load_pct.toFixed(1)}%`, (x0 + x1) / 2, h * 0.16);
    ctx.textAlign = 'left';
    ctx.fillText('planta → ECU', x0, yH - 8);
    ctx.textAlign = 'right';
    ctx.fillText('ECU → planta', x1, yL + 16);

    // packets
    this.packets = this.packets.filter((p) => now - p.born < TRAVEL_S);
    for (const p of this.packets) {
      const kind = KINDS[p.name];
      const k = (now - p.born) / TRAVEL_S;
      const eased = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
      const x = kind.dir > 0 ? x0 + (x1 - x0) * eased : x1 - (x1 - x0) * eased;
      const y = kind.dir > 0 ? yH : yL;
      const pw = 38;
      ctx.shadowColor = kind.color;
      ctx.shadowBlur = 12;
      ctx.fillStyle = kind.color;
      ctx.globalAlpha = k > 0.85 ? (1 - k) / 0.15 : 1;
      ctx.beginPath();
      ctx.roundRect(x - pw / 2, y - 8, pw, 16, 8);
      ctx.fill();
      ctx.shadowBlur = 0;
      ctx.fillStyle = '#04121a';
      ctx.font = '800 9px ui-monospace, monospace';
      ctx.textAlign = 'center';
      ctx.fillText(kind.label, x, y + 3);
      ctx.globalAlpha = 1;
    }

    // nodes
    this.drawNode(8, nodeW, 'PLANTA · PC', hardware ? `SocketCAN ${s.can_interface || ''} · C3CAN` : 'barramento virtual',
      ['HRW', 'EEC1', 'EBC2'], true);
    const ecuSub = hardware
      ? (s.control_source === 'STM32 TIMEOUT' ? 'SEM RESPOSTA' : `TSC1 ${s.torque_limit_pct.toFixed(0)}%`)
      : `ECU virtual · TSC1 ${s.torque_limit_pct.toFixed(0)}%`;
    this.drawNode(w - nodeW - 8, nodeW, 'ECU · NUCLEO-G431RB', ecuSub, ['TSC1', 'TC STAT'], hardware || true,
      s.control_source === 'STM32 TIMEOUT');
  }

  drawNode(x, width, title, subtitle, kinds, online, alarm = false) {
    const ctx = this.ctx;
    const y = 10;
    const height = this.h - 20;
    ctx.fillStyle = alarm ? 'rgba(255, 77, 94, 0.12)' : 'rgba(17, 27, 37, 0.95)';
    ctx.strokeStyle = alarm ? '#ff4d5e' : 'rgba(148, 178, 204, 0.25)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.roundRect(x, y, width, height, 10);
    ctx.fill();
    ctx.stroke();
    ctx.textAlign = 'left';
    ctx.fillStyle = '#e6eef5';
    ctx.font = '800 10px ui-monospace, monospace';
    ctx.fillText(title, x + 10, y + 18);
    ctx.fillStyle = alarm ? '#ff9aa5' : '#8193a3';
    ctx.font = '600 9.5px ui-monospace, monospace';
    ctx.fillText(subtitle, x + 10, y + 33);
    let yy = y + 52;
    for (const name of kinds) {
      const kind = KINDS[name];
      const rate = this.rates[name] ?? 0;
      ctx.fillStyle = kind.color;
      ctx.fillRect(x + 10, yy - 7, 8, 8);
      ctx.fillStyle = '#c7d3dd';
      ctx.font = '600 9.5px ui-monospace, monospace';
      ctx.fillText(`${kind.label.padEnd(5)} ${rate.toFixed(0).padStart(3)} /s`, x + 24, yy);
      yy += 15;
    }
    ctx.fillStyle = online ? '#a3e635' : '#52606d';
    ctx.beginPath();
    ctx.arc(x + width - 14, y + 14, 4, 0, Math.PI * 2);
    ctx.fill();
  }
}
