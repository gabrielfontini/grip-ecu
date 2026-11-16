'use client';

import {
  Activity, AlertTriangle, Brackets, Cable, CircleGauge, Crosshair,
  Gauge, Pause, Play, Radio, RotateCcw, ShieldCheck, WifiOff, Waves, Zap,
} from 'lucide-react';
import { CartesianGrid, Line, LineChart, XAxis, YAxis } from 'recharts';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from '@/components/ui/chart';
import { formatSession, type WheelTelemetry, useTelemetry } from '@/lib/telemetry';

const dynamicsChart: ChartConfig = {
  speed: { label: 'Vehicle', color: '#48e4df' },
  wheel: { label: 'Fastest wheel', color: '#ff5368' },
};
const controlChart: ChartConfig = {
  slip: { label: 'Slip', color: '#ff5368' },
  torque: { label: 'Torque limit', color: '#a3e635' },
};

function Metric({ label, value, unit, accent = false }: { label: string; value: string; unit: string; accent?: boolean }) {
  return <div className="metric-cell"><span>{label}</span><strong className={accent ? 'text-cyan-300' : ''}>{value}</strong><small>{unit}</small></div>;
}

function WheelCard({ wheel }: { wheel: WheelTelemetry }) {
  const critical = wheel.slip_pct > 10;
  return (
    <article className={`wheel-card ${critical ? 'wheel-card-critical' : ''}`}>
      <div className="flex items-start justify-between">
        <div><span className="eyebrow">{wheel.name}</span><div className="mt-1 flex items-baseline gap-2"><strong className="font-mono text-2xl tracking-tight">{wheel.speed_kph.toFixed(1)}</strong><span className="unit">km/h</span></div></div>
        <span className={`wheel-code ${critical ? 'bg-red-500 text-white' : ''}`}>{wheel.code}</span>
      </div>
      <div className="mt-3 grid grid-cols-3 gap-2 border-t border-white/8 pt-3 text-xs">
        <div><span className="micro-label">SLIP</span><b className={critical ? 'text-red-400' : 'text-emerald-300'}>{wheel.slip_pct.toFixed(1)}%</b></div>
        <div><span className="micro-label">TEMP</span><b>{wheel.temperature_c.toFixed(0)}°C</b></div>
        <div><span className="micro-label">SUSP</span><b>{wheel.suspension_mm.toFixed(0)} mm</b></div>
      </div>
      <div className="wheel-load"><span style={{ width: `${Math.min(100, wheel.normal_load_n / 45)}%` }} /></div>
    </article>
  );
}

