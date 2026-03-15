"""
Proxy to make sqlite3.Row work with both dict-style and attribute-style access in Jinja2.
"""
import sqlite3

class RowProxy:
    """Wraps sqlite3.Row to support both row['key'] and row.key in templates."""
    def __init__(self, row):
        if isinstance(row, RowProxy):
            self._data = row._data
        elif isinstance(row, sqlite3.Row):
            self._data = dict(row)
        elif isinstance(row, dict):
            self._data = row
        else:
            self._data = dict(row) if row else {}

    def __getitem__(self, key):
        if isinstance(key, int):
            # Support positional access: row[0]
            vals = list(self._data.values())
            return vals[key] if 0 <= key < len(vals) else None
        return self._data.get(key)

    def __getattr__(self, key):
        if key.startswith('_'):
            raise AttributeError(key)
        return self._data.get(key)

    def __contains__(self, key):
        return key in self._data

    def __iter__(self):
        return iter(self._data)

    def keys(self):
        return self._data.keys()

    def items(self):
        return self._data.items()

    def get(self, key, default=None):
        return self._data.get(key, default)

    def __repr__(self):
        return f"RowProxy({self._data})"

    def __bool__(self):
        return bool(self._data)

    # Computed properties for templates
    @property
    def full_name(self):
        parts = [self._data.get('first_name',''), self._data.get('last_name','')]
        middle = self._data.get('middle_name')
        if middle:
            parts = [parts[0], middle, parts[1]]
        return ' '.join(p for p in parts if p).strip()

    @property
    def initials(self):
        # Try full_name column first (users table), then first+last (members/students)
        name = self._data.get('full_name') or self.full_name
        parts = name.strip().split() if name else []
        if len(parts) >= 2:
            return (parts[0][0] + parts[-1][0]).upper()
        elif len(parts) == 1:
            return parts[0][:2].upper()
        return '??'

    @property
    def age(self):
        dob = self._data.get('date_of_birth')
        if not dob:
            return None
        try:
            from datetime import date
            d = date.fromisoformat(str(dob)[:10])
            today = date.today()
            return today.year - d.year - ((today.month, today.day) < (d.month, d.day))
        except Exception:
            return None


def wrap(row):
    """Wrap a single sqlite3.Row in a RowProxy."""
    if row is None:
        return None
    if isinstance(row, RowProxy):
        return row
    return RowProxy(row)

def wrap_list(rows):
    """Wrap a list of sqlite3.Rows in RowProxies."""
    if rows is None:
        return []
    return [wrap(r) for r in rows]
