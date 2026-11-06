"use client";

import { useTranslations } from "next-intl";
import { Checkbox, Field, Form } from "./ui";
import type { Post } from "@/lib/types";

const TEXT_FIELDS = ["title_ar", "body_ar", "title_en", "body_en"];

/** Builds the upload, leaving out the photo fields when no new photo was chosen. */
export function postFormData(values: Record<string, unknown>, existing?: Post) {
  const data = new FormData();
  for (const name of TEXT_FIELDS) data.set(name, String(values[name] ?? ""));
  const photo = values.photo as File | undefined;
  const description = String(values.photo_description ?? "");
  if (photo && photo.size > 0) {
    data.set("photo", photo);
    data.set("photo_description", description);
    data.set("photo_consent_confirmed", values.photo_consent_confirmed ? "true" : "false");
  } else if (existing?.has_photo) {
    data.set("photo_description", description);
  }
  return data;
}

export function PostForm({
  post,
  submit,
  action,
}: {
  post?: Post;
  submit: string;
  action: (data: FormData) => Promise<unknown>;
}) {
  const t = useTranslations("posts");
  return (
    <Form
      action={(values) => action(postFormData(values as Record<string, unknown>, post))}
      submit={submit}
    >
      <Field name="title_ar" label={t("titleAr")} required defaultValue={post?.title_ar} />
      <Field name="body_ar" long label={t("bodyAr")} required defaultValue={post?.body_ar} />
      <Field name="title_en" label={t("titleEn")} hint={t("englishHint")} defaultValue={post?.title_en} />
      <Field name="body_en" long label={t("bodyEn")} defaultValue={post?.body_en} />
      <Field
        name="photo"
        type="file"
        accept="image/jpeg,image/png,image/webp"
        label={post?.has_photo ? t("photoReplace") : t("photo")}
        hint={t("photoHint")}
      />
      <Field
        name="photo_description"
        label={t("photoDescription")}
        hint={t("photoDescriptionHint")}
        defaultValue={post?.photo_description}
      />
      <Checkbox name="photo_consent_confirmed" label={t("photoConsent")} />
    </Form>
  );
}
