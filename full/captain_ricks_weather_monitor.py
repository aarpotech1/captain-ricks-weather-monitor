"""CAPTAIN RICK'S WEATHER MONITOR — an AARPOTECH program, named and
built at Captain Rick's word (2026-12-23). Monitors the National
Weather Service (api.weather.gov — free, no key) for home base:
Lansing/Holt, Michigan.

One-shot mode prints an honest report of the sky right now: current
conditions from the nearest observation station, the next several
forecast periods off the NWS grid, and EVERY active NWS alert for
this point — warnings, watches, advisories — counted and flagged
plainly. When there are none, it says so. Watch mode polls the
alerts every 10 minutes and calls out each NEW alert the moment it
lands. Detection only — it reports what the Weather Service says;
it does not make weather, and it does not hide alerts. NWS data in,
honest numbers out."""

import json
import sys
import time
import urllib.request

API = "https://api.weather.gov"
UA = {"User-Agent": "AARPOTECH-WeatherMonitor/1.0 (aarpotech1@users.noreply.github.com)",
      "Accept": "application/geo+json"}

# Home base: the ground the Captain stands on.
HOME_LAT, HOME_LON = 42.6915, -84.5484
HOME_NAME = "Lansing/Holt, MI"


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def c_to_f(c):
    return None if c is None else c * 9.0 / 5.0 + 32.0


def kmh_to_mph(k):
    return None if k is None else k * 0.621371


def pa_to_inhg(p):
    return None if p is None else p * 0.0002953


def f1(x, unit=""):
    return "not reported" if x is None else f"{x:.0f}{unit}"


def wind_dir(deg):
    if deg is None:
        return ""
    pts = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
           "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
    return pts[int((deg + 11.25) // 22.5) % 16]


def point_data():
    return get(f"{API}/points/{HOME_LAT},{HOME_LON}")["properties"]


def current_conditions(pt):
    stations = get(pt["observationStations"])
    feats = stations.get("features", [])
    if not feats:
        return None, None
    sid = feats[0]["properties"]["stationIdentifier"]
    sname = feats[0]["properties"].get("name", sid)
    obs = get(f"{API}/stations/{sid}/observations/latest")["properties"]
    return (sid, sname), obs


def alerts():
    data = get(f"{API}/alerts/active?point={HOME_LAT},{HOME_LON}")
    return data.get("features", [])


def fmt_alert(a):
    p = a["properties"]
    return (f"*** {p.get('event', 'ALERT')} *** severity: {p.get('severity', '?')} — "
            f"{p.get('headline') or p.get('instruction') or ''} "
            f"(ends {p.get('ends') or p.get('expires') or '?'})")


def report():
    pt = point_data()
    lines = []
    lines.append(f"--- National Weather Service, as of "
                 f"{time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())} ---")
    lines.append(f"Home base: {HOME_NAME} ({HOME_LAT}, {HOME_LON}) — "
                 f"NWS office {pt['cwa']}, grid {pt['gridId']} {pt['gridX']},{pt['gridY']}, "
                 f"radar {pt['radarStation']}")

    st, obs = current_conditions(pt)
    if obs:
        t = c_to_f(obs["temperature"]["value"])
        dp = c_to_f(obs["dewpoint"]["value"])
        ws = kmh_to_mph(obs["windSpeed"]["value"])
        wg = kmh_to_mph(obs["windGust"]["value"])
        pr = pa_to_inhg(obs["barometricPressure"]["value"])
        hu = obs["relativeHumidity"]["value"]
        lines.append(f"NOW at {st[0]} ({st[1]}), observed {obs.get('timestamp', '?')}:")
        lines.append(f"  {obs.get('textDescription') or '—'} — temp {f1(t, '°F')}, "
                     f"dewpoint {f1(dp, '°F')}, humidity {f1(hu, '%')}")
        wtxt = f"{wind_dir(obs['windDirection']['value'])} at {f1(ws, ' mph')}"
        if wg:
            wtxt += f", gusting {wg:.0f} mph"
        lines.append(f"  Wind {wtxt} — pressure {('%.2f inHg' % pr) if pr else 'not reported'}")
    else:
        lines.append("NOW: no current observation available from the nearest station.")

    fc = get(pt["forecast"])["properties"]["periods"]
    lines.append("FORECAST (next 6 periods):")
    for p in fc[:6]:
        lines.append(f"  {p['name']}: {p['temperature']}°{p['temperatureUnit']} — "
                     f"{p['shortForecast']} — wind {p['windSpeed']} {p['windDirection']}")

    al = alerts()
    if al:
        lines.append(f"ACTIVE ALERTS: {len(al)}")
        for a in al:
            lines.append("  " + fmt_alert(a))
    else:
        lines.append("ACTIVE ALERTS: 0 — no active alerts for home base.")
    return "\n".join(lines), al


def watch(poll_s=600):
    seen = set()
    first = True
    print(f"Watching NWS alerts for {HOME_NAME} every {poll_s // 60} minutes — "
          f"new alerts called out as they land. Ctrl-C to stop.")
    while True:
        try:
            al = alerts()
            for a in al:
                aid = a.get("id")
                if aid in seen:
                    continue
                seen.add(aid)
                if not first:
                    print(f"NEW ALERT: {fmt_alert(a)}", flush=True)
            first = False
        except Exception as ex:
            print(f"alert read failed ({ex}); will retry", flush=True)
        time.sleep(poll_s)


if __name__ == "__main__":
    if "--watch" in sys.argv[1:]:
        watch()
    else:
        text, _ = report()
        print(text)
