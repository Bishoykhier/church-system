"use client";

import { useParams, useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { Screen } from "@/components/Shell";
import { ButtonLink, ConfirmButton, Load, Section } from "@/components/ui";
import { api } from "@/lib/api";
import { canPublish, formatDay, localized } from "@/lib/format";
import { useMe } from "@/lib/session";
import { useApi } from "@/lib/use-api";
import type { Post } from "@/lib/types";
import styles from "../posts.module.css";

export default function Page() {
  const t = useTranslations("posts");
  const locale = useLocale();
  const router = useRouter();
  const me = useMe();
  const { id } = useParams<{ id: string }>();
  const state = useApi<Post>(`/content/posts/${id}/`);
  const title = state.data ? localized(state.data, locale).title : t("title");

  return (
    <Screen title={title} lead={state.data ? formatDay(state.data.created_at, locale) : undefined}>
      <Load state={state}>
        {(post) => (
          <>
            <Section>
              {post.has_photo ? (
                // The photo sits behind a sign-in check, which an image optimizer can't pass.
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  className={styles.photo}
                  src={`/api/content/posts/${post.id}/photo/`}
                  alt={post.photo_description}
                />
              ) : null}
              <p className={styles.body}>{localized(post, locale).body}</p>
            </Section>
            {canPublish(me) ? (
              <Section>
                <div className={styles.actions}>
                  <ButtonLink href={`/posts/${post.id}/edit`}>{t("edit")}</ButtonLink>
                  <ConfirmButton
                    label={t("withdraw")}
                    title={t("withdrawTitle")}
                    body={t("withdrawBody")}
                    confirm={t("withdrawConfirm")}
                    danger
                    action={async () => {
                      await api.post(`/content/posts/${post.id}/withdraw/`);
                      router.push("/posts");
                    }}
                  />
                </div>
              </Section>
            ) : null}
          </>
        )}
      </Load>
    </Screen>
  );
}
