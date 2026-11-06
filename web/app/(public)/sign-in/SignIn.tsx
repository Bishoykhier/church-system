"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { PublicScreen } from "@/components/Shell";
import { Button, Field, Form, Notice, Section } from "@/components/ui";
import { api } from "@/lib/api";

type LoginReply = { code_required?: boolean; challenge?: string };

export function SignIn({ expired }: { expired: boolean }) {
  const t = useTranslations("signIn");
  const fields = useTranslations("fields");
  const router = useRouter();
  const [challenge, setChallenge] = useState<string | null>(null);

  async function signIn(values: Record<string, string>) {
    const reply = await api.post<LoginReply>("/auth/login/", {
      identifier: values.identifier,
      password: values.password,
      client: "web",
    });
    if (reply.code_required && reply.challenge) setChallenge(reply.challenge);
    else router.replace("/");
  }

  async function verify(values: Record<string, string>) {
    await api.post("/auth/login/verify/", { challenge, code: values.code });
    router.replace("/");
  }

  if (challenge) {
    return (
      <PublicScreen title={t("codeTitle")}>
        <Section>
          <Form action={verify} submit={t("verify")}>
            <Field
              name="code"
              label={t("code")}
              hint={t("codeHint")}
              required
              inputMode="numeric"
              pattern="[0-9]{6}"
              maxLength={6}
              autoComplete="one-time-code"
              dir="ltr"
              autoFocus
            />
          </Form>
          <div>
            <Button kind="secondary" onClick={() => setChallenge(null)}>
              {t("restart")}
            </Button>
          </div>
        </Section>
      </PublicScreen>
    );
  }

  return (
    <PublicScreen title={t("title")}>
      <Section>
        {expired ? <Notice>{t("expired")}</Notice> : null}
        <Form action={signIn} submit={t("submit")}>
          <Field
            name="identifier"
            type="email"
            label={t("identifier")}
            required
            autoComplete="username"
          />
          <Field
            name="password"
            type="password"
            label={fields("password")}
            required
            autoComplete="current-password"
          />
        </Form>
        <Link href="/forgot-password">{t("forgot")}</Link>
      </Section>
    </PublicScreen>
  );
}
