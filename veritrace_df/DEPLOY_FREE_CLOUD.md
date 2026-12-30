# Free Public Deployment Guide (Zero `localhost`)

WordPress.com free sites host **HTML/CSS/JavaScript/Gutenberg blocks** — they cannot execute Python/PyTorch servers directly. To give **every public visitor** live 4-model AI deepfake detection (**zero `localhost`**), pair your free WordPress.com website with a **free forever Hugging Face Space (Docker, 2 vCPU, 16 GB RAM)**.

## Step 1 — Deploy the Python AI API Free on Hugging Face Spaces
1. Sign up free at https://huggingface.co and click **New Space**.
2. Name it e.g. `veritrace-df-api`, select **Docker (Blank)**, **CPU Basic (Free)**, **Public**.
3. Upload this repository's `veritrace_df/` folder + `third_party/aasist/` (MIT License) + a `README.md` with:
   ```yaml
   ---
   title: VeriTrace DF API
   sdk: docker
   app_port: 7860
   ---
   ```
4. *(Optional)* Add `FIREBASE_API_KEY`, `FIREBASE_AUTH_DOMAIN`, `FIREBASE_PROJECT_ID`, `FIREBASE_STORAGE_BUCKET`, `FIREBASE_MESSAGING_SENDER_ID`, `FIREBASE_APP_ID` as Space **Secrets** to enable Google Login + numeric Firestore telemetry globally.
5. Wait ~3–5 min for build. Your free public HTTPS API URL will be:
   `https://<your-hf-username>-veritrace-df-api.hf.space`

## Step 2 — Connect WordPress.com to Your Live AI API
In your WordPress.com website (`Venguard Jh Security — VeriTrace DF`):
- Paste `https://<your-hf-username>-veritrace-df-api.hf.space` into the **Live AI Backend URL** box on the scanner page, **or**
- Embed the 2-line widget anywhere on WordPress:
  ```html
  <div id="veritrace-df-widget"></div>
  <script src="https://<your-hf-username>-veritrace-df-api.hf.space/embed.js" data-api="https://<your-hf-username>-veritrace-df-api.hf.space"></script>
  ```

## Alternative Free/Low-Cost Hosts
- **Render** / **Railway** / **Fly.io** / any Docker VPS using `veritrace_df/Dockerfile` (`PORT` env var supported out-of-the-box).
- **Local PC**: `python -m veritrace_df.api.app` (`http://127.0.0.1:5000`).
