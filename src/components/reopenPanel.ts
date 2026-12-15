import { Navigation, QuickAccessTab } from "@decky/ui";

// Steam needs the route change to settle before the side panel can open over it.
const REOPEN_DELAY_MS = 250;

/**
 * Reopen the side panel on Decky, which still shows this plugin. Called when
 * the plugin's page closes (B from its sidebar), so B leads back to the panel.
 */
export function reopenPanel(): void {
  setTimeout(() => Navigation.OpenQuickAccessMenu(QuickAccessTab.Decky), REOPEN_DELAY_MS);
}
