import type { ComponentType } from "react";
import { addEventListener, definePlugin, removeEventListener, routerHook, toaster } from "@decky/api";
import { EVENTS, type Toast } from "./api";
import { KdeConnectIcon } from "./KdeConnectIcon";
import { Panel } from "./components/Panel";
import { Icon } from "./icons";
import { go } from "./nav";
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

/** Placeholder until the page exists. */
const Placeholder = () => <div style={{ marginTop: 40, padding: 16 }}>Coming soon</div>;

export default definePlugin(() => {
  // Registered at plugin level so toasts show while the Quick Access menu is closed.
  addEventListener<[Toast]>(EVENTS.toast, showToast);

  const pages: Record<(typeof ROUTES)[keyof typeof ROUTES], ComponentType> = {
    [ROUTES.device]: Placeholder,
    [ROUTES.plugins]: Placeholder,
    [ROUTES.devices]: Placeholder,
    [ROUTES.settings]: Placeholder,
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
