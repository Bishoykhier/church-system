"use client";

import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { scheduleBody, ScheduleForm } from "@/components/ScheduleForm";
import { Screen } from "@/components/Shell";
import { Refused } from "@/components/ui";
import { api } from "@/lib/api";
import { canPublish } from "@/lib/format";
import { useMe } from "@/lib/session";

export default function Page() {
  const t = useTranslations("schedule");
  const router = useRouter();
  const me = useMe();
  return (
    <Screen title={t("new")}>
      {canPublish(me) ? (
        <ScheduleForm
          submit={t("add")}
          action={async (values) => {
            await api.post("/content/schedule/items/", scheduleBody(values));
            router.push("/schedule");
          }}
        />
      ) : (
        <Refused />
      )}
    </Screen>
  );
}
