// §11.3 Socket.IO payload contract — source of truth: docs/device_register_map_v1_5.md

export type HmiInverterStatus = "Running" | "Standby" | "Fault" | "Offline";
export type HmiPvmetStatus = "Normal" | "Stale" | "Offline";
export type HmiSystemStatus = "Normal" | "Warning" | "Fault" | "Offline";

export interface HmiAlarm {
  code: string;
  severity: string;
  message: string;
  device_id: string | null;
}

export interface HmiInverter {
  Status: HmiInverterStatus;
  Udc: number | null;
  Idc: number | null;
  Uac: number | null;
  Iac: number | null;
  Pac: number | null;
  Freq: number | null;
  Energy: number | null;
  Alarm: string | null;
  last_update_at: string | null;
}

export interface HmiSdm630 {
  U_L1: number | null;
  U_L2: number | null;
  U_L3: number | null;
  I_L1: number | null;
  I_L2: number | null;
  I_L3: number | null;
  P_L1: number | null;
  P_L2: number | null;
  P_L3: number | null;
  P_Total: number | null;
  E_Total: number | null;
  Freq: number | null;
  PF: number | null;
  last_update_at: string | null;
}

export interface HmiPvmet75 {
  Irradiance: number | null;
  Ambient_Temp: number | null;
  Module_Temp: number | null;
  Status: HmiPvmetStatus;
  last_update_at: string | null;
}

export interface HmiKpi {
  P_total: number | null;
  E_total: number | null;
  System_Status: HmiSystemStatus;
  Active_Alarm: string | null;
}

export interface HmiRealtimePayload {
  timestamp: string;
  kpi: HmiKpi;
  inverters: Record<string, HmiInverter>;
  sdm630: HmiSdm630;
  pvmet75: HmiPvmet75;
  alarms: HmiAlarm[];
}

export interface HistoryPoint {
  time: string;
  P_total: number | null;
  E_total: number | null;
}
