"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "../../../context/AuthContext";
import { ApiError } from "../../../services/apiClient";
import { loginUser } from "../../../services/authService";
import { emailError } from "../../../lib/validate";

/**
 * Hosts log in here, not on the public log in page. Only an account with the
 * ADMIN role gets through; an attendee account is turned away with a clear message.
 */
export default function AdminLoginPage() {
  const router = useRouter();
  const { user, login, logout } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState({ email: "", password: "", form: "" });
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    const found = { email: emailError(email), password: password ? "" : "Enter your password.", form: "" };
    setErrors(found);
    if (found.email || found.password) return;

    setBusy(true);
    try {
      const result = await loginUser(email.trim(), password);
      if (result.user.role !== "ADMIN") {
        setErrors({ ...found, form: "This account is not a host account. Attendees log in from the main site." });
        setBusy(false);
        return;
      }
      login(result.user, result.token);
      router.replace("/admin");
    } catch (e) {
      const wrongLogin = e instanceof ApiError && e.status === 401;
      setErrors({
        ...found,
        form: wrongLogin
          ? "That email and password do not match a host account."
          : e instanceof Error
            ? e.message
            : "You could not be logged in. Please try again.",
      });
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-dvh flex-col bg-night text-night-ink">
      <header className="wrap flex h-16 items-center justify-between">
        <Link href="/" className="font-display text-xl font-semibold tracking-tight text-white">
          Event<span className="text-accent">AI</span> <span className="text-[15px] font-medium text-night-ink-2">Host console</span>
        </Link>
        <Link href="/" className="text-[15px] font-medium text-night-ink-2 hover:text-white">
          Back to the site
        </Link>
      </header>

      <main className="wrap flex flex-1 items-start justify-center py-12 sm:py-20">
        <div className="w-full max-w-[440px] rounded-card bg-surface p-8 text-ink sm:p-10">
          <h1 className="text-3xl">Host log in</h1>
          <p className="mt-3 text-ink-2">For people who create events and manage attendees.</p>

          {user && user.role !== "ADMIN" && (
            <p className="mt-6 rounded-panel bg-warn-soft p-4 text-[15px] text-warn">
              You are logged in as {user.name}, an attendee account. Log in below with a host account, or{" "}
              <button type="button" onClick={logout} className="font-semibold underline">log out</button>.
            </p>
          )}
          {user?.role === "ADMIN" && (
            <p className="mt-6 rounded-panel bg-ok-soft p-4 text-[15px] text-ok">
              You are already logged in as {user.name}.{" "}
              <Link href="/admin" className="font-semibold underline">Open the console</Link>
            </p>
          )}

          <form onSubmit={handleSubmit} noValidate className="mt-8">
            <label htmlFor="host-email" className="label">Email</label>
            <input
              id="host-email"
              type="email"
              autoComplete="username"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              aria-invalid={Boolean(errors.email)}
              aria-describedby="host-email-error"
              className="field"
            />
            <p id="host-email-error" className="field-error">{errors.email}</p>

            <label htmlFor="host-password" className="label mt-2">Password</label>
            <input
              id="host-password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              aria-invalid={Boolean(errors.password)}
              aria-describedby="host-password-error"
              className="field"
            />
            <p id="host-password-error" className="field-error">{errors.password}</p>

            <button type="submit" disabled={busy} className="btn btn-primary btn-block mt-2">
              {busy ? "Logging in…" : "Log in as host"}
            </button>
            <p className="field-error" role="alert">{errors.form}</p>
          </form>

          <p className="mt-6 border-t border-line pt-4 text-sm text-ink-3">
            Host accounts are created by an existing host. Until the API is connected, any email containing
            &ldquo;admin&rdquo; is treated as a host.
          </p>
        </div>
      </main>
    </div>
  );
}
