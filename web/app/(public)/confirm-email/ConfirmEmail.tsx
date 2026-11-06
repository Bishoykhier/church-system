"use client";

import Link from "next/link";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { PublicScreen } from "@/components/Shell";
import { Form, Notice, Section, useStripQuery } from "@/components/ui";
import { api } from "@/lib/api";

export function ConfirmEmail({ token }: { token?: string }) {
  const t = useTranslations("confirmEmail");
  const [done, setDone] = useState(false);
  useStripQuery();

  return (
    <PublicScreen title={t("title")} lead={done ? undefined : t("lead")}>
      <Section>
        {!token ? <Notice tone="error">{t("missing")}</Notice> : null}
        {token && !done ? (
          <Form
            action={async () => {
              await api.post("/auth/email/change/confirm/", { token });
              setDone(true);
            }}
            submit={t("submit")}
          >
            {null}
          </Form>
        ) : null}
        {done ? <Notice tone="success">{t("done")}</Notice> : null}
        <Link href="/sign-in">{t("signIn")}</Link>
      </Section>
    </PublicScreen>
  );
}
