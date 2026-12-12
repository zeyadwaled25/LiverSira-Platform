import { useI18n } from "../lib/i18n";
import { Banner } from "./ui";

/** Shown above a screen's data when it comes from the phone's saved copy, not from the server. */
export function OfflineNote({ savedAt }: { savedAt: string | null }) {
  const { t, dateTime } = useI18n();
  if (!savedAt) return null;
  return (
    <Banner tone="neutral" icon="wifi-off">
      {t("m.savedCopy", { time: dateTime(savedAt) })}
    </Banner>
  );
}
