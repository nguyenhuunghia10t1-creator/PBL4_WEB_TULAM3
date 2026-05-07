import { useEffect, useState } from "react";
import type { HistoryPoint } from "../types/hmi";

const BASE_URL = import.meta.env.VITE_BACKEND_URL ?? "http://localhost:8000";

export interface HistoryPowerState {
  points: HistoryPoint[];
  loading: boolean;
  error: string | null;
}

export interface HistoryPowerParams {
  start?: string;
  end?: string;
  interval?: string;
}

export function useHistoryPower(params: HistoryPowerParams = {}): HistoryPowerState {
  const { start = "-24h", end = "now()", interval = "1h" } = params;
  const [points, setPoints] = useState<HistoryPoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const url = `${BASE_URL}/api/history/power?start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}&interval=${encodeURIComponent(interval)}`;

  useEffect(() => {
    let cancelled = false;

    fetch(url)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json() as Promise<{ points: HistoryPoint[] }>;
      })
      .then((body) => {
        if (!cancelled) {
          setPoints(body.points ?? []);
          setError(null);
          setLoading(false);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : String(err));
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [url]);

  return { points, loading, error };
}
