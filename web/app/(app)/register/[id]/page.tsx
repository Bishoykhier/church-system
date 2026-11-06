"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { PersonFields } from "@/components/PersonFields";
import { Screen } from "@/components/Shell";
import {
  ConfirmButton,
  Empty,
  Facts,
  Field,
  Form,
  Load,
  Ltr,
  Notice,
  Row,
  Rows,
  Section,
  SelectField,
} from "@/components/ui";
import { api } from "@/lib/api";
import { displayName, formatDate } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import type { Person, Sacrament } from "@/lib/types";

const KINDS = ["baptism", "chrismation", "marriage"];

function Sacraments({ person }: { person: Person }) {
  const t = useTranslations("register");
  const kind = useTranslations("kind");
  const fields = useTranslations("fields");
  const locale = useLocale();
  const state = useApi<Sacrament[]>(`/register/sacraments/?person=${person.id}`);

  return (
    <Section title={t("sacraments")}>
      <Load state={state}>
        {(rows) =>
          rows.length === 0 ? (
            <Empty>{t("noSacraments")}</Empty>
          ) : (
            <Rows>
              {rows.map((row) => (
                <Row
                  key={row.id}
                  title={kind(row.kind)}
                  detail={
                    <>
                      <div>
                        {formatDate(row.date, locale)}، {row.place}
                      </div>
                      {row.spouse_display_name ? <div>{row.spouse_display_name}</div> : null}
                    </>
                  }
                />
              ))}
            </Rows>
          )
        }
      </Load>
      <h3>{t("sacramentAdd")}</h3>
      <Form
        action={async (values) => {
          await api.post("/register/sacraments/", {
            person: person.id,
            kind: values.kind,
            date: values.date,
            place: values.place,
            spouse_name: values.spouse_name,
          });
          state.reload();
        }}
        submit={t("sacramentSave")}
        done={t("sacramentDone")}
        resetOnDone
      >
        <SelectField
          name="kind"
          label={fields("kind")}
          options={KINDS.map((value) => ({ value, label: kind(value) }))}
        />
        <Field name="date" type="date" label={fields("date")} required />
        <Field name="place" label={fields("place")} required />
        <Field name="spouse_name" label={fields("spouseName")} hint={t("spouseHint")} />
      </Form>
    </Section>
  );
}

export default function Page() {
  const t = useTranslations("register");
  const fields = useTranslations("fields");
  const common = useTranslations("common");
  const status = useTranslations("status");
  const locale = useLocale();
  const { id } = useParams<{ id: string }>();
  const state = useApi<Person>(`/register/persons/${id}/`);
  const person = state.data;
  const name = person ? displayName(person, locale) : "";

  return (
    <Screen title={name || t("title")} lead={person && person.status !== "active" ? status(person.status) : undefined}>
      <Load state={state}>
        {(person) =>
          person.status !== "active" ? (
            <>
              <Notice>{t("inactive")}</Notice>
              <Facts
                items={[
                  [fields("nameAr"), person.name_ar],
                  [fields("nameEn"), person.name_en],
                  [fields("dateOfBirth"), formatDate(person.date_of_birth, locale)],
                  [fields("phone"), person.phone ? <Ltr>{person.phone}</Ltr> : ""],
                  [fields("address"), person.address],
                ]}
              />
              <Sacraments person={person} />
            </>
          ) : (
            <>
              <Section title={t("details")}>
                <Form
                  key={person.id}
                  action={async ({ email, ...values }) => {
                    await api.patch(`/register/persons/${person.id}/`, {
                      ...values,
                      ...(person.has_account ? {} : { email: email || null }),
                    });
                    state.reload();
                  }}
                  submit={common("save")}
                  done={t("savedDone")}
                >
                  <PersonFields defaults={person} />
                  {person.has_account ? (
                    <Facts
                      items={[
                        [fields("email"), person.email ? <Ltr key="email">{person.email}</Ltr> : ""],
                        [t("account"), common("yes")],
                      ]}
                    />
                  ) : (
                    <Field
                      name="email"
                      type="email"
                      label={fields("email")}
                      defaultValue={person.email ?? ""}
                    />
                  )}
                  {person.has_account ? <p>{t("emailLocked")}</p> : null}
                </Form>
              </Section>

              <Section title={t("family")}>
                {person.family ? (
                  <>
                    <Link href={`/families/${person.family}`}>{t("openFamily")}</Link>
                    <div>
                      <ConfirmButton
                        label={t("removeFamily")}
                        title={t("removeFamilyTitle", { name })}
                        body={t("removeFamilyBody")}
                        confirm={t("removeFamilyConfirm")}
                        action={async () => {
                          await api.patch(`/register/persons/${person.id}/`, { family: null });
                          state.reload();
                        }}
                      />
                    </div>
                  </>
                ) : (
                  <p>{t("noFamily")}</p>
                )}
              </Section>

              <Sacraments person={person} />

              <Section title={t("endings")}>
                <Rows>
                  <Row title={t("leave")}>
                    <ConfirmButton
                      label={t("leave")}
                      title={t("leaveTitle", { name })}
                      body={t("leaveBody")}
                      confirm={t("leaveConfirm")}
                      danger
                      action={async () => {
                        await api.post(`/register/persons/${person.id}/leave/`);
                        state.reload();
                      }}
                    />
                  </Row>
                  <Row title={t("deceased")}>
                    <ConfirmButton
                      label={t("deceased")}
                      title={t("deceasedTitle", { name })}
                      body={t("deceasedBody")}
                      confirm={t("deceasedConfirm")}
                      danger
                      action={async () => {
                        await api.post(`/register/persons/${person.id}/deceased/`);
                        state.reload();
                      }}
                    />
                  </Row>
                </Rows>
              </Section>
            </>
          )
        }
      </Load>
    </Screen>
  );
}
