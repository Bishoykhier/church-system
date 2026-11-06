"use client";

import { useParams } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { PersonFields } from "@/components/PersonFields";
import { PublicScreen } from "@/components/Shell";
import { Checkbox, Field, Form, Notice, Section, SelectField } from "@/components/ui";
import { api } from "@/lib/api";
import { displayName } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import type { PublicForm, VoucherOption } from "@/lib/types";

export default function Page() {
  const t = useTranslations("join");
  const fields = useTranslations("fields");
  const common = useTranslations("common");
  const locale = useLocale();
  const { link } = useParams<{ link: string }>();
  const form = useApi<PublicForm>(`/joining/public/${link}/`);
  const vouchers = useApi<VoucherOption[]>(
    form.data?.open ? `/joining/public/${link}/vouchers/` : null,
  );
  const [sent, setSent] = useState(false);

  if (form.error) {
    return (
      <PublicScreen title={t("title")}>
        <Notice tone="error">{t("invalid")}</Notice>
      </PublicScreen>
    );
  }
  if (!form.data) {
    return (
      <PublicScreen title={t("title")}>
        <p role="status">{common("loading")}</p>
      </PublicScreen>
    );
  }
  const { church, open, consent } = form.data;
  if (!open || !consent) {
    return (
      <PublicScreen title={t("title")} lead={church}>
        <Notice>{t("closed")}</Notice>
      </PublicScreen>
    );
  }
  if (sent) {
    return (
      <PublicScreen title={t("title")} lead={church}>
        <Notice tone="success">{t("sent")}</Notice>
      </PublicScreen>
    );
  }

  return (
    <PublicScreen title={t("title")} lead={church}>
      <Form
        action={async (values) => {
          await api.post(`/joining/public/${link}/requests/`, {
            name_ar: values.name_ar,
            name_en: values.name_en,
            date_of_birth: values.date_of_birth,
            gender: values.gender,
            phone: values.phone,
            address: values.address,
            email: values.email,
            voucher: values.voucher,
            consent_version: consent.version,
          });
          setSent(true);
        }}
        submit={t("submit")}
      >
        <Section title={t("aboutYou")}>
          <PersonFields />
          <Field name="email" type="email" label={fields("email")} required autoComplete="email" />
        </Section>
        <Section title={t("whoKnowsYou")}>
          <p>{t("voucherHint")}</p>
          <SelectField
            name="voucher"
            label={fields("voucher")}
            required
            defaultValue=""
            options={[
              { value: "", label: t("voucherChoose") },
              ...(vouchers.data ?? []).map((person) => ({
                value: person.id,
                label: displayName(person, locale),
              })),
            ]}
          />
        </Section>
        <Section title={t("consentTitle")}>
          <p>{locale === "ar" ? consent.text_ar : consent.text_en}</p>
          <Checkbox name="consent" label={t("consentAccept")} required />
        </Section>
      </Form>
    </PublicScreen>
  );
}
