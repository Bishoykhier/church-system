"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { Screen } from "@/components/Shell";
import { Load, Notice, Section } from "@/components/ui";
import { formatNumber } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import type { BibleBook } from "@/lib/types";
import styles from "../../bible.module.css";

export default function Page() {
  const t = useTranslations("bible");
  const errors = useTranslations("errors");
  const locale = useLocale();
  const { code, book } = useParams<{ code: string; book: string }>();
  const state = useApi<BibleBook[]>(`/bible/${code}/books/`);
  const found = state.data?.find((row) => row.code === book);

  return (
    <Screen title={found?.name ?? t("title")} lead={t("chooseChapter")}>
      <Load state={state}>
        {() =>
          found ? (
            <Section>
              <ul className={styles.chapters}>
                {Array.from({ length: found.chapters }, (_, index) => index + 1).map((chapter) => (
                  <li key={chapter}>
                    <Link
                      href={`/bible/${code}/${book}/${chapter}`}
                      aria-label={t("chapterLabel", {
                        name: found.name,
                        chapter: formatNumber(chapter, locale),
                      })}
                    >
                      {formatNumber(chapter, locale)}
                    </Link>
                  </li>
                ))}
              </ul>
            </Section>
          ) : (
            <Notice tone="error">{errors("notFound")}</Notice>
          )
        }
      </Load>
    </Screen>
  );
}
