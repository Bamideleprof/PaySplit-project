import { useState } from "react";
import { PageHeader } from "../../components/layout/PageHeader";
import { Button } from "../../components/ui/Button";
import { BeneficiariesTab } from "../beneficiaries/BeneficiariesTab";
import { WalletsTab } from "./WalletsTab";

export default function DestinationsPage() {
  const [tab, setTab] = useState<"wallets" | "beneficiary">("wallets");
  const [walletOpen, setWalletOpen] = useState(false);
  const [beneOpen, setBeneOpen] = useState(false);
  return (
    <>
      <PageHeader title="Destinations" crumbs={[{ label: "Dashboard", to: "/dashboard" }, { label: "Destinations" }]}
        action={tab === "wallets" ? <Button onClick={() => setWalletOpen(true)}>+ Create Wallet</Button> : <Button onClick={() => setBeneOpen(true)}>+ Add beneficiary</Button>} />
      <div className="card p-3">
        <div className="mb-3 inline-flex rounded-lg bg-slate-100 p-1 text-sm" role="tablist">
          {([["wallets", "Wallets"], ["beneficiary", "Beneficiary"]] as const).map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={`rounded-md px-4 py-1.5 ${tab === k ? "bg-white shadow" : ""}`}>{l}</button>)}
        </div>
        {tab === "wallets" ? <WalletsTab createOpen={walletOpen} setCreateOpen={setWalletOpen} /> : <BeneficiariesTab addOpen={beneOpen} setAddOpen={setBeneOpen} />}
      </div>
    </>
  );
}
