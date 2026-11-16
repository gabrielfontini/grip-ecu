'use client';

import { useCallback, useEffect, useRef, useState } from 'react';

export type WheelTelemetry = {
  code: string;
  name: string;
  speed_kph: number;
  slip_pct: number;
  temperature_c: number;
  suspension_mm: number;
  normal_load_n: number;
  friction: number;
  driven: boolean;
};

export type CanFrame = {
  timestamp: number;
  direction: 'RX' | 'TX';
  identifier: string;
  name: string;
  data: string;
};

export type AlertRecord = {
  timestamp: number;
  severity: 'info' | 'warning' | 'critical' | 'success';
  title: string;
  detail: string;
};

export type HistoryPoint = {
  time: number;
  speed: number;
  wheel: number;
  slip: number;
  torque: number;
};

export type TelemetryState = {
  running: boolean;
  elapsed_s: number;
  distance_m: number;
  lap: number;
  profile: {
    key: string; name: string; code: string; drivetrain: string;
    mass_kg: number; max_power_kw: number; max_torque_nm: number;
    max_speed_kph: number;
  };
  scenario: { key: string; name: string; mu: number[] };
  vehicle_speed_kph: number;
  engine_rpm: number;
  gear: number;
  throttle_pct: number;
  brake_pct: number;
  steering_deg: number;
  torque_limit_pct: number;
  actual_torque_pct: number;
  control_active: boolean;
  failsafe_active: boolean;
  control_source: string;
  longitudinal_g: number;
  lateral_g: number;
  yaw_rate_dps: number;
  road_friction: number;
  front_load_kn: number;
  rear_load_kn: number;
  wheels: WheelTelemetry[];
  connected: { can: boolean; hil: boolean };
  io_errors: string[];
  can_stats: { rx: number; tx: number; loss: number; bus_load_pct: number };
  frames: CanFrame[];
  alerts: AlertRecord[];
  history: HistoryPoint[];
  ecu_diagnostics: Record<string, number | number[]>;
  hil_stats: { rx_frames: number; tx_frames: number; crc_errors: number };
  available_profiles: Array<{ key: string; name: string; code: string; drivetrain: string; mass_kg: number }>;
  available_scenarios: Array<{ key: string; name: string }>;
};

const API = 'http://127.0.0.1:8765';

export function useTelemetry() {
  const [data, setData] = useState<TelemetryState | null>(null);
  const [online, setOnline] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const runningRequest = useRef(false);

  const refresh = useCallback(async () => {
    if (runningRequest.current) return;
    runningRequest.current = true;
    try {
      const response = await fetch(`${API}/api/state`, { cache: 'no-store' });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      setData(await response.json() as TelemetryState);
      setOnline(true);
      setError(null);
    } catch (reason) {
      setOnline(false);
      setError(reason instanceof Error ? reason.message : 'backend offline');
    } finally {
      runningRequest.current = false;
    }
  }, []);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), 100);
    return () => window.clearInterval(timer);
  }, [refresh]);

  const command = useCallback(async (payload: Record<string, unknown>) => {
    try {
      const response = await fetch(`${API}/api/control`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      setData(await response.json() as TelemetryState);
      setOnline(true);
    } catch (reason) {
      setOnline(false);
      setError(reason instanceof Error ? reason.message : 'command failed');
    }
  }, []);

  return { data, online, error, command };
}

export function formatSession(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const remaining = seconds - minutes * 60;
  return `${String(minutes).padStart(2, '0')}:${remaining.toFixed(3).padStart(6, '0')}`;
}
