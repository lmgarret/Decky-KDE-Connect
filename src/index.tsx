import { addEventListener, definePlugin, removeEventListener, routerHook, toaster } from "@decky/api";
import { EVENTS, type Toast } from "./api";
import { KdeConnectIcon } from "./KdeConnectIcon";
import { Panel } from "./components/Panel";
import { TitleView } from "./components/TitleView";
import { go } from "./nav";
import { KdeConnectPage } from "./pages/KdeConnectPage";
import { ROUTES } from "./routes";

function showToast(t: Toast) {
  const subtext = [t.app, t.device].filter(Boolean).join(" · ") || undefined;
  toaster.toast({
    title: t.title,
    body: t.body,
    subtext,
    icon: <KdeConnectIcon />,
    onClick: t.kind === "pairing" ? () => go(ROUTES.devices) : undefined,
  });
}

export default definePlugin(() => {
  // Registered at plugin level so toasts show while the Quick Access menu is closed.
  addEventListener<[Toast]>(EVENTS.toast, showToast);

  // One route: it also matches every section path below it.
  routerHook.addRoute(ROUTES.root, KdeConnectPage);

  return {
    name: "KDE Connect",
    titleView: <TitleView />,
    content: <Panel />,
    icon: <KdeConnectIcon />,
    onDismount() {
      removeEventListener(EVENTS.toast, showToast);
      routerHook.removeRoute(ROUTES.root);
    },
  };
});
