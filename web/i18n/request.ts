import { cookies } from "next/headers";
import { getRequestConfig } from "next-intl/server";

export const LOCALES = ["ar", "en"] as const;
export const DEFAULT_LOCALE = "ar";

export default getRequestConfig(async () => {
  const saved = (await cookies()).get("locale")?.value;
  const locale = LOCALES.find((candidate) => candidate === saved) ?? DEFAULT_LOCALE;
  return { locale, messages: (await import(`../messages/${locale}.json`)).default };
});
