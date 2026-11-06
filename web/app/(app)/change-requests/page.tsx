"use client";

import { useLocale, useTranslations } from "next-intl";
import { Screen } from "@/components/Shell";
import { ConfirmButton, Empty, Facts, Load, Rows, Row, Section } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import type { ChangeRequest, Page as Paged, Proposal } from "@/lib/types";

function Values({ title, values }: { title: string; values: Proposal }) {
  const fields = useTranslations("fields");
  const locale = useLocale();
  return (
    <div>
      <strong>{title}</strong>
      <Facts
        items={[
          [fields("date"), formatDate(values.date, locale)],
          [fields("place"), values.place],
          [fields("spouseName"), values.spouse_name],
        ]}
      />
    </div>
  );
}

export default function Page() {
  const t = useTranslations("changeRequests");
  const kind = useTranslations("kind");
  const state = useApi<Paged<ChangeRequest>>("/register/change-requests/");

  return (
    <Screen title={t("title")} wide>
      <Section>
        <Load state={state}>
          {(result) =>
            result.results.length === 0 ? (
              <Empty>{t("empty")}</Empty>
            ) : (
              <Rows>
                {result.results.map((change) => {
                  const name = change.person_name;
                  const decide = (step: string) => async () => {
                    await api.post(`/register/change-requests/${change.id}/${step}/`);
                    state.reload();
                  };
                  return (
                    <Row
                      key={change.id}
                      title={`${name}: ${kind(change.proposed.kind)}`}
                      detail={
                        <>
                          {change.current ? (
                            <Values title={t("current")} values={change.current} />
                          ) : (
                            <strong>{t("newRecord")}</strong>
                          )}
                          <Values title={t("proposed")} values={change.proposed} />
                        </>
                      }
                    >
                      <ConfirmButton
                        label={t("approve")}
                        title={t("approveTitle", { name })}
                        body={t("approveBody")}
                        confirm={t("approveConfirm")}
                        action={decide("approve")}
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
            )
          }
        </Load>
      </Section>
    </Screen>
  );
}
