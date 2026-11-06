"use client";

import { useLocale, useTranslations } from "next-intl";
import { Screen } from "@/components/Shell";
import { Facts, Field, Form, Load, Ltr, Notice, Section } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import type { MyRecord } from "@/lib/types";

export default function Page() {
  const t = useTranslations("record");
  const fields = useTranslations("fields");
  const common = useTranslations("common");
  const locale = useLocale();
  const state = useApi<MyRecord>("/register/me/");

  return (
    <Screen title={t("title")}>
      {state.error?.status === 404 ? (
        <Notice>{t("none")}</Notice>
      ) : (
        <Load state={state}>
          {(record) => (
            <>
              <Section title={t("contact")}>
                <p>{t("contactHint")}</p>
                <Form
                  action={(values) =>
                    api.patch("/register/me/", { phone: values.phone, address: values.address })
                  }
                  submit={common("save")}
                  done={t("saved")}
                >
                  <Field
                    name="phone"
                    type="tel"
                    label={fields("phone")}
                    defaultValue={record.phone}
                    autoComplete="tel"
                  />
                  <Field
                    name="address"
                    long
                    label={fields("address")}
                    defaultValue={record.address}
                  />
                </Form>
              </Section>
              <Section title={t("church")}>
                <Facts
                  items={[
                    [fields("nameAr"), record.name_ar],
                    [fields("nameEn"), record.name_en],
                    [fields("dateOfBirth"), formatDate(record.date_of_birth, locale)],
                    [fields("email"), record.email ? <Ltr>{record.email}</Ltr> : ""],
                  ]}
                />
                <p>{t("churchHint")}</p>
              </Section>
            </>
          )}
        </Load>
      )}
    </Screen>
  );
}
