import { router } from "expo-router";
import { Pressable, View } from "react-native";
import { CaseList } from "../../components/CaseRow";
import { Banner, Button, Card, Disclaimer, H1, H2, Icon, LinkText, Muted, Pill, Row, Screen, SkeletonCard, Txt } from "../../components/ui";
import { api } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { useI18n } from "../../lib/i18n";
import { colors, radius, space } from "../../lib/theme";
import { useLoad } from "../../lib/useLoad";
import { OfflineNote } from "../../components/OfflineNote";

type Href = Parameters<typeof router.push>[0];

/** The doctor's home: what needs attention, their numbers, and the newest cases. */
export default function Dashboard() {
  const { t } = useI18n();
  const { user, refresh: refreshUser } = useAuth();
  const { data, savedAt, error, refreshing, refresh } = useLoad(() => api.dashboard(), [], "dashboard");
  const phase2 = !!user?.features?.phase2_registry;
  const verified = user?.verification_status === "APPROVED";
  const first = (user?.full_name ?? "").trim().split(/\s+/)[0];

  const tiles: { key: string; value: number | undefined; to: Href; tone?: "flag" | "action"; sub?: string }[] = [
    { key: "dash.total", value: data?.cases_total, to: "/doctor/history" },
    { key: "dash.week", value: data?.cases_this_week, to: { pathname: "/doctor/history", params: { filter: "week" } } },
    { key: "dash.flagged", value: data?.cases_flagged, to: { pathname: "/doctor/history", params: { filter: "flagged" } }, tone: "flag" },
    { key: "dash.pending", value: data?.cases_to_review, to: { pathname: "/doctor/history", params: { filter: "review" } }, tone: "action" },
  ];
  if (phase2) {
    tiles.push({
      key: "dash.patients",
      value: data?.patients_linked,
      to: "/doctor/patients",
      sub: data?.requests_waiting ? t("dash.waitingSub", { n: data.requests_waiting }) : undefined,
    });
  }

  return (
    <View style={{ flex: 1 }}>
      <Screen
        refreshing={refreshing}
        onRefresh={() => {
          refresh();
          refreshUser().catch(() => {});
        }}
      >
        <Muted weight="semibold" color={colors.action}>
          {t("dash.eyebrow")}
        </Muted>
        <Row wrap>
          <H1>{t("dash.hello", { name: first })}</H1>
          {verified && <Pill text={`✓ ${t("verify.APPROVED")}`} tone="ok" />}
        </Row>
        <Muted>{t("dash.lead")}</Muted>
        <Button variant="primary" icon="upload" title={t("nav.new")} onPress={() => router.navigate("/doctor/new")} />
        {error ? <Banner tone="flag">{`${error} ${t("m.waking")}`}</Banner> : null}
        <OfflineNote savedAt={savedAt} />

        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: space.sm }} accessibilityLabel={t("dash.numbers")}>
          {tiles.map((tile) => (
            <Pressable
              key={tile.key}
              accessibilityRole="link"
              onPress={() => router.navigate(tile.to)}
              style={({ pressed }) => ({
                flexBasis: "47%",
                flexGrow: 1,
                backgroundColor: tile.tone === "flag" ? colors.flagBg : tile.tone === "action" ? colors.actionSoft : colors.card,
                borderColor: tile.tone === "flag" ? colors.flagBorder : tile.tone === "action" ? "#bfdbfe" : colors.border,
                borderWidth: 1,
                borderRadius: radius,
                padding: space.md,
                opacity: pressed ? 0.8 : 1,
              })}
            >
              <Txt weight="bold" size={26} color={tile.tone === "flag" ? colors.flagText : colors.text}>
                {tile.value ?? (error ? "–" : "…")}
              </Txt>
              <Txt size={13} weight="medium" color={tile.tone === "flag" ? colors.flagText : colors.text2}>
                {t(tile.key)}
              </Txt>
              {tile.sub ? <Muted size={12}>{tile.sub}</Muted> : null}
            </Pressable>
          ))}
        </View>

        <Card>
          <H2>{t("dash.todo")}</H2>
          {!verified && (
            <Todo icon="shield">
              <Txt size={14}>{user?.verification_status === "PENDING" ? t("nudge.pending") : t("dash.todoVerify")}</Txt>
              {user?.verification_status !== "PENDING" && (
                <LinkText title={t("nudge.action")} onPress={() => router.push("/verification")} />
              )}
            </Todo>
          )}
          {!!data?.cases_critical && (
            <Todo icon="flag">
              <Txt size={14}>{t("dash.todoCritical", { n: data.cases_critical })}</Txt>
              <LinkText
                title={t("dash.open")}
                onPress={() => router.navigate({ pathname: "/doctor/history", params: { filter: "flagged" } })}
              />
            </Todo>
          )}
          {!!data?.cases_to_review && (
            <Todo icon="flag">
              <Txt size={14}>{t("dash.todoReview", { n: data.cases_to_review })}</Txt>
              <LinkText
                title={t("dash.open")}
                onPress={() => router.navigate({ pathname: "/doctor/history", params: { filter: "review" } })}
              />
            </Todo>
          )}
          {phase2 && verified && (
            <Todo icon="users">
              <Txt size={14}>
                {data?.requests_waiting ? t("dash.todoWaiting", { n: data.requests_waiting }) : t("dash.todoPatients")}
              </Txt>
              <LinkText title={t("nav.patients")} onPress={() => router.navigate("/doctor/patients")} />
            </Todo>
          )}
          {data && !data.cases_to_review && verified && !data.requests_waiting ? <Muted>{t("dash.allDone")}</Muted> : null}
        </Card>

        {data?.review_first?.length ? (
          <>
            <Row style={{ justifyContent: "space-between" }}>
              <H2>{t("dash.reviewFirst")}</H2>
              <LinkText
                title={t("dash.all")}
                onPress={() => router.navigate({ pathname: "/doctor/history", params: { filter: "flagged" } })}
              />
            </Row>
            <Muted>{t("dash.reviewFirstHint")}</Muted>
            <CaseList items={data.review_first} />
          </>
        ) : null}

        <Row style={{ justifyContent: "space-between" }}>
          <H2>{t("dash.recent")}</H2>
          <LinkText title={t("dash.all")} onPress={() => router.navigate("/doctor/history")} />
        </Row>
        {data && data.recent.length === 0 ? (
          <Card>
            <Muted>{t("history.empty")}</Muted>
            <Button variant="primary" title={t("history.start")} onPress={() => router.navigate("/doctor/new")} />
          </Card>
        ) : data ? (
          <CaseList items={data.recent} />
        ) : !error ? (
          <SkeletonCard />
        ) : null}
      </Screen>
      <Disclaimer />
    </View>
  );
}

function Todo({ icon, children }: { icon: "shield" | "flag" | "users"; children: React.ReactNode }) {
  return (
    <Row style={{ alignItems: "flex-start" }}>
      <View style={{ paddingTop: 3 }}>
        <Icon name={icon} size={16} color={colors.text2} />
      </View>
      <View style={{ flex: 1, gap: 2 }}>{children}</View>
    </Row>
  );
}
