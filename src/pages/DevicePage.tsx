import { useEffect, useState, type CSSProperties, type ReactNode } from "react";
import { ButtonItem, Field, Navigation, PanelSection, PanelSectionRow, ToggleField, useParams } from "@decky/ui";
import { getCommands, removeCommand, setPluginEnabled, type Command, type Device, type Snapshot } from "../api";
import { showCommandDialog } from "../components/CommandDialog";
import { Page } from "../components/Page";
import { showUnpairDialog } from "../components/UnpairDialog";
import { BatteryIcon, DeviceIcon, PluginIcon, SignalIcon } from "../icons";
import { go } from "../nav";
import { notify, notifyResult } from "../notify";
import { CONTROLS, PLUGIN_INFO, type PluginId } from "../plugins";
import { ROUTES, pluginsPath } from "../routes";
import { useSnapshot } from "../useSnapshot";
import { batteryLabel, deviceById } from "../view";

const DIM = "#8b929a";
const RUNCOMMAND: PluginId = "kdeconnect_runcommand";
const NOTIFICATIONS: PluginId = "kdeconnect_notifications";

export const SUBTITLE_STYLE: CSSProperties = {
  display: "flex",
  alignItems: "center",
  gap: 8,
  padding: "0 16px 8px",
  color: DIM,
  fontSize: 14,
};
const CMD_STYLE: CSSProperties = { fontFamily: "monospace", fontSize: 12, color: DIM, wordBreak: "break-all" };
const ROW_LABEL: CSSProperties = { display: "flex", alignItems: "center", gap: 10 };

/** The `:id` route param, decoded. */
export function useDeviceId(): string {
  const { id } = useParams<{ id: string }>();
  try {
    return decodeURIComponent(id);
  } catch {
    return id;
  }
}

/** The device with this id, when it is in the snapshot and connected. */
export function connectedDevice(snapshot: Snapshot | null, id: string): Device | null {
  const dev = deviceById(snapshot, id);
  return dev && dev.status === "connected" ? dev : null;
}

/** Shown when the page's device was unpaired or left while the page was open. */
export function NotConnected({ title }: { title: string }) {
  return (
    <Page title={title}>
      <PanelSection>
        <PanelSectionRow>
          <Field label="This device is no longer connected" bottomSeparator="none" />
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" onClick={() => Navigation.NavigateBack()}>
            Back
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>
    </Page>
  );
}

/**
 * A plugin's toggle. Disabled while its own save is pending; a failed save is
 * notified and the toggle remounts from `checked` (Steam's toggle keeps its own
 * state and ignores an unchanged `checked`).
 */
export function PluginToggle({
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
    <PanelSectionRow>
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
    </PanelSectionRow>
  );
}

function InfoRow({ icon, label, value }: { icon: ReactNode; label: string; value: string }) {
  return (
    <PanelSectionRow>
      <Field
        label={
          <span style={ROW_LABEL}>
            {icon}
            {label}
          </span>
        }
        padding="compact"
      >
        <span style={{ color: DIM }}>{value}</span>
      </Field>
    </PanelSectionRow>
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
    <PanelSection title={PLUGIN_INFO[RUNCOMMAND].name}>
      {commands === null ? (
        <PanelSectionRow>
          <Field label="Loading…" padding="compact" bottomSeparator="none" />
        </PanelSectionRow>
      ) : commands.length === 0 ? (
        <PanelSectionRow>
          <Field label={<span style={{ color: DIM }}>No commands</span>} padding="compact" />
        </PanelSectionRow>
      ) : (
        commands.map((c) => (
          <PanelSectionRow key={c.key}>
            <ButtonItem
              label={c.name}
              description={<span style={CMD_STYLE}>{c.command}</span>}
              disabled={busy}
              onClick={() => void remove(c)}
            >
              Remove
            </ButtonItem>
          </PanelSectionRow>
        ))
      )}
      <PanelSectionRow>
        <ButtonItem layout="below" disabled={busy} onClick={() => showCommandDialog(dev, () => void load())}>
          Add command
        </ButtonItem>
      </PanelSectionRow>
    </PanelSection>
  );
}

export function DevicePage() {
  const id = useDeviceId();
  const { snapshot, refresh } = useSnapshot();

  if (snapshot === null) {
    return (
      <Page title="">
        <PanelSection spinner />
      </Page>
    );
  }

  const dev = connectedDevice(snapshot, id);
  if (!dev) return <NotConnected title={deviceById(snapshot, id)?.name ?? "Device"} />;

  const battery = batteryLabel(dev);
  const controls = CONTROLS.filter((p) => dev.supportedPlugins.includes(p));
  const onSaved = () => void refresh();

  return (
    <Page title={dev.name}>
      <div style={SUBTITLE_STYLE}>
        <DeviceIcon type={dev.type} size={18} />
        Connected
      </div>

      {(battery !== null || dev.sims.length > 0) && (
        <PanelSection title="Information">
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
        </PanelSection>
      )}

      {controls.length > 0 && (
        <PanelSection title="Controls">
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
        </PanelSection>
      )}

      {dev.plugins[RUNCOMMAND] && <RunCommands dev={dev.id} />}

      <PanelSection title="Actions">
        <PanelSectionRow>
          <ButtonItem layout="below" onClick={() => go(pluginsPath(dev.id))}>
            Plugin Settings
          </ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" onClick={() => showUnpairDialog(dev, () => go(ROUTES.devices))}>
            Unpair
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>
    </Page>
  );
}
