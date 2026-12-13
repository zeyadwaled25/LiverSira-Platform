import { Tabs } from "expo-router/js-tabs";
import { BrandHeader } from "../../components/BrandHeader";
import { tabIcon, useTabScreenOptions } from "../../components/tabOptions";
import { useI18n } from "../../lib/i18n";

/** The patient's screens: their doctors and consent, the reports their doctors publish, and the account. */
export default function PatientTabs() {
  const { t, lang } = useI18n();
  const screenOptions = useTabScreenOptions(lang);
  return (
    <Tabs screenOptions={screenOptions}>
      <Tabs.Screen
        name="index"
        options={{ title: t("nav.care"), tabBarIcon: tabIcon("heart"), header: () => <BrandHeader /> }}
      />
      <Tabs.Screen name="reports" options={{ title: t("care.examinations"), tabBarIcon: tabIcon("file-text") }} />
      <Tabs.Screen name="account" options={{ title: t("nav.account"), tabBarIcon: tabIcon("user") }} />
    </Tabs>
  );
}
