import { VFC } from "react";

// KDE Connect symbolic icon (kdeconnectindicator), from KDE's kdeconnect-kde
// repository. Uses currentColor so it follows the Decky theme.
export const KdeConnectIcon: VFC = () => (
  <svg viewBox="0 0 22 22" width="1em" height="1em" fill="currentColor">
    <path d="m 5,3 v 16 h 12 v -16 z m 1,1 h 10 v 14 h -10 z" />
    <path d="m 7,5 v 12 l 8,-0.002 V 5 Z m 3.120115,3.0561434 v 2.4528936 l 1.769301,-2.4126838 1.447611,0.3216914 -1.849724,2.4126834 1.849724,2.533317 -1.447611,0.442327 -1.769301,-2.613741 v 2.372473 L 8.7529278,13.766162 V 8.1767767 Z" />
  </svg>
);
