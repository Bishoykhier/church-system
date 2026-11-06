"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { Screen } from "@/components/Shell";
import { Empty, LinkRow, Load, Pager, Rows, Section } from "@/components/ui";
import uiStyles from "@/components/ui.module.css";
import { displayName } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import type { JoinRow, Page as Paged } from "@/lib/types";

const FILTERS = ["awaiting_vouch", "vouched", "approved", "declined", "cancelled", "expired"];

export default function Page() {
  const t = useTranslations("joinRequests");
  const status = useTranslations("status");
  const locale = useLocale();
  const [filter, setFilter] = useState("vouched");
  const [page, setPage] = useState(1);
  const params = new URLSearchParams({ page: String(page) });
  if (filter) params.set("status", filter);
  const state = useApi<Paged<JoinRow>>(`/joining/requests/?${params}`);

  return (
    <Screen title={t("title")} wide>
      <Section>
        <div className={uiStyles.field}>
          <label htmlFor="status-filter">{t("filter")}</label>
          <select
            id="status-filter"
            value={filter}
            onChange={(event) => {
              setFilter(event.target.value);
              setPage(1);
            }}
          >
            <option value="">{t("all")}</option>
            {FILTERS.map((value) => (
              <option key={value} value={value}>
                {status(value)}
              </option>
            ))}
          </select>
        </div>
        <Load state={state}>
          {(result) =>
            result.results.length === 0 ? (
              <Empty>{t("empty")}</Empty>
            ) : (
              <>
                <Rows>
                  {result.results.map((row) => (
                    <LinkRow
                      key={row.id}
                      href={`/join-requests/${row.id}`}
                      title={displayName(row, locale) || status(row.status)}
                      detail={
                        <>
                          {status(row.status)}
                          {row.assisted ? <div>{t("assistedTag")}</div> : null}
                          {row.voucher_name ? (
                            <div>{t("voucher", { name: row.voucher_name })}</div>
                          ) : null}
                        </>
                      }
                    />
                  ))}
                </Rows>
                <Pager page={page} hasNext={Boolean(result.next)} onChange={setPage} />
              </>
            )
          }
        </Load>
      </Section>
    </Screen>
  );
}
