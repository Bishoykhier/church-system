"use client";

import Link from "next/link";
import { useTranslations } from "next-intl";
import { PublicScreen } from "@/components/Shell";
import { Field, Form, Section } from "@/components/ui";
import { api } from "@/lib/api";

export default function Page() {
  const t = useTranslations("forgot");
  const fields = useTranslations("fields");
  return (
    <PublicScreen title={t("title")} lead={t("lead")}>
      <Section>
        <Form
          action={(values) => api.post("/auth/password/reset/", { email: values.email })}
          submit={t("submit")}
          done={t("done")}
        >
          <Field name="email" type="email" label={fields("email")} required autoComplete="email" />
        </Form>
        <Link href="/sign-in">{t("back")}</Link>
      </Section>
    </PublicScreen>
  );
}
