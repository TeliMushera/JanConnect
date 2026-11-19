import { useEffect, useRef, useState } from "react";
import { Eye, X } from "lucide-react";
import { createPortal } from "react-dom";

const LANGUAGE_TAGS = {
  English: "en",
  Hindi: "hi",
  Kannada: "kn",
  Tamil: "ta",
  Telugu: "te",
  Marathi: "mr",
  Bengali: "bn",
  Gujarati: "gu",
  Malayalam: "ml",
  Punjabi: "pa",
  Urdu: "ur",
};

export default function MessagePreview({
  title,
  subtitle,
  text,
  language = "English",
  buttonLabel = "Read full message",
}) {
  const [open, setOpen] = useState(false);
  const dialogRef = useRef(null);
  const closeButtonRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;

    const previousFocus = document.activeElement;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    closeButtonRef.current?.focus();

    function handleKeyDown(event) {
      if (event.key === "Escape") {
        event.preventDefault();
        setOpen(false);
        return;
      }

      if (event.key !== "Tab") return;
      const focusable = dialogRef.current?.querySelectorAll(
        'button:not([disabled]), [href], input:not([disabled]), textarea:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])',
      );
      if (!focusable?.length) return;

      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener("keydown", handleKeyDown);
      if (previousFocus instanceof HTMLElement && previousFocus.isConnected) {
        previousFocus.focus();
      }
    };
  }, [open]);

  return (
    <>
      <button
        className="message-preview-trigger"
        type="button"
        onClick={() => setOpen(true)}
        aria-label={`${buttonLabel}: ${title}`}
      >
        <Eye size={15} />
        {buttonLabel}
      </button>
      {open && createPortal(
        <div
          className="message-preview-backdrop"
          onClick={(event) => {
            if (event.target === event.currentTarget) setOpen(false);
          }}
        >
          <section
            ref={dialogRef}
            className="message-preview-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="message-preview-title"
          >
            <header className="message-preview-header">
              <div>
                <h2 id="message-preview-title">{title}</h2>
                {subtitle && <p>{subtitle}</p>}
              </div>
              <button
                ref={closeButtonRef}
                className="message-preview-close"
                type="button"
                onClick={() => setOpen(false)}
                aria-label="Close message preview"
              >
                <X size={20} />
              </button>
            </header>
            <div
              className={`message-preview-content ${language === "Urdu" ? "is-rtl" : ""}`}
              lang={LANGUAGE_TAGS[language] || "und"}
              dir={language === "Urdu" ? "rtl" : "auto"}
            >
              {text || "There is no message content to preview."}
            </div>
          </section>
        </div>,
        document.body,
      )}
    </>
  );
}
