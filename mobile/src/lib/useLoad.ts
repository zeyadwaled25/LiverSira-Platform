import { useFocusEffect } from "expo-router";
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "./api";
import { useI18n } from "./i18n";
import { loadOrSaved } from "./offline";

/**
 * Loads a screen's data each time the screen comes into view, with pull-to-refresh.
 * `deps` are the values the load reads (a filter, an id): it runs again when one changes.
 * With `offlineKey`, the answer is saved on the phone and shown when the server cannot be reached;
 * `savedAt` is then the time it was saved (null when the data is live).
 */
export function useLoad<T>(load: () => Promise<T>, deps: unknown[] = [], offlineKey?: string) {
  const { t } = useI18n();
  const [data, setData] = useState<T | null>(null);
  const [savedAt, setSavedAt] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const live = useRef(true);

  // Always call the newest `load` and key; `key` says when the load's inputs changed.
  const latest = useRef({ load, offlineKey });
  useEffect(() => {
    latest.current = { load, offlineKey };
  });
  const key = JSON.stringify(deps);

  const reload = useCallback(
    async (pulled = false) => {
      if (pulled) setRefreshing(true);
      try {
        const { load: run, offlineKey: saveAs } = latest.current;
        const result = saveAs ? await loadOrSaved(saveAs, run) : { data: await run(), savedAt: null };
        if (!live.current) return;
        setData(result.data);
        setSavedAt(result.savedAt);
        setError(null);
      } catch (e) {
        if (!live.current) return;
        setError(e instanceof ApiError ? (e.status === 0 ? t("m.offline") : e.message) : t("common.error"));
      } finally {
        if (live.current) setRefreshing(false);
      }
    },
    [t],
  );

  useFocusEffect(
    useCallback(() => {
      live.current = true;
      reload();
      return () => {
        live.current = false;
      };
      // eslint-disable-next-line react-hooks/exhaustive-deps -- `key` stands for the load's inputs
    }, [reload, key]),
  );

  return { data, setData, savedAt, error, refreshing, reload, refresh: () => reload(true) };
}
