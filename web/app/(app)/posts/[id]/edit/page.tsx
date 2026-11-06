"use client";

import { useParams, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { PostForm } from "@/components/PostForm";
import { Screen } from "@/components/Shell";
import { ConfirmButton, Load, Refused, Section } from "@/components/ui";
import { api } from "@/lib/api";
import { canPublish } from "@/lib/format";
import { useMe } from "@/lib/session";
import { useApi } from "@/lib/use-api";
import type { Post } from "@/lib/types";

export default function Page() {
  const t = useTranslations("posts");
  const common = useTranslations("common");
  const router = useRouter();
  const me = useMe();
  const { id } = useParams<{ id: string }>();
  const state = useApi<Post>(canPublish(me) ? `/content/posts/${id}/` : null);

  if (!canPublish(me)) {
    return (
      <Screen title={t("edit")}>
        <Refused />
      </Screen>
    );
  }

  return (
    <Screen title={t("edit")}>
      <Load state={state}>
        {(post) => (
          <>
            <PostForm
              key={post.id}
              post={post}
              submit={common("save")}
              action={async (data) => {
                await api.patch(`/content/posts/${post.id}/`, data);
                router.push(`/posts/${post.id}`);
              }}
            />
            {post.has_photo ? (
              <Section>
                <div>
                  <ConfirmButton
                    label={t("photoRemove")}
                    title={t("photoRemoveTitle")}
                    body={t("photoRemoveBody")}
                    confirm={t("photoRemoveConfirm")}
                    danger
                    action={async () => {
                      await api.patch(`/content/posts/${post.id}/`, { remove_photo: true });
                      state.reload();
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
