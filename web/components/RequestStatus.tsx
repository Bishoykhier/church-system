"use client";

import { useLocale, useTranslations } from "next-intl";
import { ConfirmButton, Facts, Load, Ltr, Notice, Section } from "./ui";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import type { MyRequest } from "@/lib/types";

const OPEN = ["awaiting_email", "awaiting_vouch", "vouched"];

/** What an applicant sees through their private link: only their own form. */
export function RequestStatus({ token }: { token: string }) {
  const t = useTranslations("joinRequest");
  const status = useTranslations("status");
  const fields = useTranslations("fields");
  const locale = useLocale();
  const state = useApi<MyRequest>("/joining/requests/mine/", token);

  return (
    <Load state={state}>
      {(request) => (
        <Section>
          <Notice tone={request.status === "approved" ? "success" : "info"}>
            <strong>{status(request.status)}. </strong>
            {t(`help.${request.status}`)}
          </Notice>
          <Facts
            items={[
              [fields("nameAr"), request.name_ar],
              [fields("nameEn"), request.name_en],
              [fields("dateOfBirth"), formatDate(request.date_of_birth, locale)],
              [fields("phone"), request.phone ? <Ltr>{request.phone}</Ltr> : ""],
              [fields("email"), request.email ? <Ltr>{request.email}</Ltr> : ""],
              [fields("address"), request.address],
            ]}
          />
          {OPEN.includes(request.status) ? (
            <div>
              <ConfirmButton
                label={t("cancel")}
                title={t("cancelTitle")}
                body={t("cancelBody")}
                confirm={t("cancelConfirm")}
                danger
                action={async () => {
                  await api.post("/joining/requests/cancel/", { token });
                  state.reload();
                }}
              />
            </div>
          ) : null}
        </Section>
      )}
    </Load>
  );
}
