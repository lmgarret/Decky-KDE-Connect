import { useEffect, useState } from "react";
import {
  DialogBody,
  DialogControlsSection,
  DialogControlsSectionHeader,
  SteamSpinner,
  TextField,
  ToggleField,
} from "@decky/ui";
import { getSettings, setDeviceName, setSetting, type Settings, type Snapshot } from "../api";
import { notify, notifyResult } from "../notify";

type ToggleKey = "startOnBoot" | "callToasts" | "fileToasts";

/** Start on boot, this Deck's name, and which toasts to show. */
export function SettingsSection({ snapshot, refresh }: { snapshot: Snapshot; refresh: () => Promise<void> }) {
  const [settings, setSettings] = useState<Settings | null>(null);
  // The user's edit of the device name; null shows the daemon's announced name.
  const [name, setName] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  // Bumped to remount the toggles from the saved values: Steam's toggles keep
  // their own state and ignore an unchanged `checked` after a failed save.
  const [rev, setRev] = useState(0);

  async function loadSettings() {
    try {
      setSettings(await getSettings());
    } catch {
      notify("Failed");
    }
  }

  useEffect(() => {
    void loadSettings();
  }, []);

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
    if (name === null) return;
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

  if (settings === null) return <SteamSpinner />;

  const toggle = (label: string, key: ToggleKey) => (
    <ToggleField label={label} checked={settings[key]} disabled={pending} onChange={(v) => void save(key, v)} />
  );

  return (
    <DialogBody key={rev} style={{ paddingBottom: 48 }}>
      <DialogControlsSection>
        <DialogControlsSectionHeader>General</DialogControlsSectionHeader>
        {toggle("Start on boot", "startOnBoot")}
        <TextField
          label="Device name"
          description="How this Deck appears on your other devices"
          value={name ?? snapshot.announcedName}
          disabled={snapshot.daemon !== "running"}
          onChange={(e) => setName(e.target.value)}
          onBlur={() => void saveName()}
        />
      </DialogControlsSection>
      <DialogControlsSection>
        <DialogControlsSectionHeader>Toasts</DialogControlsSectionHeader>
        {toggle("Incoming calls", "callToasts")}
        {toggle("Received files", "fileToasts")}
      </DialogControlsSection>
    </DialogBody>
  );
}
