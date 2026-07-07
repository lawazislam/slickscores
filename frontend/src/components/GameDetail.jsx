import { useEffect, useState } from "react";
import { api } from "../api.js";

export default function GameDetail({ id, user, onBack, onNeedAuth }) {
  const [game, setGame] = useState(null);
  const [reviews, setReviews] = useState([]);
  const [score, setScore] = useState(0);
  const [comment, setComment] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api(`/games/${id}`).then(setGame).catch((e) => setError(e.message));
    api(`/games/${id}/reviews`).then((d) => setReviews(d.reviews)).catch(() => {});
  }, [id]);

  async function submitReview() {
    if (!user) return onNeedAuth();
    if (!score) return setError("Pick a score first.");
    setSaving(true);
    setError("");
    try {
      const res = await api(`/games/${id}/review`, {
        method: "POST",
        body: JSON.stringify({ score, comment }),
      });
      setGame((g) => ({ ...g, my_rating: res.my_rating, already_reviewed: true, community: res.community }));
      const d = await api(`/games/${id}/reviews`);
      setReviews(d.reviews);
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  }

  if (error && !game) return <p className="error">{error} <button className="btn" onClick={onBack}>Back</button></p>;
  if (!game) return <p className="empty">Loading…</p>;

  const locked = game.already_reviewed;

  return (
    <article className="detail">
      <button className="btn back" onClick={onBack}>&larr; All games</button>
      <div className="detail-hero">
        {game.background_image && <img src={game.background_image} alt="" />}
        <div>
          <h2>{game.name}</h2>
          <p className="meta">
            {game.released || "TBA"}
            {game.genres?.length ? ` · ${game.genres.join(", ")}` : ""}
            {game.rating ? ` · RAWG ${game.rating}/5` : ""}
          </p>
          <div className="community">
            {game.community?.count
              ? <>Community score: <b>{game.community.average}/10</b> ({game.community.count} review{game.community.count > 1 ? "s" : ""})</>
              : "No reviews yet, be the first."}
          </div>
          <div className="detail-links">
            {game.trailer_url && (
              <a className="btn btn-primary" href={game.trailer_url} target="_blank" rel="noopener noreferrer">
                ▶ Watch Trailer
              </a>
            )}
            {game.website && (
              <a className="btn" href={game.website} target="_blank" rel="noopener noreferrer">Official site</a>
            )}
          </div>
        </div>
      </div>

      {game.description && <p className="plot">{game.description}</p>}

      <section className="review-box">
        <h3>{locked ? "Your review" : "Leave your review"}</h3>
        {locked ? (
          <p className="locked-note">
            You rated this <b>{game.my_rating}/10</b>. One review per account, it is final.
          </p>
        ) : (
          <>
            <div className="rate-row" aria-label="Rate this game">
              {Array.from({ length: 10 }, (_, i) => i + 1).map((n) => (
                <button key={n} className={`star ${score >= n ? "on" : ""}`}
                        onClick={() => setScore(n)} aria-label={`Rate ${n} out of 10`}>★</button>
              ))}
              {score > 0 && <span className="mine">{score}/10</span>}
            </div>
            <textarea
              placeholder={user ? "Say something about it (optional)..." : "Log in to review this game"}
              value={comment} maxLength={500} rows={3}
              onChange={(e) => setComment(e.target.value)} disabled={!user}
            />
            {error && <p className="error">{error}</p>}
            <button className="btn btn-primary" disabled={saving} onClick={submitReview}>
              {user ? "Submit review" : "Log in to review"}
            </button>
            <p className="hint">One review per account. Once submitted, it is final.</p>
          </>
        )}
      </section>

      {reviews.length > 0 && (
        <section className="reviews">
          <h3>Reviews ({reviews.length})</h3>
          {reviews.map((r, i) => (
            <div className="review" key={i}>
              <div className="review-head">
                <span className="review-user">@{r.username}</span>
                <span className="review-score">{r.score}/10</span>
                <span className="review-date">{r.rated_at?.slice(0, 10)}</span>
              </div>
              {r.comment && <p>{r.comment}</p>}
            </div>
          ))}
        </section>
      )}
    </article>
  );
}
