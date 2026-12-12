import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { adminMe, adminUpdate } from "../../api/admin";
import { errMsg } from "../../api/client";
import { PageHeader } from "../../components/layout/PageHeader";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Input";
import { toast } from "../../store/toastStore";
import { useAuth } from "../../store/authStore";
import { PasswordCard } from "../settings/SettingsPage";
import { useNavigate } from "react-router-dom";

export default function AdminSettingsPage() {
  const nav = useNavigate();
  const me = useQuery({ queryKey: ["admin-me"], queryFn: adminMe });
  const qc = useQueryClient();
  const logout = useAuth((s) => s.logout);
  const [f, setF] = useState({ first_name: "", last_name: "", phone: "" });
  useEffect(() => { if (me.data) setF({ first_name: me.data.first_name, last_name: me.data.last_name, phone: me.data.phone ?? "" }); }, [me.data]);
  const save = useMutation({ mutationFn: () => adminUpdate(f), onSuccess: () => { qc.invalidateQueries({ queryKey: ["admin-me"] }); qc.invalidateQueries({ queryKey: ["me"] }); toast.ok("Profile updated"); }, onError: (e) => toast.err(errMsg(e)) });
  return (
    <>
      <PageHeader title="Settings" crumbs={[{ label: "Dashboard", to: "/admin" }, { label: "Settings" }]} />
      <div className="card grid gap-4 p-4 lg:grid-cols-[300px_1fr]">
        <aside className="rounded-2xl bg-gradient-to-b from-brand-soft to-white p-4"><p className="text-lg font-semibold">{me.data?.first_name} {me.data?.last_name}</p><p className="text-xs text-ink-faint">Super Admin</p><p className="mt-3 text-xs text-ink-faint">{me.data?.email}</p>
          <Button variant="outline" className="mt-4 w-full" onClick={() => { logout(); nav("/admin/login", { replace: true }); }}>Sign Out</Button></aside>
        <div className="space-y-4">
          <section className="panel space-y-3"><h2 className="font-semibold">Personal details</h2><div className="grid gap-3 sm:grid-cols-2"><Input label="First name" value={f.first_name} onChange={(e) => setF({ ...f, first_name: e.target.value })} /><Input label="Last name" value={f.last_name} onChange={(e) => setF({ ...f, last_name: e.target.value })} /><Input label="Email address" value={me.data?.email ?? ""} disabled /><Input label="Phone Number" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} /></div><Button loading={save.isPending} onClick={() => save.mutate()}>Save</Button></section>
          <section className="panel space-y-3"><h2 className="font-semibold">Security</h2><PasswordCard /></section>
        </div>
      </div>
    </>
  );
}
