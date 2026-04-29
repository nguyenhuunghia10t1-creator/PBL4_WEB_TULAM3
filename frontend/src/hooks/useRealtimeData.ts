import { useEffect, useState } from "react";
import { io, Socket } from "socket.io-client";

// Phase 2: replace `unknown` with the HmiRealtimePayload type from types/hmi.ts
export function useRealtimeData(backendUrl: string): unknown {
  const [data, setData] = useState<unknown>(null);

  useEffect(() => {
    const socket: Socket = io(backendUrl);

    socket.on("hmi:realtime", (payload: unknown) => {
      setData(payload);
    });

    return () => {
      socket.disconnect();
    };
  }, [backendUrl]);

  return data;
}
