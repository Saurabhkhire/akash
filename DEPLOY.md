# Deploy Threat Detection System on Akash & Test

## Prerequisites

- Docker installed and logged in (`docker login`)
- Wallet with AKT (Keplr or Leap), ~0.5 AKT + fees
- AkashML API key from [chatapi.akash.network](https://chatapi.akash.network/)

---

## Step 1: Build the Docker image

From the **akash** project root:

```bash
cd "d:\Projects\Akash X Venice\akash"

# Replace YOUR_DOCKERHUB_USER with your Docker Hub username
docker build -t YOUR_DOCKERHUB_USER/threat-detection:1.0 .
```

If the build fails, fix any errors (e.g. missing dashboard files). The image includes the backend and the built React dashboard.

---

## Step 2: Push to Docker Hub

```bash
docker push YOUR_DOCKERHUB_USER/threat-detection:1.0
```

Use the same tag as in Step 1. For a private registry, update `deploy.yaml` to use that image URL and configure image pull secrets if required.

---

## Step 3: Update deploy.yaml with your image

Edit `deploy.yaml` and set the image line to your pushed image:

```yaml
services:
  threat-api:
    image: YOUR_DOCKERHUB_USER/threat-detection:1.0
```

Save the file.

---

## Step 4: Deploy on Akash Console

1. Open **[Akash Console](https://console.akash.network)**.
2. Connect your wallet (Keplr or Leap) and ensure you have AKT for deployment.
3. Click **Deploy** (or **New Deployment**).
4. Choose **Custom** or **Upload SDL** and paste the contents of `deploy.yaml` (or upload the file).
5. Set **environment variables** for the service:
   - `AKASHML_API_KEY` = your key from chatapi.akash.network (required for LLM)
   - `RESEND_API_KEY` = optional (email)
   - `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER` = optional (SMS)
   - `EMERGENCY_SERVICE_WEBHOOK` = optional (emergency webhook URL)
6. Review **bids** from providers and accept one.
7. Complete the transaction. Wait until the deployment is **Active**.
8. Copy the **lease URL** (e.g. `https://xxxxx.provider.akash.network` or the hostname shown in the Console).

---

## Step 5: Test the deployment

Use your deployment base URL (no path for health, or add path as below). Example base URL: `https://your-deployment.provider.akash.network`.

### 5.1 Health check

```bash
curl https://YOUR_AKASH_URL/health
```

Expected: `{"status":"ok","service":"threat-detection"}`

### 5.2 Open the dashboard in a browser

Visit:

```
https://YOUR_AKASH_URL/
```

You should see the Threat Detection dashboard (stats, danger zones, case history, report form). If you see a blank page or 404, the backend may still be starting; wait a minute and refresh.

### 5.3 Report a threat via API

```bash
curl -X POST https://YOUR_AKASH_URL/threats \
  -H "Content-Type: application/json" \
  -d "{\"description\":\"person holding something sharp\",\"threat_percent\":70,\"risk\":\"high\",\"place\":\"Room 411\",\"contact_name\":\"Saurabh Khire\",\"contact_email\":\"saurabhskhire@gmail.com\",\"contact_phone\":\"+12162397712\",\"building\":\"ZOX\",\"send_email\":false,\"send_sms\":false}"
```

Expected: JSON with the created case (id, status, etc.).

### 5.4 Check Case History and other endpoints

- In the dashboard, confirm the new case appears in **Case History** (refresh if needed).
- Optional:
  - `GET https://YOUR_AKASH_URL/threats` – list cases
  - `GET https://YOUR_AKASH_URL/agent/state` – agent heartbeat
  - `GET https://YOUR_AKASH_URL/emergency-tickets` – tickets (empty until cluster logic creates one)

### 5.5 Reset and test again (optional)

```bash
curl -X POST https://YOUR_AKASH_URL/reset
```

Then repeat 5.3 and 5.4 to verify a fresh state.

---

## Step 6: Point Venice (SuperSafe) at the deployed backend

In the Venice app, set the Akash backend as the threat API so live video detections create cases on Akash:

1. In **supersafe-monitoring**, create or edit `.env`:
   ```env
   VITE_AKASH_THREAT_API_URL=https://YOUR_AKASH_URL
   ```
2. Restart the Venice dev server (`npm run dev`).
3. Start monitoring; when Venice detects a threat, it will POST to your Akash deployment and the case will appear in the Akash dashboard Case History (Room 411, Building ZOX, Saurabh Khire).

---

## Troubleshooting

| Issue | What to try |
|-------|---------------------|
| 404 on `/health` or `/threats` | Wait 1–2 min after deploy; check the exact URL (no trailing slash for /health). |
| 500 on POST /threats | Check backend logs in Akash Console (Logs tab). Often missing or invalid `AKASHML_API_KEY`. |
| Dashboard blank | Ensure you open `https://YOUR_AKASH_URL/` (root). API and assets are on the same host. |
| CORS errors from Venice | Backend allows `allow_origins=["*"]`; if you still see CORS, confirm the request URL is correct. |
| No bids on Akash | Try again; ensure SDL and image name are valid and the image is public. |

---

## Summary

1. Build image → push to Docker Hub.  
2. Deploy with `deploy.yaml` on Akash Console; set `AKASHML_API_KEY` (and optional env vars).  
3. Test: `/health`, open `/` for dashboard, `POST /threats`, then check Case History.  
4. Optionally set `VITE_AKASH_THREAT_API_URL` in Venice to send live detections to Akash.
