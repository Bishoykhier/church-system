"use client";

import { useTranslations } from "next-intl";
import { Screen } from "@/components/Shell";
import { Field, Form, Refused, Section } from "@/components/ui";
import { api } from "@/lib/api";
import { canSee, useMe } from "@/lib/session";

export default function Page() {
  const t = useTranslations("invitations");
  const fields = useTranslations("fields");
  const me = useMe();

  if (!canSee(me, "invitations")) {
    return (
      <Screen title={t("title")}>
        <Refused />
      </Screen>
    );
  }

  return (
    <Screen title={t("title")}>
      <Section>
        <p>{t("lead")}</p>
        <Form
          action={(values) => api.post("/joining/invitations/", values)}
          submit={t("submit")}
          done={t("done")}
          resetOnDone
        >
          <Field name="email" type="email" label={fields("email")} required />
          <Field name="name_ar" label={fields("nameAr")} />
          <Field name="name_en" label={fields("nameEn")} />
        </Form>
      </Section>
    </Screen>
  );
}
