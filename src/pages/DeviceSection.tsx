import { Fragment, useEffect, useState, type CSSProperties, type ReactNode } from "react";
import {
  ButtonItem,
  DialogBody,
  DialogControlsSection,
  DialogControlsSectionHeader,
  Field,
  Navigation,
  TextField,
  ToggleField,
} from "@decky/ui";
import {
  getCommands,
  getIncomingPath,
  removeCommand,
  setIncomingPath,
  setPluginEnabled,
  type Command,
  type Snapshot,
} from "../api";
import { showCommandDialog } from "../components/CommandDialog";
import { showUnpairDialog } from "../components/UnpairDialog";
import { BatteryIcon, PluginIcon, SignalIcon } from "../icons";
import { notify, notifyResult } from "../notify";
import { CONTROLS, PLUGIN_INFO, RELEVANT_PLUGINS, type PluginId } from "../plugins";
import { ROUTES } from "../routes";
import { batteryLabel, connectedDevice } from "../view";

const DIM = "#8b929a";
const RUNCOMMAND: PluginId = "kdeconnect_runcommand";
const NOTIFICATIONS: PluginId = "kdeconnect_notifications";
const SHARE: PluginId = "kdeconnect_share";
/** Plugin settings past the Controls group, in KDE Connect's order. */
const OTHER_PLUGINS = RELEVANT_PLUGINS.filter((p) => !CONTROLS.includes(p));

// Room under the last row for Steam's footer, which overlays the bottom of the section.
const BODY_STYLE = { paddingBottom: 48 } as const;
const CMD_STYLE: CSSProperties = { fontFamily: "monospace", fontSize: 12, color: DIM, wordBreak: "break-all" };
const ROW_LABEL: CSSProperties = { display: "flex", alignItems: "center", gap: 10 };

/** Shown when the section's device was unpaired or left while the page was open. */
function NotConnected() {
  return (
    <DialogBody style={BODY_STYLE}>
      <DialogControlsSection>
        <Field label="This device is no longer connected" bottomSeparator="none" />
        <ButtonItem layout="below" onClick={() => Navigation.Navigate(ROUTES.devices)}>
          Devices
        </ButtonItem>
      </DialogControlsSection>
    </DialogBody>
  );
}

/**
 * A plugin's toggle. Disabled while its own save is pending; a failed save is
 * notified and the toggle remounts from `checked` (Steam's toggle keeps its own
 * state and ignores an unchanged `checked`).
 */
function PluginToggle({
  dev,
  id,
  checked,
  hint,
  onSaved,
}: {
  dev: string;
  id: PluginId;
  checked: boolean;
  hint?: ReactNode;
  onSaved: () => void;
}) {
  const [pending, setPending] = useState(false);
  const [rev, setRev] = useState(0);
  const info = PLUGIN_INFO[id];

  async function change(on: boolean) {
    setPending(true);
    try {
      if (notifyResult(await setPluginEnabled(dev, id, on))) onSaved();
      else setRev((n) => n + 1);
    } catch {
      notify("Failed");
      setRev((n) => n + 1);
    } finally {
      setPending(false);
    }
  }

  return (
    <ToggleField
      key={rev}
      label={
        <span style={ROW_LABEL}>
          <PluginIcon id={id} size={18} />
          {info.name}
        </span>
      }
      description={
        <>
          {info.description}
          {hint && <div style={{ marginTop: 4, color: DIM }}>{hint}</div>}
        </>
      }
      checked={checked}
      disabled={pending}
      onChange={(on) => void change(on)}
    />
  );
}

function InfoRow({ icon, label, value }: { icon: ReactNode; label: string; value: string }) {
  return (
    <Field
      label={
        <span style={ROW_LABEL}>
          {icon}
          {label}
        </span>
      }
      focusable
    >
      <span style={{ color: DIM }}>{value}</span>
    </Field>
  );
}

function RunCommands({ dev }: { dev: string }) {
  const [commands, setCommands] = useState<Command[] | null>(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      setCommands(await getCommands(dev));
    } catch {
      setCommands([]);
      notify("Failed");
    }
  }

  useEffect(() => {
    void load();
  }, [dev]);

  async function remove(c: Command) {
    setBusy(true);
    try {
      notifyResult(await removeCommand(dev, c.key));
    } catch {
      notify("Failed");
    } finally {
      setBusy(false);
      await load();
    }
  }

  return (
    <DialogControlsSection>
      <DialogControlsSectionHeader>{PLUGIN_INFO[RUNCOMMAND].name}</DialogControlsSectionHeader>
      {commands === null ? (
        <Field label="Loading…" bottomSeparator="none" />
      ) : commands.length === 0 ? (
        <Field label={<span style={{ color: DIM }}>No commands</span>} />
      ) : (
        commands.map((c) => (
          <ButtonItem
            key={c.key}
            label={c.name}
            description={<span style={CMD_STYLE}>{c.command}</span>}
            disabled={busy}
            onClick={() => void remove(c)}
          >
            Remove
          </ButtonItem>
        ))
      )}
      <ButtonItem layout="below" disabled={busy} onClick={() => showCommandDialog(dev, () => void load())}>
        Add command
      </ButtonItem>
    </DialogControlsSection>
  );
}

