import { router, useLocalSearchParams } from "expo-router";
import { useEffect, useRef } from "react";
import { Platform, View } from "react-native";
import { Logo } from "../components/Logo";
import { Loading } from "../components/ui";
import { useAuth } from "../lib/auth";
import { completeGoogle, readAnswer } from "../lib/googleSignIn";
import { useI18n } from "../lib/i18n";
import { colors } from "../lib/theme";

/** Where a Google sign-in comes back: liversira://auth?ticket=… on a phone, /app/auth#ticket=… on the
 * web version. Trades the ticket for a token (the app then opens the account's screens), or goes back
 * to sign-in with the reason. On a phone the sign-in screen may have finished it already. */
export default function GoogleReturn() {
  const { signIn } = useAuth();
  const { t } = useI18n();
  const params = useLocalSearchParams<{ ticket?: string; error?: string; role?: string }>();
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    let answer: { ticket?: string; error?: string; role?: string } = params;
    if (Platform.OS === "web" && typeof window !== "undefined") {
      answer = readAnswer(window.location.href);
      // The ticket must not stay in the address or the history.
      window.history.replaceState(null, "", window.location.pathname);
    }
    completeGoogle(answer)
      .then(async (result) => {
        if (result.kind === "signed-in") await signIn(result.response, result.remember);
        else if (result.kind === "error")
          router.replace({ pathname: "/sign-in", params: { googleError: result.error, googleRole: result.role ?? "" } });
        // Already finished by the sign-in screen (the app is moving on), or nothing to finish.
        else setTimeout(() => router.replace("/"), 1500);
      })
      .catch(() => router.replace({ pathname: "/sign-in", params: { googleError: "expired" } }));
  }, [params, signIn]);

  return (
    <View style={{ flex: 1, backgroundColor: colors.bg, alignItems: "center", justifyContent: "center", gap: 16 }}>
      <Logo size={40} />
      <Loading label={t("auth.google.finishing")} />
    </View>
  );
}
