"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { Screen } from "@/components/Shell";
import { ButtonLink, Empty, Field, Form, LinkRow, Load, Pager, Rows, Section } from "@/components/ui";
import { displayName } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import type { Page as Paged, PersonRow } from "@/lib/types";

export default function Page() {
  const t = useTranslations("register");
  const common = useTranslations("common");
  const status = useTranslations("status");
  const locale = useLocale();
  const [term, setTerm] = useState("");
  const [page, setPage] = useState(1);
  const params = new URLSearchParams({ page: String(page) });
  if (term) params.set("q", term);
  const state = useApi<Paged<PersonRow>>(`/register/persons/?${params}`);

  return (
    <Screen title={t("title")} wide>
      <Section>
        <Form
          action={async (values) => {
            setPage(1);
            setTerm(values.q.trim());
          }}
          submit={common("search")}
        >
          <Field name="q" type="search" label={t("search")} hint={t("searchHint")} />
        </Form>
        <div>
          <ButtonLink href="/register/new">{t("add")}</ButtonLink>
        </div>
      </Section>
      <Section>
        <Load state={state}>
          {(result) =>
            result.results.length === 0 ? (
              <Empty>{t("empty")}</Empty>
            ) : (
              <>
                <p role="status">{t("results", { count: result.count })}</p>
                <Rows>
                  {result.results.map((person) => (
                    <LinkRow
                      key={person.id}
                      href={`/register/${person.id}`}
                      title={displayName(person, locale)}
                      detail={person.status === "active" ? undefined : status(person.status)}
                    />
                  ))}
                </Rows>
                <Pager page={page} hasNext={Boolean(result.next)} onChange={setPage} />
              </>
            )
          }
        </Load>
      </Section>
    </Screen>
  );
}
