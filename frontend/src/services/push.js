import { getApps, initializeApp } from "@firebase/app";
import {
  getMessaging,
  getToken,
  deleteToken,
  isSupported,
} from "@firebase/messaging";
import { api } from "./api";

const config = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
  messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID,
  appId: import.meta.env.VITE_FIREBASE_APP_ID,
};

const vapidKey = import.meta.env.VITE_FIREBASE_VAPID_KEY;

export async function enablePushNotifications(trackingId = "") {
  if (!("Notification" in window) || !("serviceWorker" in navigator)) {
    throw new Error("This browser does not support web push notifications.");
  }
  const missingSettings = [
    ...Object.entries(config)
      .filter(([, value]) => !value)
      .map(([key]) => `VITE_FIREBASE_${key.replace(/[A-Z]/g, (letter) => `_${letter}`).toUpperCase()}`),
    ...(!vapidKey ? ["VITE_FIREBASE_VAPID_KEY"] : []),
  ];
  if (missingSettings.length) {
    throw new Error(
      `Firebase web settings are missing: ${missingSettings.join(", ")}. ` +
      "Add them to frontend/.env and restart the frontend (or rebuild the Docker image).",
    );
  }
  if (!(await isSupported())) {
    throw new Error("Firebase notifications are not supported in this browser.");
  }

  const permission = await Notification.requestPermission();
  if (permission !== "granted") {
    throw new Error("Notification permission was not granted in the browser.");
  }

  const serviceWorkerUrl = new URL("/firebase-messaging-sw.js", window.location.origin);
  Object.entries(config).forEach(([key, value]) => {
    serviceWorkerUrl.searchParams.set(key, value);
  });
  const registration = await navigator.serviceWorker.register(serviceWorkerUrl);
  const app = getApps()[0] || initializeApp(config);
  const messaging = getMessaging(app);
  const token = await getToken(messaging, {
    vapidKey,
    serviceWorkerRegistration: registration,
  });
  if (!token) {
    throw new Error("Firebase did not return a device token.");
  }

  await api.post("/public/push/devices", {
    token,
    platform: "web",
    tracking_id: trackingId || null,
  });
}


export async function disablePushNotifications() {
  if (!(await isSupported())) {
    throw new Error("Firebase notifications are not supported in this browser.");
  }

  const app = getApps()[0] || initializeApp(config);
  const messaging = getMessaging(app);

  const registration = await navigator.serviceWorker.getRegistration(
    "/firebase-messaging-sw.js"
  );

  if (!registration) {
    return;
  }

  const token = await getToken(messaging, {
    vapidKey,
    serviceWorkerRegistration: registration,
  });

  if (token) {
    await api.delete("/public/push/devices", {
      data: { token },
    });

    await deleteToken(messaging);
  }
}