"use client";

import Link from "next/link";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { PersonFields } from "@/components/PersonFields";
import { PublicScreen } from "@/components/Shell";
import { Checkbox, Facts, Field, Form, Ltr, Notice, Section, useStripQuery } from "@/components/ui";
import { api } from "@/lib/api";
import { useApi } from "@/lib/use-api";
import type { Invitation } from "@/lib/types";

export function AcceptInvitation({ token }: { token?: string }) {
  const t = useTranslations("invitation");
  const join = useTranslations("join");
  const fields = useTranslations("fields");
  const common = useTranslations("common");
  const locale = useLocale();
  const state = useApi<Invitation>(token ? "/joining/invitations/accept/" : null, token);
  const [done, setDone] = useState(false);
  useStripQuery();

  if (!token || state.error) {
    return (
      <PublicScreen title={t("title")}>
        <Notice tone="error">{t("missing")}</Notice>
      </PublicScreen>
    );
  }
  if (done) {
    return (
      <PublicScreen title={t("title")}>
        <Section>
          <Notice tone="success">{t("done")}</Notice>
          <Link href="/sign-in">{t("signIn")}</Link>
        </Section>
      </PublicScreen>
    );
  }
  if (!state.data) {
    return (
      <PublicScreen title={t("title")}>
        <p role="status">{common("loading")}</p>
      </PublicScreen>
    );
  }
  const invitation = state.data;
  const consent = invitation.consent;
  if (!consent) {
    return (
      <PublicScreen title={t("title")} lead={invitation.church}>
        <Notice>{t("notOpen")}</Notice>
      </PublicScreen>
    );
  }

  return (
    <PublicScreen title={t("title")} lead={t("lead", { church: invitation.church })}>
      <Form
        action={async (values) => {
          await api.post(
            "/joining/invitations/accept/",
            {
              name_ar: values.name_ar,
              name_en: values.name_en,
              date_of_birth: values.date_of_birth,
              gender: values.gender,
              phone: values.phone,
              address: values.address,
              password: values.password,
              consent_version: consent.version,
            },
            { joinToken: token },
          );
          setDone(true);
        }}
        submit={t("submit")}
      >
        <Section title={join("aboutYou")}>
          <Facts items={[[fields("email"), <Ltr key="email">{invitation.email}</Ltr>]]} />
          <PersonFields defaults={{ name_ar: invitation.name_ar, name_en: invitation.name_en }} />
          <Field
            name="password"
            type="password"
            label={fields("password")}
            hint={fields("passwordHint")}
            required
            autoComplete="new-password"
          />
        </Section>
        <Section title={join("consentTitle")}>
          <p>{locale === "ar" ? consent.text_ar : consent.text_en}</p>
          <Checkbox name="consent" label={join("consentAccept")} required />
        </Section>
      </Form>
    </PublicScreen>
  );
}
