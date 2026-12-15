import { Fragment, useEffect, useState } from "react";
import { PanelSection, PanelSectionRow, TextField } from "@decky/ui";
import { getIncomingPath, setIncomingPath } from "../api";
import { Page } from "../components/Page";
import { notify, notifyResult } from "../notify";
import { RELEVANT_PLUGINS, type PluginId } from "../plugins";
import { useSnapshot } from "../useSnapshot";
import { NotConnected, PluginToggle, SUBTITLE_STYLE, connectedDevice, useDeviceId } from "./DevicePage";

const SHARE: PluginId = "kdeconnect_share";
const TITLE = "Plugin Settings";

/** "Save received files to": loaded on mount, saved on blur when changed. */
function IncomingPath({ dev }: { dev: string }) {
  const [saved, setSaved] = useState<string | null>(null);
  const [value, setValue] = useState("");
  const [pending, setPending] = useState(false);

  useEffect(() => {
    let live = true;
    getIncomingPath(dev)
      .then((p) => {
        if (!live) return;
        setSaved(p ?? "");
        setValue(p ?? "");
      })
      .catch(() => {
        if (live) setSaved("");
        notify("Failed");
      });
    return () => {
      live = false;
    };
  }, [dev]);

  async function save() {
    if (saved === null) return;
    const path = value.trim();
    if (path === saved) {
      setValue(saved);
      return;
    }
    setPending(true);
    try {
      if (notifyResult(await setIncomingPath(dev, path))) {
        setSaved(path);
        setValue(path);
      } else {
        setValue(saved);
      }
    } catch {
      notify("Failed");
      setValue(saved);
    } finally {
      setPending(false);
    }
  }

  return (
    <PanelSectionRow>
      <TextField
        label="Save received files to"
        value={value}
        disabled={saved === null || pending}
        onChange={(e) => setValue(e.target.value)}
        onBlur={() => void save()}
      />
    </PanelSectionRow>
  );
}

export function PluginSettingsPage() {
  const id = useDeviceId();
  const { snapshot, refresh } = useSnapshot();

  if (snapshot === null) {
    return (
      <Page title={TITLE}>
        <PanelSection spinner />
      </Page>
    );
  }

  const dev = connectedDevice(snapshot, id);
  if (!dev) return <NotConnected title={TITLE} />;

  const plugins = RELEVANT_PLUGINS.filter((p) => dev.supportedPlugins.includes(p));
  const onSaved = () => void refresh();

  return (
    <Page title={TITLE}>
      <div style={SUBTITLE_STYLE}>{dev.name}</div>
      <PanelSection>
        {plugins.map((p) => (
          <Fragment key={p}>
            <PluginToggle dev={dev.id} id={p} checked={dev.plugins[p] ?? false} onSaved={onSaved} />
            {p === SHARE && dev.plugins[SHARE] && <IncomingPath dev={dev.id} />}
          </Fragment>
        ))}
      </PanelSection>
    </Page>
  );
}
