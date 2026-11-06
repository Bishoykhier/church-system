"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { RequestStatus } from "@/components/RequestStatus";
import { PublicScreen } from "@/components/Shell";
import { Form, Notice, useStripQuery } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

export function ConfirmRequest({ token }: { token?: string }) {
  const t = useTranslations("joinConfirm");
  const request = useTranslations("joinRequest");
  const [confirmed, setConfirmed] = useState(false);
  useStripQuery();

  if (!token) {
    return (
      <PublicScreen title={t("title")}>
        <Notice tone="error">{t("missing")}</Notice>
      </PublicScreen>
    );
  }
  if (confirmed) {
    return (
      <PublicScreen title={request("title")}>
        <RequestStatus token={token} />
      </PublicScreen>
    );
  }
  return (
    <PublicScreen title={t("title")} lead={t("lead")}>
      {/* A button, not an automatic step, so email scanners opening the link can't confirm it. */}
      <Form
        action={async () => {
          try {
            await api.post("/joining/requests/confirm/", { token });
          } catch (error) {
            // Already confirmed: opening the link again shows the request's status.
            if ((error as ApiError).status !== 409) throw error;
          }
          setConfirmed(true);
        }}
        submit={t("submit")}
      >
        {null}
      </Form>
    </PublicScreen>
  );
}
