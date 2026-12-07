"use client";

import { useState } from "react";
import { Search } from "lucide-react";
import { useAuth } from "../../../../context/AuthContext";
import { createUser, getAllUsers, updateUser } from "../../../../services/authService";
import { emailError, newPasswordError } from "../../../../lib/validate";
import { useLoad } from "../../../../lib/useLoad";
import { User, UserRole } from "../../../../types";

const roleLabel = (role: UserRole) => (role === "ADMIN" ? "Host" : "Attendee");
const EMPTY_FORM = { name: "", email: "", password: "", role: "USER" as UserRole };
const NO_ERRORS = { name: "", email: "", password: "", form: "" };

export default function AdminUsersPage() {
  const { user: me } = useAuth();
  const { data, loading, error, reload } = useLoad("admin-users", getAllUsers);
  const [search, setSearch] = useState("");
  const [role, setRole] = useState<"ALL" | UserRole>("ALL");
  const [status, setStatus] = useState<"ALL" | "ACTIVE" | "SUSPENDED">("ALL");
  const [formOpen, setFormOpen] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [errors, setErrors] = useState(NO_ERRORS);
  const [saving, setSaving] = useState(false);
  const [rowError, setRowError] = useState<{ id: string; message: string } | null>(null);

  const accounts = data ?? [];
  const query = search.trim().toLowerCase();
  const filtered = accounts.filter(
    (account) =>
      (query === "" || account.name.toLowerCase().includes(query) || account.email.toLowerCase().includes(query)) &&
      (role === "ALL" || account.role === role) &&
      (status === "ALL" || (status === "ACTIVE") === (account.isActive !== false))
  );

  const closeForm = () => {
    setForm(EMPTY_FORM);
    setErrors(NO_ERRORS);
    setFormOpen(false);
  };

  const handleAdd = async (event: React.FormEvent) => {
    event.preventDefault();
    const found = {
      name: form.name.trim() ? "" : "Enter the person's name.",
      email: emailError(form.email),
      password: newPasswordError(form.password),
      form: "",
    };
    setErrors(found);
    if (found.name || found.email || found.password) return;

    setSaving(true);
    try {
      await createUser(form.name.trim(), form.email.trim(), form.password, form.role);
      closeForm();
      reload();
    } catch (e) {
      setErrors({ ...found, form: e instanceof Error ? e.message : "The account could not be created. Please try again." });
    } finally {
      setSaving(false);
    }
  };

  const change = async (account: User, changes: { role?: UserRole; isActive?: boolean }) => {
    setRowError(null);
    try {
      await updateUser(account.id, changes);
      reload();
    } catch (e) {
      setRowError({ id: account.id, message: e instanceof Error ? e.message : "The change could not be saved." });
    }
  };

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl">Users</h1>
          <p className="num mt-1 text-ink-2">
            {loading
              ? "Loading accounts"
              : `${accounts.length} accounts, of which ${accounts.filter((a) => a.role === "ADMIN").length} can host, ${
                  accounts.filter((a) => a.isActive === false).length
                } suspended`}
          </p>
        </div>
        {!formOpen && (
          <button type="button" onClick={() => setFormOpen(true)} className="btn btn-primary btn-sm">Add user</button>
        )}
      </div>

      {formOpen && (
        <form onSubmit={handleAdd} noValidate className="card mt-6 p-6">
          <h2 className="text-xl font-medium">New user</h2>
          <div className="mt-5 grid gap-x-5 sm:grid-cols-2">
            <div>
              <label htmlFor="user-name" className="label">Full name</label>
              <input id="user-name" autoComplete="off" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} aria-invalid={Boolean(errors.name)} className="field" />
              <p className="field-error">{errors.name}</p>
            </div>
            <div>
              <label htmlFor="user-email" className="label">Email</label>
              <input id="user-email" type="email" autoComplete="off" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} aria-invalid={Boolean(errors.email)} className="field" />
              <p className="field-error">{errors.email}</p>
            </div>
            <div>
              <label htmlFor="user-password" className="label">First password</label>
              <input id="user-password" type="password" autoComplete="new-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} aria-invalid={Boolean(errors.password)} className="field" />
              <p className="field-error">{errors.password}</p>
            </div>
            <div>
              <label htmlFor="user-role" className="label">Role</label>
              <select id="user-role" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as UserRole })} className="field">
                <option value="USER">Attendee</option>
                <option value="ADMIN">Host</option>
              </select>
              <p className="field-error" />
            </div>
          </div>
          <p className="field-error" role="alert">{errors.form}</p>
          <div className="mt-2 flex gap-2">
            <button type="submit" disabled={saving} className="btn btn-primary">{saving ? "Adding…" : "Add user"}</button>
            <button type="button" onClick={closeForm} disabled={saving} className="btn btn-secondary">Discard</button>
          </div>
        </form>
      )}

      <div className="mt-6 grid gap-4 sm:grid-cols-[1.6fr_1fr_1fr]">
        <div>
          <label htmlFor="user-search" className="label">Search</label>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-3" aria-hidden />
            <input id="user-search" type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Name or email" className="field pl-10" />
          </div>
        </div>
        <div>
          <label htmlFor="user-role-filter" className="label">Role</label>
          <select id="user-role-filter" value={role} onChange={(e) => setRole(e.target.value as typeof role)} className="field">
            <option value="ALL">All roles</option>
            <option value="USER">Attendees</option>
            <option value="ADMIN">Hosts</option>
          </select>
        </div>
        <div>
          <label htmlFor="user-status-filter" className="label">Status</label>
          <select id="user-status-filter" value={status} onChange={(e) => setStatus(e.target.value as typeof status)} className="field">
            <option value="ALL">Any status</option>
            <option value="ACTIVE">Active</option>
            <option value="SUSPENDED">Suspended</option>
          </select>
        </div>
      </div>

      {error && (
        <div className="card mt-6 p-6" role="alert">
          <p className="font-medium">Users could not be loaded</p>
          <p className="mt-1 text-ink-2">{error}</p>
          <button type="button" onClick={reload} className="btn btn-secondary btn-sm mt-4">Try again</button>
        </div>
      )}

      <div className="card mt-6 overflow-x-auto">
        <table className="tbl">
          <thead>
            <tr>
              <th>Name</th>
              <th>Email</th>
              <th>Role</th>
              <th>Status</th>
              <th className="text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            {loading && (
              <tr><td colSpan={5}><div className="skeleton h-6 w-full" aria-hidden /></td></tr>
            )}
            {filtered.map((account) => {
              const active = account.isActive !== false;
              const isMe = account.id === me?.id;
              return (
                <tr key={account.id}>
                  <td className="font-medium">
                    {account.name}
                    {isMe && <span className="ml-2 text-sm font-normal text-ink-3">you</span>}
                  </td>
                  <td className="text-ink-2">{account.email}</td>
                  <td>{roleLabel(account.role)}</td>
                  <td>
                    <span className={`badge ${active ? "badge-ok" : "badge-warn"}`}>{active ? "Active" : "Suspended"}</span>
                  </td>
                  <td>
                    {/* A host cannot suspend or demote their own account, so those buttons are left out. */}
                    {!isMe && (
                      <div className="flex justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => change(account, { role: account.role === "ADMIN" ? "USER" : "ADMIN" })}
                          className="btn btn-secondary btn-sm"
                        >
                          {account.role === "ADMIN" ? "Make attendee" : "Make host"}
                        </button>
                        <button type="button" onClick={() => change(account, { isActive: !active })} className="btn btn-secondary btn-sm">
                          {active ? "Suspend" : "Reactivate"}
                        </button>
                      </div>
                    )}
                    {rowError?.id === account.id && <p className="mt-1 text-right text-sm text-danger" role="alert">{rowError.message}</p>}
                  </td>
                </tr>
              );
            })}
            {!loading && !error && filtered.length === 0 && (
              <tr>
                <td colSpan={5} className="py-10 text-center text-ink-2">No users match. Change the search or filters.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
