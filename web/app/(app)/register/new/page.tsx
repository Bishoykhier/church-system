"use client";

import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { PersonFields } from "@/components/PersonFields";
import { Screen } from "@/components/Shell";
import { Field, Form, Refused } from "@/components/ui";
import { api } from "@/lib/api";
import { canSee, useMe } from "@/lib/session";
import type { Person } from "@/lib/types";

export default function Page() {
  const t = useTranslations("register");
  const common = useTranslations("common");
  const fields = useTranslations("fields");
  const router = useRouter();
  const me = useMe();

  if (!canSee(me, "register")) {
    return (
      <Screen title={t("add")}>
        <Refused />
      </Screen>
    );
  }

  return (
    <Screen title={t("add")}>
      <Form
        action={async ({ email, ...values }) => {
          const person = await api.post<Person>("/register/persons/", {
            ...values,
            email: email || null,
          });
          router.push(`/register/${person.id}`);
        }}
        submit={common("save")}
      >
        <PersonFields />
        <Field name="email" type="email" label={fields("email")} />
      </Form>
    </Screen>
  );
}
