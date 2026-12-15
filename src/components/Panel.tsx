import { useEffect, useState, type CSSProperties } from "react";
import { ButtonItem, Field, PanelSection, PanelSectionRow, ToggleField } from "@decky/ui";
import { isEnabled, restartDaemon, setEnabled, type Device } from "../api";
import { BatteryIcon, DeviceIcon, SignalIcon } from "../icons";
import { go } from "../nav";
import { notify, notifyResult } from "../notify";
import { ROUTES, devicePath } from "../routes";
import { useSnapshot } from "../useSnapshot";
import { byStatus, panelWarnings, type Warning } from "../view";
import { showPairingDialog } from "./PairingDialog";

const AMBER = "#e0a030";
const RED = "#ff8a8a";
const DIM = "#8b929a";

const DOT: CSSProperties = {
  display: "inline-block",
  width: 6,
  height: 6,
  borderRadius: "50%",
  background: "currentColor",
  marginRight: 8,
  verticalAlign: "middle",
};

function WarningRow({ w, onRestart }: { w: Warning; onRestart: () => void }) {
  const stopped = w.kind === "stopped";
  const text = stopped ? "KDE Connect stopped · Select to restart" : `Pairing request from “${w.dev.name}”`;
  return (
    <PanelSectionRow>
      <Field
        label={
          <span style={{ fontSize: 13, color: stopped ? RED : AMBER }}>
            <span style={DOT} />
            {text}
          </span>
        }
        padding="compact"
        bottomSeparator="none"
        focusable
        highlightOnFocus
        onActivate={() => (stopped ? onRestart() : showPairingDialog(w.dev))}
      />
    </PanelSectionRow>
  );
}

/** Signal and battery, right-aligned in a device row. */
function DeviceStatus({ d }: { d: Device }) {
  const sim = d.sims[0];
  return (
    <span style={{ display: "flex", alignItems: "center", gap: 6, color: DIM, fontSize: 13 }}>
      {sim && (
        <>
          <SignalIcon strength={sim.strength} />
          <span>{sim.strength < 0 ? "–" : sim.networkType}</span>
        </>
      )}
      {d.battery !== null && (
        <>
          <BatteryIcon level={d.battery} charging={d.charging ?? false} />
          <span>{d.battery}%</span>
        </>
      )}
    </span>
  );
}

function DeviceRow({ d }: { d: Device }) {
  return (
    <PanelSectionRow>
      <Field
        label={
          <span style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <DeviceIcon type={d.type} size={18} />
            <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{d.name}</span>
          </span>
        }
        padding="compact"
        bottomSeparator="none"
        focusable
        highlightOnFocus
        onActivate={() => go(devicePath(d.id))}
      >
        <DeviceStatus d={d} />
      </Field>
    </PanelSectionRow>
  );
}

export function Panel() {
  const { snapshot } = useSnapshot();
  const [enabled, setLocal] = useState<boolean | null>(null);
  const [pending, setPending] = useState(false);

  useEffect(() => {
    isEnabled()
      .then(setLocal)
      .catch(() => setLocal(false));
  }, []);

  async function toggle(on: boolean) {
    setPending(true);
    setLocal(on);
    try {
      if (!notifyResult(await setEnabled(on))) setLocal(!on);
    } catch {
      notify("Failed");
      setLocal(!on);
    } finally {
      setPending(false);
    }
  }

  async function restart() {
    try {
      notifyResult(await restartDaemon());
    } catch {
      notify("Failed");
    }
  }

  if (enabled === null) return <PanelSection spinner />;

  const desktop = snapshot?.daemon === "desktop";
  const connected = snapshot ? byStatus(snapshot.devices).connected : [];
  const running = enabled && snapshot?.daemon === "running";

  return (
    <PanelSection>
      <PanelSectionRow>
        <ToggleField label="Enable" checked={enabled} disabled={pending || desktop} onChange={toggle} />
      </PanelSectionRow>

      {desktop && (
        <PanelSectionRow>
          <Field label="Managed by Desktop Mode" padding="compact" bottomSeparator="none" />
        </PanelSectionRow>
      )}

      {snapshot &&
        panelWarnings(snapshot, enabled).map((w) => (
          <WarningRow key={w.kind === "pairing" ? w.dev.id : "stopped"} w={w} onRestart={restart} />
        ))}

      {running && (
        <>
          <PanelSectionRow>
            <Field label="Connected" padding="compact" bottomSeparator="none" />
          </PanelSectionRow>
          {connected.length === 0 ? (
            <PanelSectionRow>
              <Field
                label={<span style={{ color: DIM, fontSize: 13 }}>No devices connected</span>}
                padding="compact"
                bottomSeparator="none"
              />
            </PanelSectionRow>
          ) : (
            connected.map((d) => <DeviceRow key={d.id} d={d} />)
          )}
        </>
      )}

      {!desktop && (
        <>
          <PanelSectionRow>
            <ButtonItem layout="below" onClick={() => go(ROUTES.devices)}>
              Devices
            </ButtonItem>
          </PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem layout="below" onClick={() => go(ROUTES.settings)}>
              Settings
            </ButtonItem>
          </PanelSectionRow>
        </>
      )}
    </PanelSection>
  );
}
