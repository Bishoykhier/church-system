"use client";

import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Screen } from "@/components/Shell";
import { Empty, Field, Form, LinkRow, Load, Pager, Rows, Section } from "@/components/ui";
import { api } from "@/lib/api";
import { useApi } from "@/lib/use-api";
import type { Family, Page as Paged } from "@/lib/types";

export default function Page() {
  const t = useTranslations("families");
  const common = useTranslations("common");
  const router = useRouter();
  const [term, setTerm] = useState("");
  const [page, setPage] = useState(1);
  const params = new URLSearchParams({ page: String(page) });
  if (term) params.set("q", term);
  const state = useApi<Paged<Family>>(`/register/families/?${params}`);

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
          <Field name="q" type="search" label={t("search")} />
        </Form>
      </Section>
      <Section>
        <Load state={state}>
          {(result) =>
            result.results.length === 0 ? (
              <Empty>{t("empty")}</Empty>
            ) : (
              <>
                <Rows>
                  {result.results.map((family) => (
                    <LinkRow
                      key={family.id}
                      href={`/families/${family.id}`}
                      title={family.name || t("unnamed")}
                    />
                  ))}
                </Rows>
                <Pager page={page} hasNext={Boolean(result.next)} onChange={setPage} />
              </>
            )
          }
        </Load>
      </Section>
      <Section title={t("add")}>
        <Form
          action={async (values) => {
            const family = await api.post<Family>("/register/families/", { name: values.name });
            router.push(`/families/${family.id}`);
          }}
          submit={t("add")}
        >
          <Field name="name" label={t("name")} required />
        </Form>
      </Section>
    </Screen>
  );
}
