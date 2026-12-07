"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useAuth } from "../../../context/AuthContext";
import { loginUser } from "../../../services/authService";
import { ApiError } from "../../../services/apiClient";
import { emailError, safeNext } from "../../../lib/validate";

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const next = searchParams.get("next");
  const { login } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState({ email: "", password: "", form: "" });
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    const found = {
      email: emailError(email),
      password: password ? "" : "Enter your password.",
      form: "",
    };
    setErrors(found);
    if (found.email || found.password) return;

    setBusy(true);
    try {
      const { user, token } = await loginUser(email.trim(), password);
      login(user, token);
      router.replace(safeNext(next, "/events"));
    } catch (e) {
      const wrongLogin = e instanceof ApiError && e.status === 401;
      setErrors({
        email: "",
        password: "",
        form: wrongLogin
          ? "That email and password do not match an account. Check both and try again."
          : e instanceof Error
            ? e.message
            : "You could not be logged in. Please try again.",
      });
      setBusy(false);
    }
  };

  const signupHref = next ? `/register?next=${encodeURIComponent(next)}` : "/register";

  return (
    <>
      <h1 className="text-3xl sm:text-4xl">Log in</h1>
      <p className="mt-3 text-ink-2">
        {next?.startsWith("/events/") ? "Log in to finish registering for the event." : "See your registrations and register for new events."}
      </p>

      <form onSubmit={handleSubmit} noValidate className="mt-8">
        <label htmlFor="login-email" className="label">Email</label>
        <input
          id="login-email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          aria-invalid={Boolean(errors.email)}
          aria-describedby="login-email-error"
          className="field"
        />
        <p id="login-email-error" className="field-error">{errors.email}</p>

        <label htmlFor="login-password" className="label mt-2">Password</label>
        <input
          id="login-password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          aria-invalid={Boolean(errors.password)}
          aria-describedby="login-password-error"
          className="field"
        />
        <p id="login-password-error" className="field-error">{errors.password}</p>

        <button type="submit" disabled={busy} className="btn btn-primary btn-block mt-2">
          {busy ? "Logging in…" : "Log in"}
        </button>
        <p className="field-error" role="alert">{errors.form}</p>
      </form>

      <p className="mt-4 text-[15px] text-ink-2">
        New here? <Link href={signupHref} className="link">Create an account</Link>
      </p>
      <p className="mt-8 border-t border-line pt-4 text-sm text-ink-3">
        Hosting an event? <Link href="/admin/login" className="link">Use the host log in</Link>
      </p>
    </>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="skeleton h-96 w-full" aria-hidden />}>
      <LoginForm />
    </Suspense>
  );
}
