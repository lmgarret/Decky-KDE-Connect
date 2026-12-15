import { Navigation } from "@decky/ui";

/** Open a routed page from the Quick Access menu. */
export function go(path: string): void {
  Navigation.Navigate(path);
  Navigation.CloseSideMenus();
}
