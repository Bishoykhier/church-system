import { ResetPassword } from "./ResetPassword";

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | undefined>>;
}) {
  const { uid, token } = await searchParams;
  return <ResetPassword uid={uid} token={token} />;
}