export default function Home() {
  const { data, online, error, command } = useTelemetry();

  if (!data) {
    return (
      <main className="grid min-h-screen place-items-center bg-background px-6 text-foreground">
        <section className="offline-card">
          <div className="brand-mark mx-auto"><WifiOff className="size-5" /></div>
          <span className="eyebrow mt-5">Vortex TCS Lab</span>
          <h1>Conectando à planta veicular</h1>
          <p>Inicie o backend Python em <code>127.0.0.1:8765</code>. O painel reconecta automaticamente.</p>
          {error && <pre>{error}</pre>}
        </section>
      </main>
    );
  }

  const maximumSlip = Math.max(...data.wheels.map((wheel) => wheel.slip_pct));
  const activeAlert = data.alerts.find((alert) => alert.severity === 'critical' || alert.severity === 'warning') ?? data.alerts[0];
  const diagnostic = data.ecu_diagnostics;
  const modeLabel = data.connected.can ? 'CAN HARDWARE' : 'VIRTUAL BUS';
  const drivenAxle = data.profile.drivetrain === 'RWD' ? 'REAR AXLE' : 'ALL-WHEEL';

  return (
    <main className="min-h-screen bg-background text-foreground">
      {!online && <div className="connection-warning"><WifiOff /> Backend offline · exibindo a última amostra válida</div>}
      <header className="topbar">
        <div className="flex min-w-0 items-center gap-4">
          <div className="brand-mark"><Brackets className="size-5" /></div>
          <div className="min-w-0"><div className="flex items-center gap-2"><h1 className="truncate text-sm font-black tracking-[0.18em]">VORTEX TCS LAB</h1><Badge className="border-cyan-400/30 bg-cyan-400/10 text-cyan-200">ECU 01</Badge></div><p className="text-[10px] uppercase tracking-[0.24em] text-zinc-500">Vehicle dynamics · Hardware in the loop</p></div>
        </div>
        <div className="hidden items-center gap-5 md:flex">
          <div className="status-pill"><span className={`status-dot ${data.connected.can ? '' : 'status-dot-virtual'}`} /> {modeLabel}</div>
          <div className="status-pill"><Radio className="size-3.5 text-cyan-300" /> {data.connected.hil ? 'VCP ONLINE' : 'HIL VIRTUAL'}</div>
          <div className="font-mono text-xs text-zinc-400">SESSION <b className="text-zinc-100">{formatSession(data.elapsed_s)}</b></div>
        </div>
      </header>

      <section className="telemetry-ribbon">
        <Metric label="VEHICLE SPEED" value={data.vehicle_speed_kph.toFixed(0)} unit="km/h" accent />
        <Metric label="ENGINE" value={data.engine_rpm.toLocaleString('en-US', { maximumFractionDigits: 0 })} unit={`rpm · g${data.gear}`} />
        <Metric label="THROTTLE" value={data.throttle_pct.toFixed(0)} unit="%" />
        <Metric label="TORQUE LIMIT" value={data.torque_limit_pct.toFixed(0)} unit="%" accent />
        <Metric label="LONG. G" value={`${data.longitudinal_g >= 0 ? '+' : ''}${data.longitudinal_g.toFixed(2)}`} unit="g" />
        <Metric label="ROAD μ" value={data.road_friction.toFixed(2)} unit={data.scenario.name} />
      </section>

      <div className="dashboard-grid">
        <aside className="panel control-panel">
          <div className="section-heading"><Gauge className="size-4" /><span>Driver controls</span></div>
          <div className="grid grid-cols-3 gap-2">
            <Button onClick={() => void command({ action: 'start' })} className="h-9 bg-cyan-400 font-bold text-zinc-950 hover:bg-cyan-300"><Play /> RUN</Button>
            <Button onClick={() => void command({ action: 'pause' })} variant="outline" className="h-9 border-white/10 bg-white/3"><Pause /> HOLD</Button>
            <Button onClick={() => void command({ action: 'reset' })} variant="outline" size="icon-lg" className="h-9 border-white/10 bg-white/3" aria-label="Reset simulation"><RotateCcw /></Button>
          </div>

          <div className="mt-6 space-y-4">
            <label className="range-control"><span><b>Throttle</b><output>{data.throttle_pct.toFixed(0)}%</output></span><input aria-label="Throttle" type="range" min="0" max="100" value={data.throttle_pct} onChange={(event) => void command({ throttle_pct: Number(event.target.value) })} /></label>
            <label className="range-control range-red"><span><b>Brake</b><output>{data.brake_pct.toFixed(0)}%</output></span><input aria-label="Brake" type="range" min="0" max="100" value={data.brake_pct} onChange={(event) => void command({ brake_pct: Number(event.target.value) })} /></label>
            <label className="range-control"><span><b>Steering</b><output>{data.steering_deg >= 0 ? '+' : ''}{data.steering_deg.toFixed(1)}°</output></span><input aria-label="Steering" type="range" min="-30" max="30" step="0.5" value={data.steering_deg} onChange={(event) => void command({ steering_deg: Number(event.target.value) })} /></label>
          </div>

          <Button onClick={() => void command({ action: 'inject_slip', duration_s: 2.0 })} variant="destructive" className="mt-5 h-9 w-full border border-red-400/20 bg-red-500/12 font-mono text-[10px] font-bold tracking-wider text-red-300"><Crosshair /> INJECT SLIP EVENT</Button>

          <div className="section-heading mt-7"><Zap className="size-4" /><span>Vehicle profile</span></div>
          <div className="mode-stack">
            {data.available_profiles.map((profile, index) => (
              <button onClick={() => void command({ profile: profile.key })} className={`mode-button ${data.profile.key === profile.key ? 'mode-active' : ''}`} key={profile.key}>
                <span>{String(index + 1).padStart(2, '0')}</span><div><b>{profile.name}</b><small>{profile.drivetrain} · {profile.mass_kg.toLocaleString('en-US')} kg · {profile.code}</small></div>
              </button>
            ))}
          </div>

          <div className="section-heading mt-7"><Waves className="size-4" /><span>Scenario</span></div>
          <div className="grid grid-cols-2 gap-2">
            {data.available_scenarios.map((scenario) => <button onClick={() => void command({ scenario: scenario.key })} className={`scenario ${data.scenario.key === scenario.key ? 'active' : ''}`} key={scenario.key}>{scenario.name}</button>)}
          </div>

          <div className="simulation-facts"><div><span>DISTANCE</span><b>{(data.distance_m / 1000).toFixed(2)} km</b></div><div><span>LAP</span><b>{String(data.lap).padStart(2, '0')}</b></div></div>
        </aside>

        <section className="panel vehicle-panel">
          <div className="vehicle-heading">
            <div><span className="eyebrow">Live chassis map</span><h2>{data.profile.name} <em>{data.profile.code}</em></h2></div>
            <div className="flex flex-wrap justify-end gap-2">
              {data.control_active && <Badge className="border-red-400/30 bg-red-500/12 text-red-300"><AlertTriangle /> TC ACTIVE</Badge>}
              {!data.control_active && <Badge className="border-cyan-400/30 bg-cyan-400/10 text-cyan-200"><ShieldCheck /> GRIP NOMINAL</Badge>}
              <Badge className="border-emerald-400/30 bg-emerald-400/10 text-emerald-200"><ShieldCheck /> FAILSAFE ARMED</Badge>
            </div>
          </div>

          <div className="vehicle-stage">
            <div className="stage-axis stage-axis-x" /><div className="stage-axis stage-axis-y" />
            <div className="aero-readout aero-front"><span>FRONT LOAD</span><b>{data.front_load_kn.toFixed(2)} kN</b></div>
            <div className="aero-readout aero-rear"><span>REAR LOAD</span><b>{data.rear_load_kn.toFixed(2)} kN</b></div>
            <div className="wheel-position wheel-fl"><WheelCard wheel={data.wheels[0]} /></div>
            <div className="wheel-position wheel-fr"><WheelCard wheel={data.wheels[1]} /></div>
            <div className="wheel-position wheel-rl"><WheelCard wheel={data.wheels[2]} /></div>
            <div className="wheel-position wheel-rr"><WheelCard wheel={data.wheels[3]} /></div>
            <div className="car-glow" />
            <img className="car-render" src="/formula-car-top.png" alt="Original open-wheel race car viewed from above" />
            {data.control_active && <div className="traction-callout"><span className="pulse-ring" /><div><b>{drivenAxle} SLIP</b><small>Torque request cut −{Math.max(0, 100 - data.torque_limit_pct).toFixed(0)}%</small></div></div>}
          </div>

          <div className="vehicle-footer">
            <div><span>Yaw rate</span><b>{data.yaw_rate_dps >= 0 ? '+' : ''}{data.yaw_rate_dps.toFixed(1)}°/s</b></div>
            <div><span>Lateral G</span><b>{data.lateral_g >= 0 ? '+' : ''}{data.lateral_g.toFixed(2)} g</b></div>
            <div><span>Ride height model</span><b>{data.wheels[0].suspension_mm.toFixed(0)} / {data.wheels[2].suspension_mm.toFixed(0)} mm</b></div>
            <div><span>Control source</span><b>{data.control_source}</b></div>
          </div>
        </section>

        <aside className="panel bus-panel">
          <div className="section-heading justify-between"><div className="flex items-center gap-2"><Cable className="size-4" /><span>CAN bus</span></div><Badge className="border-emerald-400/20 bg-emerald-400/8 text-emerald-300">{data.can_stats.bus_load_pct.toFixed(1)}% LOAD</Badge></div>
          <div className="bus-summary"><div><span>ECU RX</span><b>{data.can_stats.rx.toLocaleString()}</b></div><div><span>ECU TX</span><b>{data.can_stats.tx.toLocaleString()}</b></div><div><span>LOSS</span><b className={data.can_stats.loss ? 'text-red-400' : 'text-emerald-300'}>{data.can_stats.loss}</b></div></div>
          <div className="can-list">
            {data.frames.slice(0, 7).map((frame, index) => (
              <article className="can-frame" key={`${frame.timestamp}-${index}`} style={{ opacity: 1 - index * 0.075 }}>
                <div className="flex items-center justify-between"><span className={`direction ${frame.direction === 'TX' ? 'direction-tx' : ''}`}>{frame.direction}</span><time>{frame.timestamp.toFixed(3)}</time></div>
                <div className="mt-2 flex items-baseline justify-between gap-3"><b>{frame.name}</b><code>{frame.identifier}</code></div><pre>{frame.data}</pre>
              </article>
            ))}
          </div>

          {activeAlert && <div className={`alert-card alert-${activeAlert.severity}`}><div className="alert-icon"><AlertTriangle /></div><div><span>{activeAlert.severity.toUpperCase()} · LAP {String(data.lap).padStart(2, '0')}</span><b>{activeAlert.title}</b><p>{activeAlert.detail}</p></div></div>}

          <div className="ecu-health">
            <div className="section-heading"><Activity className="size-4" /><span>ECU health</span></div>
            <div className="health-row"><span>Control WCET</span><b>{Number(diagnostic.control_wcet_us ?? 0)} μs</b></div>
            <div className="health-row"><span>Loop deadline</span><b className="text-emerald-300">5.0 ms</b></div>
            <div className="health-row"><span>Heap free</span><b>{Number(diagnostic.free_heap_bytes ?? 0).toLocaleString()} B</b></div>
            <div className="health-row"><span>HIL CRC errors</span><b className={data.hil_stats.crc_errors ? 'text-red-400' : 'text-emerald-300'}>{data.hil_stats.crc_errors}</b></div>
            <div className="health-row"><span>CAN status</span><b className="text-emerald-300">ACTIVE</b></div>
          </div>
        </aside>
      </div>

      <section className="charts-grid">
        <article className="chart-panel">
          <div className="chart-heading"><div><span className="eyebrow">Wheel correlation</span><h3>Vehicle vs fastest wheel</h3></div><span>km/h · 15 s window</span></div>
          <ChartContainer config={dynamicsChart} className="h-[190px] w-full">
            <LineChart accessibilityLayer data={data.history.slice(-300)} margin={{ top: 12, right: 10, left: -20, bottom: 0 }}>
              <CartesianGrid vertical={false} stroke="rgba(255,255,255,.07)" /><XAxis dataKey="time" tickFormatter={(value) => Number(value).toFixed(0)} tickLine={false} axisLine={false} minTickGap={30} /><YAxis tickLine={false} axisLine={false} width={45} /><ChartTooltip content={<ChartTooltipContent indicator="line" />} /><Line dataKey="speed" type="monotone" stroke="var(--color-speed)" strokeWidth={2} dot={false} isAnimationActive={false} /><Line dataKey="wheel" type="monotone" stroke="var(--color-wheel)" strokeWidth={1.5} dot={false} isAnimationActive={false} />
            </LineChart>
          </ChartContainer>
        </article>
        <article className="chart-panel">
          <div className="chart-heading"><div><span className="eyebrow">Control response</span><h3>Slip vs torque limit</h3></div><span>% · engage 12 / release 8</span></div>
          <ChartContainer config={controlChart} className="h-[190px] w-full">
            <LineChart accessibilityLayer data={data.history.slice(-300)} margin={{ top: 12, right: 10, left: -20, bottom: 0 }}>
              <CartesianGrid vertical={false} stroke="rgba(255,255,255,.07)" /><XAxis dataKey="time" tickFormatter={(value) => Number(value).toFixed(0)} tickLine={false} axisLine={false} minTickGap={30} /><YAxis domain={[0, 100]} tickLine={false} axisLine={false} width={45} /><ChartTooltip content={<ChartTooltipContent indicator="line" />} /><Line dataKey="slip" type="monotone" stroke="var(--color-slip)" strokeWidth={2} dot={false} isAnimationActive={false} /><Line dataKey="torque" type="monotone" stroke="var(--color-torque)" strokeWidth={1.5} dot={false} isAnimationActive={false} />
            </LineChart>
          </ChartContainer>
        </article>
      </section>

      <footer className="footer-strip">
        <div><CircleGauge className="size-4 text-cyan-300" /><span>Peak slip</span><b>{maximumSlip.toFixed(1)}%</b></div>
        <div className="footer-track"><span style={{ width: `${Math.min(100, maximumSlip / 0.2)}%` }} /></div>
        <div className="hidden lg:flex"><span>Control source</span><b>{data.control_source}</b></div>
        <div><span>Frame age</span><b>≤ 10 ms</b></div>
      </footer>
    </main>
  );
}
