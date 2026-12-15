import type { ReactNode } from "react";

// Steam's header (~40px) and footer (~40px) overlay a routed page. A percentage
// height did not keep the last rows clear of the footer on device, so size the
// page to the viewport to make it its own scroller, with room past the last row.
const PAGE_STYLE = {
  marginTop: "40px",
  height: "calc(100vh - 40px)",
  overflowY: "auto",
  overflowX: "hidden",
  paddingBottom: "80px",
  scrollPaddingBottom: "80px",
  boxSizing: "border-box",
} as const;
const TITLE_STYLE = {
  margin: 0,
  padding: "12px 16px 4px",
  fontSize: "22px",
  fontWeight: 700,
  color: "#fff",
} as const;

/** A routed page: short title, then scrolling content. */
export function Page({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div style={PAGE_STYLE}>
      <h2 style={TITLE_STYLE}>{title}</h2>
      {children}
    </div>
  );
}
