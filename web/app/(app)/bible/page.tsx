"use client";

import Link from "next/link";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { Screen } from "@/components/Shell";
import {
  Button,
  Empty,
  Field,
  Form,
  LinkRow,
  Load,
  Notice,
  Pager,
  Rows,
  Section,
} from "@/components/ui";
import uiStyles from "@/components/ui.module.css";
import { formatNumber } from "@/lib/format";
import { api } from "@/lib/api";
import { useReadingPlace } from "@/lib/reading-place";
import { useApi } from "@/lib/use-api";
import type { BibleBook, Bookmark, Page as Paged, SearchHit, Translation } from "@/lib/types";
import styles from "./bible.module.css";

function Search({ code, language }: { code: string; language: string }) {
  const t = useTranslations("bible");
  const common = useTranslations("common");
  const locale = useLocale();
  const [term, setTerm] = useState("");
  const [page, setPage] = useState(1);
  const params = new URLSearchParams({ q: term, page: String(page) });
  const results = useApi<Paged<SearchHit>>(term ? `/bible/${code}/search/?${params}` : null);

  return (
    <Section title={t("search")}>
      <Form
        action={async (values) => {
          setPage(1);
          setTerm(values.q.trim());
        }}
        submit={common("search")}
      >
        <Field name="q" type="search" label={t("searchLabel")} required minLength={2} />
      </Form>
      {term ? (
        <Load state={results}>
          {(found) =>
            found.results.length === 0 ? (
              <Empty>{t("noResults")}</Empty>
            ) : (
              <>
                <p role="status">{t("results", { count: found.count })}</p>
                <Rows>
                  {found.results.map((hit) => (
                    <LinkRow
                      key={`${hit.book}-${hit.chapter}-${hit.number}`}
                      href={`/bible/${code}/${hit.book}/${hit.chapter}`}
                      title={`${hit.name} ${formatNumber(hit.chapter, locale)}:${formatNumber(hit.number, locale)}`}
                      detail={
                        <span lang={language} className={styles.hit}>
                          {hit.text}
                        </span>
                      }
                    />
                  ))}
                </Rows>
                <Pager page={page} hasNext={Boolean(found.next)} onChange={setPage} />
              </>
            )
          }
        </Load>
      ) : null}
    </Section>
  );
}

function Bookmarks() {
  const t = useTranslations("bible");
  const locale = useLocale();
  const state = useApi<Bookmark[]>("/bible/bookmarks/");
  return (
    <Section title={t("bookmarks")}>
      <Load state={state}>
        {(rows) =>
          rows.length === 0 ? (
            <Empty>{t("noBookmarks")}</Empty>
          ) : (
            <Rows>
              {rows.map((row) => (
                <li key={row.id} className={styles.bookmark}>
                  <Link href={`/bible/${row.translation}/${row.book}/${row.chapter}`}>
                    {row.name} {formatNumber(row.chapter, locale)}:
                    {formatNumber(row.number, locale)}
                  </Link>
                  <Button
                    kind="secondary"
                    onClick={async () => {
                      await api.delete(`/bible/bookmarks/${row.id}/`);
                      state.reload();
                    }}
                  >
                    {t("bookmarkRemove")}
                  </Button>
                </li>
              ))}
            </Rows>
          )
        }
      </Load>
    </Section>
  );
}

function Books({ code }: { code: string }) {
  const t = useTranslations("bible");
  const state = useApi<BibleBook[]>(`/bible/${code}/books/`);
  return (
    <Section title={t("books")}>
      <Load state={state}>
        {(books) => (
          <Rows>
            {books.map((book) => (
              <LinkRow key={book.code} href={`/bible/${code}/${book.code}`} title={book.name} />
            ))}
          </Rows>
        )}
      </Load>
    </Section>
  );
}

export default function Page() {
  const t = useTranslations("bible");
  const locale = useLocale();
  const place = useReadingPlace();
  const state = useApi<Translation[]>("/bible/translations/");
  const [chosen, setChosen] = useState<string | null>(null);

  return (
    <Screen title={t("title")}>
      <Load state={state}>
        {(translations) => {
          if (translations.length === 0) return <Notice>{t("notApproved")}</Notice>;
          const current =
            translations.find((row) => row.code === chosen) ??
            translations.find((row) => row.language === locale) ??
            translations[0];
          return (
            <>
              {translations.length > 1 ? (
                <div className={uiStyles.field}>
                  <label htmlFor="translation">{t("translation")}</label>
                  <select
                    id="translation"
                    value={current.code}
                    onChange={(event) => setChosen(event.target.value)}
                  >
                    {translations.map((row) => (
                      <option key={row.code} value={row.code}>
                        {locale === "ar" ? row.name_ar : row.name_en}
                      </option>
                    ))}
                  </select>
                </div>
              ) : null}
              {place ? (
                <Section title={t("continue")}>
                  <Rows>
                    <LinkRow
                      href={`/bible/${place.translation}/${place.book}/${place.chapter}`}
                      title={`${place.name} ${formatNumber(place.chapter, locale)}`}
                    />
                  </Rows>
                </Section>
              ) : null}
              <Search code={current.code} language={current.language} />
              <Bookmarks />
              <Books code={current.code} />
            </>
          );
        }}
      </Load>
    </Screen>
  );
}
