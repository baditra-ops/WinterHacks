import { useEffect, useRef, useState } from 'react';

export default function FloorPlan({
  tables,
  tableOccupancy,
  selectedTableId,
  onSelectTable,
  highlightedTableIds,
  flightBurstId,
  movedRecords,
}) {
  const wrapRef = useRef(null);
  const nodeRefs = useRef({});
  const [flightTokens, setFlightTokens] = useState([]);
  const [glideTokens, setGlideTokens] = useState([]);

  // Guests flying to their seats after solving
  useEffect(() => {
    if (!flightBurstId || !wrapRef.current) return;
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;

    const wrapRect = wrapRef.current.getBoundingClientRect();
    const startX = wrapRect.width / 2;
    const startY = 12;

    const tokens = [];
    let idx = 0;
    for (const t of tables) {
      const occ = tableOccupancy[t.id];
      if (!occ || occ.used === 0) continue;
      const el = nodeRefs.current[t.id];
      if (!el) continue;
      const r = el.getBoundingClientRect();
      const tx = r.left - wrapRect.left + r.width / 2;
      const ty = r.top - wrapRect.top + r.height / 2;
      tokens.push({
        id: `${flightBurstId}-${t.id}`,
        sx: `${startX}px`,
        sy: `${startY}px`,
        tx: `${tx}px`,
        ty: `${ty}px`,
        dur: `${540 + (idx % 6) * 75}ms`,
      });
      idx += 1;
    }

    setFlightTokens(tokens);
    const timer = setTimeout(() => setFlightTokens([]), 1200);
    return () => clearTimeout(timer);
  }, [flightBurstId, tables, tableOccupancy]);

  // Moved families gliding from old table to new table on late RSVP
  useEffect(() => {
    if (!movedRecords || movedRecords.length === 0 || !wrapRef.current) return;
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;

    const wrapRect = wrapRef.current.getBoundingClientRect();
    const glides = movedRecords
      .map((m, i) => {
        const fromEl = nodeRefs.current[m.from_table];
        const toEl = nodeRefs.current[m.to_table];
        if (!fromEl || !toEl) return null;
        const fr = fromEl.getBoundingClientRect();
        const tr = toEl.getBoundingClientRect();
        return {
          id: `${m.family_id}-${i}-${Date.now()}`,
          label: m.family_id,
          sx: `${fr.left - wrapRect.left + fr.width / 2}px`,
          sy: `${fr.top - wrapRect.top + fr.height / 2}px`,
          tx: `${tr.left - wrapRect.left + tr.width / 2}px`,
          ty: `${tr.top - wrapRect.top + tr.height / 2}px`,
        };
      })
      .filter(Boolean);

    setGlideTokens(glides);
    const timer = setTimeout(() => setGlideTokens([]), 1300);
    return () => clearTimeout(timer);
  }, [movedRecords]);

  if (tables.length === 0) {
    return (
      <div className="floor-plan-wrap">
        <p style={{ color: 'var(--ivory-muted)', fontSize: 14 }}>
          No tables match the current filter.
        </p>
      </div>
    );
  }

  return (
    <div className="floor-plan-wrap" ref={wrapRef}>
      <div className="flight-layer" aria-hidden="true">
        {flightTokens.map(tok => (
          <span
            key={tok.id}
            className="flight-token"
            style={{
              '--sx': tok.sx,
              '--sy': tok.sy,
              '--tx': tok.tx,
              '--ty': tok.ty,
              '--dur': tok.dur,
            }}
          />
        ))}
        {glideTokens.map(tok => (
          <span
            key={tok.id}
            className="glide-token"
            style={{
              '--sx': tok.sx,
              '--sy': tok.sy,
              '--tx': tok.tx,
              '--ty': tok.ty,
            }}
          >
            {tok.label}
          </span>
        ))}
      </div>

      <div className="floor-grid">
        {tables.map(t => {
          const occ = tableOccupancy[t.id] || { used: 0, wcUsed: 0, families: [] };
          const isSelected = selectedTableId === t.id;
          const isHighlighted = highlightedTableIds.has(t.id);
          const cap = Number(t.capacity);
          const cx = 50;
          const cy = 50;
          const tableR = 23;
          const seatOrbit = 37;

          return (
            <button
              key={t.id}
              type="button"
              ref={el => {
                nodeRefs.current[t.id] = el;
              }}
              onClick={() => onSelectTable(t.id)}
              className={`table-node${isSelected ? ' selected' : ''}${isHighlighted ? ' highlighted' : ''}`}
              aria-label={`Table ${t.id}, ${occ.used} of ${cap} seats occupied`}
            >
              <svg className="table-svg" viewBox="0 0 100 100" aria-hidden="true">
                {Array.from({ length: cap }).map((_, sIdx) => {
                  const angle = (sIdx / cap) * Math.PI * 2 - Math.PI / 2;
                  const sx = cx + Math.cos(angle) * seatOrbit;
                  const sy = cy + Math.sin(angle) * seatOrbit;
                  const filled = sIdx < occ.used;
                  return (
                    <circle
                      key={sIdx}
                      cx={sx}
                      cy={sy}
                      r={filled ? 4.3 : 3.6}
                      fill={
                        filled
                          ? t.warm
                            ? '#f4c45f'
                            : '#f6f1e7'
                          : 'transparent'
                      }
                      stroke={filled ? 'none' : 'rgba(246,241,231,0.32)'}
                      strokeWidth="1"
                      strokeDasharray={filled ? undefined : '2 1.5'}
                    />
                  );
                })}

                <circle
                  cx={cx}
                  cy={cy}
                  r={tableR}
                  fill={t.warm ? 'rgba(229, 169, 60, 0.16)' : 'rgba(158, 197, 232, 0.08)'}
                  stroke={t.warm ? '#e5a93c' : 'rgba(158, 197, 232, 0.48)'}
                  strokeWidth="1.5"
                />
                <text
                  x={cx}
                  y={cy + 4}
                  textAnchor="middle"
                  fill="#f6f1e7"
                  fontSize="11"
                  fontWeight="600"
                  fontFamily="Manrope, sans-serif"
                >
                  {t.id}
                </text>
              </svg>

              <div className="table-meta">
                <strong>
                  {occ.used}/{cap}
                </strong>{' '}
                {t.warm ? 'Warm' : 'Hall'}
                {t.wheelchair_spaces > 0 ? ` · WC ${t.wheelchair_spaces}` : ''}
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
