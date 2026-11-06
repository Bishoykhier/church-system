import { ConfirmEmail } from "./ConfirmEmail";

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | undefined>>;
}) {
  const { token } = await searchParams;
  return <ConfirmEmail token={token} />;
}
