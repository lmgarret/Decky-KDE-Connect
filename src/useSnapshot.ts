import { useCallback, useEffect, useState } from "react";
import { addEventListener, removeEventListener } from "@decky/api";
import { EVENTS, getSnapshot, type Snapshot } from "./api";

/** The latest snapshot: fetched on mount, then kept current by the backend's `snapshot` events. */
export function useSnapshot(): { snapshot: Snapshot | null; refresh: () => Promise<void> } {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);

  const refresh = useCallback(async () => {
    try {
      setSnapshot(await getSnapshot());
    } catch {
      // Keep the last snapshot; the next event or refresh updates it.
    }
  }, []);

  useEffect(() => {
    const onSnapshot = (s: Snapshot) => setSnapshot(s);
    addEventListener<[Snapshot]>(EVENTS.snapshot, onSnapshot);
    void refresh();
    return () => {
      removeEventListener(EVENTS.snapshot, onSnapshot);
    };
  }, [refresh]);

  return { snapshot, refresh };
}
