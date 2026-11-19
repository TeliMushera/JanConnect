import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { CheckCircle2, Star } from "lucide-react";
import { api } from "../services/api";
import PushEnrollmentButton from "../components/PushEnrollmentButton";
import "../App.css";

export default function PublicFeedback() {
  const [params] = useSearchParams();
  const trackingId = params.get("tracking_id") || "";
  const [rating, setRating] = useState(0);
  const [comment, setComment] = useState("");
  const [loading, setLoading] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState("");

  async function submit(event) {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      await api.post("/public/feedback", {
        tracking_id: trackingId,
        rating: rating || null,
        comment: comment.trim() || null,
      });
      setSubmitted(true);
    } catch (err) {
      setError(err.response?.data?.detail || "Your feedback could not be submitted. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="public-feedback-page">
      <section className="public-feedback-card">
        <span className="feedback-mark"><Star size={20} fill="currentColor" /></span>
        {submitted ? (
          <div className="feedback-success">
            <CheckCircle2 size={40} />
            <p className="eyebrow">THANK YOU</p>
            <h1>Your voice matters.</h1>
            <p>Your response has been shared with the team.</p>
          </div>
        ) : (
          <>
            <p className="eyebrow">JANCONNECT · COMMUNITY FEEDBACK</p>
            <h1>How did this message help?</h1>
            <p>Your response helps us make public information clearer and more useful.</p>
            <PushEnrollmentButton trackingId={trackingId} />
            <form onSubmit={submit}>
              <fieldset className="feedback-rating">
                <legend>Your rating</legend>
                {[1, 2, 3, 4, 5].map((value) => (
                  <button
                    type="button"
                    key={value}
                    className={value <= rating ? "is-selected" : ""}
                    aria-label={`${value} out of 5 stars`}
                    aria-pressed={rating === value}
                    onClick={() => setRating(value)}
                  ><Star size={28} fill={value <= rating ? "currentColor" : "none"} /></button>
                ))}
              </fieldset>
              <label htmlFor="feedback-comment">Anything else you would like us to know?</label>
              <textarea
                id="feedback-comment"
                value={comment}
                onChange={(event) => setComment(event.target.value)}
                maxLength={4000}
                rows={5}
                placeholder="Share a thought, question or suggestion..."
              />
              {error && <p className="inline-notice is-error" role="alert">{error}</p>}
              <button className="button-primary" type="submit" disabled={loading || !trackingId || (!rating && !comment.trim())}>
                {loading ? "Sending..." : "Send feedback"}
              </button>
              {!trackingId && <small className="feedback-error">This feedback link is missing its message reference.</small>}
            </form>
          </>
        )}
      </section>
    </main>
  );
}
