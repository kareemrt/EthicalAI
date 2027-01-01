// Reads and writes contact lists as CSV. Rows with problems are reported, never silently dropped.

const Roster = (() => {
  const DAY = 24 * 3600e3;
  const FORMULA = /^[=+\-@\t]/;
  const COLUMNS = ["name", "household", "phone", "born", "exposed", "last_exposed", "doses", "last_dose", "weight_kg", "flags"];
  const PLAN_COLUMNS = ["call_at", "treatment", "window_shuts", "outcome", "watch_until"]; // written by us, skipped when read back
  const REQUIRED = ["name", "born", "exposed"];
  const FLAGS = { pregnant: "pregnant", immunocompromised: "immunocompromised", immune: "immune", healthworker: "healthworker", "no-mmr": "noMmr", called: "called" };

  function parseCsv(text) {
    const rows = [[""]];
    let quoted = false;
    text = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
    for (let i = 0; i < text.length; i++) {
      const c = text[i], row = rows.at(-1);
      if (quoted) {
        if (c !== '"') row[row.length - 1] += c;
        else if (text[i + 1] === '"') { row[row.length - 1] += '"'; i++; }
        else quoted = false;
      }
      else if (c === '"') quoted = true;
      else if (c === ",") row.push("");
      else if (c === "\n") rows.push([""]);
      else row[row.length - 1] += c;
    }
    return rows.map((r) => r.map((cell) => cell.trim()));
  }

  // "2027-01-13" or "2027-01-13 09:30", read as local wall-clock time. NaN if it is not a real date.
  function parseTime(text) {
    const m = /^(\d{4})-(\d\d)-(\d\d)(?:[ T](\d\d):(\d\d))?$/.exec(text);
    if (!m) return NaN;
    const [year, month, day, hour, minute] = m.slice(1).map((n) => Number(n ?? 0));
    const t = Date.UTC(year, month - 1, day, hour, minute);
    const d = new Date(t);
    return d.getUTCMonth() === month - 1 && d.getUTCDate() === day && hour < 24 && minute < 60 ? t : NaN;
  }

  function readPerson(cell, now) {
    const problems = [];
    const time = (column) => {
      const t = parseTime(cell[column]);
      if (Number.isNaN(t)) problems.push(`${column} "${cell[column]}" should look like 2027-01-13${column.includes("exposed") ? " or 2027-01-13 09:30" : ""}`);
      return t;
    };
    const number = (column, ok, hint) => {
      if (!cell[column]) return null;
      const n = Number(cell[column]);
      if (!ok(n)) problems.push(`${column} "${cell[column]}" should be ${hint}`);
      return n;
    };

    if (!cell.name) problems.push("name is missing");
    const person = {
      cell,
      name: cell.name,
      household: cell.household || cell.phone || null,
      phone: cell.phone ?? "",
      born: time("born"),
      exposed: time("exposed"),
      lastDose: cell.last_dose ? time("last_dose") : null,
      doses: number("doses", (n) => Number.isInteger(n) && n >= 0 && n < 10, "a whole number") ?? 0,
      weight: number("weight_kg", (n) => n > 0 && n < 400, "a weight in kg"),
    };
    person.lastExposed = cell.last_exposed ? time("last_exposed") : person.exposed;
    for (const word of (cell.flags ?? "").toLowerCase().split(/[\s;,]+/).filter(Boolean)) {
      if (FLAGS[word]) person[FLAGS[word]] = true;
      else problems.push(`flag "${word}" is not one of ${Object.keys(FLAGS).join(", ")}`);
    }
    if (person.exposed > now) problems.push("exposed is in the future");
    if (person.born > person.exposed) problems.push("born after being exposed");
    if (person.lastExposed < person.exposed) problems.push("last_exposed is before exposed");
    return { person, problems };
  }

  // Returns { people, problems, unread }: problems are sentences with row numbers,
  // and unread holds the cells of the rows left out, so that saving keeps them.
  function read(text, now) {
    const [header, ...rows] = parseCsv(text);
    const names = header.map((h) => h.toLowerCase().replace(/\s+/g, "_"));
    const missing = REQUIRED.filter((c) => !names.includes(c));
    if (missing.length) return { people: [], unread: [], problems: [`The first line must name the columns. Missing: ${missing.join(", ")}.`] };

    const people = [], unread = [], problems = names.filter((n) => n && ![...COLUMNS, ...PLAN_COLUMNS].includes(n)).map((n) => `Column "${n}" was ignored.`);
    rows.forEach((row, i) => {
      if (row.every((c) => !c)) return;
      const cell = Object.fromEntries(names.map((n, j) => [n, (row[j] ?? "").replace(/^'(?=[=+\-@])/, "")]));
      const result = readPerson(cell, now);
      if (row.length > names.length) result.problems.push("has more cells than the header");
      if (result.problems.length) unread.push(cell);
      if (result.problems.length) problems.push(`Row ${i + 2} (${cell.name || "no name"}) was left out: ${result.problems.join("; ")}.`);
      else people.push({ ...result.person, row: i + 2, household: result.person.household ?? `row ${i + 2}` });
    });
    return { people, problems, unread };
  }

  // A case is infectious from 4 days before the rash to 4 days after.
  function outsideInfectiousPeriod(person, rash) {
    return person.lastExposed < rash - 4 * DAY || person.exposed >= rash + 5 * DAY;
  }

  // A leading quote mark stops spreadsheets from running a cell as a formula. read() takes it off again.
  function toCsv(rows) {
    const safe = (v) => {
      const s = String(v ?? "");
      return `"${(FORMULA.test(s) ? "'" + s : s).replace(/"/g, '""')}"`;
    };
    return rows.map((r) => r.map(safe).join(",")).join("\r\n") + "\r\n";
  }

  return { COLUMNS, PLAN_COLUMNS, read, toCsv, parseTime, outsideInfectiousPeriod };
})();

if (typeof module !== "undefined") module.exports = Roster;
