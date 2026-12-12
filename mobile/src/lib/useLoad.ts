import { useFocusEffect } from "expo-router";
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "./api";
import { useI18n } from "./i18n";

/**
 * Loads a screen's data each time the screen comes into view, with pull-to-refresh.
 * `deps` are the values the load reads (a filter, an id): it runs again when one changes.
 */
export function useLoad<T>(load: () => Promise<T>, deps: unknown[] = []) {
  const { t } = useI18n();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const live = useRef(true);

  // Always call the newest `load`; `key` says when its inputs changed.
  const latest = useRef(load);
  useEffect(() => {
    latest.current = load;
  });
  const key = JSON.stringify(deps);

  const reload = useCallback(
    async (pulled = false) => {
      if (pulled) setRefreshing(true);
      try {
        const value = await latest.current();
        if (!live.current) return;
        setData(value);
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

  return { data, setData, error, refreshing, reload, refresh: () => reload(true) };
}
