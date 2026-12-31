# Dubai Police DeepfakeX Challenge — Official Submission Form Package

> **Disclaimer:** Independent security research submission prepared by **Jaydip Hadiya — Venguard Jh Security**. This document does **not** claim or imply any official endorsement, certification, or partnership with Dubai Police prior to formal evaluation.

Copy and paste each field below directly into the Dubai Police DeepfakeX Challenge submission portal. Complete all placeholder fields (`<YOUR_EMAIL_HERE>`, `<YOUR_PHONE_HERE>`) and personally review every declaration checkbox before submitting.

---

## 1. Verified Word-Count Summary

All length-constrained narrative fields were verified programmatically with Python `len(text.split())` and sit comfortably within the challenge limits:

| Form Field | Language | Python `split()` Word Count | Portal Limit | Target Band | Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Q1 — Describe your idea & how it works** | EN | **178** | 200 words | 175–192 | **PASS** |
| **Q1 — Describe your idea & how it works** | AR | **189** | 200 words | ≤ 200 | **PASS** |
| **Q2 — Innovation & addressing deepfakes** | EN | **131** | 150 words | ≤ 150 | **PASS** |
| **Q2 — Innovation & addressing deepfakes** | AR | **126** | 150 words | ≤ 150 | **PASS** |
| **Q3 — Practical development & implementation** | EN | **132** | 150 words | ≤ 150 | **PASS** |
| **Q3 — Practical development & implementation** | AR | **125** | 150 words | ≤ 150 | **PASS** |

---

## 2. Applicant & Project Profile

| Portal Field | Value to Paste |
| :--- | :--- |
| **Full Name / Team Name** | `Jaydip Hadiya — Venguard Jh Security` |
| **Email Address** | `<YOUR_EMAIL_HERE>` *(replace privately before submitting)* |
| **Contact Number** | `<YOUR_PHONE_HERE>` *(replace privately before submitting)* |
| **Organization / University** *(optional)* | `Independent Security Research — Venguard Jh Security (Org: Hacking-Devil)` |
| **Participant Type** *(select one)* | **`Independent Innovator | مبتكر مستقل`** |
| **Worked with Dubai Police before?** | **`No | لا`** |

---

## 2B. Verified Applicant Background & DFIR Experience *(from GitHub)*

*For reviewer context & supporting attachment (`github.com/hadiya-jaydip` · `linkedin.com/in/jaydip-hadiya`).*

**Jaydip Hadiya** — *Digital Forensics & Incident Response (DFIR) Specialist | Endpoint, Mobile & Telecom Forensics* (Based in **United Arab Emirates** · GitHub member since **July 2018**)

