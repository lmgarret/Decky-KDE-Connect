import { useState, type CSSProperties, type ReactNode } from "react";
import {
  ButtonItem,
  DialogButton,
  Field,
  Focusable,
  Navigation,
  PanelSection,
  PanelSectionRow,
} from "@decky/ui";
import { pair, type Device, type PairAction } from "../api";
import { Page } from "../components/Page";
import { showUnpairDialog } from "../components/UnpairDialog";
import { BatteryIcon, DeviceIcon } from "../icons";
import { notify, notifyResult } from "../notify";
import { devicePath } from "../routes";
import { useSnapshot } from "../useSnapshot";
import { byStatus } from "../view";

const DIM = "#8b929a";

const SUBTITLE_STYLE: CSSProperties = { padding: "0 16px 8px", fontSize: 13, color: DIM };
const NAME_STYLE: CSSProperties = { overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" };
const BUTTONS_STYLE: CSSProperties = { display: "flex", gap: 8 };
const BUTTON_STYLE: CSSProperties = { width: "auto", minWidth: 0, padding: "0 16px", height: 32, lineHeight: "32px" };

function Name({ d, dim }: { d: Device; dim?: boolean }) {
  return (
    <span style={{ display: "flex", alignItems: "center", gap: 10, color: dim ? DIM : undefined }}>
      <DeviceIcon type={d.type} size={18} />
      <span style={NAME_STYLE}>{d.name}</span>
    </span>
  );
}

function Empty() {
  return (
    <PanelSectionRow>
      <Field label={<span style={{ color: DIM, fontSize: 13 }}>No devices</span>} bottomSeparator="none" />
    </PanelSectionRow>
  );
}

/** A device row whose right side is a row of gamepad-focusable buttons. */
function ButtonRow({ d, dim, children }: { d: Device; dim?: boolean; children: ReactNode }) {
  return (
    <PanelSectionRow>
      <Field label={<Name d={d} dim={dim} />} bottomSeparator="none">
        <Focusable style={BUTTONS_STYLE} flow-children="horizontal">
          {children}
        </Focusable>
      </Field>
    </PanelSectionRow>
  );
}

function ConnectedRow({ d }: { d: Device }) {
  return (
    <PanelSectionRow>
      <Field
        label={<Name d={d} />}
        bottomSeparator="none"
        focusable
        highlightOnFocus
        onActivate={() => Navigation.Navigate(devicePath(d.id))}
      >
        {d.battery !== null && (
          <span style={{ display: "flex", alignItems: "center", gap: 6, color: DIM, fontSize: 13 }}>
            <BatteryIcon level={d.battery} charging={d.charging ?? false} />
            <span>{d.battery}%</span>
          </span>
        )}
      </Field>
    </PanelSectionRow>
  );
}

function AvailableRow({
  d,
  busy,
  onPair,
}: {
  d: Device;
  busy: boolean;
  onPair: (d: Device, action: PairAction) => void;
}) {
  if (d.pairRequestedByPeer) {
    return (
      <ButtonRow d={d}>
        <DialogButton style={BUTTON_STYLE} disabled={busy} onClick={() => onPair(d, "accept")}>
          Accept
        </DialogButton>
        <DialogButton style={BUTTON_STYLE} disabled={busy} onClick={() => onPair(d, "reject")}>
          Reject
        </DialogButton>
      </ButtonRow>
    );
  }
  if (d.pairRequested) {
    return (
      <PanelSectionRow>
        <Field label={<Name d={d} />} bottomSeparator="none">
          <span style={{ color: DIM, fontSize: 13 }}>Waiting for the device…</span>
        </Field>
      </PanelSectionRow>
    );
  }
  return (
    <ButtonRow d={d}>
      <DialogButton style={BUTTON_STYLE} disabled={busy} onClick={() => onPair(d, "request")}>
        Request pairing
      </DialogButton>
    </ButtonRow>
  );
}

function RememberedRow({ d, onDone }: { d: Device; onDone: () => void }) {
  return (
    <ButtonRow d={d} dim>
      <DialogButton style={BUTTON_STYLE} onClick={() => showUnpairDialog(d, onDone)}>
        Unpair
      </DialogButton>
    </ButtonRow>
  );
}

export function DevicesPage() {
  const { snapshot, refresh } = useSnapshot();
  const [pending, setPending] = useState<ReadonlySet<string>>(new Set());

  function setBusy(id: string, busy: boolean) {
    setPending((prev) => {
      const next = new Set(prev);
      if (busy) next.add(id);
      else next.delete(id);
      return next;
    });
  }

  async function onPair(d: Device, action: PairAction) {
    if (pending.has(d.id)) return;
    setBusy(d.id, true);
    try {
      notifyResult(await pair(d.id, action));
    } catch {
      notify("Failed");
    } finally {
      setBusy(d.id, false);
      await refresh();
    }
  }

  const refreshButton = (
    <PanelSection>
      <PanelSectionRow>
        <ButtonItem layout="below" onClick={() => void refresh()}>
          Refresh
        </ButtonItem>
      </PanelSectionRow>
    </PanelSection>
  );

  if (snapshot === null) {
    return (
      <Page title="Devices">
        <PanelSection spinner />
      </Page>
    );
  }

  const subtitle = <div style={SUBTITLE_STYLE}>This device: {snapshot.announcedName}</div>;

  if (snapshot.daemon !== "running") {
    const line = snapshot.daemon === "desktop" ? "Managed by Desktop Mode" : "KDE Connect is not running";
    return (
      <Page title="Devices">
        {subtitle}
        <PanelSection>
          <PanelSectionRow>
            <Field label={line} bottomSeparator="none" />
          </PanelSectionRow>
        </PanelSection>
        {refreshButton}
      </Page>
    );
  }

  const groups = byStatus(snapshot.devices);

  return (
    <Page title="Devices">
      {subtitle}
      <PanelSection title="Connected">
        {groups.connected.length === 0 ? <Empty /> : groups.connected.map((d) => <ConnectedRow key={d.id} d={d} />)}
      </PanelSection>
      <PanelSection title="Available">
        {groups.available.length === 0 ? (
          <Empty />
        ) : (
          groups.available.map((d) => <AvailableRow key={d.id} d={d} busy={pending.has(d.id)} onPair={onPair} />)
        )}
      </PanelSection>
      <PanelSection title="Remembered">
        {groups.remembered.length === 0 ? (
          <Empty />
        ) : (
          groups.remembered.map((d) => <RememberedRow key={d.id} d={d} onDone={() => void refresh()} />)
        )}
      </PanelSection>
      {refreshButton}
    </Page>
  );
}
