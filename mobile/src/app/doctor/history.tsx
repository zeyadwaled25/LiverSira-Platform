import { router, useLocalSearchParams } from "expo-router";
import { useEffect, useState } from "react";
import { View } from "react-native";
import { CaseRow } from "../../components/CaseRow";
import { Banner, Button, Card, Input, Muted, Row, Screen, Segmented, SkeletonCard } from "../../components/ui";
import { api } from "../../lib/api";
import { useI18n } from "../../lib/i18n";
import { space } from "../../lib/theme";
import { useLoad } from "../../lib/useLoad";
import { OfflineNote } from "../../components/OfflineNote";

const PAGE = 10;
// The dashboard's tiles open History with the matching filter.
const FILTERS = ["", "review", "reviewed", "flagged", "clear", "week"] as const;
type Filter = (typeof FILTERS)[number];
const FILTER_LABEL: Record<Filter, string> = {
  "": "history.all",
  review: "history.toReview",
  reviewed: "history.reviewed",
  flagged: "history.flagged",
  clear: "history.clear",
  week: "history.week",
};

// "To check first" and "To review" list the cases in the review order: critical flags, then review
// flags, then counts the model estimated with no flag (newest first within each).
function query(filter: Filter) {
  if (filter === "flagged") return { flagged: true, sort: "priority" as const };
  if (filter === "clear") return { flagged: false };
  if (filter === "review") return { review: "pending" as const, sort: "priority" as const };
  if (filter === "reviewed") return { review: "done" as const };
  if (filter === "week") return { days: 7 };
  return {};
}

export default function History() {
  const { t } = useI18n();
  const params = useLocalSearchParams<{ filter?: string }>();
  const asked = params.filter ?? "";
  const [filter, setFilter] = useState<Filter>((FILTERS as readonly string[]).includes(asked) ? (asked as Filter) : "");
  const [text, setText] = useState("");
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);

  // A tile on the dashboard opens History with its filter (adjusted while rendering, not in an effect).
  const [seenAsked, setSeenAsked] = useState(asked);
  if (asked !== seenAsked) {
    setSeenAsked(asked);
    if ((FILTERS as readonly string[]).includes(asked)) {
      setFilter(asked as Filter);
      setOffset(0);
    }
  }

  useEffect(() => {
    const timer = setTimeout(() => {
      setSearch(text);
      setOffset(0);
    }, 300);
    return () => clearTimeout(timer);
  }, [text]);

  const { data: page, savedAt, error, refreshing, refresh } = useLoad(
    () => api.cases({ ...query(filter), q: search, limit: PAGE, offset }),
    [filter, search, offset],
    // Offline: only the first page of each filter, never a search (no typed text in a saved key).
    search || offset ? undefined : `cases:${filter || "all"}`,
  );

  return (
    <Screen refreshing={refreshing} onRefresh={refresh}>
      <Muted>{t("history.lead")}</Muted>
      <Input value={text} onChangeText={setText} placeholder={t("history.search")} accessibilityLabel={t("history.search")} autoCapitalize="none" />
      <Segmented
        scroll
        label={t("history.filter")}
        value={filter}
        onChange={(f) => {
          setFilter(f);
          setOffset(0);
          router.setParams({ filter: f || undefined });
        }}
        options={FILTERS.map((f) => ({ value: f, label: t(FILTER_LABEL[f]) }))}
      />
      {error ? <Banner tone="flag">{error}</Banner> : null}
      <OfflineNote savedAt={savedAt} />
      {!page && !error && (
        <>
          <SkeletonCard />
          <SkeletonCard />
        </>
      )}
      {page && page.items.length === 0 && (
        <Card>
          <Muted>{search || filter ? t("history.noMatch") : t("history.empty")}</Muted>
          <Button variant="primary" title={t("history.start")} onPress={() => router.navigate("/doctor/new")} />
        </Card>
      )}
      {page && page.items.length > 0 && (
        <View style={{ gap: space.sm }}>
          {page.items.map((c) => (
            <CaseRow key={c.id} c={c} showExpiry />
          ))}
          <Row style={{ justifyContent: "space-between" }}>
            <Button small title={t("history.previous")} disabled={offset === 0} onPress={() => setOffset(Math.max(0, offset - PAGE))} />
            <Muted>{t("history.range", { from: offset + 1, to: offset + page.items.length, total: page.total })}</Muted>
            <Button small title={t("history.next")} disabled={offset + PAGE >= page.total} onPress={() => setOffset(offset + PAGE)} />
          </Row>
        </View>
      )}
    </Screen>
  );
}
