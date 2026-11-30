import { redirect } from "next/navigation";

export default async function LegacyFinancialPage({
  searchParams,
}: {
  searchParams: Promise<{ report?: string }>;
}) {
  const { report } = await searchParams;
  if (report === "creditors") redirect("/payables");
  if (report === "profit_loss") redirect("/profit-loss");
  redirect("/balance-sheet");
}
