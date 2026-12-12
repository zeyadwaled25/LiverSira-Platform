import { useState } from "react";
import { View } from "react-native";
import { Banner, Button, Card, H2, Input, Muted, Pill, Row, Screen, SkeletonCard, Txt } from "../../components/ui";
import { api, ApiError } from "../../lib/api";
import { confirm } from "../../lib/confirm";
import { useI18n } from "../../lib/i18n";
import { label } from "../../lib/text";
import { colors, space } from "../../lib/theme";
import { useLoad } from "../../lib/useLoad";
import { OfflineNote } from "../../components/OfflineNote";

/** The patient's own care: their reference, doctors' requests, their doctors and their consent. */
export default function MyCare() {
  const { t, dateTime } = useI18n();
  const { data, savedAt, error: loadError, refreshing, refresh, reload } = useLoad(
    () => Promise.all([api.myCareLinks(), api.myConsents(), api.myPatient().catch(() => null)]),
    [],
    "care",
  );
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function run(action: () => Promise<unknown>, done?: string) {
    setError(null);
    setMessage(null);
    setBusy(true);
    try {
      await action();
      if (done) setMessage(done);
      await reload();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("common.error"));
    } finally {
      setBusy(false);
    }
  }

  if (!data) {
    return (
      <Screen refreshing={refreshing} onRefresh={refresh}>
        {loadError ? <Banner tone="flag">{loadError}</Banner> : <SkeletonCard />}
      </Screen>
    );
  }
  const [links, consents, me] = data;
  const consent = consents.current.care_link_access ?? null;
  const requests = links.filter((l) => l.status === "INVITED");
  const doctors = links.filter((l) => l.status !== "INVITED");
  return (
    <Screen refreshing={refreshing} onRefresh={refresh}>
      <Muted>{t("care.lead")}</Muted>
      {message ? <Banner tone="action">{message}</Banner> : null}
      {error ? <Banner tone="flag">{error}</Banner> : null}
      <OfflineNote savedAt={savedAt} />

      {me && (
        <Card>
          <Muted>{t("care.yourRef")}</Muted>
          <Txt weight="bold" size={22} ltr selectable>
            {me.public_ref}
          </Txt>
          <Muted>{t("care.yourRefText")}</Muted>
        </Card>
      )}

      {requests.length > 0 && (
        <Card style={{ borderColor: colors.action }}>
          <H2>{t("care.requests")}</H2>
          <Muted>{t("care.consentText")}</Muted>
          {requests.map((link) => (
            <View key={link.id} style={{ gap: space.sm, paddingTop: space.sm, borderTopWidth: 1, borderTopColor: colors.border }}>
              <Row wrap>
                <Txt weight="semibold">{link.doctor_name}</Txt>
                {link.doctor_verified ? <Pill text={`✓ ${t("verify.APPROVED")}`} tone="ok" /> : null}
              </Row>
              {link.doctor_specialty || link.doctor_institution ? (
                <Muted>{[link.doctor_specialty, link.doctor_institution].filter(Boolean).join(" · ")}</Muted>
              ) : null}
              <Row>
                <Button
                  style={{ flex: 1 }}
                  small
                  variant="primary"
                  title={t("care.acceptWithConsent")}
                  disabled={busy}
                  onPress={() => run(() => api.acceptCareLink(link.id, consents.version), t("care.accepted"))}
                />
                <Button
                  style={{ flex: 1 }}
                  small
                  title={t("care.decline")}
                  disabled={busy}
                  onPress={() => run(() => api.declineCareLink(link.id), t("care.declined"))}
                />
              </Row>
            </View>
          ))}
        </Card>
      )}

      <Card>
        <H2>{t("care.doctors")}</H2>
        {doctors.length === 0 && <Muted>{t("care.none")}</Muted>}
        {doctors.map((link) => (
          <View key={link.id} style={{ gap: 6, paddingVertical: space.sm, borderTopWidth: 1, borderTopColor: colors.border }}>
            <Row wrap>
              <Txt weight="semibold" style={{ flexShrink: 1 }}>
                {link.doctor_name}
              </Txt>
              <Pill text={label(t, "care", link.status)} tone={link.status === "ACTIVE" ? "ok" : "neutral"} />
            </Row>
            <Muted>{dateTime(link.accepted_at ?? link.created_at)}</Muted>
            {link.status === "ACTIVE" && (
              <Button
                small
                variant="danger"
                title={t("care.revoke")}
                disabled={busy}
                onPress={async () => {
                  if (await confirm(t("m.confirmTitle"), t("m.revokeConfirm"), t("care.revoke"), t("account.cancel"))) {
                    run(() => api.revokeCareLink(link.id, ""), t("care.revoked"));
                  }
                }}
              />
            )}
          </View>
        ))}
        <Input label={t("care.newInvitation")} value={code} onChangeText={setCode} ltr autoCapitalize="none" autoCorrect={false} />
        <Muted>{t("care.consentText")}</Muted>
        <Button
          title={t("care.acceptWithConsent")}
          disabled={code.trim().length < 8 || busy}
          onPress={() =>
            run(async () => {
              // The code may be pasted as the whole invitation link.
              const raw = code.trim();
              const token = raw.match(/[?&]token=([^&\s]+)/)?.[1] ?? raw;
              await api.acceptInvitation(decodeURIComponent(token), consents.version);
              setCode("");
            }, t("care.accepted"))
          }
        />
      </Card>

      <Card>
        <H2>{t("care.consent")}</H2>
        <Row wrap>
          <Txt size={14}>{`${t("care.consentStatus")}:`}</Txt>
          <Pill text={consent ? t(`consent.${consent}`) : "—"} tone={consent === "GRANTED" ? "ok" : "neutral"} />
          <Muted ltr>{consents.version}</Muted>
        </Row>
        <Muted>{t("care.consentEffect")}</Muted>
        {consent === "GRANTED" ? (
          <Button
            variant="danger"
            title={t("care.withdraw")}
            disabled={busy}
            onPress={async () => {
              if (await confirm(t("m.confirmTitle"), t("m.withdrawConfirm"), t("care.withdraw"), t("account.cancel"))) {
                run(() => api.setConsent("WITHDRAWN", consents.version), t("care.withdrawn"));
              }
            }}
          />
        ) : (
          <Button
            variant="primary"
            title={t("care.grant")}
            disabled={busy}
            onPress={() => run(() => api.setConsent("GRANTED", consents.version), t("care.granted"))}
          />
        )}
        {consents.history.map((h, i) => (
          <Muted key={i}>{`${dateTime(h.created_at)} · ${label(t, "consent", h.status)} · ${h.version}`}</Muted>
        ))}
      </Card>
    </Screen>
  );
}
