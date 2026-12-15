import { useState, type CSSProperties, type ReactNode } from "react";
import {
  ButtonItem,
  DialogBody,
  DialogButton,
  DialogControlsSection,
  DialogControlsSectionHeader,
  Field,
  Focusable,
  Navigation,
} from "@decky/ui";
import { pair, type Device, type PairAction, type Snapshot } from "../api";
import { showUnpairDialog } from "../components/UnpairDialog";
import { BatteryIcon, DeviceIcon } from "../icons";
import { notify, notifyResult } from "../notify";
import { devicePath } from "../routes";
import { byStatus } from "../view";

const DIM = "#8b929a";

// Room under the last row for Steam's footer, which overlays the bottom of the section.
const BODY_STYLE = { paddingBottom: 48 } as const;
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
  return <Field label={<span style={{ color: DIM, fontSize: 13 }}>No devices</span>} bottomSeparator="none" />;
}

/** A device row whose right side is a row of gamepad-focusable buttons. */
function ButtonRow({ d, dim, children }: { d: Device; dim?: boolean; children: ReactNode }) {
  return (
    <Field label={<Name d={d} dim={dim} />} bottomSeparator="none">
      <Focusable style={BUTTONS_STYLE} flow-children="horizontal">
        {children}
      </Focusable>
    </Field>
  );
}

function ConnectedRow({ d }: { d: Device }) {
  return (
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
      <Field label={<Name d={d} />} bottomSeparator="none">
        <span style={{ color: DIM, fontSize: 13 }}>Waiting for the device…</span>
      </Field>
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

/** This Deck's name, then connected, available and remembered devices: pairing and unpairing. */
export function DevicesSection({ snapshot, refresh }: { snapshot: Snapshot; refresh: () => Promise<void> }) {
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

  const thisDevice = (
    <DialogControlsSection>
      <DialogControlsSectionHeader>This device</DialogControlsSectionHeader>
      <Field label={snapshot.announcedName} bottomSeparator="none" />
    </DialogControlsSection>
  );
  const refreshButton = (
    <DialogControlsSection>
      <ButtonItem layout="below" onClick={() => void refresh()}>
        Refresh
      </ButtonItem>
    </DialogControlsSection>
  );

  if (snapshot.daemon !== "running") {
    const line =
      snapshot.daemon === "desktop"
        ? "Managed by Desktop Mode"
        : snapshot.daemon === "starting"
          ? "KDE Connect is starting…"
          : "KDE Connect is not running";
    return (
      <DialogBody style={BODY_STYLE}>
        {thisDevice}
        <DialogControlsSection>
          <Field label={line} bottomSeparator="none" />
        </DialogControlsSection>
        {refreshButton}
      </DialogBody>
    );
  }

  const groups = byStatus(snapshot.devices);

  return (
    <DialogBody style={BODY_STYLE}>
      {thisDevice}
      <DialogControlsSection>
        <DialogControlsSectionHeader>Connected</DialogControlsSectionHeader>
        {groups.connected.length === 0 ? <Empty /> : groups.connected.map((d) => <ConnectedRow key={d.id} d={d} />)}
      </DialogControlsSection>
      <DialogControlsSection>
        <DialogControlsSectionHeader>Available</DialogControlsSectionHeader>
        {groups.available.length === 0 ? (
          <Empty />
        ) : (
          groups.available.map((d) => <AvailableRow key={d.id} d={d} busy={pending.has(d.id)} onPair={onPair} />)
        )}
      </DialogControlsSection>
      <DialogControlsSection>
        <DialogControlsSectionHeader>Remembered</DialogControlsSectionHeader>
        {groups.remembered.length === 0 ? (
          <Empty />
        ) : (
          groups.remembered.map((d) => <RememberedRow key={d.id} d={d} onDone={() => void refresh()} />)
        )}
      </DialogControlsSection>
      {refreshButton}
    </DialogBody>
  );
}
