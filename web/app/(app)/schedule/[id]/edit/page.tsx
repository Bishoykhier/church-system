"use client";

import { useParams, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { scheduleBody, ScheduleForm } from "@/components/ScheduleForm";
import { Screen } from "@/components/Shell";
import { ConfirmButton, Load, Section } from "@/components/ui";
import { api } from "@/lib/api";
import { useApi } from "@/lib/use-api";
import type { ScheduleEntry } from "@/lib/types";

export default function Page() {
  const t = useTranslations("schedule");
  const common = useTranslations("common");
  const router = useRouter();
  const { id } = useParams<{ id: string }>();
  const state = useApi<ScheduleEntry>(`/content/schedule/items/${id}/`);

  return (
    <Screen title={t("edit")}>
      <Load state={state}>
        {(entry) => (
          <>
            <ScheduleForm
              key={entry.id}
              entry={entry}
              submit={common("save")}
              action={async (values) => {
                await api.patch(`/content/schedule/items/${entry.id}/`, scheduleBody(values));
                router.push("/schedule");
              }}
            />
            <Section>
              <div>
                <ConfirmButton
                  label={t("remove")}
                  title={t("removeTitle")}
                  body={t("removeBody")}
                  confirm={t("removeConfirm")}
                  danger
                  action={async () => {
                    await api.delete(`/content/schedule/items/${entry.id}/`);
                    router.push("/schedule");
                  }}
                />
              </div>
            </Section>
          </>
        )}
      </Load>
    </Screen>
  );
}
