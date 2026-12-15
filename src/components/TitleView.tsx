import { DialogButton, Focusable, staticClasses } from "@decky/ui";
import { FaCog } from "react-icons/fa";
import { go } from "../nav";
import { ROUTES } from "../routes";

/** The side panel's title with a Settings button on the right, as MoonDeck does. */
export function TitleView() {
  return (
    <Focusable
      style={{
        display: "flex",
        padding: 0,
        width: "100%",
        boxShadow: "none",
        alignItems: "center",
        justifyContent: "space-between",
      }}
      className={staticClasses.Title}
    >
      <div>KDE Connect</div>
      <DialogButton
        style={{ height: 28, width: 40, minWidth: 0, padding: "10px 12px" }}
        onClick={() => go(ROUTES.settings)}
      >
        <FaCog style={{ marginTop: -4, display: "block" }} />
      </DialogButton>
    </Focusable>
  );
}
