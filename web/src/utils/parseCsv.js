/**
 * Parse a guests CSV string into normalized guest objects matching solver.py.
 */
export function parseGuestsCsv(csvText) {
  const lines = csvText
    .split(/\r?\n/)
    .map(line => line.trim())
    .filter(Boolean);

  if (lines.length < 2) {
    throw new Error('CSV must include a header row and at least one family.');
  }

  const headers = lines[0].split(',').map(h => h.trim().toLowerCase());
  const required = ['family_id', 'family_name', 'size', 'elderly', 'wheelchair_count'];
  for (const col of required) {
    if (!headers.includes(col)) {
      throw new Error(`Missing required CSV column: ${col}`);
    }
  }

  const idx = name => headers.indexOf(name);
  const keepIdx = idx('keep_apart_from');

  return lines.slice(1).map((line, i) => {
    const parts = line.split(',').map(p => p.trim());
    const size = Number.parseInt(parts[idx('size')], 10);
    const wc = Number.parseInt(parts[idx('wheelchair_count')] || '0', 10);

    if (!parts[idx('family_id')] || Number.isNaN(size) || size <= 0) {
      throw new Error(`Invalid guest row at line ${i + 2}.`);
    }

    return {
      family_id: parts[idx('family_id')],
      family_name: parts[idx('family_name')] || parts[idx('family_id')],
      size,
      elderly: ['yes', 'true', '1'].includes((parts[idx('elderly')] || '').toLowerCase()),
      wheelchair_count: Number.isNaN(wc) ? 0 : wc,
      keep_apart_from: keepIdx >= 0 ? parts[keepIdx] || '' : '',
    };
  });
}
