import { useCallback, useEffect, useRef, useState } from "react";
import { SidebarNavigation, SteamSpinner, type SidebarNavigationPage } from "@decky/ui";
import { FaCog, FaLink, FaStethoscope } from "react-icons/fa";
import type { Device } from "../api";
import { reopenPanel } from "../components/reopenPanel";
import { DeviceIcon } from "../icons";
import { ROUTES, devicePath } from "../routes";
import { useSnapshot } from "../useSnapshot";
import { byStatus, sidebarDevices, withSeparators } from "../view";
import { DeviceSection } from "./DeviceSection";
import { DevicesSection } from "./DevicesSection";
import { SettingsSection } from "./SettingsSection";
import { TroubleshootingSection } from "./TroubleshootingSection";

/** The plugin's full screen: one entry per connected device, then Devices, Settings and Troubleshooting. */
export function KdeConnectPage() {
  const { snapshot, refresh } = useSnapshot();
  // Devices whose section is shown: their entry stays after they disconnect,
  // so the open route says "no longer connected" instead of jumping away.
  const [open, setOpen] = useState<ReadonlySet<string>>(new Set());
  const lastSeen = useRef(new Map<string, Device>());
  if (snapshot) for (const d of byStatus(snapshot.devices).connected) lastSeen.current.set(d.id, d);

  const onOpen = useCallback((id: string) => {
    setOpen((prev) => new Set(prev).add(id));
    return () =>
      setOpen((prev) => {
        const next = new Set(prev);
        next.delete(id);
        return next;
      });
  }, []);

  // B from the sidebar closes the page; reopen the side panel behind it. The
  // sidebar must not sit inside another Focusable, which upsets its focus.
  useEffect(() => reopenPanel, []);

  // Until the first snapshot there are no device entries for a device route to match.
  if (snapshot === null) return <SteamSpinner />;

  const devices: SidebarNavigationPage[] = sidebarDevices(snapshot, open, lastSeen.current).map((d) => ({
    title: d.name,
    icon: <DeviceIcon type={d.type} />,
    route: devicePath(d.id),
    content: <DeviceSection id={d.id} snapshot={snapshot} refresh={refresh} onOpen={onOpen} />,
    visible: true,
  }));

  return (
    <SidebarNavigation
      title="KDE Connect"
      showTitle
      pages={withSeparators<SidebarNavigationPage>([
        devices,
        [
          {
            title: "Devices",
            icon: <FaLink />,
            route: ROUTES.devices,
            content: <DevicesSection snapshot={snapshot} refresh={refresh} />,
            visible: true,
          },
        ],
        [
          {
            title: "Settings",
            icon: <FaCog />,
            route: ROUTES.settings,
            content: <SettingsSection snapshot={snapshot} refresh={refresh} />,
            visible: true,
          },
          {
            title: "Troubleshooting",
            icon: <FaStethoscope />,
            route: ROUTES.troubleshooting,
            content: <TroubleshootingSection snapshot={snapshot} refresh={refresh} />,
            visible: true,
          },
        ],
      ])}
    />
  );
}
