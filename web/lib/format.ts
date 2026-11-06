import type { Named } from "./types";

const dateLocale = (locale: string) => (locale === "ar" ? "ar-EG" : "en-GB");

/** Dates from the backend have no time, so format them without shifting time zones. */
export function formatDate(value: string | null | undefined, locale: string) {
  if (!value) return "";
  return new Intl.DateTimeFormat(dateLocale(locale), {
    dateStyle: "long",
    timeZone: "UTC",
  }).format(new Date(`${value.slice(0, 10)}T00:00:00Z`));
}

export function displayName(person: Named, locale: string) {
  return locale === "ar" ? person.name_ar || person.name_en : person.name_en || person.name_ar;
}
