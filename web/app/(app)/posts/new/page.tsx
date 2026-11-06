"use client";

import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { PostForm } from "@/components/PostForm";
import { Screen } from "@/components/Shell";
import { Refused } from "@/components/ui";
import { api } from "@/lib/api";
import { canPublish } from "@/lib/format";
import { useMe } from "@/lib/session";
import type { Post } from "@/lib/types";

export default function Page() {
  const t = useTranslations("posts");
  const router = useRouter();
  const me = useMe();
  return (
    <Screen title={t("new")}>
      {canPublish(me) ? (
        <PostForm
          submit={t("publish")}
          action={async (data) => {
            const post = await api.post<Post>("/content/posts/", data);
            router.push(`/posts/${post.id}`);
          }}
        />
      ) : (
        <Refused />
      )}
    </Screen>
  );
}
