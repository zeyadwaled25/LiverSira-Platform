import { Tabs } from "expo-router/js-tabs";
import { BrandHeader } from "../../components/BrandHeader";
import { tabIcon, useTabScreenOptions } from "../../components/tabOptions";
import { useAuth } from "../../lib/auth";
import { useI18n } from "../../lib/i18n";

/** The doctor's screens. Patients appear when the server has Phase 2 (patients and consent) turned on. */
export default function DoctorTabs() {
  const { t, lang } = useI18n();
  const screenOptions = useTabScreenOptions(lang);
  const { user } = useAuth();
  const phase2 = !!user?.features?.phase2_registry;
  return (
    <Tabs screenOptions={screenOptions}>
      {/* The home tab shows the LiverSira and institution header instead of a "Dashboard" title; the tab
          keeps its name. */}
      <Tabs.Screen
        name="index"
        options={{ title: t("nav.dashboard"), tabBarIcon: tabIcon("home"), header: () => <BrandHeader /> }}
      />
      <Tabs.Screen name="new" options={{ title: t("nav.new"), tabBarIcon: tabIcon("plus-circle") }} />
      <Tabs.Screen name="history" options={{ title: t("nav.history"), tabBarIcon: tabIcon("clock") }} />
      <Tabs.Screen
        name="patients"
        options={{ title: t("nav.patients"), tabBarIcon: tabIcon("users"), href: phase2 ? undefined : null }}
      />
      <Tabs.Screen name="account" options={{ title: t("nav.account"), tabBarIcon: tabIcon("user") }} />
    </Tabs>
  );
}
