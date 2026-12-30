/**
 * Venguard Jh Security — Firebase Configuration Template
 *
 * How to enable Google Sign-In & Cloud Firestore telemetry:
 * 1. Copy this file to: api/static/firebase.config.js
 *    (or paste these values directly into the in-app "Configure Firebase" dialog,
 *    which saves them to browser localStorage under "venguard_firebase_config").
 * 2. In Firebase Console (https://console.firebase.google.com/):
 *    - Create a project (or select an existing one).
 *    - Project Settings -> General -> Your apps -> Add Web App (</>).
 *    - Copy the generated firebaseConfig fields below.
 * 3. Enable Google Authentication:
 *    - Build -> Authentication -> Sign-in method -> Google -> Enable.
 *    - Add your host(s) under Authorized domains (e.g. localhost, 127.0.0.1).
 * 4. Enable Cloud Firestore:
 *    - Build -> Firestore Database -> Create database.
 *    - Recommended Firestore rules (strict numeric-only telemetry, no media/PII):
 *
 *      rules_version = '2';
 *      service cloud.firestore {
 *        match /databases/{database}/documents {
 *          match /metrics/{metricId} {
 *            allow create: if request.auth != null
 *              && request.resource.data.keys().hasOnly([
 *                'uid', 'riskScore', 'latencyMs', 'anomalyCount',
 *                'channel', 'verdict', 'schemaVersion', 'createdAt'
 *              ])
 *              && request.resource.data.uid == request.auth.uid
 *              && request.resource.data.riskScore is number
 *              && request.resource.data.latencyMs is number
 *              && request.resource.data.anomalyCount is int;
 *            allow read: if request.auth != null
 *              && resource.data.uid == request.auth.uid;
 *            allow update, delete: if false;
 *          }
 *          match /users/{userId} {
 *            allow read, write: if request.auth != null
 *              && request.auth.uid == userId;
 *          }
 *        }
 *      }
 *
 * Security note:
 * - Never commit real credentials if your repository is public.
 * - Venguard Jh Security only records strictly numeric/enum scan metrics.
 *   No images, media bytes, filenames, or URLs are ever sent to Firebase.
 */

window.VENGUARD_FIREBASE_CONFIG = {
  apiKey: "",
  authDomain: "",
  projectId: "",
  storageBucket: "",
  messagingSenderId: "",
  appId: ""
};
