import { router } from "expo-router";
import { useEffect, useState } from "react";
import { Linking, View } from "react-native";
import { api, ApiError, tokenStore, type DoctorProfile } from "../lib/api";
import { useAuth } from "../lib/auth";
import { confirm } from "../lib/confirm";
import { API_URL, WEB_URL } from "../lib/config";
import { hasKey, useI18n } from "../lib/i18n";
import { initials, label, strongEnough } from "../lib/text";
import { colors, space } from "../lib/theme";
import { LanguageToggle } from "./LanguageToggle";
import { Banner, Button, Card, H2, Input, KeyValue, LinkText, Muted, PasswordInput, Pill, Row, Screen, Txt } from "./ui";

/** The signed-in user's own account: details, language, sign out, and deleting the account. */
export function AccountScreen() {
  const { user, signOut, signOutEverywhere, refresh } = useAuth();
  const { t, dateTime } = useI18n();
  const [password, setPassword] = useState("");
  const [confirmEmail, setConfirmEmail] = useState("");
  const noPassword = user?.has_password === false;
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [profile, setProfile] = useState<DoctorProfile | null>(null);
  const doctor = user?.role === "DOCTOR";

  useEffect(() => {
    if (!doctor) return;
    api.doctorProfile().then(setProfile).catch(() => setProfile(null));
  }, [doctor, user?.verification_status]);

  async function remove() {
    if (!(await confirm(t("m.confirmTitle"), t("account.deleteText"), t("account.delete"), t("account.cancel")))) return;
    setBusy(true);
    setError(null);
    try {
      await api.deleteMe(noPassword ? { confirm_email: confirmEmail.trim() } : { password });
      await signOut();
    } catch (err) {
      const wrong = noPassword ? t("account.wrongEmail") : t("account.wrongPassword");
      setError(err instanceof ApiError && err.status === 401 ? wrong : t("common.error"));
      setBusy(false);
    }
  }

  async function leave() {
    if (await confirm(t("m.confirmTitle"), t("m.signOutConfirm"), t("auth.signOut"), t("account.cancel"))) await signOut();
  }

  if (!user) return null;
  const status = user.verification_status ?? "NOT_SUBMITTED";
  const verified = doctor && status === "APPROVED";
  const roleName = user.role ? label(t, "role", user.role) : "";
  return (
    <Screen onRefresh={() => refresh().catch(() => {})}>
      <Card>
        <Row>
          <View
            style={{
              width: 56,
              height: 56,
              borderRadius: 28,
              backgroundColor: verified ? colors.action : colors.infoBg,
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <Txt weight="bold" size={20} color={verified ? colors.white : colors.infoText} center ltr>
              {initials(user.full_name)}
            </Txt>
          </View>
          <View style={{ flex: 1, gap: 4 }}>
            <H2>{user.full_name}</H2>
            <Muted ltr>{user.email}</Muted>
            <Row wrap gap={6}>
              <Pill text={roleName} />
              {doctor && (
                <Pill
                  text={`${verified ? "✓ " : ""}${hasKey(`verify.${status}`) ? t(`verify.${status}`) : status}`}
                  tone={verified ? "ok" : status === "PENDING" ? "warn" : "neutral"}
                />
              )}
            </Row>
          </View>
        </Row>
      </Card>

      <Card>
        <Row style={{ justifyContent: "space-between" }}>
          <H2>{t("m.language")}</H2>
          <LanguageToggle />
        </Row>
      </Card>

      {doctor && (
        <Card>
          <H2>{t("account.professional")}</H2>
          {verified ? (
            <Muted>{t("account.verifiedText")}</Muted>
          ) : (
            <>
              <Muted>{status === "PENDING" ? t("nudge.pending") : t("nudge.unverified")}</Muted>
              {status !== "PENDING" && <LinkText title={t("nudge.action")} onPress={() => router.push("/verification")} />}
            </>
          )}
          {profile?.license_number ? (
            <View>
              <KeyValue name={t("verify.license")} value={profile.license_number} />
              <KeyValue name={t("verify.authority")} value={profile.license_authority ?? "—"} />
              <KeyValue name={t("verify.specialty")} value={profile.specialty ?? "—"} />
              {profile.institution ? <KeyValue name={t("verify.institution")} value={profile.institution} /> : null}
              {verified && profile.decided_at ? <KeyValue name={t("account.verifiedOn")} value={dateTime(profile.decided_at)} /> : null}
            </View>
          ) : null}
          {verified && <Button small title={t("account.updateCreds")} onPress={() => router.push("/verification")} />}
        </Card>
      )}

      <Card>
        <H2>{t("account.details")}</H2>
        <KeyValue name={t("account.name")} value={user.full_name} />
        <KeyValue name={t("account.email")} value={user.email} ltr />
        <KeyValue name={t("account.role")} value={roleName} />
        <KeyValue name={t("account.since")} value={dateTime(user.created_at)} />
        <KeyValue name={t("m.server")} value={API_URL.replace(/^https?:\/\//, "")} ltr />
      </Card>

      <SignInMethods />

      <Card>
        <Button icon="log-out" title={t("auth.signOut")} onPress={leave} />
        <Muted>{t("account.signOutAllText")}</Muted>
        <Button variant="ghost" title={t("account.signOutAll")} onPress={() => signOutEverywhere()} />
      </Card>

      {doctor && (
        <Card>
          <H2>{t("dash.about")}</H2>
          <Muted>{t("dash.aboutText")}</Muted>
          <LinkText title={t("m.about")} onPress={() => Linking.openURL(`${WEB_URL}/about`)} />
        </Card>
      )}

      <Card>
        <H2>{t("account.deleteTitle")}</H2>
        <Muted>{t("account.deleteText")}</Muted>
        {noPassword ? (
          <Input
            label={t("account.confirmEmail")}
            value={confirmEmail}
            onChangeText={setConfirmEmail}
            ltr
            autoCapitalize="none"
            autoCorrect={false}
            keyboardType="email-address"
          />
        ) : (
          <Input label={t("account.password")} value={password} onChangeText={setPassword} secureTextEntry ltr autoComplete="current-password" />
        )}
        <Button
          variant="danger"
          title={t("account.delete")}
          disabled={noPassword ? !confirmEmail.trim() : !password}
          busy={busy}
          onPress={remove}
        />
        {error ? <Banner tone="flag">{error}</Banner> : null}
      </Card>
      <View style={{ height: space.lg }} />
    </Screen>
  );
}

/** How this account signs in: Google (linked or not) and the password (change it, or add one to a
 * Google account). Saving ends the other sessions; this phone gets a new token. */
function SignInMethods() {
  const { user, signIn } = useAuth();
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);
  if (!user) return null;
  const hasPassword = user.has_password !== false;

  async function save() {
    setError(null);
    if (!strongEnough(next)) {
      setError(t("auth.weak"));
      return;
    }
    setBusy(true);
    try {
      const remember = await tokenStore.remembered();
      const response = await api.changePassword(hasPassword ? current : null, next, remember);
      await signIn(response, remember);
      setOpen(false);
      setCurrent("");
      setNext("");
      setSaved(true);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) setError(t("account.wrongCurrent"));
      else if (err instanceof ApiError && err.status === 429) setError(t("auth.tooMany"));
      else setError(err instanceof ApiError ? err.message : t("common.error"));
    } finally {
      setBusy(false);
    }
  }

  const reveal = { showLabel: t("auth.showPassword"), hideLabel: t("auth.hidePassword") };
  return (
    <Card>
      <H2>{t("account.signInTitle")}</H2>
      <KeyValue name={t("account.google")} value={user.google_linked ? t("account.googleLinked") : t("account.googleNotLinked")} />
      <KeyValue name={t("account.passwordLabel")} value={hasPassword ? t("account.hasPassword") : t("account.noPassword")} />
      {saved ? <Banner tone="action">{t("account.passwordSaved")}</Banner> : null}
      {open ? (
        <View style={{ gap: space.sm }}>
          {hasPassword && (
            <PasswordInput label={t("account.currentPassword")} value={current} onChangeText={setCurrent} autoComplete="current-password" {...reveal} />
          )}
          <PasswordInput
            label={t("account.newPassword")}
            value={next}
            onChangeText={setNext}
            autoComplete="new-password"
            textContentType="newPassword"
            hint={t("auth.passwordHint")}
            {...reveal}
          />
          {error ? <Banner tone="flag">{error}</Banner> : null}
          <Row gap={8}>
            <Button
              variant="primary"
              small
              title={hasPassword ? t("account.changePassword") : t("account.setPassword")}
              busy={busy}
              disabled={!next || (hasPassword && !current)}
              onPress={save}
            />
            <Button variant="ghost" small title={t("account.cancel")} onPress={() => setOpen(false)} />
          </Row>
        </View>
      ) : (
        <Button
          small
          title={hasPassword ? t("account.changePassword") : t("account.setPassword")}
          onPress={() => {
            setOpen(true);
            setSaved(false);
          }}
        />
      )}
    </Card>
  );
}
