"use client";

import { useParams } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { useEffect } from "react";
import { Screen } from "@/components/Shell";
import { ButtonLink, Load, Section } from "@/components/ui";
import { api } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import { saveReadingPlace } from "@/lib/reading-place";
import { useApi } from "@/lib/use-api";
import type { Bookmark, Chapter } from "@/lib/types";
import styles from "../../../bible.module.css";

export default function Page() {
  const t = useTranslations("bible");
  const locale = useLocale();
  const { code, book, chapter } = useParams<{ code: string; book: string; chapter: string }>();
  const state = useApi<Chapter>(`/bible/${code}/${book}/${chapter}/`);
  const bookmarks = useApi<Bookmark[]>("/bible/bookmarks/");
  const data = state.data;

  useEffect(() => {
    if (data) {
      saveReadingPlace({
        translation: data.translation,
        book: data.book,
        name: data.name,
        chapter: data.chapter,
      });
    }
  }, [data]);

  const title = data ? `${data.name} ${formatNumber(data.chapter, locale)}` : t("title");
  const here = (bookmarks.data ?? []).filter(
    (row) => row.translation === code && row.book === book && row.chapter === Number(chapter),
  );

  async function toggle(number: number) {
    const existing = here.find((row) => row.number === number);
    if (existing) {
      await api.delete(`/bible/bookmarks/${existing.id}/`);
    } else {
      await api.post("/bible/bookmarks/", {
        translation: code,
        book,
        chapter: Number(chapter),
        number,
      });
    }
    bookmarks.reload();
  }

  return (
    <Screen title={title}>
      <Load state={state}>
        {(current) => {
          const direction = current.language === "ar" ? "rtl" : "ltr";
          const neighbours = (
            <nav className={styles.nav} aria-label={t("chapterNav")}>
              {current.previous ? (
                <ButtonLink href={`/bible/${code}/${current.previous.book}/${current.previous.chapter}`}>
                  {t("previous")}
                </ButtonLink>
              ) : (
                <span />
              )}
              <ButtonLink href={`/bible/${code}/${current.book}`}>{t("chapters")}</ButtonLink>
              {current.next ? (
                <ButtonLink href={`/bible/${code}/${current.next.book}/${current.next.chapter}`}>
                  {t("next")}
                </ButtonLink>
              ) : (
                <span />
              )}
            </nav>
          );
          return (
            <>
              <Section>
                <p>{t("bookmarkHint")}</p>
                <div className={styles.scripture} lang={current.language} dir={direction}>
                  {current.verses.map((verse) =>
                    verse.number === 0 ? (
                      <p key="title" className={styles.title}>
                        {verse.text}
                      </p>
                    ) : (
                      <p key={verse.number} className={styles.verse}>
                        <button
                          type="button"
                          className={styles.number}
                          aria-pressed={here.some((row) => row.number === verse.number)}
                          aria-label={t("bookmarkVerse", {
                            number: formatNumber(verse.number, current.language),
                          })}
                          onClick={() => toggle(verse.number)}
                        >
                          {formatNumber(verse.number, current.language)}
                        </button>
                        {verse.text}
                      </p>
                    ),
                  )}
                </div>
              </Section>
              {neighbours}
            </>
          );
        }}
      </Load>
    </Screen>
  );
}
