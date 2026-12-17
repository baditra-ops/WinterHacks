import SpotlightCard from './SpotlightCard';

export default function TableDetails({ table, occupancy, searchQuery }) {
  if (!table) {
    return (
      <div className="details-sticky">
        <SpotlightCard
          theme="dark"
          spotlightColor="#e5a93c"
          spotlightSize={320}
          intensity={0.35}
        >
          <div className="details-inner">
            <h2 className="details-title">Table Details</h2>
            <p className="section-sub" style={{ marginTop: 10 }}>
              Select any round table on the floor plan to inspect seated families and the solver&apos;s reason for each seat.
            </p>
          </div>
        </SpotlightCard>
      </div>
    );
  }

  const occ = occupancy || { used: 0, wcUsed: 0, families: [] };
  const q = searchQuery.trim().toLowerCase();

  return (
    <div className="details-sticky">
      <SpotlightCard
        theme="dark"
        spotlightColor="#e5a93c"
        spotlightSize={340}
        intensity={0.42}
        style={{ '--spotlight-card-surface': '#0b1633' }}
      >
        <div className="details-inner">
          <div className="details-header">
            <div>
              <h2 className="details-title">Table {table.id}</h2>
              <div className="details-specs">
                <span>
                  Seats: {occ.used} / {table.capacity}
                </span>
                <span>
                  Wheelchair spaces: {occ.wcUsed} / {table.wheelchair_spaces}
                </span>
              </div>
            </div>
            <span className={`badge ${table.warm ? 'badge-warm' : 'badge-cool'}`}>
              {table.warm ? 'Warm Table' : 'Standard'}
            </span>
          </div>

          <div className="seat-list">
            {occ.families.length === 0 ? (
              <p className="section-sub">No families seated at this table yet.</p>
            ) : (
              occ.families.map(fam => {
                const isMatch =
                  q &&
                  (fam.family_name.toLowerCase().includes(q) ||
                    fam.family_id.toLowerCase().includes(q));
                return (
                  <div key={fam.family_id} className={`seat-item${isMatch ? ' match' : ''}`}>
                    <div className="seat-item-top">
                      <span>
                        {fam.family_name} ({fam.family_id})
                      </span>
                      <span>{fam.size} guests</span>
                    </div>
                    <div className="seat-item-reason">{fam.reason}</div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </SpotlightCard>
    </div>
  );
}
