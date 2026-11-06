"use client";

import { useParams } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { Screen } from "@/components/Shell";
import { Button, Empty, Field, Form, LinkRow, Load, Row, Rows, Section } from "@/components/ui";
import { api } from "@/lib/api";
import { displayName } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import type { FamilyDetail, Page as Paged, PersonRow } from "@/lib/types";

function AddMember({ familyId, onAdded }: { familyId: string; onAdded: () => void }) {
  const t = useTranslations("families");
  const common = useTranslations("common");
  const locale = useLocale();
  const [term, setTerm] = useState("");
  const results = useApi<Paged<PersonRow>>(
    term ? `/register/persons/?${new URLSearchParams({ q: term })}` : null,
  );

  return (
    <Section title={t("addMember")}>
      <Form action={async (values) => setTerm(values.q.trim())} submit={common("search")}>
        <Field name="q" type="search" label={t("addMemberSearch")} required minLength={2} />
      </Form>
      {term ? (
        <Load state={results}>
          {(found) => {
            const people = found.results.filter(
              (person) => person.family !== familyId && person.status === "active",
            );
            return people.length === 0 ? (
              <Empty>{t("noResults")}</Empty>
            ) : (
              <Rows>
                {people.map((person) => (
                  <Row key={person.id} title={displayName(person, locale)}>
                    <Button
                      kind="secondary"
                      onClick={async () => {
                        await api.patch(`/register/persons/${person.id}/`, { family: familyId });
                        onAdded();
                        results.reload();
                      }}
                    >
                      {t("addMemberButton")}
                    </Button>
                  </Row>
                ))}
              </Rows>
            );
          }}
        </Load>
      ) : null}
    </Section>
  );
}

export default function Page() {
  const t = useTranslations("families");
  const locale = useLocale();
  const { id } = useParams<{ id: string }>();
  const state = useApi<FamilyDetail>(`/register/families/${id}/`);

  return (
    <Screen title={state.data?.name || t("unnamed")}>
      <Load state={state}>
        {(family) => (
          <>
            <Section title={t("members")}>
              {family.members.length === 0 ? (
                <Empty>{t("noMembers")}</Empty>
              ) : (
                <Rows>
                  {family.members.map((person) => (
                    <LinkRow
                      key={person.id}
                      href={`/register/${person.id}`}
                      title={displayName(person, locale)}
                    />
                  ))}
                </Rows>
              )}
            </Section>
            <AddMember familyId={family.id} onAdded={state.reload} />
            <Section title={t("name")}>
              <Form
                key={family.id}
                action={async (values) => {
                  await api.patch(`/register/families/${family.id}/`, { name: values.name });
                  state.reload();
                }}
                submit={t("rename")}
                done={t("renameDone")}
              >
                <Field name="name" label={t("name")} required defaultValue={family.name} />
              </Form>
            </Section>
          </>
        )}
      </Load>
    </Screen>
  );
}
