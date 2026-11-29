"""Repeatable import: data/Attendee_Dataset.xlsx -> data/seed/*.csv + data/seed/import_report.json
Needs openpyxl for this step only; the app itself is stdlib-only and reads the CSVs.
Rules: skip fully empty rows, trim, dedupe exact retries by the stable ID, FLAG (never merge) rows that share an ID but differ."""
import csv, json, pathlib, datetime
import openpyxl
ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "Attendee_Dataset.xlsx"
OUT = ROOT / "data" / "seed"
SHEETS = {"Event":("event",None),"Targets":("targets",None),"Campaigns":("campaigns","campaign_id"),
 "Daily Marketing":("daily","activity_id"),"People":("people","person_id"),
 "Interest and Engagement":("interactions","interaction_id"),"Registrations":("registrations","registration_id"),
 "Registration History":("history","history_id"),"Check-ins":("checkins","event_id")}
def fmt(v):
    if v is None: return ""
    if isinstance(v, datetime.datetime):
        if v.hour == 0 and v.minute == 0 and v.second == 0: return v.date().isoformat()
        return v.strftime("%Y-%m-%dT%H:%M:%S") + "+05:30"
    if isinstance(v, float) and v.is_integer(): return str(int(v))
    return str(v).strip()
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.load_workbook(SRC, data_only=True)
    report = {"source": SRC.name, "tables": {}}
    for sheet,(name,key) in SHEETS.items():
        rows = list(wb[sheet].iter_rows(values_only=True))
        header = [str(h).strip() for h in rows[0]]
        data, empty = [], 0
        for r in rows[1:]:
            if all(c is None or str(c).strip()=="" for c in r): empty += 1; continue
            data.append([fmt(c) for c in r])
        kept, seen, dups, conflicts = [], {}, 0, []
        if key:
            ki = header.index(key)
            for r in data:
                k = r[ki]
                if k in seen:
                    if seen[k] == r: dups += 1
                    else: conflicts.append(k)
                    continue
                seen[k] = r; kept.append(r)
        else: kept = data
        with open(OUT / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(header); w.writerows(kept)
        report["tables"][name] = {"sheet": sheet, "raw_rows": len(data), "empty_rows_skipped": empty,
            "exact_retry_duplicates_removed": dups, "conflicting_ids_flagged": sorted(set(conflicts)), "rows_loaded": len(kept)}
    (OUT / "import_report.json").write_text(json.dumps(report, indent=2))
    for k,v in report["tables"].items(): print(k, v["raw_rows"], "->", v["rows_loaded"], "dups", v["exact_retry_duplicates_removed"], "conflicts", len(v["conflicting_ids_flagged"]))
if __name__ == "__main__": main()
