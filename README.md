# Fit_Buddy

## Oura Ring

Register an [Oura API application](https://developer.ouraring.com/).
Set these variables in the backend environment or the local `backend/.env` file.
Use the exact callback URL registered with Oura, for example
`http://localhost:8000/integrations/oura/callback` for a local backend.

```dotenv
OURA_CLIENT_ID=
OURA_CLIENT_SECRET=
OURA_REDIRECT_URI=
TOKEN_ENCRYPTION_KEY=
```

Keep the existing Fernet key if WHOOP or Fitbit is configured. For a new installation,
generate a key once with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
and save it in your secret store.

In Profile, choose **Connect Oura Ring**, select the data to share, and use **Sync Now**.
Each manual sync requests the last 14 days and shows the latest available results
in Profile. Daily heart rate averages use UTC days. The app keeps Oura readings
in the current view only. They are excluded from saved history, AI prompts,
training guidance, nutrition suggestions and workout matching. Disconnecting
removes stored tokens and requests revocation at Oura.

The public `/privacy#oura-deletion` form supports people who cannot sign in.
Set `SENDGRID_API_KEY`, `SENDGRID_FROM` and `FRONTEND_BASE_URL` on the backend
to deliver one-time codes. The form removes Oura access only after confirmation.
Monitor the privacy contact inbox for requests that arrive outside the form.

Run the mocked provider tests from `backend` after installing `requirements-dev.txt`.

```sh
python -m unittest discover -s tests -v
```
