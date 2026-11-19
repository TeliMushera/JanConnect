importScripts("https://www.gstatic.com/firebasejs/11.10.0/firebase-app-compat.js");
importScripts("https://www.gstatic.com/firebasejs/11.10.0/firebase-messaging-compat.js");

const config = Object.fromEntries(new URLSearchParams(self.location.search));
firebase.initializeApp(config);

firebase.messaging().onBackgroundMessage((payload) => {
  const title = payload.notification?.title || "JanConnect";
  self.registration.showNotification(title, {
    body: payload.notification?.body || "",
    data: { link: payload.fcmOptions?.link || "/announcements" },
  });
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const target = new URL(event.notification.data?.link || "/announcements", self.location.origin);
  event.waitUntil(self.clients.openWindow(target.toString()));
});
