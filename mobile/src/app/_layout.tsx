import {
  IBMPlexSansArabic_400Regular,
  IBMPlexSansArabic_500Medium,
  IBMPlexSansArabic_600SemiBold,
  IBMPlexSansArabic_700Bold,
} from "@expo-google-fonts/ibm-plex-sans-arabic";
import { Inter_400Regular, Inter_500Medium, Inter_600SemiBold, Inter_700Bold } from "@expo-google-fonts/inter";
import { useFonts } from "expo-font";
import { router } from "expo-router";
import { Stack } from "expo-router/js-stack";
import * as SplashScreen from "expo-splash-screen";
import { StatusBar } from "expo-status-bar";
import { useEffect, useRef } from "react";
import { Pressable, View } from "react-native";
import { Icon } from "../components/ui";
import { GestureHandlerRootView } from "react-native-gesture-handler";
import { AuthProvider, useAuth } from "../lib/auth";
import { CaseDraftProvider } from "../lib/caseDraft";
import { I18nProvider, useI18n } from "../lib/i18n";
import { colors, fonts } from "../lib/theme";

SplashScreen.preventAutoHideAsync().catch(() => {});

export const unstable_settings = { anchor: "index" };

export default function RootLayout() {
  const [fontsLoaded, fontError] = useFonts({
    Inter_400Regular,
    Inter_500Medium,
    Inter_600SemiBold,
    Inter_700Bold,
    IBMPlexSansArabic_400Regular,
    IBMPlexSansArabic_500Medium,
    IBMPlexSansArabic_600SemiBold,
    IBMPlexSansArabic_700Bold,
  });
  return (
    <GestureHandlerRootView style={{ flex: 1 }}>
      <I18nProvider>
        <AuthProvider>
          <CaseDraftProvider>
            <StatusBar style="dark" />
            <Screens ready={fontsLoaded || !!fontError} />
          </CaseDraftProvider>
        </AuthProvider>
      </I18nProvider>
    </GestureHandlerRootView>
  );
}

function home(role: string | undefined) {
  if (!role) return "/sign-in" as const;
  if (role === "DOCTOR") return "/doctor" as const;
  if (role === "PATIENT") return "/patient" as const;
  return "/admin" as const;
}

/** Each account type has its own screens; the server checks the role on every request anyway. */
function Screens({ ready }: { ready: boolean }) {
  const { user, loading } = useAuth();
  const { t, lang, rtl } = useI18n();
  const done = ready && !loading;

  useEffect(() => {
    if (done) SplashScreen.hideAsync().catch(() => {});
  }, [done]);

  // Signing in or out swaps the whole set of screens: start again on the new account type's home.
  const role = user?.role;
  const lastRole = useRef(role);
  useEffect(() => {
    if (!done || lastRole.current === role) return;
    lastRole.current = role;
    router.replace(home(role));
  }, [done, role]);

  if (!done) return null;

  return (
    // The whole app follows the language's direction, at once, without a restart.
    <View style={{ flex: 1, direction: rtl ? "rtl" : "ltr" }}>
      <Stack
        screenOptions={{
          headerTitleAlign: "center",
          headerTintColor: colors.action,
          headerTitleStyle: { fontFamily: fonts[lang].semibold, color: colors.text },
          headerStyle: { backgroundColor: colors.card },
          cardStyle: { backgroundColor: colors.bg },
          // The header is drawn in JavaScript, so it follows the language's direction; the back arrow
          // points the way the screens move.
          headerLeft: ({ canGoBack }) =>
            canGoBack ? (
              <Pressable
                accessibilityRole="button"
                accessibilityLabel={t("m.back")}
                onPress={() => router.back()}
                hitSlop={12}
                style={{ paddingHorizontal: 16 }}
              >
                <Icon name={rtl ? "arrow-right" : "arrow-left"} size={22} color={colors.action} />
              </Pressable>
            ) : null,
        }}
      >
        <Stack.Screen name="index" options={{ headerShown: false }} />
        {/* Where a Google sign-in comes back (liversira://auth), signed in or not. */}
        <Stack.Screen name="auth" options={{ headerShown: false }} />
        <Stack.Protected guard={!user}>
          <Stack.Screen name="sign-in" options={{ headerShown: false }} />
        </Stack.Protected>
        <Stack.Protected guard={role === "DOCTOR"}>
          <Stack.Screen name="doctor" options={{ headerShown: false }} />
          <Stack.Screen name="case/[id]" options={{ title: t("case.title") }} />
          <Stack.Screen name="patients/[id]" options={{ title: t("patients.title") }} />
          <Stack.Screen name="verification" options={{ title: t("verify.title") }} />
        </Stack.Protected>
        <Stack.Protected guard={role === "PATIENT"}>
          <Stack.Screen name="patient" options={{ headerShown: false }} />
          <Stack.Screen name="exam/[id]" options={{ title: t("care.report") }} />
        </Stack.Protected>
        <Stack.Protected guard={!!user && role !== "DOCTOR" && role !== "PATIENT"}>
          <Stack.Screen name="admin" options={{ title: t("nav.admin") }} />
        </Stack.Protected>
      </Stack>
    </View>
  );
}
