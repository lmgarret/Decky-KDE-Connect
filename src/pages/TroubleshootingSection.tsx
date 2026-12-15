import { useEffect, useRef, useState } from "react";
import {
  ButtonItem,
  DialogBody,
  DialogControlsSection,
  DialogControlsSectionHeader,
  Field,
  Focusable,
} from "@decky/ui";
import { getLogs, restartDaemon, type Snapshot } from "../api";
import { notify, notifyResult } from "../notify";

const LOG_LINES = 200;
const LOG_STYLE = {
  fontFamily: "monospace",
  fontSize: "12px",
  lineHeight: "16px",
  whiteSpace: "pre-wrap",
  overflowWrap: "anywhere",
  maxHeight: "240px",
  overflowY: "auto",
  margin: 0,
  padding: "6px",
  // Without these the box can grow past the section's width and widen the page.
  boxSizing: "border-box",
  width: "100%",
  minWidth: 0,
  background: "rgba(0, 0, 0, 0.3)",
} as const;

function daemonLabel(s: Snapshot): string {
  if (s.daemon === "desktop") return "Managed by Desktop Mode";
  if (s.daemon === "running") return `Running · restarted ${s.restarts ?? 0} times`;
  if (s.daemon === "starting") return "Starting…";
  return "Stopped";
}

/** The daemon's state, its log, and Restart. */
export function TroubleshootingSection({
  snapshot,
  refresh,
}: {
  snapshot: Snapshot;
  refresh: () => Promise<void>;
}) {
  const [logs, setLogs] = useState("");
  const [pending, setPending] = useState(false);
  const logRef = useRef<HTMLDivElement>(null);

  async function loadLogs() {
    try {
      setLogs((await getLogs(LOG_LINES)).join("\n"));
    } catch {
      notify("Failed");
    }
  }

  useEffect(() => {
    void loadLogs();
  }, []);

  // Show the newest lines first: start the box scrolled to the bottom.
  useEffect(() => {
    const el = logRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [logs]);

  async function restart() {
    if (pending) return;
    setPending(true);
    try {
      notifyResult(await restartDaemon());
    } catch {
      notify("Failed");
    } finally {
      setPending(false);
      await refresh();
      await loadLogs();
    }
  }

  return (
    <DialogBody style={{ paddingBottom: 48 }}>
      <DialogControlsSection>
        <DialogControlsSectionHeader>KDE Connect</DialogControlsSectionHeader>
        <Field label="KDE Connect daemon" focusable>
          {daemonLabel(snapshot)}
        </Field>
        <ButtonItem label="Restart KDE Connect" disabled={pending} onClick={() => void restart()}>
          Restart
        </ButtonItem>
      </DialogControlsSection>
      <DialogControlsSection>
        <DialogControlsSectionHeader>Log</DialogControlsSectionHeader>
        {/* Focusable (onActivate) so the gamepad can land on the box and scroll it. */}
        <Focusable ref={logRef} style={LOG_STYLE} onActivate={() => {}}>
          {/* Plain text child: React escapes it, the log is never parsed as HTML. */}
          {logs}
        </Focusable>
        <ButtonItem label={`Last ${LOG_LINES} lines`} onClick={() => void loadLogs()}>
          Refresh logs
        </ButtonItem>
      </DialogControlsSection>
    </DialogBody>
  );
}
