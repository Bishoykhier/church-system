"use client";

import { useParams } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { Screen } from "@/components/Shell";
import {
  ConfirmButton,
  Empty,
  Facts,
  Form,
  LinkRow,
  Load,
  Ltr,
  Notice,
  Rows,
  Section,
  SelectField,
} from "@/components/ui";
import { api } from "@/lib/api";
import { displayName, formatDate } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import type { Consent, JoinDetail, VoucherOption } from "@/lib/types";

const OPEN = ["awaiting_vouch", "vouched"];

function Reassign({ requestId, onDone }: { requestId: string; onDone: () => void }) {
  const t = useTranslations("joinRequests");
  const fields = useTranslations("fields");
  const join = useTranslations("join");
  const locale = useLocale();
  const options = useApi<{ vouchers: VoucherOption[]; consent: Consent | null }>(
    "/joining/assisted/options/",
  );
  return (
    <Section title={t("reassign")}>
      <Load state={options}>
        {({ vouchers }) => (
          <Form
            action={async (values) => {
              await api.post(`/joining/requests/${requestId}/reassign/`, {
                voucher: values.voucher,
              });
              onDone();
            }}
            submit={t("reassignSubmit")}
            done={t("reassignDone")}
          >
            <SelectField
              name="voucher"
              label={fields("voucher")}
              required
              defaultValue=""
              options={[
                { value: "", label: join("voucherChoose") },
                ...vouchers.map((person) => ({
                  value: person.id,
                  label: displayName(person, locale),
                })),
              ]}
            />
          </Form>
        )}
      </Load>
    </Section>
  );
}

export default function Page() {
  const t = useTranslations("joinRequests");
  const fields = useTranslations("fields");
  const status = useTranslations("status");
  const locale = useLocale();
  const { id } = useParams<{ id: string }>();
  const state = useApi<JoinDetail>(`/joining/requests/${id}/`);
  const [outcome, setOutcome] = useState<"approved" | "emailFailed" | null>(null);
  const title = state.data ? displayName(state.data, locale) : "";

  return (
    <Screen title={title || t("title")} lead={state.data ? status(state.data.status) : undefined}>
      {outcome ? (
        <Notice tone={outcome === "approved" ? "success" : "error"}>{t(outcome)}</Notice>
      ) : null}
      <Load state={state}>
        {(request) => {
          const name = displayName(request, locale);
          if (!OPEN.includes(request.status)) {
            return <Notice>{t("closed")}</Notice>;
          }
          return (
            <>
              <Section title={t("detail")}>
                <Facts
                  items={[
                    [fields("nameAr"), request.name_ar],
                    [fields("nameEn"), request.name_en],
                    [fields("dateOfBirth"), formatDate(request.date_of_birth, locale)],
                    [fields("phone"), request.phone ? <Ltr>{request.phone}</Ltr> : ""],
                    [fields("email"), request.email ? <Ltr>{request.email}</Ltr> : ""],
                    [fields("address"), request.address],
                    [fields("voucher"), request.voucher_name],
                    ...(request.assisted ? ([["", t("assistedTag")]] as [string, string][]) : []),
                  ]}
                />
              </Section>

              <Section title={t("duplicates")}>
                {request.possible_duplicates.length === 0 ? (
                  <Empty>{t("noDuplicates")}</Empty>
                ) : (
                  <>
                    <p>{t("duplicatesHint")}</p>
                    <Rows>
                      {request.possible_duplicates.map((person) => (
                        <LinkRow
                          key={person.id}
                          href={`/register/${person.id}`}
                          title={displayName(person, locale)}
                        />
                      ))}
                    </Rows>
                  </>
                )}
              </Section>

              {request.status === "vouched" ? (
                <Section>
                  <div>
                    <ConfirmButton
                      label={t("approve")}
                      title={t("approveTitle", { name })}
                      body={t("approveBody")}
                      confirm={t("approveConfirm")}
                      action={async () => {
                        const reply = await api.post<{ email_sent: boolean | null }>(
                          `/joining/requests/${request.id}/approve/`,
                        );
                        setOutcome(reply.email_sent === false ? "emailFailed" : "approved");
                        state.reload();
                      }}
                    />
                  </div>
                </Section>
              ) : (
                <Reassign requestId={request.id} onDone={state.reload} />
              )}

              <Section>
                <div>
                  <ConfirmButton
                    label={t("decline")}
                    title={t("declineTitle", { name })}
                    body={t("declineBody")}
                    confirm={t("declineConfirm")}
                    danger
                    action={async () => {
                      await api.post(`/joining/requests/${request.id}/decline/`);
                      state.reload();
                    }}
                  />
                </div>
              </Section>
            </>
          );
        }}
      </Load>
    </Screen>
  );
}
