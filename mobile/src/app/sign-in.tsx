import { useLocalSearchParams } from "expo-router";
import { useEffect, useState } from "react";
import { View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { Checkbox } from "../components/Checkbox";
import { GoogleButton, OrLine } from "../components/GoogleButton";
import { InstallHint } from "../components/InstallHint";
import { KeyboardScrollView } from "../components/KeyboardScrollView";
import { LanguageToggle } from "../components/LanguageToggle";
import { Logo } from "../components/Logo";
import { Banner, Button, Card, Disclaimer, H1, Input, LinkText, Muted, PasswordInput, Pill, Row, Segmented, Txt } from "../components/ui";
import { api, ApiError, type AuthConfig } from "../lib/api";
import { useAuth } from "../lib/auth";
import { signInWithGoogle, type GoogleResult } from "../lib/googleSignIn";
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
  const [config, setConfig] = useState<AuthConfig | null>(null);
  const [googleBusy, setGoogleBusy] = useState(false);
  // An account of another type: offer to switch to its door in one tap.
  const [otherDoor, setOtherDoor] = useState<Door | null>(null);
  // Back from Google through the /auth screen with a reason it did not work.
  const params = useLocalSearchParams<{ googleError?: string; googleRole?: string }>();

  useEffect(() => {
    let live = true;
    api
      .authConfig()
      .then((c) => live && setConfig(c))
      .catch(() => {});
    return () => {
      live = false;
    };
  }, []);

  useEffect(() => {
    if (params.googleError) showGoogleError(params.googleError, params.googleRole);
    // Once, for the reason the screen was opened with.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params.googleError, params.googleRole]);

  const doors: { value: Door; label: string; icon: "users" | "user" | "shield" }[] = [
    { value: "DOCTOR", label: t("auth.as.DOCTOR"), icon: "users" },
    { value: "PATIENT", label: t("auth.as.PATIENT"), icon: "user" },
    ...(signup ? [] : [{ value: "SYSTEM_ADMIN" as const, label: t("auth.as.SYSTEM_ADMIN"), icon: "shield" as const }]),
  ];
  const hintKey = `auth.hint.${signup ? "signup" : "login"}.${role}`;

  // The API answers in English; show the common answers in the app's language.
  function authError(e: ApiError): string {
    if (e.code === "use_google") return t("auth.useGoogle");
    if (!signup && e.status === 401) return t("auth.wrong");
    const roleKey = `auth.wrongRole.${e.role}`;
    if (e.code === "wrong_role" && e.role && hasKey(roleKey)) {
      setOtherDoor(e.role as Door);
      return t(roleKey);
    }
    if (signup && e.status === 409) return t("auth.exists");
    if (e.status === 422 && /email/i.test(e.message)) return t("auth.badEmail");
    if (e.status === 429) return t("auth.tooMany");
    if (e.status === 0) return `${t("m.offline")} ${t("m.waking")}`;
    return e.message;
  }

  function showGoogleError(code: string, accountRole?: string) {
    const roleKey = `auth.wrongRole.${accountRole}`;
    const codeKey = `auth.google.${code}`;
    if (code === "wrong_role" && accountRole && hasKey(roleKey)) {
      setError(t(roleKey));
      setOtherDoor(accountRole as Door);
    } else if (code === "offline") setError(`${t("m.offline")} ${t("m.waking")}`);
    else setError(hasKey(codeKey) ? t(codeKey) : t("auth.google.expired"));
  }

  function pick(r: Door) {
    setRole(r);
    setError(null);
    setOtherDoor(null);
  }

  async function google() {
    if (role === "SYSTEM_ADMIN") return;
    setError(null);
    setOtherDoor(null);
    setGoogleBusy(true);
    let result: GoogleResult = { kind: "none" };
    try {
      result = await signInWithGoogle(role, remember);
    } catch {
      result = { kind: "error", error: "expired" };
    }
    if (result.kind === "signed-in") {
      await signIn(result.response, result.remember);
      return; // the app moves to the account's screens
    }
    setGoogleBusy(false);
    if (result.kind === "error") showGoogleError(result.error, result.role);
  }

  async function submit() {
    setError(null);
    setOtherDoor(null);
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
    setOtherDoor(null);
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
            onChange={pick}
          />
          {hasKey(hintKey) ? <Muted>{t(hintKey)}</Muted> : null}
          {config?.google && role !== "SYSTEM_ADMIN" ? (
            <>
              <GoogleButton
                title={signup ? t("auth.google.signup") : t("auth.google.continue")}
                busy={googleBusy}
                onPress={google}
              />
              <OrLine text={t("auth.orEmail")} />
            </>
          ) : null}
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
          <PasswordInput
            label={t("auth.password")}
            showLabel={t("auth.showPassword")}
            hideLabel={t("auth.hidePassword")}
            value={password}
            onChangeText={setPassword}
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
          {error ? (
            <Banner
              tone="flag"
              action={
                otherDoor && otherDoor !== role && doors.some((d) => d.value === otherDoor) ? (
                  <Button small title={t("auth.switchTo", { role: t(`auth.as.${otherDoor}`) })} onPress={() => pick(otherDoor)} />
                ) : undefined
              }
            >
              {error}
            </Banner>
          ) : null}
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
