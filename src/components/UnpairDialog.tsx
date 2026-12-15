import { ConfirmModal, showModal } from "@decky/ui";
import { pair, type Device } from "../api";
import { notify, notifyResult } from "../notify";

/** Confirm, then unpair; `onDone` runs after a successful unpair. */
export function showUnpairDialog(dev: Device, onDone?: () => void): void {
  showModal(
    <ConfirmModal
      strTitle={`Unpair ${dev.name}?`}
      strDescription="You will need to pair again to use it with this Deck."
      strOKButtonText="Unpair"
      bDestructiveWarning
      onOK={async () => {
        try {
          if (notifyResult(await pair(dev.id, "unpair"))) onDone?.();
        } catch {
          notify("Failed");
        }
      }}
    />,
  );
}
