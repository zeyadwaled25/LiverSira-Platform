import { Platform } from "react-native";
import { useI18n } from "../lib/i18n";
import { Banner } from "./ui";

/** In Safari on an iPhone (not yet opened from the home screen): how to add the app to the home screen. */
function inIphoneSafari(): boolean {
  if (Platform.OS !== "web" || typeof navigator === "undefined") return false;
  const standalone = (navigator as Navigator & { standalone?: boolean }).standalone === true;
  return !standalone && /iPhone|iPad|iPod/.test(navigator.userAgent);
}

export function InstallHint() {
  const { t } = useI18n();
  if (!inIphoneSafari()) return null;
  return (
    <Banner tone="info" icon="share">
      {t("m.installIphone")}
    </Banner>
  );
}
