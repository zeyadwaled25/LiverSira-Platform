export function dateTime(iso: string): string {
  // The API stores UTC; SQLite drops the zone, so treat a bare timestamp as UTC.
  const value = /[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`;
  return new Date(value).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}
