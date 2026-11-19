import { useState } from "react";
import { BellRing, BellOff } from "lucide-react";
import {
  enablePushNotifications,
  disablePushNotifications,
} from "../services/push";

export default function PushEnrollmentButton({ trackingId = "" }) {
  const [enabled, setEnabled] = useState(
    typeof Notification !== "undefined" &&
      Notification.permission === "granted"
  );
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  async function toggleNotifications() {
    setBusy(true);
    setError("");
    setNotice("");

    try {
      if (enabled) {
        await disablePushNotifications();
        setEnabled(false);
        setNotice("Notifications are disabled on this device.");
      } else {
        await enablePushNotifications(trackingId);
        setEnabled(true);
        setNotice("Notifications are enabled on this device.");
      }
    } catch (err) {
      setError(err.message || "Notification settings could not be updated.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="push-enrollment">
      <button
        type="button"
        className="button-secondary"
        onClick={toggleNotifications}
        disabled={busy}
      >
        {enabled ? <BellOff size={16} /> : <BellRing size={16} />}
        {busy
          ? "Please wait..."
          : enabled
            ? "Disable notifications"
            : "Enable notifications"}
      </button>

      {notice && (
        <small className="inline-notice is-success" role="status">
          {notice}
        </small>
      )}

      {error && (
        <small className="inline-notice is-error" role="alert">
          {error}
        </small>
      )}
    </div>
  );
}