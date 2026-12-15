import { useState } from "react";
import { ConfirmModal, TextField, showModal } from "@decky/ui";
import { addCommand } from "../api";
import { notify, notifyResult } from "../notify";

function CommandModal({
  dev,
  onAdded,
  closeModal,
}: {
  dev: string;
  onAdded: () => void;
  closeModal?: () => void;
}) {
  const [name, setName] = useState("");
  const [command, setCommand] = useState("");
  const ready = name.trim() !== "" && command.trim() !== "";

  async function add() {
    try {
      if (notifyResult(await addCommand(dev, name.trim(), command))) onAdded();
    } catch {
      notify("Failed");
    }
  }

  return (
    <ConfirmModal
      strTitle="Add command"
      strOKButtonText="Add"
      bOKDisabled={!ready}
      onOK={() => {
        if (ready) void add();
      }}
      closeModal={closeModal}
    >
      <TextField label="Name" value={name} focusOnMount onChange={(e) => setName(e.target.value)} />
      <TextField label="Command" value={command} onChange={(e) => setCommand(e.target.value)} />
    </ConfirmModal>
  );
}

/** Ask for a run command's name and shell command, then add it; `onAdded` runs after a successful add. */
export function showCommandDialog(dev: string, onAdded: () => void): void {
  showModal(<CommandModal dev={dev} onAdded={onAdded} />);
}
