/** The same rules the backend applies, so the form can explain them before the request is sent. */

export function emailError(email: string): string {
  if (!email.trim()) return "Enter your email address.";
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) return "Enter an email like name@example.com.";
  return "";
}

export function newPasswordError(password: string): string {
  if (password.length < 8) return "Use at least 8 characters.";
  if (!/[A-Z]/.test(password)) return "Add at least one uppercase letter.";
  if (!/[0-9]/.test(password)) return "Add at least one number.";
  if (!/[^A-Za-z0-9\s]/.test(password)) return "Add at least one special character, such as ! or @.";
  return "";
}

/** Only allow going back to a page on this site after logging in. */
export function safeNext(next: string | null, fallback: string): string {
  if (next && next.startsWith("/") && !next.startsWith("//")) return next;
  return fallback;
}
