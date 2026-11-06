import type { Me, Named } from "./types";

const dateLocale = (locale: string) => (locale === "ar" ? "ar-EG" : "en-GB");

/** Dates from the backend have no time, so format them without shifting time zones. */
export function formatDate(value: string | null | undefined, locale: string) {
  if (!value) return "";
  return new Intl.DateTimeFormat(dateLocale(locale), {
    dateStyle: "long",
    timeZone: "UTC",
  }).format(new Date(`${value.slice(0, 10)}T00:00:00Z`));
}

export function formatDay(value: string, locale: string) {
  return new Intl.DateTimeFormat(dateLocale(locale), {
    weekday: "long",
    day: "numeric",
    month: "long",
    timeZone: "UTC",
  }).format(new Date(`${value.slice(0, 10)}T00:00:00Z`));
}

/** Schedule times are already Cairo wall-clock times, so they're shown exactly as stored. */
export function formatTime(value: string | null | undefined, locale: string) {
  if (!value) return "";
  return new Intl.DateTimeFormat(dateLocale(locale), {
    hour: "numeric",
    minute: "2-digit",
    timeZone: "UTC",
  }).format(new Date(`1970-01-01T${value}Z`));
}

export function formatNumber(value: number, locale: string) {
  return new Intl.NumberFormat(dateLocale(locale)).format(value);
}

/** Joins the parts that exist, with the comma that belongs to the language. */
export function joined(parts: (string | null | undefined)[], locale: string) {
  return parts.filter(Boolean).join(locale === "ar" ? "، " : ", ");
}

export function displayName(person: Named, locale: string) {
  return locale === "ar" ? person.name_ar || person.name_en : person.name_en || person.name_ar;
}

/** Arabic is always present, so English readers fall back to it when there's no English. */
export function localized(
  item: { title_ar: string; title_en: string; body_ar?: string; body_en?: string },
  locale: string,
) {
  if (locale === "en" && item.title_en) {
    return { title: item.title_en, body: item.body_en || item.body_ar || "" };
  }
  return { title: item.title_ar, body: item.body_ar || item.body_en || "" };
}

export function canPublish(me: Me) {
  return me.is_publisher && (me.role === "office" || me.role === "priest");
}
