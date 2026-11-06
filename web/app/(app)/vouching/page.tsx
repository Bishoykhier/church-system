"use client";

import { useLocale, useTranslations } from "next-intl";
import { Screen } from "@/components/Shell";
import { ConfirmButton, Empty, Load, Ltr, Row, Rows, Section } from "@/components/ui";
import { api } from "@/lib/api";
import { displayName, formatDate } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import type { VouchingRow } from "@/lib/types";

export default function Page() {
  const t = useTranslations("vouching");
  const locale = useLocale();
  const state = useApi<VouchingRow[]>("/joining/vouching/");

  return (
    <Screen title={t("title")}>
      <Load state={state}>
        {(rows) =>
          rows.length === 0 ? (
            <Empty>{t("empty")}</Empty>
          ) : (
            <Section>
              <p>{t("lead")}</p>
              <Rows>
                {rows.map((row) => {
                  const name = displayName(row, locale);
                  const decide = (step: string) => async () => {
                    await api.post(`/joining/vouching/${row.id}/${step}/`);
                    state.reload();
                  };
                  return (
                    <Row
                      key={row.id}
                      title={name}
                      detail={
                        <>
                          <div>{formatDate(row.date_of_birth, locale)}</div>
                          {row.phone ? (
                            <div>
                              <Ltr>{row.phone}</Ltr>
                            </div>
                          ) : null}
                        </>
                      }
                    >
                      <ConfirmButton
                        label={t("vouch")}
                        title={t("vouchTitle", { name })}
                        body={t("vouchBody")}
                        confirm={t("vouchConfirm")}
                        action={decide("vouch")}
                      />
                      <ConfirmButton
                        label={t("decline")}
                        title={t("declineTitle", { name })}
                        body={t("declineBody")}
                        confirm={t("declineConfirm")}
                        danger
                        action={decide("decline")}
                      />
                    </Row>
                  );
                })}
              </Rows>
            </Section>
          )
        }
      </Load>
    </Screen>
  );
}
