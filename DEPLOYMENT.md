# Fit Buddy Deployment Guide

Recommended stack:

- Frontend: Vercel free
- Backend: Render free/paid starter, Railway, or Fly.io
- Database: Neon Postgres free tier
- Domain/DNS: Cloudflare free

## 1. Rotate Secrets First

Before deploying, rotate any API keys that were pasted into chat or logs.

Required production secrets:

```env
DATABASE_URL=postgresql://...
GEMINI_API_KEY=...
AUTH_SECRET_KEY=generate-a-long-random-secret
AI_PRIMARY_PROVIDER=gemini
GEMINI_API_MODE=generate_content
GEMINI_MODEL=gemini-2.5-flash
AI_PROVIDER_TIMEOUT_SECONDS=25
```

Optional:

```env
XAI_API_KEY=...
XAI_MODEL=grok-4.3
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
GOOGLE_REDIRECT_URI=https://your-backend-url/oauth/google/callback
SMTP_HOST=...
SMTP_PORT=587
SMTP_USER=...
SMTP_PASSWORD=...
SMTP_FROM=no-reply@your-domain.com
SMTP_TLS=true
```

## 2. Create Neon Postgres

1. Create a Neon project.
2. Create a database for Fit Buddy.
3. Copy the pooled connection string.
4. Use it as `DATABASE_URL` in the backend host.

Use the `postgresql://...` URL, not a local SQLite URL.

## 3. Deploy Backend

Recommended first choice: Render.

Backend settings:

```txt
Root Directory: backend
Build Command: pip install -r requirements.txt
Start Command: uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Backend environment variables:

```env
DATABASE_URL=your-neon-postgres-url
GEMINI_API_KEY=your-rotated-gemini-key
AUTH_SECRET_KEY=your-long-random-auth-secret
AI_PRIMARY_PROVIDER=gemini
GEMINI_API_MODE=generate_content
GEMINI_MODEL=gemini-2.5-flash
AI_PROVIDER_TIMEOUT_SECONDS=25
FRONTEND_ORIGINS=https://your-vercel-app.vercel.app
FRONTEND_BASE_URL=https://your-vercel-app.vercel.app
```

For email verification and password reset emails, configure SMTP:

```env
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USER=your-smtp-username
SMTP_PASSWORD=your-smtp-password
SMTP_FROM=no-reply@your-domain.com
SMTP_TLS=true
```

For Google OAuth, create a Google OAuth web client and add:

```env
GOOGLE_CLIENT_ID=your-google-client-id
GOOGLE_CLIENT_SECRET=your-google-client-secret
GOOGLE_REDIRECT_URI=https://your-backend-url/oauth/google/callback
```

Also add this authorized redirect URI in Google Cloud Console:

```txt
https://your-backend-url/oauth/google/callback
```

After deployment, test:

```txt
https://your-backend-url/
```

Expected response:

```json
{"message":"Virtual Gym Trainer Backend Running"}
```

## 3.1. Seed Production Knowledge Tables

A new Neon database starts empty. After the backend is connected to Neon, run these from the backend host shell, or locally with `DATABASE_URL` pointing at Neon:

```bash
cd backend
python scripts/seed_workout_knowledge.py
python scripts/seed_diet_knowledge.py
python scripts/seed_ai_support_knowledge.py
```

These scripts load the workout templates, diet plans, calorie scaling rows, injury alternatives, exercise substitutions, and AI rules from:

```txt
backend/Virtual_Gym_Trainer_Complete_Production_Knowledge_Base.xlsx
```

Run them before testing signup/workouts/diet in production.

## 4. Deploy Frontend

Recommended: Vercel.

Frontend settings:

```txt
Root Directory: frontend
Build Command: npm run build
Install Command: npm install
```

Frontend environment variable:

```env
NEXT_PUBLIC_API_BASE_URL=https://your-backend-url
NEXT_PUBLIC_SITE_URL=https://your-vercel-app.vercel.app
```

Redeploy frontend after setting the variable.

## 5. Update Backend CORS

After Vercel gives the final frontend URL, update backend:

```env
FRONTEND_ORIGINS=https://your-vercel-app.vercel.app
```

If you add a custom domain later:

```env
FRONTEND_ORIGINS=https://your-vercel-app.vercel.app,https://fitbuddy.com
```

Then redeploy/restart backend.

## 6. Connect Cloudflare Domain

1. Add your domain to Cloudflare.
2. Change domain nameservers to Cloudflare nameservers.
3. In Vercel, add your custom domain.
4. In Cloudflare DNS, point the domain to Vercel as Vercel instructs.
5. Keep SSL/TLS mode as `Full`.

## 7. Final Production Test

Test this flow:

1. Sign up.
2. Verify the signup email.
3. Sign in.
4. Request and complete a password reset.
5. Sign in with Google if OAuth is configured.
6. Dashboard loads.
7. Profile edits save.
8. Workout page loads.
9. Exercise checkboxes save.
10. Diet meal logging saves.
11. Check-in saves with date.
12. AI Trainer answers with current workout, diet, check-in, and profile context.

## Deployment Notes

- Do not commit `.env` files.
- Keep API keys only in platform environment variables.
- Use Neon Postgres for production data.
- xAI is wired but not active by default. Set `AI_PRIMARY_PROVIDER=xai` only after xAI credits/licensing are active.
