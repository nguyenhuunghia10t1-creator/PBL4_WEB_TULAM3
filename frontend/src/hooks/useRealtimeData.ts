import { useEffect, useRef, useState } from "react";
import { io } from "socket.io-client";
import type { HmiRealtimePayload } from "../types/hmi";

const DEFAULT_URL = import.meta.env.VITE_BACKEND_URL ?? "http://localhost:8000";

export interface RealtimeState {
  data: HmiRealtimePayload | null;
  isConnected: boolean;
  lastError: string | null;
  lastReceivedAt: Date | null;
  ageMs: number | null;
}

export function useRealtimeData(backendUrl?: string): RealtimeState {
  const url = backendUrl ?? DEFAULT_URL;
  const [data, setData] = useState<HmiRealtimePayload | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [lastError, setLastError] = useState<string | null>(null);
  const [lastReceivedAt, setLastReceivedAt] = useState<Date | null>(null);
  const [ageMs, setAgeMs] = useState<number | null>(null);

  // Ref so the age-timer can read the latest value without being a dep.
  const lastReceivedAtRef = useRef<Date | null>(null);

  useEffect(() => {
    const socket = io(url);

    socket.on("connect", () => {
      setIsConnected(true);
      setLastError(null);
    });
    socket.on("disconnect", () => {
      setIsConnected(false);
    });
    socket.on("connect_error", (err: Error) => {
      setLastError(err.message);
    });
    socket.on("hmi:realtime", (payload: HmiRealtimePayload) => {
      const now = new Date();
      lastReceivedAtRef.current = now;
      setLastReceivedAt(now);
      setData(payload);
    });

    return () => {
      socket.disconnect();
    };
  }, [url]);

  // Update ageMs every 500 ms from the ref — not synchronous setState in effect.
  useEffect(() => {
    const id = window.setInterval(() => {
      setAgeMs(
        lastReceivedAtRef.current
          ? Date.now() - lastReceivedAtRef.current.getTime()
          : null,
      );
    }, 500);
    return () => window.clearInterval(id);
  }, []);

  return { data, isConnected, lastError, lastReceivedAt, ageMs };
}
