"use client";

import Link from "next/link";
import { useLocale, useTranslations } from "next-intl";
import { Screen } from "@/components/Shell";
import { ButtonLink, ConfirmButton, Empty, Load, Row, Rows, Section } from "@/components/ui";
import { api } from "@/lib/api";
import { canPublish, formatDay, formatTime, joined, localized } from "@/lib/format";
import { useMe } from "@/lib/session";
import { useApi } from "@/lib/use-api";
import type { Occurrence } from "@/lib/types";

export default function Page() {
  const t = useTranslations("schedule");
  const kinds = useTranslations("scheduleKind");
  const locale = useLocale();
  const me = useMe();
  const publisher = canPublish(me);
  const state = useApi<Occurrence[]>("/content/schedule/upcoming/");

  return (
    <Screen title={t("title")}>
      <Section>
        {publisher ? (
          <div>
            <ButtonLink href="/schedule/new">{t("new")}</ButtonLink>
          </div>
        ) : null}
        <Load state={state}>
          {(rows) =>
            rows.length === 0 ? (
              <Empty>{t("empty")}</Empty>
            ) : (
              <Rows>
                {rows.map((row) => {
                  const day = formatDay(row.date, locale);
                  const start = formatTime(row.start_time, locale);
                  const end = formatTime(row.end_time, locale);
                  const title = localized(row, locale).title;
                  return (
                    <Row
                      key={`${row.item}-${row.date}`}
                      title={title}
                      detail={
                        <>
                          <div>{joined([day, end ? `${start} – ${end}` : start], locale)}</div>
                          <div>{joined([kinds(row.kind), row.place], locale)}</div>
                        </>
                      }
                    >
                      {publisher ? (
                        <>
                          <Link href={`/schedule/${row.item}/edit`}>{t("edit")}</Link>
                          <ConfirmButton
                            label={t("cancelDate")}
                            title={t("cancelDateTitle", { title, day })}
                            body={t("cancelDateBody")}
                            confirm={t("cancelDateConfirm")}
                            danger
                            action={async () => {
                              await api.post(`/content/schedule/items/${row.item}/cancel/`, {
                                date: row.date,
                              });
                              state.reload();
                            }}
                          />
                        </>
                      ) : null}
                    </Row>
                  );
                })}
              </Rows>
            )
          }
        </Load>
      </Section>
    </Screen>
  );
}
