import { useEffect, useState } from "react";
import { View } from "react-native";
import { Banner, Button, Card, H2, Input, Muted, Pill, Row, Screen, Txt } from "../components/ui";
import { api, ApiError, type DoctorProfile } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useI18n } from "../lib/i18n";
import { label } from "../lib/text";
import { space } from "../lib/theme";

type Form = { license_number: string; license_authority: string; specialty: string; institution: string };

/** The doctor's professional profile and verification status. Once verified, a change to the licence,
 * issuer or specialty goes back to an administrator; the doctor never sets their own status. */
export default function Verification() {
  const { t, dateTime } = useI18n();
  const { refresh } = useAuth();
  const [profile, setProfile] = useState<DoctorProfile | null>(null);
  const [form, setForm] = useState<Form>({ license_number: "", license_authority: "", specialty: "", institution: "" });
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function show(p: DoctorProfile) {
    setProfile(p);
    setForm({
      license_number: p.license_number ?? "",
      license_authority: p.license_authority ?? "",
      specialty: p.specialty ?? "",
      institution: p.institution ?? "",
    });
  }

  useEffect(() => {
    api
      .doctorProfile()
      .then(show)
      .catch((e) => setError(e instanceof ApiError ? e.message : t("common.error")));
  }, [t]);

  async function run(action: () => Promise<DoctorProfile>, done?: string) {
    setError(null);
    setMessage(null);
    setBusy(true);
    try {
      show(await action());
      if (done) setMessage(done);
      refresh().catch(() => {});
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("common.error"));
    } finally {
      setBusy(false);
    }
  }

  const status = profile?.verification_status ?? "NOT_SUBMITTED";
  const approved = status === "APPROVED";
  const canSubmit = !!profile?.license_number && ["NOT_SUBMITTED", "REJECTED", "REVOKED"].includes(status);
  const credentialsChanged =
    !!profile &&
    (form.license_number.trim() !== (profile.license_number ?? "") ||
      form.license_authority.trim() !== (profile.license_authority ?? "") ||
      form.specialty.trim() !== (profile.specialty ?? ""));
  const field = (key: keyof Form, text: string) => (
    <Input label={text} value={form[key]} onChangeText={(v) => setForm({ ...form, [key]: v })} />
  );

  return (
    <Screen>
      <Muted>{t("verify.lead")}</Muted>
      <Card>
        <Row>
          <Muted>{t("verify.status")}:</Muted>
          <Pill text={label(t, "verify", status)} tone={approved ? "ok" : status === "PENDING" ? "warn" : "neutral"} />
        </Row>
        {field("license_number", t("verify.license"))}
        {field("license_authority", t("verify.authority"))}
        {field("specialty", t("verify.specialty"))}
        {field("institution", t("verify.institution"))}
        {approved && credentialsChanged ? <Banner tone="flag">{t("account.reverifyWarning")}</Banner> : <Muted>{t("verify.reverifyNote")}</Muted>}
        <View style={{ gap: space.sm }}>
          <Button
            title={approved && credentialsChanged ? t("account.saveAndReverify") : t("verify.save")}
            busy={busy}
            disabled={!form.license_number.trim() || !form.license_authority.trim() || !form.specialty.trim()}
            onPress={() =>
              run(() => api.saveDoctorProfile({ ...form, institution: form.institution.trim() || null }), t("verify.saved"))
            }
          />
          {!approved && (
            <Button variant="primary" title={t("verify.submit")} disabled={!canSubmit || busy} onPress={() => run(api.submitDoctorProfile)} />
          )}
        </View>
        {message ? <Banner tone="action">{message}</Banner> : null}
        {error ? <Banner tone="flag">{error}</Banner> : null}
      </Card>
      {profile && profile.history.length > 0 && (
        <Card>
          <H2>{t("verify.history")}</H2>
          {profile.history.map((h, i) => (
            <Txt key={i} size={13}>
              {`${dateTime(h.created_at)} · ${h.event} → ${label(t, "verify", h.to_status)}${h.reason ? ` · ${h.reason}` : ""}`}
            </Txt>
          ))}
        </Card>
      )}
    </Screen>
  );
}
