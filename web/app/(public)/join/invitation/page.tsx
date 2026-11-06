import { AcceptInvitation } from "./AcceptInvitation";

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | undefined>>;
}) {
  const { token } = await searchParams;
  return <AcceptInvitation token={token} />;
}
