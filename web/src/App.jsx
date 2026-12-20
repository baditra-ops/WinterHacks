import { useEffect, useMemo, useState } from 'react';
import ClickSpark from './components/ClickSpark';
import CountUp from './components/CountUp';
import FloorPlan from './components/FloorPlan';
import Hero from './components/Hero';
import TableDetails from './components/TableDetails';
import { API_BASE_URL } from './config';
import { parseGuestsCsv } from './utils/parseCsv';

export default function App() {
  const [guests, setGuests] = useState([]);
  const [tables, setTables] = useState([]);
  const [plan, setPlan] = useState(null);
  const [selectedTableId, setSelectedTableId] = useState(null);
  const [filter, setFilter] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(null);
  const [error, setError] = useState('');
  const [statusMsg, setStatusMsg] = useState('');
  const [flightBurstId, setFlightBurstId] = useState(0);
  const [lateResult, setLateResult] = useState(null);

  const [lateForm, setLateForm] = useState({
    family_id: 'F099',
    family_name: 'Kapoor (Late)',
    size: 4,
    elderly: 'yes',
    wheelchair_count: 0,
    keep_apart_from: '',
  });

  const loadSample = async (silent = false) => {
    setLoading('sample');
    if (!silent) setError('');
    try {
      const [guestsRes, tablesRes] = await Promise.all([
        fetch('/sample/guests.csv'),
        fetch('/sample/tables.json'),
      ]);
      if (!guestsRes.ok || !tablesRes.ok) {
        throw new Error('Could not load sample data files.');
      }
      const [csvText, sampleTables] = await Promise.all([
        guestsRes.text(),
        tablesRes.json(),
      ]);
      const sampleGuests = parseGuestsCsv(csvText);
      setGuests(sampleGuests);
      setTables(sampleTables);
      setPlan(null);
      setLateResult(null);
      setSelectedTableId(sampleTables[0]?.id || null);
      setStatusMsg(`Loaded ${sampleGuests.length} families and ${sampleTables.length} tables.`);
    } catch (err) {
      if (!silent) {
        setError(`Failed to load sample data: ${err.message}`);
      }
    } finally {
      setLoading(null);
    }
  };

  useEffect(() => {
    loadSample(true);
  }, []);

  const handleCsvUpload = async e => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError('');
    try {
      const text = await file.text();
      const parsed = parseGuestsCsv(text);
      setGuests(parsed);
      setPlan(null);
      setLateResult(null);
      setStatusMsg(`Uploaded ${parsed.length} families from ${file.name}.`);
    } catch (err) {
      setError(err.message);
    } finally {
      e.target.value = '';
    }
  };

  const handleSolve = async () => {
    if (guests.length === 0 || tables.length === 0) {
      setError('Load sample guests or upload a CSV first.');
      return;
    }
    setLoading('solve');
    setError('');
    setLateResult(null);
    try {
      const res = await fetch(`${API_BASE_URL}/solve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ guests, tables }),
      });
      const text = await res.text();
      let data;
      try {
        data = JSON.parse(text);
      } catch {
        throw new Error(text || `HTTP ${res.status}`);
      }
      if (!res.ok) throw new Error(data.error || 'Solve request failed.');
      setPlan(data);
      setFlightBurstId(id => id + 1);
      setStatusMsg('Seating plan solved');
    } catch (err) {
      setError(`Solve failed: ${err.message}`);
    } finally {
      setLoading(null);
    }
  };

  const handleLateRsvp = async e => {
    e.preventDefault();
    if (!plan) {
      setError('Run Solve before adding a late RSVP.');
      return;
    }
    if (!lateForm.family_id.trim() || !lateForm.family_name.trim()) {
      setError('Late RSVP requires a Family ID and Family Name.');
      return;
    }

    setLoading('late');
    setError('');
    try {
      const familyPayload = {
        ...lateForm,
        family_id: lateForm.family_id.trim(),
        family_name: lateForm.family_name.trim(),
        size: Number(lateForm.size),
        wheelchair_count: Number(lateForm.wheelchair_count),
        keep_apart_from: lateForm.keep_apart_from.trim(),
      };
      const res = await fetch(`${API_BASE_URL}/late-rsvp`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          plan,
          family: familyPayload,
          guests,
          tables,
        }),
      });
      const text = await res.text();
      let data;
      try {
        data = JSON.parse(text);
      } catch {
        throw new Error(text || `HTTP ${res.status}`);
      }
      if (!res.ok) throw new Error(data.error || 'Late RSVP request failed.');

      setLateResult(data);
      if (data.added) {
        setPlan({ assignments: data.assignments, unseated: data.unseated });
        setGuests(prev => {
          const exists = prev.some(g => g.family_id === familyPayload.family_id);
          return exists ? prev : [...prev, familyPayload];
        });
        const assignedTid = data.assignments[familyPayload.family_id]?.table_id;
        if (assignedTid) setSelectedTableId(assignedTid);
      }
    } catch (err) {
      setError(`Late RSVP failed: ${err.message}`);
    } finally {
      setLoading(null);
    }
  };

  const guestMap = useMemo(() => {
    const map = {};
    for (const g of guests) map[g.family_id] = g;
    return map;
  }, [guests]);

  const tableOccupancy = useMemo(() => {
    const occ = {};
    for (const t of tables) {
      occ[t.id] = { used: 0, wcUsed: 0, families: [] };
    }
    if (!plan) return occ;

    for (const [fid, info] of Object.entries(plan.assignments)) {
      const tid = info.table_id;
      if (!tid || !occ[tid]) continue;
      const g = guestMap[fid];
      const size = g ? Number(g.size) : 0;
      const wc = g ? Number(g.wheelchair_count) : 0;
      occ[tid].used += size;
      occ[tid].wcUsed += wc;
      occ[tid].families.push({
        family_id: fid,
        family_name: info.family_name || g?.family_name || fid,
        size,
        reason: info.reason,
      });
    }
    return occ;
  }, [tables, plan, guestMap]);

  const highlightedTableIds = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const set = new Set();
    if (!q || !plan) return set;
    for (const [fid, info] of Object.entries(plan.assignments)) {
      if (!info.table_id) continue;
      const name = (info.family_name || '').toLowerCase();
      if (name.includes(q) || fid.toLowerCase().includes(q)) {
        set.add(info.table_id);
      }
    }
    return set;
  }, [searchQuery, plan]);

  useEffect(() => {
    if (highlightedTableIds.size > 0) {
      const first = Array.from(highlightedTableIds)[0];
      setSelectedTableId(first);
    }
  }, [highlightedTableIds]);

  const filteredTables = useMemo(() => {
    return tables.filter(t => {
      const occ = tableOccupancy[t.id] || { used: 0 };
      if (filter === 'warm') return t.warm;
      if (filter === 'wheelchair') return t.wheelchair_spaces > 0;
      if (filter === 'full') return occ.used >= t.capacity;
      if (filter === 'spare') return occ.used < t.capacity;
      return true;
    });
  }, [tables, tableOccupancy, filter]);

  const summary = useMemo(() => {
    const totalGuests = guests.reduce((acc, g) => acc + Number(g.size || 0), 0);
    if (!plan) {
      return {
        seatedGuests: 0,
        totalGuests,
        seatedFamilies: 0,
        totalFamilies: guests.length,
        warmTablesUsed: 0,
        unseatedCount: 0,
      };
    }
    let seatedGuests = 0;
    let seatedFamilies = 0;
    for (const [fid, info] of Object.entries(plan.assignments)) {
      if (info.table_id) {
        seatedFamilies += 1;
        seatedGuests += Number(guestMap[fid]?.size || 0);
      }
    }
    const warmTablesUsed = tables.filter(
      t => t.warm && (tableOccupancy[t.id]?.used || 0) > 0
    ).length;

    return {
      seatedGuests,
      totalGuests,
      seatedFamilies,
      totalFamilies: guests.length,
      warmTablesUsed,
      unseatedCount: plan.unseated?.length || 0,
    };
  }, [guests, tables, plan, guestMap, tableOccupancy]);

  const selectedTable = tables.find(t => t.id === selectedTableId) || null;

  return (
    <>
      <Hero
        seatedCount={summary.seatedGuests}
        totalFamilies={summary.totalFamilies}
        seatedFamilies={summary.seatedFamilies}
      />

      <main id="planner" className="planner">
        <section className="controls-bar" aria-label="Seating controls">
          <div className="controls-left">
            <button
              type="button"
              className="btn"
              onClick={() => loadSample(false)}
              disabled={loading !== null}
            >
              {loading === 'sample' ? 'Loading...' : 'Load Sample Guests'}
            </button>

            <label className="btn file-label">
              Upload CSV
              <input type="file" accept=".csv,text/csv" onChange={handleCsvUpload} />
            </label>

            <ClickSpark
              sparkColor={['#f4c45f', '#f6f1e7', '#e5a93c']}
              sparkCount={12}
              sparkRadius={26}
              style={{ width: 'auto', height: 'auto' }}
            >
              <button
                type="button"
                className="btn btn-primary"
                onClick={handleSolve}
                disabled={loading !== null || guests.length === 0}
              >
                {loading === 'solve' ? 'Solving...' : 'Solve Seating'}
              </button>
            </ClickSpark>
          </div>

          <div className="search-wrap">
            <input
              type="search"
              className="input"
              placeholder="Search family or ID"
              value={searchQuery}
              onChange={e => setSearchQuery(e.target.value)}
              aria-label="Search family"
            />
          </div>
        </section>

        {error && (
          <div className="banner banner-error" role="alert">
            <strong>Notice:</strong> {error}
          </div>
        )}

        {!error && statusMsg && (
          <div className="banner banner-info" role="status">
            <div className="banner-row">
              <span className="dot dot-warm" aria-hidden="true" />
              <span>{statusMsg}</span>
            </div>
          </div>
        )}

        {plan?.unseated?.length > 0 && (
          <div className="banner banner-error" role="alert">
            <strong>Unseated Families ({plan.unseated.length}):</strong>
            <ul className="moved-list">
              {plan.unseated.map(u => (
                <li key={u.family_id}>
                  {u.family_name} ({u.family_id}, {u.size} guests): {u.reason}
                </li>
              ))}
            </ul>
          </div>
        )}

        <section className="summary-strip" aria-label="Real seating summary">
          <div className="stat-cell">
            <div className="stat-label">Seated guests</div>
            <div className="stat-value stat-value-accent">
              <CountUp to={summary.seatedGuests} duration={0.9} />
            </div>
            <div className="stat-sub">of {summary.totalGuests} total guests</div>
          </div>

          <div className="stat-cell">
            <div className="stat-label">Families seated</div>
            <div className="stat-value">
              <CountUp to={summary.seatedFamilies} duration={0.9} />
            </div>
            <div className="stat-sub">of {summary.totalFamilies} families</div>
          </div>

          <div className="stat-cell">
            <div className="stat-label">Warm tables used</div>
            <div className="stat-value">
              <CountUp to={summary.warmTablesUsed} duration={0.9} />
            </div>
            <div className="stat-sub">
              of {tables.filter(t => t.warm).length} warm tables
            </div>
          </div>

          <div className="stat-cell">
            <div className="stat-label">Unseated families</div>
            <div className="stat-value">
              <CountUp to={summary.unseatedCount} duration={0.9} />
            </div>
            <div className="stat-sub">
              {plan ? 'from solver output' : 'run Solve to compute'}
            </div>
          </div>
        </section>

        <div className="filter-row">
          <div className="chips" role="tablist" aria-label="Filter tables">
            {[
              ['all', 'All Tables'],
              ['warm', 'Warm'],
              ['wheelchair', 'Wheelchair'],
              ['spare', 'Spare Seats'],
              ['full', 'Full'],
            ].map(([key, label]) => (
              <button
                key={key}
                type="button"
                className={`chip${filter === key ? ' active' : ''}`}
                onClick={() => setFilter(key)}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="legend">
            <span className="legend-item">
              <span className="dot dot-warm" /> Warm table seat
            </span>
            <span className="legend-item">
              <span className="dot dot-cool" /> Standard seat
            </span>
            <span className="legend-item">
              <span className="dot dot-empty" /> Spare seat
            </span>
          </div>
        </div>

        <section className="hall-layout" aria-label="Reception hall floor plan">
          <FloorPlan
            tables={filteredTables}
            tableOccupancy={tableOccupancy}
            selectedTableId={selectedTableId}
            onSelectTable={setSelectedTableId}
            highlightedTableIds={highlightedTableIds}
            flightBurstId={flightBurstId}
            movedRecords={lateResult?.moved || []}
          />

          <TableDetails
            table={selectedTable}
            occupancy={selectedTable ? tableOccupancy[selectedTable.id] : null}
            searchQuery={searchQuery}
          />
        </section>

        <section className="late-section" aria-label="Late RSVP">
          <h2 className="section-heading">Late RSVP</h2>
          <p className="section-sub">
            Add a late family without reshuffling the hall. The solver tries an open spot first, then at most 1 or 2 moves.
          </p>

          <form className="late-form" onSubmit={handleLateRsvp}>
            <div className="field">
              <label htmlFor="late-id">Family ID</label>
              <input
                id="late-id"
                className="input"
                value={lateForm.family_id}
                onChange={e => setLateForm(f => ({ ...f, family_id: e.target.value }))}
                required
              />
            </div>

            <div className="field">
              <label htmlFor="late-name">Family Name</label>
              <input
                id="late-name"
                className="input"
                value={lateForm.family_name}
                onChange={e => setLateForm(f => ({ ...f, family_name: e.target.value }))}
                required
              />
            </div>

            <div className="field">
              <label htmlFor="late-size">Size</label>
              <input
                id="late-size"
                type="number"
                min="1"
                max="12"
                className="input"
                value={lateForm.size}
                onChange={e => setLateForm(f => ({ ...f, size: e.target.value }))}
                required
              />
            </div>

            <div className="field">
              <label htmlFor="late-elderly">Elderly</label>
              <select
                id="late-elderly"
                className="input"
                value={lateForm.elderly}
                onChange={e => setLateForm(f => ({ ...f, elderly: e.target.value }))}
              >
                <option value="yes">Yes</option>
                <option value="no">No</option>
              </select>
            </div>

            <div className="field">
              <label htmlFor="late-wc">Wheelchairs</label>
              <input
                id="late-wc"
                type="number"
                min="0"
                max="6"
                className="input"
                value={lateForm.wheelchair_count}
                onChange={e => setLateForm(f => ({ ...f, wheelchair_count: e.target.value }))}
              />
            </div>

            <div className="field">
              <label htmlFor="late-apart">Keep Apart From</label>
              <input
                id="late-apart"
                className="input"
                placeholder="Optional ID (e.g. F003)"
                value={lateForm.keep_apart_from}
                onChange={e => setLateForm(f => ({ ...f, keep_apart_from: e.target.value }))}
              />
            </div>

            <button
              type="submit"
              className="btn btn-primary"
              disabled={loading !== null || !plan}
            >
              {loading === 'late' ? 'Placing...' : 'Add Late Family'}
            </button>
          </form>

          {lateResult && (() => {
            const moved = lateResult.moved || [];
            const lateName =
              lateResult.assignments?.[lateForm.family_id.trim()]?.family_name ||
              lateForm.family_name.trim();
            const lateTid = lateResult.assignments?.[lateForm.family_id.trim()]?.table_id;
            let headline = lateResult.reason;
            if (lateResult.added) {
              if (moved.length === 0) {
                headline = `${lateName} added at ${lateTid}. No seated families needed to move.`;
              } else if (moved.length === 1) {
                headline = `${lateName} added at ${lateTid}. 1 family moved from ${moved[0].from_table} to ${moved[0].to_table}.`;
              } else {
                const hops = moved.map(m => `${m.from_table} → ${m.to_table}`).join(', ');
                headline = `${lateName} added at ${lateTid}. ${moved.length} families moved (${hops}).`;
              }
            }
            return (
              <div
                className={`banner ${lateResult.added ? 'banner-info' : 'banner-error'}`}
                style={{ marginTop: 16 }}
                role="status"
              >
                <div className="banner-row">
                  <span
                    className={`dot ${lateResult.added ? 'dot-warm' : ''}`}
                    style={lateResult.added ? undefined : { background: 'var(--danger)' }}
                    aria-hidden="true"
                  />
                  <strong>{headline}</strong>
                </div>
                {moved.length > 0 && (
                  <ul className="moved-list">
                    {moved.map(m => (
                      <li key={m.family_id}>
                        {m.family_name} ({m.family_id}): {m.from_table} → {m.to_table} — {m.reason}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            );
          })()}
        </section>
      </main>
    </>
  );
}
