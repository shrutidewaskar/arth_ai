# ArthAI — Email Verification Delivery Audit

**Date**: 2027-01-01  
**Scope**: Supabase Authentication Email Verification & Gmail Delivery

---

## 1. Root Cause
1. **External Email Delivery Layer (Supabase Default Mailer)**: By default, Supabase Auth uses its shared built-in mailer (`noreply@mail.app.supabase.io`), which is strictly rate-limited (typically 2–4 emails/hour project-wide) and frequently throttled, dropped, or rejected by Gmail without custom SMTP + SPF/DKIM/DMARC domain authentication.
2. **Frontend Delivery Assumption**: `supabase.auth.signUp()` and `supabase.auth.resend()` return `{ error: null }` when Supabase **accepts** the request into its queue—they do **not** confirm SMTP or Gmail inbox delivery. Previously, `verify-error/page.tsx` displayed `"Fresh verification link sent!"` and `register/page.tsx` displayed `"We've sent a verification link to..."`, implying confirmed delivery.

## 2. Existing Flows Inspected
- **Signup**: `frontend/src/app/register/page.tsx` -> `supabase.auth.signUp({ email, password, options: { emailRedirectTo: "${appUrl}/auth/callback" } })`.
- **Callback**: `frontend/src/app/auth/callback/route.ts` -> handles `error`/`error_code` query params, PKCE `exchangeCodeForSession(code)`, and `verifyOtp({ token_hash, type })`.
- **Resend**: `frontend/src/app/auth/verify-error/page.tsx` -> `supabase.auth.resend({ type: "signup", email, options: { emailRedirectTo } })`.

## 3. Code Changes Made
- **`frontend/src/app/auth/verify-error/page.tsx`**:
  - Replaced `"Fresh verification link sent!"` with truthful `"Verification email request submitted. Please check your inbox and spam folder..."`.
  - Added a 60-second resend cooldown (`cooldownSeconds`) to prevent uncontrolled repeated requests.
  - Added explicit handling for rate-limit (`429` / `"rate limit"`) responses.
  - Replaced `err: any` with `err: unknown`.
- **`frontend/src/app/register/page.tsx`**:
  - Updated confirmation copy to `"Verification email request submitted for:"` with explicit inbox + spam folder guidance.

## 4. Verification
- `cd frontend; npx tsc --noEmit src/app/auth/verify-error/page.tsx src/app/register/page.tsx` passed with 0 errors.

## 5. Required External Supabase Dashboard Configuration
Because Supabase project settings and SMTP credentials live outside this repository, verify the following in **Supabase Dashboard → Authentication**:
1. **Custom SMTP (Required for reliable Gmail delivery)**: Configure **Project Settings → Authentication → SMTP Settings** with a verified domain/sender (e.g., Resend, Postmark, AWS SES, or SendGrid) with valid **SPF, DKIM, and DMARC** DNS records.
2. **Redirect URLs**: Under **Authentication → URL Configuration**, ensure `Site URL` and `Redirect URLs` include:
   - `http://localhost:3000/auth/callback` (development)
   - `https://<your-production-domain>/auth/callback` (production)
3. **Email Templates**: Under **Authentication → Email Templates → Confirm signup**, ensure the link uses `{{ .ConfirmationURL }}` (or `{{ .SiteURL }}/auth/callback?token_hash={{ .TokenHash }}&type=signup`).
