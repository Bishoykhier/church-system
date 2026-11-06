"use client";

import { useLocale, useTranslations } from "next-intl";
import { PersonFields } from "@/components/PersonFields";
import { Screen } from "@/components/Shell";
import { Checkbox, Field, Form, Load, Notice, Section, SelectField } from "@/components/ui";
import { api } from "@/lib/api";
import { displayName } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import type { Consent, VoucherOption } from "@/lib/types";

export default function Page() {
  const t = useTranslations("assisted");
  const fields = useTranslations("fields");
  const join = useTranslations("join");
  const locale = useLocale();
  const state = useApi<{ vouchers: VoucherOption[]; consent: Consent | null }>(
    "/joining/assisted/options/",
  );

  return (
    <Screen title={t("title")}>
      <Load state={state}>
        {({ vouchers, consent }) =>
          !consent ? (
            <Notice>{t("noWording")}</Notice>
          ) : (
            <Section>
              <p>{t("lead")}</p>
              <Form
                action={async ({ email, paper_consent_recorded: paper, ...values }) => {
                  await api.post("/joining/assisted/", {
                    ...values,
                    email: email || null,
                    consent_version: consent.version,
                    paper_consent_recorded: paper === "on",
                  });
                }}
                submit={t("submit")}
                done={t("done")}
                resetOnDone
              >
                <PersonFields />
                <Field name="email" type="email" label={fields("email")} hint={t("emailHint")} />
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
                <Section title={t("consentTitle")}>
                  <p>{locale === "ar" ? consent.text_ar : consent.text_en}</p>
                  <Checkbox name="paper_consent_recorded" label={t("paper")} required />
                </Section>
              </Form>
            </Section>
          )
        }
      </Load>
    </Screen>
  );
}
