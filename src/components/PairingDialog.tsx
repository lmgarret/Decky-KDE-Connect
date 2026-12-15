import { ConfirmModal, showModal } from "@decky/ui";
import { pair, type Device } from "../api";
import { DeviceIcon } from "../icons";
import { notify, notifyResult } from "../notify";

async function act(dev: Device, action: "accept" | "reject") {
  try {
    notifyResult(await pair(dev.id, action));
  } catch {
    notify("Failed");
  }
}

/** KDE Connect's pairing prompt: the device and its verification key, Accept or Reject; B only closes it. */
export function showPairingDialog(dev: Device): void {
  showModal(
    <ConfirmModal
      strTitle="Pairing request"
      strOKButtonText="Accept"
      strMiddleButtonText="Reject"
      strCancelButtonText="Not now"
      bDisableBackgroundDismiss
      onOK={() => void act(dev, "accept")}
      onMiddleButton={() => void act(dev, "reject")}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 12 }}>
        <DeviceIcon type={dev.type} size={20} />
        <span>
          <b>{dev.name}</b> wants to pair with this Deck. Check that the same key shows on both devices.
        </span>
      </div>
      <div
        style={{
          fontFamily: "monospace",
          fontSize: 22,
          letterSpacing: 2,
          textAlign: "center",
          padding: 10,
          background: "rgba(0, 0, 0, 0.3)",
          borderRadius: 2,
        }}
      >
        {dev.verificationKey || "—"}
      </div>
    </ConfirmModal>,
  );
}
