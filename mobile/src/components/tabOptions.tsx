import type { TabsScreenOptions } from "expo-router/js-tabs";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import type { Lang } from "../lib/i18n";
import { colors, fonts } from "../lib/theme";
import { Icon, type IconName } from "./ui";

/** The look shared by the doctor's and the patient's tab bars. */
export function useTabScreenOptions(lang: Lang): TabsScreenOptions {
  const { bottom } = useSafeAreaInsets();
  return {
    headerTitleAlign: "center",
    headerTitleStyle: { fontFamily: fonts[lang].semibold, color: colors.text },
    headerStyle: { backgroundColor: colors.card },
    tabBarActiveTintColor: colors.action,
    tabBarInactiveTintColor: colors.text2,
    // The default item is 49 points tall, which squeezes the label and clips its descenders
    // (Arabic needs more room still), so the bar and its items are a little taller.
    tabBarStyle: { height: 60 + bottom, paddingTop: 4, paddingBottom: bottom },
    tabBarItemStyle: { height: 55 },
    tabBarLabelStyle: { fontFamily: fonts[lang].medium, fontSize: 11, lineHeight: 16 },
    sceneStyle: { backgroundColor: colors.bg },
  };
}

export function tabIcon(name: IconName) {
  return function TabIcon({ color, size }: { color: unknown; size: number }) {
    return <Icon name={name} color={String(color)} size={size - 2} />;
  };
}
