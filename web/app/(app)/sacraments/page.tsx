"use client";

import { useLocale, useTranslations } from "next-intl";
import { useRef, useState } from "react";
import { Screen } from "@/components/Shell";
import { Button, Empty, Field, Form, Load, Row, Rows, Section, SelectField } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import type { ChangeRequest, MySacrament } from "@/lib/types";

const KINDS = ["baptism", "chrismation", "marriage"];

export default function Page() {
  const t = useTranslations("sacraments");
  const kind = useTranslations("kind");
  const status = useTranslations("status");
  const fields = useTranslations("fields");
  const locale = useLocale();
  const records = useApi<MySacrament[]>("/register/me/sacraments/");
  const requests = useApi<ChangeRequest[]>("/register/me/change-requests/");
  const [editing, setEditing] = useState<MySacrament | "new" | null>(null);
  const formArea = useRef<HTMLDivElement>(null);
  const record = editing && editing !== "new" ? editing : null;

  function open(target: MySacrament | "new") {
    setEditing(target);
    window.setTimeout(() => formArea.current?.scrollIntoView({ block: "start" }), 0);
  }

  return (
    <Screen title={t("title")}>
      <Section>
        <Load state={records}>
          {(rows) =>
            rows.length === 0 ? (
              <Empty>{t("empty")}</Empty>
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
                        {row.spouse_name ? (
                          <div>
                            {t("spouse")}: {row.spouse_name}
                          </div>
                        ) : null}
                      </>
                    }
                  >
                    <Button kind="secondary" onClick={() => open(row)}>
                      {t("fix")}
                    </Button>
                  </Row>
                ))}
              </Rows>
            )
          }
        </Load>
        <div>
          <Button kind="secondary" onClick={() => open("new")}>
            {t("add")}
          </Button>
        </div>
      </Section>

      {editing ? (
        <div ref={formArea}>
          <Section title={t("requestTitle")}>
            <p>{t("requestLead")}</p>
            <Form
              key={record?.id ?? "new"}
              action={async (values) => {
                await api.post("/register/me/change-requests/", {
                  sacrament: record?.id ?? null,
                  kind: record?.kind ?? values.kind,
                  date: values.date,
                  place: values.place,
                  spouse_name: values.spouse_name ?? "",
                });
                requests.reload();
              }}
              submit={t("requestSubmit")}
              done={t("requestDone")}
            >
              {record ? (
                <p>
                  <strong>{kind(record.kind)}</strong>
                </p>
              ) : (
                <SelectField
                  name="kind"
                  label={fields("kind")}
                  options={KINDS.map((value) => ({ value, label: kind(value) }))}
                />
              )}
              <Field
                name="date"
                type="date"
                label={fields("date")}
                required
                defaultValue={record?.date}
              />
              <Field name="place" label={fields("place")} required defaultValue={record?.place} />
              {!record || record.kind === "marriage" ? (
                <Field
                  name="spouse_name"
                  label={fields("spouseName")}
                  defaultValue={record?.spouse_name}
                />
              ) : null}
            </Form>
          </Section>
        </div>
      ) : null}

      <Section title={t("requests")}>
        <Load state={requests}>
          {(rows) =>
            rows.length === 0 ? (
              <Empty>{t("requestsEmpty")}</Empty>
            ) : (
              <Rows>
                {rows.map((row) => (
                  <Row
                    key={row.id}
                    title={kind(row.proposed.kind)}
                    detail={
                      <>
                        <div>
                          {formatDate(row.proposed.date, locale)}، {row.proposed.place}
                        </div>
                        <div>{status(row.status)}</div>
                      </>
                    }
                  />
                ))}
              </Rows>
            )
          }
        </Load>
      </Section>
    </Screen>
  );
}
