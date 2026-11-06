import { ConfirmRequest } from "./ConfirmRequest";

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | undefined>>;
}) {
  const { token } = await searchParams;
  return <ConfirmRequest token={token} />;
}
