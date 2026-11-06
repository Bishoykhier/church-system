"use client";

import { useLocale, useTranslations } from "next-intl";
import styles from "./Shell.module.css";

export function LanguageSwitch() {
  const t = useTranslations("common");
  const locale = useLocale();
  const other = locale === "ar" ? "en" : "ar";

  function change() {
    document.cookie = `locale=${other}; path=/; max-age=31536000; samesite=lax`;
    window.location.reload();
  }

  return (
    <button type="button" className={styles.language} onClick={change} lang={other}>
      {t("otherLanguage")}
    </button>
  );
}
