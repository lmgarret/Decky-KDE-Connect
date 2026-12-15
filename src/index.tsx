import { useEffect, useState } from "react";
import { PanelSection, PanelSectionRow, ToggleField } from "@decky/ui";
import { callable, definePlugin } from "@decky/api";
import { KdeConnectIcon } from "./KdeConnectIcon";

const isEnabled = callable<[], boolean>("is_enabled");
const setEnabled = callable<[enabled: boolean], void>("set_enabled");

function Content() {
  const [enabled, setLocal] = useState(false);

  useEffect(() => {
    void isEnabled().then(setLocal);
  }, []);

  return (
    <PanelSection>
      <PanelSectionRow>
        <ToggleField
          label="Enable"
          checked={enabled}
          onChange={(on: boolean) => {
            setLocal(on);
            void setEnabled(on);
          }}
        />
      </PanelSectionRow>
      <PanelSectionRow>
        <div>You need to pair it first in desktop mode.</div>
      </PanelSectionRow>
    </PanelSection>
  );
}

export default definePlugin(() => ({
  name: "KDE Connect",
  titleView: <div>KDE Connect</div>,
  content: <Content />,
  icon: <KdeConnectIcon />,
}));