- **Forensics Analyst & IT Systems Specialist (IT Consultant)** — *Cyber Police Department (Government Cyber Operations), March 2022 – Present (Bhavnagar, India):* Disk/mobile/endpoint forensics (**Cellebrite UFED, FTK Imager, Autopsy, EnCase, The Sleuth Kit, KAPE, Magnet AXIOM, Velociraptor**); telecom & network analysis (**CDR, IPDR, SDR**) producing court-ready forensic findings for **50+ cybercrime cases** with strict hash integrity & chain of custody; led technical rollout across a **46-member team** for a district-level Police Management & Case Tracking System.
- **Cybersecurity Consultant (Remote)** — *DSP Office, Bhavnagar (March 2022 – September 2022):* Incident response playbooks & risk mitigation.
- **Cyber Security Trainer** — *GMIT College (May 2021 – October 2021):* Hands-on cybersecurity & digital forensics workshops.
- **Open-Source Security & Engineering:** Founder/Admin of [`Hacking-Devil`](https://github.com/Hacking-Devil); merged PR [`iannini25/open-security-agent#97`](https://github.com/iannini25/open-security-agent/pull/97) (`sigma_check.py` gates `S01`–`S06`, ATT&CK v19); author of *TeleTrace Sentinel* (`cdr-pro`), `Free_PDF_Edditor`, `Free-OCR`, `ScanMint-Updates`, and `dubai-police-deepfake-forensics`.
- **Education & Standards:** **B.E. in IT** (Gyanmanjari Institute of Technology, 2020–2023, CGPA 7.76) · **Diploma in IT** (Sir Bhavsinhji Polytechnic Institute, 2017–2020, CGPA 6.63) · Standards: **ISO/IEC 27037**, **NIST SP 800-86 / 800-61**, **MITRE ATT&CK**, **UAE PDPL** · Training: IBM Cybersecurity Training & EC-Council CEHv12 iLearn Courseware · Languages: English, Hindi, Gujarati.

---

## 3. Idea Title (Bilingual)

**English:**
```text
VeriTrace DF v3.4: Explainable 3-Layer, Zero-Retention Deepfake Forensics Platform
```

**Arabic (العربية):**
```text
منصة VeriTrace DF v3.4: نظام جنائي رقمي ثلاثي الطبقات وقابل للتفسير لكشف التزييف العميق دون الاحتفاظ بالوسائط
```

---

## 4. Challenge Track (Select ONE)

- **Selected Track:** **`Deepfake Detection & Analysis | كشف التزييف العميق وتحليله`**

> *Supporting note:* Strictly **one** primary track is selected above; the platform's C2PA/metadata inspection, SHA-256 chain-of-custody intake, and audio/video verification workflows also provide supporting **Identity Protection** and **Content Authenticity** layers.

---

## 5. Submission Narrative Responses

### Q1 — Describe your idea and how it would work

**Portal Limit:** Maximum **200 words** (use either EN or AR, or bilingual only if the portal allows >200 combined words).

#### English (178 / 200 words)

```text
VeriTrace DF v3.4 by Venguard Jh Security is a zero-retention digital media forensics platform built to inspect suspected synthetic images, videos, audio, and social links. It operates across three sequential layers. Layer 1 enforces read-only intake, computing a SHA-256 cryptographic hash on untouched raw bytes before parsing or decoding. Layer 2 inspects container metadata, EXIF/XMP/IPTC/C2PA manifests, MP4 atom trees, and trailing appended bytes. Layer 3 analyzes raw pixel, compression, and acoustic signals.

Four dedicated AI tasks run inside the scanner: Photo analysis, Video analysis decoding 8 rendered frames alongside embedded audio, multi-window Audio analysis (3×12s), and YouTube/Social stream inspection. These combine in-browser FP32 engines (Vision-V224, Forensics-384, VoiceWave-ASV) with cloud-blueprint wrappers (Vision-S2, Spectra-FFT, FrameGuard-EV, VoiceShield-500M).

An interactive Forensics Lab exposes verifiable artifacts: Error Level Analysis (ELA), noise-residual variance mapping (PRNU approximation), 8×8 clone detection, MP4 box parsing, binary carving, radix-2 FFT spectrograms, and ENF 50/60 Hz tracking (with reference-log caveat). Deployment uses Cloudflare Pages, a Worker CORS proxy, R2 model storage (~3.94 GB), and a GPU worker whose ephemeral SQLite metadata auto-purges within one hour without storing user media.
```

#### Arabic (189 / 200 words)

```text
منصة VeriTrace DF v3.4 من Venguard Jh Security هي نظام للتحقيق الجنائي الرقمي للوسائط يعمل دون احتفاظ بالملفات، لفحص الصور ومقاطع الفيديو والتسجيلات الصوتية وروابط منصات التواصل المشتبه بتزييفها. تعمل المنصة عبر ثلاث طبقات متتابعة: تبدأ الطبقة الأولى باستلام للقراءة فقط يحسب بصمة SHA-256 على البايتات الخام غير المعدلة قبل أي تحليل أو فك ترميز. وتفحص الطبقة الثانية البيانات الوصفية وبيانات EXIF وXMP وIPTC وC2PA وبنية ذرات MP4 وأي بايتات ملحقة بنهاية الملف. أما الطبقة الثالثة فتحلل إشارات البكسل والضغط والصوت الخام.

تنفذ المنصة أربع مهام ذكاء اصطناعي مخصصة: تحليل الصور، وتحليل الفيديو عبر 8 إطارات مصيرة مع المسار الصوتي المدمج، وتحليل الصوت متعدد النوافذ (3×12 ثانية)، وفحص روابط يوتيوب ومنصات التواصل. وتجمع بين محركات FP32 داخل المتصفح (Vision-V224 وForensics-384 وVoiceWave-ASV) ومحركات السحابة (Vision-S2 وSpectra-FFT وFrameGuard-EV وVoiceShield-500M).

كما يوفر مختبر الأدلة الجنائية التفاعلي أدوات قابلة للتحقق: تحليل مستوى الخطأ (ELA)، وخريطة تباين الضوضاء (تقريب PRNU)، وكشف النسخ 8×8، وتحليل صناديق MP4، واستخراج الملفات المدمجة، ومخطط FFT الطيفي، وتتبع تردد ENF بترددي 50 و60 هرتز مع تنويه مرجعي. ويعتمد النشر على Cloudflare Pages ووكيل Worker وخدمة R2 (~3.94 غيغابايت) وخادم GPU يحذف البيانات الوصفية تلقائياً خلال ساعة دون تخزين الوسائط.
```

---

### Q2 — What makes your idea innovative, and how could it help address deepfake-related challenges?

**Portal Limit:** Maximum **150 words**.

#### English (131 / 150 words)

```text
Unlike black-box detectors returning bare probability scores, VeriTrace DF v3.4 wraps audited open-weight research backbones inside a multi-layer forensic framework built from real Cyber Police DFIR experience (50+ cybercrime cases, ISO/IEC 27037 chain-of-custody workflows). It produces inspectable evidence: SHA-256 hashes, container anomalies, ELA maps, spectral cutoffs, and per-frame timelines supporting analysts and judicial review.

Its dual-mode design lowers adoption friction: investigators triage instantly in-browser using zero-server FP32 models, or route to a Cloudflare R2-backed GPU worker for heavier video/audio analysis without changing workflows.

Privacy-by-design enforces zero media retention—raw files stay in memory during browser or proxy inspection, while ephemeral metadata auto-purges after one hour. Built for UAE government portals and social-media monitoring teams requiring defensible triage, scalability, and honest licensing transparency, including non-commercial disclosures where upstream weights require separate commercial licenses.
```

#### Arabic (126 / 150 words)

```text
بخلاف أدوات الكشف المغلقة التي تعطي نسبة احتمالية مجردة، تغلف VeriTrace DF v3.4 نماذج بحثية مفتوحة الأوزان ومدققة ضمن إطار جنائي متعدد الطبقات ينتج أدلة قابلة للفحص: بصمات تشفيرية، وشذوذات الحاويات، وخرائط ELA، وانقطاعات طيفية، وجداول زمنية لكل إطار، مما يدعم المحللين البشريين والمراجعة القانونية بشفافية ودون ادعاء تدريب النماذج من الصفر.

ويتميز نمط التنفيذ المزدوج بسهولة التبني العملي؛ إذ يمكن فرز الوسائط فوراً داخل المتصفح بنماذج FP32 دون خادم، أو التحول إلى خادم GPU مرتبط بمخزن Cloudflare R2 للأحمال الأكبر دون تغيير تجربة المستخدم.

وتضمن الخصوصية بالتصميم عدم الاحتفاظ بأي وسائط، إذ تبقى الملفات بالذاكرة فقط وتُحذف البيانات الوصفية المؤقتة خلال ساعة تلقائياً. وتناسب هذه البنية بوابات البلاغات الحكومية وفرق رصد منصات التواصل في الإمارات، مع الإفصاح الصريح عن التراخيص غير التجارية قبل التشغيل التجاري.
```

---

### Q3 — How could your idea be developed or implemented in practice?

**Portal Limit:** Maximum **150 words**.

#### English (132 / 150 words)

```text
Built on an existing live prototype and prior rollout experience deploying a district-level police case-tracking system across a 46-member team, implementation follows three low-risk phases.

Phase 1 (Pilot, Weeks 1–4): Deploy the zero-retention web app alongside a private Cloudflare R2 bucket (~3.94 GB, within the free tier) and containerize the backend using Dockerfile.cloud_gpu on approved GPU infrastructure for blind evaluation with UAE stakeholders.

Phase 2 (Portal Integration, Weeks 5–10): Expose stateless REST endpoints behind a secure API gateway for integration into public reporting portals—generating automated triage reports, SHA-256 chain-of-custody logs, and analyst escalation queues.

Phase 3 (Calibration & Production, Weeks 11–16): Calibrate thresholds on Arabic speech, Gulf accents, and compressed social footage; complete security audits; and clear commercial licensing (securing an Idiap license or commercial replacement for VoiceShield-500M) prior to operational launch.
```

#### Arabic (125 / 150 words)

```text
يتبع التنفيذ ثلاث مراحل عملية منخفضة المخاطر تنطلق من النموذج الأولي الحي الحالي بدلاً من البدء من الصفر.

المرحلة الأولى (التشغيل التجريبي، الأسابيع 1–4): نشر تطبيق الويب الحالي عديم الاحتفاظ بالملفات مع مخزن Cloudflare R2 خاص (~3.94 غيغابايت ضمن الفئة المجانية)، وتشغيل الخلفية السحابية عبر حاوية Dockerfile.cloud_gpu على بنية GPU معتمدة لإجراء تقييم داخلي مع الجهات المعنية في الإمارات.

المرحلة الثانية (التكامل مع البوابات، الأسابيع 5–10): إتاحة واجهات برمجية (REST API) عديمة الحالة خلف بوابة آمنة لربط المنصة ببوابات الإبلاغ العامة، وإصدار تقارير فرز آلية وسجلات SHA-256 وقوائم إحالة للمحللين.

المرحلة الثالثة (المعايرة والجاهزية التشغيلية، الأسابيع 11–16): معايرة العتبات على اللهجات العربية والخليجية ومقاطع التواصل المضغوطة، واستكمال التدقيق الأمني، وتصفية التراخيص التجارية (الحصول على ترخيص Idiap التجاري أو بديل مكافئ لمحرك VoiceShield-500M) قبل التشغيل الفعلي.
```

---

## 6. Links & Supporting Attachments

| Portal Field | Value / Attachment |
| :--- | :--- |
| **Supporting Presentation (PDF / PPTX)** | Attach `docs/VeriTrace_DF_DeepfakeX_Pitch_Deck.pdf` **or** `docs/VeriTrace_DF_DeepfakeX_Pitch_Deck.pptx` *(11 slides, well under **10 MB**)* |
| **GitHub Repository Link** | `https://github.com/hadiya-jaydip/dubai-police-deepfake-forensics` |
| **Demo / Website Link** | `https://veritrace-df.pages.dev/` |

> **Pre-upload reminder:** Confirm that `docs/VeriTrace_DF_DeepfakeX_Pitch_Deck.pdf` exists locally, opens cleanly with 10 slides, and is strictly under **10 MB** before uploading it to the portal.

---

## 7. Engine Attribution & Licensing Transparency Appendix

*Optional reference for judge Q&A — demonstrates technical honesty and licensing diligence.*

All **Venguard Jh Security** engines are forensic wrappers around **audited open-weight research backbones** (not trained from scratch):

| Venguard Jh Engine Name | Modality / Task | Audited Open-Weight Backbone | Weight Size | Execution Mode | Upstream License |
| :--- | :--- | :--- | :---: | :--- | :--- |
| **Venguard Jh Vision-V224** | Photo & Video frames | `onnx-community/Deep-Fake-Detector-v2-Model-ONNX` | Browser FP32 | In-Browser (Zero Server) | Upstream open weights |
| **Venguard Jh Forensics-384** | Photo & Video pixel artifacts | `onnx-community/CommunityForensics-DeepfakeDet-ViT-ONNX` | Browser FP32 | In-Browser (Zero Server) | Upstream open weights |
| **Venguard Jh VoiceWave-ASV** | Audio & Video audio track | `ai8shiro/deepfake-audio-wav2vec2-ONNX` | Browser FP32 | In-Browser (Zero Server) | Upstream open weights |
| **Venguard Jh Vision-S2** | Photo (semantic) | `Bombek1/ai-image-detector-siglip-dinov2` | `2.11 GB` | Cloud R2 GPU Worker | MIT *(backbone weights fetched at boot)* |
| **Venguard Jh Spectra-FFT** | Photo (frequency physics) | `Reju983/ai-generated-image-detector` | `0.08 MB` *(code-only)* | Cloud R2 / 2D FFT | Apache-2.0 |
| **Venguard Jh FrameGuard-EV** | Video (batch FFmpeg frames) | `faisalishfaq2005/deepfake-detection-efficientnet-vit` | `82.44 MB` | Cloud R2 GPU Worker | MIT |
| **Venguard Jh VoiceShield-500M** | Audio (voice spoof/clone) | `Speech-Arena-2025/DF_Arena_500M_V_1` | `1.75 GB` | Cloud R2 GPU Worker | **`other` — Non-Commercial*** |

> **\*Commercial Licensing & Scientific Caveats:**
> - **VoiceShield-500M:** Upstream research weights carry a **non-commercial license** and require a **separate commercial license from Idiap** (or replacement with a commercially licensed backbone) before commercial or production deployment.
> - **Noise/PRNU Map:** Approximates local sensor/compression noise uniformity; true PRNU camera-source fingerprinting requires verified flat-field reference photos from the suspect camera sensor.
> - **ENF 50/60 Hz Tracking:** Requires comparison against a verified regional utility-grid reference log to establish recording-time correlation.
> - **Total Cloud R2 Budget:** `~3.94 GB` across the 4 blueprint models (fits within Cloudflare R2's 10 GB/month free tier). See [`docs/10_phase1_blueprint_audit.md`](10_phase1_blueprint_audit.md) and [`docs/11_cloudflare_r2_model_storage.md`](11_cloudflare_r2_model_storage.md).

---

## 8. Declarations & Data Privacy Checklist (User to Confirm Personally)

Leave these unchecked until **Jaydip Hadiya** personally reviews and ticks each box on the official portal:

- [ ] Replaced `<YOUR_EMAIL_HERE>` with my verified contact email address.
- [ ] Replaced `<YOUR_PHONE_HERE>` with my active contact phone number (with country code).
- [ ] Confirmed `Participant Type` (`Independent Innovator | مبتكر مستقل`) and `Worked with Dubai Police before?` (`No | لا`).
- [ ] Confirmed **only ONE** Challenge Track is selected: `Deepfake Detection & Analysis | كشف التزييف العميق وتحليله`.
- [ ] Verified pasted Q1 (≤ 200 words), Q2 (≤ 150 words), and Q3 (≤ 150 words) do not get truncated by the portal's live counter.
- [ ] Attached `docs/VeriTrace_DF_DeepfakeX_Pitch_Deck.pdf` and confirmed file size **< 10 MB** (10 slides).
- [ ] Tested live links in an incognito browser: `https://veritrace-df.pages.dev/` and `https://github.com/hadiya-jaydip/dubai-police-deepfake-forensics`.
- [ ] Read and accepted the **Originality & Ownership Declaration** (confirming honest attribution of open-weight research backbones and zero unverified claims).
- [ ] Read and accepted the **Dubai Police Challenge Terms & Conditions**.
- [ ] Read and accepted the **Data Privacy & Processing Consent** (confirming zero sensitive/third-party personal data was uploaded).
- [ ] Confirmed **no claim of Dubai Police endorsement** appears in any submitted text, link, or attachment.
