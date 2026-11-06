"use client";

import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { LanguageSwitch } from "@/components/LanguageSwitch";
import { Screen } from "@/components/Shell";
import { Button, Field, Form, Facts, Ltr, Section } from "@/components/ui";
import { api } from "@/lib/api";
import { useMe } from "@/lib/session";

export default function Page() {
  const t = useTranslations("settings");
  const fields = useTranslations("fields");
  const router = useRouter();
  const me = useMe();

  async function signOut() {
    await api.post("/auth/logout/");
    router.replace("/sign-in");
  }

  return (
    <Screen title={t("title")}>
      <Section title={t("password")}>
        <Form
          action={(values) =>
            api.post("/auth/password/change/", {
              current_password: values.current_password,
              new_password: values.new_password,
            })
          }
          submit={t("passwordSubmit")}
          done={t("passwordDone")}
          resetOnDone
        >
          <Field
            name="current_password"
            type="password"
            label={fields("currentPassword")}
            required
            autoComplete="current-password"
          />
          <Field
            name="new_password"
            type="password"
            label={fields("newPassword")}
            hint={fields("passwordHint")}
            required
            autoComplete="new-password"
          />
        </Form>
      </Section>
      <Section title={t("email")}>
        {me.email ? <Facts items={[[fields("email"), <Ltr key="email">{me.email}</Ltr>]]} /> : null}
        <p>{t("emailHint")}</p>
        <Form
          action={(values) =>
            api.post("/auth/email/change/", {
              password: values.password,
              new_email: values.new_email,
            })
          }
          submit={t("emailSubmit")}
          done={t("emailDone")}
          resetOnDone
        >
          <Field name="new_email" type="email" label={t("emailNew")} required autoComplete="email" />
          <Field
            name="password"
            type="password"
            label={fields("currentPassword")}
            required
            autoComplete="current-password"
          />
        </Form>
      </Section>
      <Section title={t("language")}>
        <div>
          <LanguageSwitch />
        </div>
      </Section>
      <Section>
        <div>
          <Button kind="secondary" onClick={signOut}>
            {t("signOut")}
          </Button>
        </div>
      </Section>
    </Screen>
  );
}