/** "Save received files to": loaded on mount, saved on blur when changed. */
function IncomingPath({ dev }: { dev: string }) {
  const [saved, setSaved] = useState<string | null>(null);
  const [value, setValue] = useState("");
  const [pending, setPending] = useState(false);

  useEffect(() => {
    let live = true;
    getIncomingPath(dev)
      .then((p) => {
        if (!live) return;
        setSaved(p ?? "");
        setValue(p ?? "");
      })
      .catch(() => {
        if (live) setSaved("");
        notify("Failed");
      });
    return () => {
      live = false;
    };
  }, [dev]);

  async function save() {
    if (saved === null) return;
    const path = value.trim();
    if (path === saved) {
      setValue(saved);
      return;
    }
    setPending(true);
    try {
      if (notifyResult(await setIncomingPath(dev, path))) {
        setSaved(path);
        setValue(path);
      } else {
        setValue(saved);
      }
    } catch {
      notify("Failed");
      setValue(saved);
    } finally {
      setPending(false);
    }
  }

  return (
    <TextField
      label="Save received files to"
      value={value}
      disabled={saved === null || pending}
      onChange={(e) => setValue(e.target.value)}
      onBlur={() => void save()}
    />
  );
}

/**
 * One paired device: battery and signal, its plugins and their settings, and
 * Unpair. `onOpen` runs on mount and returns the cleanup for unmount, so the
 * page keeps this device's sidebar entry while it is shown.
 */
export function DeviceSection({
  id,
  snapshot,
  refresh,
  onOpen,
}: {
  id: string;
  snapshot: Snapshot | null;
  refresh: () => Promise<void>;
  onOpen: (id: string) => () => void;
}) {
  useEffect(() => onOpen(id), [id, onOpen]);

  const dev = connectedDevice(snapshot, id);
  if (!dev) return <NotConnected />;

  const battery = batteryLabel(dev);
  const supported = (p: PluginId) => dev.supportedPlugins.includes(p);
  const controls = CONTROLS.filter(supported);
  const others = OTHER_PLUGINS.filter(supported);
  const onSaved = () => void refresh();

  return (
    <DialogBody style={BODY_STYLE}>
      {(battery !== null || dev.sims.length > 0) && (
        <DialogControlsSection>
          <DialogControlsSectionHeader>Information</DialogControlsSectionHeader>
          {battery !== null && dev.battery !== null && (
            <InfoRow
              icon={<BatteryIcon level={dev.battery} charging={dev.charging} size={18} />}
              label="Battery"
              value={battery}
            />
          )}
          {dev.sims.map((s, i) => (
            <InfoRow
              key={i}
              icon={<SignalIcon strength={s.strength} size={18} />}
              label={s.name}
              value={s.strength < 0 ? "No signal" : s.networkType}
            />
          ))}
        </DialogControlsSection>
      )}

      {controls.length > 0 && (
        <DialogControlsSection>
          <DialogControlsSectionHeader>Controls</DialogControlsSectionHeader>
          {controls.map((p) => (
            <PluginToggle
              key={p}
              dev={dev.id}
              id={p}
              checked={dev.plugins[p] ?? false}
              hint={p === NOTIFICATIONS ? "Choose apps in KDE Connect on your phone" : undefined}
              onSaved={onSaved}
            />
          ))}
        </DialogControlsSection>
      )}

      {dev.plugins[RUNCOMMAND] && <RunCommands dev={dev.id} />}

      {others.length > 0 && (
        <DialogControlsSection>
          <DialogControlsSectionHeader>Plugins</DialogControlsSectionHeader>
          {others.map((p) => (
            <Fragment key={p}>
              <PluginToggle dev={dev.id} id={p} checked={dev.plugins[p] ?? false} onSaved={onSaved} />
              {p === SHARE && dev.plugins[SHARE] && <IncomingPath dev={dev.id} />}
            </Fragment>
          ))}
        </DialogControlsSection>
      )}

      <DialogControlsSection>
        <DialogControlsSectionHeader>Pairing</DialogControlsSectionHeader>
        <ButtonItem
          label="Unpair"
          description="You will need to pair again to use it with this Deck"
          onClick={() => showUnpairDialog(dev, () => Navigation.Navigate(ROUTES.devices))}
        >
          Unpair
        </ButtonItem>
      </DialogControlsSection>
    </DialogBody>
  );
}
