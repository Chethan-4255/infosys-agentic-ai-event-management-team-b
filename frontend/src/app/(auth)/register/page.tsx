"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useAuth } from "../../../context/AuthContext";
import { registerUser } from "../../../services/authService";
import { emailError, newPasswordError, safeNext } from "../../../lib/validate";

function RegisterForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const next = searchParams.get("next");
  const { login } = useAuth();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState({ name: "", email: "", password: "", form: "" });
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    const found = {
      name: name.trim() ? "" : "Enter your name.",
      email: emailError(email),
      password: newPasswordError(password),
      form: "",
    };
    setErrors(found);
    if (found.name || found.email || found.password) return;

    setBusy(true);
    try {
      // People who sign up here are always attendees. Host accounts are created by an existing host.
      const { user, token } = await registerUser(name.trim(), email.trim(), password);
      login(user, token);
      router.replace(safeNext(next, "/events"));
    } catch (e) {
      setErrors({ ...found, form: e instanceof Error ? e.message : "The account could not be created. Please try again." });
      setBusy(false);
    }
  };

  const loginHref = next ? `/login?next=${encodeURIComponent(next)}` : "/login";

  return (
    <>
      <h1 className="text-3xl sm:text-4xl">Create an account</h1>
      <p className="mt-3 text-ink-2">You need one to register for events and see your registrations.</p>

      <form onSubmit={handleSubmit} noValidate className="mt-8">
        <label htmlFor="signup-name" className="label">Full name</label>
        <input
          id="signup-name"
          type="text"
          autoComplete="name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          aria-invalid={Boolean(errors.name)}
          aria-describedby="signup-name-error"
          className="field"
        />
        <p id="signup-name-error" className="field-error">{errors.name}</p>

        <label htmlFor="signup-email" className="label mt-2">Email</label>
        <input
          id="signup-email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          aria-invalid={Boolean(errors.email)}
          aria-describedby="signup-email-error"
          className="field"
        />
        <p id="signup-email-error" className="field-error">{errors.email}</p>

        <label htmlFor="signup-password" className="label mt-2">Password</label>
        <input
          id="signup-password"
          type="password"
          autoComplete="new-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          aria-invalid={Boolean(errors.password)}
          aria-describedby="signup-password-help"
          className="field"
        />
        <p id="signup-password-help" className={errors.password ? "field-error" : "hint min-h-5"}>
          {errors.password || "At least 8 characters, with an uppercase letter, a lowercase letter and a number."}
        </p>

        <button type="submit" disabled={busy} className="btn btn-primary btn-block mt-4">
          {busy ? "Creating account…" : "Create account"}
        </button>
        <p className="field-error" role="alert">{errors.form}</p>
      </form>

      <p className="mt-4 text-[15px] text-ink-2">
        Already have an account? <Link href={loginHref} className="link">Log in</Link>
      </p>
    </>
  );
}

export default function RegisterPage() {
  return (
    <Suspense fallback={<div className="skeleton h-96 w-full" aria-hidden />}>
      <RegisterForm />
    </Suspense>
  );
}
