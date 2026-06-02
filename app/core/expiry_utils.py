from datetime import datetime, date

def get_expiry_date_from_attributes(attributes) -> str:
    if not attributes or not isinstance(attributes, dict):
        return None
    # First search for any key containing "expiry" case-insensitively
    for k, v in attributes.items():
        if "expiry" in k.lower() and v:
            return str(v).strip()
    return None

def parse_date_robust(date_str: str) -> date:
    if not date_str:
        return None
    ds = date_str.strip()
    # Try standard formats
    for fmt in ("%Y-%m-%d", "%Y-%d-%m", "%d-%m-%Y", "%m-%d-%Y", "%Y/%m/%d", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(ds, fmt).date()
        except ValueError:
            continue
    # Try parsing manually split parts to support things like YYYY-M-D or D-M-YYYY
    try:
        cleaned = ds.replace("/", "-")
        parts = cleaned.split("-")
        if len(parts) == 3:
            p1, p2, p3 = int(parts[0]), int(parts[1]), int(parts[2])
            if p1 > 1000:  # YYYY-M-D or YYYY-D-M
                # Assume standard ISO order YYYY-MM-DD
                return date(p1, p2, p3)
            elif p3 > 1000:  # D-M-YYYY or M-D-YYYY
                # Check which of p1 or p2 could be month
                if p1 <= 12 and p2 > 12:
                    return date(p3, p1, p2)
                elif p2 <= 12 and p1 > 12:
                    return date(p3, p2, p1)
                else:
                    # Default to M-D-YYYY
                    return date(p3, p1, p2)
    except Exception:
        pass
    return None
