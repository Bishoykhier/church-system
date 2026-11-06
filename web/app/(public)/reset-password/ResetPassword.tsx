"use client";

import Link from "next/link";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { PublicScreen } from "@/components/Shell";
import { Field, Form, Notice, Section, useStripQuery } from "@/components/ui";
import { api } from "@/lib/api";

export function ResetPassword({ uid, token }: { uid?: string; token?: string }) {
  const t = useTranslations("reset");
  const fields = useTranslations("fields");
  const [saved, setSaved] = useState(false);
  useStripQuery();

  if (!uid || !token) {
    return (
      <PublicScreen title={t("title")}>
        <Section>
          <Notice tone="error">{t("missing")}</Notice>
          <Link href="/forgot-password">{t("request")}</Link>
        </Section>
      </PublicScreen>
    );
  }

  if (saved) {
    return (
      <PublicScreen title={t("title")}>
        <Section>
          <Notice tone="success">{t("done")}</Notice>
          <Link href="/sign-in">{t("signIn")}</Link>
        </Section>
      </PublicScreen>
    );
  }

  return (
    <PublicScreen title={t("title")}>
      <Section>
        <Form
          action={async (values) => {
            await api.post("/auth/password/reset/confirm/", {
              uid,
              token,
              new_password: values.new_password,
            });
            setSaved(true);
          }}
          submit={t("submit")}
        >
          <Field
            name="new_password"
            type="password"
            label={fields("newPassword")}
            hint={fields("passwordHint")}
            required
            autoComplete="new-password"
          />
        </Form>
        <Link href="/forgot-password">{t("request")}</Link>
      </Section>
    </PublicScreen>
  );
}
