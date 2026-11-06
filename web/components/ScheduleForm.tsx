"use client";

import { useTranslations } from "next-intl";
import { Checkbox, Field, Form, SelectField } from "./ui";
import type { ScheduleEntry } from "@/lib/types";

export const SCHEDULE_KINDS = ["liturgy", "class", "event"];

export function scheduleBody(values: Record<string, string>) {
  return {
    kind: values.kind,
    title_ar: values.title_ar,
    title_en: values.title_en,
    date: values.date,
    start_time: values.start_time,
    end_time: values.end_time || null,
    place: values.place,
    repeats_weekly: values.repeats_weekly === "on",
    last_date: values.last_date || null,
  };
}

export function ScheduleForm({
  entry,
  submit,
  action,
}: {
  entry?: ScheduleEntry;
  submit: string;
  action: (values: Record<string, string>) => Promise<unknown>;
}) {
  const t = useTranslations("schedule");
  const kinds = useTranslations("scheduleKind");
  return (
    <Form action={action} submit={submit}>
      <SelectField
        name="kind"
        label={t("kind")}
        defaultValue={entry?.kind ?? "liturgy"}
        options={SCHEDULE_KINDS.map((value) => ({ value, label: kinds(value) }))}
      />
      <Field name="title_ar" label={t("titleAr")} required defaultValue={entry?.title_ar} />
      <Field name="title_en" label={t("titleEn")} defaultValue={entry?.title_en} />
      <Field name="date" type="date" label={t("date")} required defaultValue={entry?.date} />
      <Field
        name="start_time"
        type="time"
        label={t("start")}
        hint={t("timeHint")}
        required
        defaultValue={entry?.start_time?.slice(0, 5)}
      />
      <Field
        name="end_time"
        type="time"
        label={t("end")}
        defaultValue={entry?.end_time?.slice(0, 5)}
      />
      <Field name="place" label={t("place")} defaultValue={entry?.place} />
      <Checkbox
        name="repeats_weekly"
        label={t("repeats")}
        defaultChecked={entry?.repeats_weekly}
      />
      <Field
        name="last_date"
        type="date"
        label={t("lastDate")}
        hint={t("lastDateHint")}
        defaultValue={entry?.last_date ?? undefined}
      />
    </Form>
  );
}
