// Deterministic gradient art per title, so the no-API-key demo still has
// distinct, colorful covers instead of identical grey boxes.
function coverArt(name) {
  let h = 0;
  for (const c of name) h = (h * 31 + c.charCodeAt(0)) % 360;
  const h2 = (h + 60) % 360;
  return `linear-gradient(150deg, hsl(${h} 65% 30%), hsl(${h2} 70% 16%))`;
}

export default function GameGrid({ games, onOpen }) {
  if (!games.length) {
    return <p className="empty">No games found. Try a different search.</p>;
  }
  return (
    <div className="grid">
      {games.map((g) => (
        <button key={g.id} className="card" onClick={() => onOpen(g.id)}>
          {g.background_image ? (
            <img src={g.background_image} alt="" loading="lazy" />
          ) : (
            <div className="cover-fallback" style={{ background: coverArt(g.name) }}>
              <span>{g.name}</span>
            </div>
          )}
          <div className="card-body">
            <h3>{g.name}</h3>
            <p className="meta">
              {g.released ? g.released.slice(0, 4) : "TBA"}
              {g.genres?.length ? ` · ${g.genres.join(", ")}` : ""}
            </p>
          </div>
        </button>
      ))}
    </div>
  );
}
