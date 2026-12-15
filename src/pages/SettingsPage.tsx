import { useEffect, useRef, useState } from "react";
import {
  ButtonItem,
  Field,
  Focusable,
  PanelSection,
  PanelSectionRow,
  TextField,
  ToggleField,
} from "@decky/ui";
import {
  getLogs,
  getSettings,
  restartDaemon,
  setDeviceName,
  setSetting,
  type Settings,
  type Snapshot,
} from "../api";
import { useSnapshot } from "../useSnapshot";
import { notify, notifyResult } from "../notify";
import { Page } from "../components/Page";

const LOG_LINES = 200;
const LOG_STYLE = {
  fontFamily: "monospace",
  fontSize: "12px",
  lineHeight: "16px",
  whiteSpace: "pre-wrap",
  overflowWrap: "anywhere",
  maxHeight: "240px",
  overflowY: "auto",
  // Inset like a Field (16px): a plain element in a PanelSectionRow gets none.
  margin: "0 16px",
  padding: "6px",
  // Without these the box takes the row's full width plus its margin and widens the page.
  boxSizing: "border-box",
  width: "calc(100% - 32px)",
  minWidth: 0,
  background: "rgba(0, 0, 0, 0.3)",
} as const;

type ToggleKey = "startOnBoot" | "callToasts" | "fileToasts";

function daemonLabel(s: Snapshot | null): string {
  if (s === null) return "";
  if (s.daemon === "desktop") return "Managed by Desktop Mode";
  if (s.daemon === "running") return `Running · restarted ${s.restarts ?? 0} times`;
  return "Stopped";
}

export function SettingsPage() {
  const { snapshot, refresh } = useSnapshot();
  const [settings, setSettings] = useState<Settings | null>(null);
  // The user's edit of the device name; null shows the daemon's announced name.
  const [name, setName] = useState<string | null>(null);
  const [logs, setLogs] = useState("");
  const [pending, setPending] = useState(false);
  // Bumped to remount the toggles from the saved values: Steam's toggles keep
  // their own state and ignore an unchanged `checked` after a failed save.
  const [rev, setRev] = useState(0);
  const logRef = useRef<HTMLDivElement>(null);

  async function loadSettings() {
    try {
      setSettings(await getSettings());
    } catch {
      notify("Failed");
    }
  }

  async function loadLogs() {
    try {
      setLogs((await getLogs(LOG_LINES)).join("\n"));
    } catch {
      notify("Failed");
    }
  }

  useEffect(() => {
    void loadSettings();
    void loadLogs();
  }, []);

  // Show the newest lines first: start the box scrolled to the bottom.
  useEffect(() => {
    const el = logRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [logs, rev]);

  async function save(key: ToggleKey, value: boolean) {
    if (pending) return;
    setPending(true);
    try {
      if (!notifyResult(await setSetting(key, value))) setRev((n) => n + 1);
    } catch {
      notify("Failed");
      setRev((n) => n + 1);
    } finally {
      setPending(false);
      await loadSettings();
    }
  }

  async function saveName() {
    if (name === null || snapshot === null) return;
    if (name.trim() === snapshot.announcedName) {
      setName(null);
      return;
    }
    try {
      if (notifyResult(await setDeviceName(name))) await refresh();
    } catch {
      notify("Failed");
    }
    // Back to the daemon's value: the new name on success, the old one on failure.
    setName(null);
  }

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

  if (settings === null) {
    return (
      <Page title="Settings">
        <PanelSection spinner />
      </Page>
    );
  }

  const toggle = (label: string, key: ToggleKey) => (
    <PanelSectionRow>
      <ToggleField
        label={label}
        checked={settings[key]}
        disabled={pending}
        onChange={(v) => void save(key, v)}
      />
    </PanelSectionRow>
  );

  const running = snapshot?.daemon === "running";

  return (
    <Page title="Settings" key={rev}>
      <PanelSection>
        {toggle("Start on boot", "startOnBoot")}
        <PanelSectionRow>
          <TextField
            label="Device name"
            description="How this Deck appears on your other devices"
            value={name ?? snapshot?.announcedName ?? ""}
            disabled={!running}
            onChange={(e) => setName(e.target.value)}
            onBlur={() => void saveName()}
          />
        </PanelSectionRow>
      </PanelSection>
      <PanelSection title="Toasts">
        {toggle("Incoming calls", "callToasts")}
        {toggle("Received files", "fileToasts")}
      </PanelSection>
      <PanelSection title="Troubleshooting">
        <PanelSectionRow>
          <Field label="KDE Connect daemon">{daemonLabel(snapshot)}</Field>
        </PanelSectionRow>
        <PanelSectionRow>
          {/* Focusable (onActivate) so the gamepad can land on the box and scroll it. */}
          <Focusable ref={logRef} style={LOG_STYLE} onActivate={() => {}}>
            {/* Plain text child: React escapes it, the log is never parsed as HTML. */}
            {logs}
          </Focusable>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" disabled={pending} onClick={() => void restart()}>
            Restart KDE Connect
          </ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" onClick={() => void loadLogs()}>
            Refresh logs
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>
    </Page>
  );
}
