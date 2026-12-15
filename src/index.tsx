import type { ComponentType } from "react";
import { addEventListener, definePlugin, removeEventListener, routerHook, toaster } from "@decky/api";
import { EVENTS, type Toast } from "./api";
import { KdeConnectIcon } from "./KdeConnectIcon";
import { Panel } from "./components/Panel";
import { Icon } from "./icons";
import { go } from "./nav";
import { DevicePage } from "./pages/DevicePage";
import { DevicesPage } from "./pages/DevicesPage";
import { PluginSettingsPage } from "./pages/PluginSettingsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { ROUTES } from "./routes";
import type { IconName } from "./view";

const TOAST_ICONS: Record<Toast["kind"], IconName> = {
  notification: "preferences-desktop-notification",
  call: "call-start",
  file: "folder-network",
  pairing: "smartphone",
};

function showToast(t: Toast) {
  const subtext = [t.app, t.device].filter(Boolean).join(" · ") || undefined;
  toaster.toast({
    title: t.title,
    body: t.body,
    subtext,
    icon: <Icon name={TOAST_ICONS[t.kind]} />,
    onClick: t.kind === "pairing" ? () => go(ROUTES.devices) : undefined,
  });
}

export default definePlugin(() => {
  // Registered at plugin level so toasts show while the Quick Access menu is closed.
  addEventListener<[Toast]>(EVENTS.toast, showToast);

  const pages: Record<(typeof ROUTES)[keyof typeof ROUTES], ComponentType> = {
    [ROUTES.device]: DevicePage,
    [ROUTES.plugins]: PluginSettingsPage,
    [ROUTES.devices]: DevicesPage,
    [ROUTES.settings]: SettingsPage,
  };
  const routes = Object.keys(pages) as (keyof typeof pages)[];
  for (const path of routes) routerHook.addRoute(path, pages[path], { exact: true });

  return {
    name: "KDE Connect",
    titleView: <div>KDE Connect</div>,
    content: <Panel />,
    icon: <KdeConnectIcon />,
    onDismount() {
      removeEventListener(EVENTS.toast, showToast);
      for (const path of routes) routerHook.removeRoute(path);
    },
  };
});
