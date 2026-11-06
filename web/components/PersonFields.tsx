"use client";

import { useTranslations } from "next-intl";
import { Field, SelectField } from "./ui";

type Defaults = {
  name_ar?: string;
  name_en?: string;
  date_of_birth?: string | null;
  gender?: string;
  phone?: string;
  address?: string;
};

export function PersonFields({ defaults = {} }: { defaults?: Defaults }) {
  const t = useTranslations("fields");
  return (
    <>
      <Field
        name="name_ar"
        label={t("nameAr")}
        hint={t("nameHint")}
        defaultValue={defaults.name_ar}
        autoComplete="name"
      />
      <Field name="name_en" label={t("nameEn")} defaultValue={defaults.name_en} />
      <Field
        name="date_of_birth"
        type="date"
        label={t("dateOfBirth")}
        required
        defaultValue={defaults.date_of_birth ?? undefined}
        autoComplete="bday"
      />
      <SelectField
        name="gender"
        label={t("gender")}
        defaultValue={defaults.gender ?? ""}
        options={[
          { value: "", label: t("genderNone") },
          { value: "male", label: t("male") },
          { value: "female", label: t("female") },
        ]}
      />
      <Field
        name="phone"
        type="tel"
        label={t("phone")}
        defaultValue={defaults.phone}
        autoComplete="tel"
      />
      <Field
        name="address"
        long
        label={t("address")}
        defaultValue={defaults.address}
        autoComplete="street-address"
      />
    </>
  );
}
