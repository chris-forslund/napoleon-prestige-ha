"""Pure-Python helpers with no Home Assistant imports, so they can be unit tested anywhere.

Safety rules live here:
  * allowed_request(): only GET, plus the single sign-in POST. There is no code path that writes a property or sends a command.
  * Temperatures come from the grill in Celsius. An exact 0 on the grill probe means "not measuring", and 4095 is a "no target" sentinel."""
import ast, datetime, io, json, math, zipfile

LOGIN_URL = "https://user-field.aylanetworks.com/users/sign_in.json"
DATA_URL = "https://ads-field.aylanetworks.com/apiv1/"
PYPI_JSON = "https://pypi.org/pypi/pynapoleon/0.0.5/json"
WHEEL_NAME = "pynapoleon-0.0.5-py3-none-any.whl"
WHEEL_SHA256 = "453521fe370777597355785648f8d5818f76c005dd172583d0e545ef7cdc09a6"
WHEEL_HOST = "https://files.pythonhosted.org/"


def allowed_request(method, url):
    """True only for GET on the Ayla data host, GET on PyPI metadata/wheel, and the one login POST."""
    if method == "POST":
        return url == LOGIN_URL
    if method == "GET":
        return url.startswith(DATA_URL) or url == PYPI_JSON or url.startswith(WHEEL_HOST)
    return False


def parse_stamp(s):
    if not isinstance(s, str):
        return None
    try:
        d = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d.timestamp() if d.tzinfo else None


def props_of(rows):
    """Normalise Ayla property rows. A property name that appears twice is dropped entirely, since the right one cannot be known."""
    out, seen, dup = {}, set(), set()
    for row in rows if isinstance(rows, list) else []:
        p = row.get("property", row) if isinstance(row, dict) else None
        if not isinstance(p, dict) or not isinstance(p.get("name"), str):
            continue
        name = p["name"].split(":")[-1].upper()
        if name in seen:
            dup.add(name)
            continue
        seen.add(name)
        val = p.get("value")
        if isinstance(val, str) and val[:1] in '[{"-0123456789tfn':
            try:
                val = json.loads(val)
            except ValueError:
                pass
        out[name] = {"value": val, "ts": parse_stamp(p.get("data_updated_at"))}
    for n in dup:
        out.pop(n, None)
    return out


def temp_c(value, lo, hi, zero_missing=False):
    """Celsius number in range, else None. bool, NaN, inf, text and the 4095 sentinel are rejected."""
    if type(value) not in (int, float) or not math.isfinite(value) or (zero_missing and value == 0):
        return None
    return float(value) if lo <= value <= hi else None


def reading(props, name, now, lo, hi, zero_missing=False):
    """-> (celsius or None, age in seconds or None). A reading without a usable device timestamp has no age and is not trusted."""
    p = props.get(name)
    if not p:
        return None, None
    return temp_c(p["value"], lo, hi, zero_missing), (None if p["ts"] is None else max(0.0, now - p["ts"]))


def flag(props, name):
    v = (props.get(name) or {}).get("value")
    return None if v is None or isinstance(v, (dict, list, str)) else bool(v)


def raw(props, name):
    v = (props.get(name) or {}).get("value")
    return v


def extract_defaults(wheel_bytes):
    """Read the public Ayla application id and secret as literals from the pinned wheel. Parsed with ast: nothing is imported or run."""
    values = {}
    with zipfile.ZipFile(io.BytesIO(wheel_bytes)) as z:
        for path in z.namelist():
            if not path.startswith("pynapoleon/") or not path.endswith(".py"):
                continue
            for node in ast.walk(ast.parse(z.read(path))):
                if isinstance(node, (ast.Assign, ast.AnnAssign)):
                    target = node.targets[0] if isinstance(node, ast.Assign) else node.target
                    name = getattr(target, "id", "").lower()
                    value = getattr(node.value, "value", None)
                    for key in ("app_id", "app_secret"):
                        if name.endswith(key) and isinstance(value, str) and len(value) > 8 and "eu" not in name.split("_"):
                            values.setdefault(key, set()).add(value)
    if set(values) != {"app_id", "app_secret"} or any(len(v) != 1 for v in values.values()):
        raise ValueError("Could not identify the US application defaults")
    return {k: next(iter(v)) for k, v in values.items()}
