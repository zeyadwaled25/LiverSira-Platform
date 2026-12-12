import { useState } from "react";
import { View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { Checkbox } from "../components/Checkbox";
import { InstallHint } from "../components/InstallHint";
import { KeyboardScrollView } from "../components/KeyboardScrollView";
import { LanguageToggle } from "../components/LanguageToggle";
import { Logo } from "../components/Logo";
import { Banner, Button, Card, Disclaimer, H1, Input, LinkText, Muted, Pill, Row, Segmented, Txt } from "../components/ui";
import { api, ApiError } from "../lib/api";
import { useAuth } from "../lib/auth";
import { hasKey, useI18n } from "../lib/i18n";
import { strongEnough } from "../lib/text";
import { colors, space } from "../lib/theme";

type Door = "DOCTOR" | "PATIENT" | "SYSTEM_ADMIN";

/** Sign in or sign up, by account type: each type has its own door, as on the web. Administrators are
 * never created here. */
export default function SignIn() {
  const { signIn } = useAuth();
  const { t } = useI18n();
  const insets = useSafeAreaInsets();
  const [signup, setSignup] = useState(false);
  const [role, setRole] = useState<Door>("DOCTOR");
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [remember, setRemember] = useState(true);

  const doors: { value: Door; label: string; icon: "users" | "user" | "shield" }[] = [
    { value: "DOCTOR", label: t("auth.as.DOCTOR"), icon: "users" },
    { value: "PATIENT", label: t("auth.as.PATIENT"), icon: "user" },
    ...(signup ? [] : [{ value: "SYSTEM_ADMIN" as const, label: t("auth.as.SYSTEM_ADMIN"), icon: "shield" as const }]),
  ];
  const hintKey = `auth.hint.${signup ? "signup" : "login"}.${role}`;

  // The API answers in English; show the common answers in the app's language.
  function authError(e: ApiError): string {
    if (!signup && e.status === 401) return t("auth.wrong");
    if (e.code === "wrong_role" && e.role && hasKey(`auth.wrongRole.${e.role}`)) return t(`auth.wrongRole.${e.role}`);
    if (signup && e.status === 409) return t("auth.exists");
    if (e.status === 422 && /email/i.test(e.message)) return t("auth.badEmail");
    if (e.status === 0) return `${t("m.offline")} ${t("m.waking")}`;
    return e.message;
  }

  async function submit() {
    setError(null);
    if (signup && !strongEnough(password)) {
      setError(t("auth.weak"));
      return;
    }
    setBusy(true);
    try {
      const response = signup
        ? await api.register(email.trim(), name.trim(), password, role === "PATIENT" ? "PATIENT" : "DOCTOR", remember)
        : await api.login(email.trim(), password, role, remember);
      await signIn(response, remember);
    } catch (e) {
      setError(e instanceof ApiError ? authError(e) : t("common.error"));
      setBusy(false);
    }
  }

  function switchMode() {
    setSignup(!signup);
    setError(null);
    if (role === "SYSTEM_ADMIN") setRole("DOCTOR");
  }

  return (
    <View style={{ flex: 1, backgroundColor: colors.bg }}>
      <KeyboardScrollView contentContainerStyle={{ padding: space.lg, paddingTop: insets.top + space.lg, gap: space.lg }}>
        <Row style={{ justifyContent: "space-between" }}>
          <Logo size={34} />
          <LanguageToggle />
        </Row>
        <Pill text={t("app.badge")} tone="warn" />
        <InstallHint />
        <View style={{ gap: space.sm }}>
          <Txt size={15} color={colors.text2}>
            {t("auth.intro")}
          </Txt>
          {["auth.point1", "auth.point2", "auth.point3"].map((k) => (
            <Txt key={k} size={14} color={colors.text2}>{`•  ${t(k)}`}</Txt>
          ))}
        </View>
        <Card style={{ gap: space.md }}>
          <H1>{signup ? t("auth.createAccount") : t("auth.signIn")}</H1>
          <Segmented
            label={t("auth.accountType")}
            options={doors}
            value={role}
            onChange={(r) => {
              setRole(r);
              setError(null);
            }}
          />
          {hasKey(hintKey) ? <Muted>{t(hintKey)}</Muted> : null}
          {signup && (
            <Input label={t("auth.name")} value={name} onChangeText={setName} autoComplete="name" maxLength={120} textContentType="name" />
          )}
          <Input
            label={t("auth.email")}
            value={email}
            onChangeText={setEmail}
            ltr
            autoCapitalize="none"
            autoCorrect={false}
            keyboardType="email-address"
            autoComplete="email"
            textContentType="emailAddress"
            testID="email"
          />
          <Input
            label={t("auth.password")}
            value={password}
            onChangeText={setPassword}
            ltr
            secureTextEntry
            autoComplete={signup ? "new-password" : "current-password"}
            textContentType={signup ? "newPassword" : "password"}
            hint={signup ? t("auth.passwordHint") : undefined}
            onSubmitEditing={submit}
            testID="password"
          />
          <View>
            <Checkbox checked={remember} onChange={setRemember} text={t("m.remember")} testID="remember" />
            <Muted>{t("m.rememberHint")}</Muted>
          </View>
          {error ? <Banner tone="flag">{error}</Banner> : null}
          <Button
            variant="primary"
            title={busy ? t("auth.wait") : signup ? t("auth.create") : t("auth.signIn")}
            busy={busy}
            disabled={!email.trim() || !password || (signup && !name.trim())}
            onPress={submit}
            testID="submit"
          />
          {role !== "SYSTEM_ADMIN" && (
            <Row style={{ justifyContent: "center" }} wrap gap={6}>
              <Muted>{signup ? t("auth.haveAccount") : t("auth.newHere")}</Muted>
              <LinkText title={signup ? t("auth.signIn") : t("auth.createAccount")} onPress={switchMode} />
            </Row>
          )}
        </Card>
      </KeyboardScrollView>
      <View style={{ paddingBottom: insets.bottom }}>
        <Disclaimer />
      </View>
    </View>
  );
}
