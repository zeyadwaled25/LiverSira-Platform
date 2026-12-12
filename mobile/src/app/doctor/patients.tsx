import { router } from "expo-router";
import { useState } from "react";
import { Pressable, Share, View } from "react-native";
import { Banner, Button, Card, H2, Icon, Input, Muted, Pill, Row, Screen, Segmented, SkeletonCard, Txt } from "../../components/ui";
import { api, ApiError, type Invitation, type Patient } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { WEB_URL } from "../../lib/config";
import { confirm } from "../../lib/confirm";
import { useI18n } from "../../lib/i18n";
import { label } from "../../lib/text";
import { colors, radius, space } from "../../lib/theme";
import { useLoad } from "../../lib/useLoad";
import { OfflineNote } from "../../components/OfflineNote";

/** A verified doctor's patients and invitations (Phase 2, synthetic patients only). */
export default function Patients() {
  const { t, dateTime, rtl } = useI18n();
  const { can } = useAuth();
  const allowed = can("patients:invite");
  const { data: patients, savedAt, error: loadError, refreshing, refresh, reload } = useLoad(
    () => (allowed ? api.patients() : Promise.resolve([] as Patient[])),
    [allowed],
    "patients",
  );
  const [form, setForm] = useState({ display_name: "", birth_year: "", sex: "" });
  const [invitation, setInvitation] = useState<Invitation | null>(null);
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function run(action: () => Promise<unknown>) {
    setError(null);
    setMessage(null);
    setBusy(true);
    try {
      await action();
      await reload();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("common.error"));
    } finally {
      setBusy(false);
    }
  }

  function link() {
    run(async () => {
      try {
        await api.linkPatient(email.trim());
      } catch (err) {
        if (err instanceof ApiError && err.status === 404) throw new ApiError(404, t("patients.noAccount"));
        if (err instanceof ApiError && err.status === 409) throw new ApiError(409, t("patients.alreadyAsked"));
        throw err;
      }
      setEmail("");
      setMessage(t("patients.requestSent"));
    });
  }

  function add() {
    run(async () => {
      const result = await api.addPatient({
        display_name: form.display_name.trim(),
        birth_year: form.birth_year ? Number(form.birth_year) : null,
        sex: (form.sex || null) as "female" | "male" | "other" | null,
        synthetic: true,
      });
      setInvitation(result);
      setForm({ display_name: "", birth_year: "", sex: "" });
    });
  }

  if (!allowed) {
    return (
      <Screen>
        <Card>
          <H2>{t("patients.title")}</H2>
          <Muted>{t("patients.needVerification")}</Muted>
          <Button variant="primary" title={t("m.verifyOpen")} onPress={() => router.push("/verification")} />
        </Card>
      </Screen>
    );
  }

  const inviteLink = invitation ? `${WEB_URL}/invite?token=${invitation.invite_token}` : "";
  return (
    <Screen refreshing={refreshing} onRefresh={refresh}>
      <Muted>{t("patients.lead")}</Muted>
      {message ? <Banner tone="action">{message}</Banner> : null}
      {error || loadError ? <Banner tone="flag">{(error ?? loadError)!}</Banner> : null}
      <OfflineNote savedAt={savedAt} />

      <H2>{t("patients.list")}</H2>
      {!patients && !loadError && <SkeletonCard />}
      {patients && patients.length === 0 && <Muted>{t("patients.none")}</Muted>}
      {patients?.map((p) => (
        <Pressable
          key={p.id}
          disabled={!p.access}
          accessibilityRole={p.access ? "link" : undefined}
          onPress={() => router.push(`/patients/${p.id}`)}
          style={({ pressed }) => ({
            backgroundColor: colors.card,
            borderRadius: radius,
            borderWidth: 1,
            borderColor: colors.border,
            padding: space.md,
            gap: 6,
            opacity: pressed ? 0.8 : 1,
          })}
        >
          <Row>
            <View style={{ flex: 1 }}>
              <Txt weight="semibold">{p.display_name}</Txt>
              <Muted ltr={!rtl}>{p.public_ref}</Muted>
            </View>
            {p.access ? <Icon name={rtl ? "chevron-left" : "chevron-right"} color={colors.text2} /> : null}
          </Row>
          <Row wrap gap={6}>
            <Pill text={label(t, "care", p.link.status)} tone={p.access ? "ok" : p.link.status === "INVITED" ? "warn" : "neutral"} />
            {p.consent ? <Pill text={`${t("patients.consent")}: ${t(`consent.${p.consent}`)}`} /> : null}
            {p.has_account ? <Pill text={t("patients.hasAccount")} /> : null}
          </Row>
          <Row wrap>
            {p.link.status === "INVITED" && (
              <Button small title={t("patients.cancel")} disabled={busy} onPress={() => run(() => api.cancelInvitation(p.link.id))} />
            )}
            {p.link.status === "ACTIVE" && (
              <Button
                small
                variant="danger"
                title={t("patients.end")}
                disabled={busy}
                onPress={async () => {
                  if (await confirm(t("m.confirmTitle"), t("m.endConfirm"), t("patients.end"), t("account.cancel"))) {
                    run(() => api.endCare(p.link.id, ""));
                  }
                }}
              />
            )}
            {!["INVITED", "ACTIVE"].includes(p.link.status) && (
              <Button
                small
                title={t("patients.reinvite")}
                disabled={busy}
                onPress={() => run(async () => setInvitation(await api.reinvite(p.id)))}
              />
            )}
          </Row>
        </Pressable>
      ))}

      <Card>
        <H2>{t("patients.linkTitle")}</H2>
        <Muted>{t("patients.linkText")}</Muted>
        <Input
          label={t("patients.email")}
          value={email}
          onChangeText={setEmail}
          ltr
          autoCapitalize="none"
          autoCorrect={false}
          keyboardType="email-address"
        />
        <Button variant="primary" title={t("patients.sendRequest")} disabled={!email.includes("@") || busy} onPress={link} />
      </Card>

      <Card>
        <H2>{t("patients.add")}</H2>
        <Muted>{t("patients.addText")}</Muted>
        <Input label={t("patients.name")} value={form.display_name} onChangeText={(v) => setForm({ ...form, display_name: v })} maxLength={120} />
        <Input
          label={t("patients.birthYear")}
          value={form.birth_year}
          onChangeText={(v) => setForm({ ...form, birth_year: v.replace(/\D/g, "").slice(0, 4) })}
          keyboardType="number-pad"
          ltr
        />
        <Muted weight="medium">{t("patients.sex")}</Muted>
        <Segmented
          value={form.sex}
          onChange={(v) => setForm({ ...form, sex: v })}
          options={[
            { value: "", label: "—" },
            { value: "female", label: t("patients.female") },
            { value: "male", label: t("patients.male") },
            { value: "other", label: t("patients.other") },
          ]}
        />
        <Muted>{t("patients.syntheticNote")}</Muted>
        <Button title={t("patients.invite")} disabled={!form.display_name.trim() || busy} onPress={add} />
        {invitation && (
          <Banner tone="action" icon="link">
            <Txt size={14} color={colors.actionDark}>
              {t("patients.inviteOnce")}
            </Txt>
            <Txt size={13} ltr selectable>
              {inviteLink}
            </Txt>
            <Muted>{`${t("patients.expires")}: ${dateTime(invitation.invite_expires_at)}`}</Muted>
            <Button small icon="share-2" title={t("m.share")} onPress={() => Share.share({ message: inviteLink })} />
          </Banner>
        )}
      </Card>
    </Screen>
  );
}
