"""Firmware 4.15 (raw version 1039): what changed in the points table and how the integration copes."""
import sys, importlib.util, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, REST_414, REST_415
import harness
harness.install()

spec = importlib.util.spec_from_file_location(
    "nibe_local_api", SRC + "/__init__.py", submodule_search_locations=[SRC])
pkg = importlib.util.module_from_spec(spec); sys.modules["nibe_local_api"] = pkg; spec.loader.exec_module(pkg)

from nibe_local_api import api as napi, catalog, const

results = []
def check(name, cond, detail=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail and not cond else ""))

DATA = catalog.load_data(SRC + "/data.json")
load = lambda path: {int(k): v for k, v in json.load(open(path, encoding="utf-8")).items()}
new, old = load(REST_415), load(REST_414)
infos_new, infos_old = catalog.build_infos(new, DATA), catalog.build_infos(old, DATA)

check("4.15: version register 1039 decodes to 4.15", napi.firmware_version(new) == "4.15")

# --- 22130 "Instantaneous used power": 4.15 says kW / divisor 1000 / 3 decimals, the register holds W
meta = new[22130]["metadata"]
check("4.15 export: point 22130 now reports kW, divisor 1000, 3 decimals (the reason for the override)",
      (meta["unit"], meta["divisor"], meta["decimal"]) == ("kW", 1000, 3), meta)
check("4.15: raw 22130 is watts (1283 in the export), so the divisor stays at 1",
      napi.divisor(22130, new[22130]) == 1 and napi.scaled_value(22130, new[22130]) == new[22130]["value"]["integerValue"])
check("4.15: entity 22130 keeps unit W and device class power (statistics continue)",
      infos_new[22130].unit == "W" and infos_new[22130].device_class == "power" and infos_new[22130].state_class == "measurement",
      (infos_new[22130].unit, infos_new[22130].device_class, infos_new[22130].state_class))
check("4.15: 22130 is the same entity as on 4.14.6 (unit, class, name)",
      all(getattr(infos_new[22130], f) == getattr(infos_old[22130], f) for f in ("unit", "device_class", "state_class", "name", "kind", "enabled")))
check("const: 22130 display decimals pinned to 0", const.DECIMAL_OVERRIDES.get(22130) == 0)
check("old firmware (4.14.6, divisor 1, W) still gives the raw watts",
      napi.scaled_value(22130, old[22130]) == old[22130]["value"]["integerValue"])

# --- everything else is unchanged against 4.14.6, apart from the one new point
changed = {}
for p in set(new) & set(old):
    for f in ("name", "kind", "unit", "device_class", "state_class", "category", "enabled", "live", "options", "reason", "min_raw", "max_raw", "range_note"):
        if getattr(infos_old[p], f) != getattr(infos_new[p], f): changed.setdefault(p, []).append(f)
check("diff vs 4.14.6: no entity definition changed", not changed, changed)
check("diff vs 4.14.6: exactly one new point, 7867 'BF1 EP14 Flow Input'",
      set(new) - set(old) == {7867} and not (set(old) - set(new)), (set(new) - set(old), set(old) - set(new)))
i = infos_new[7867]
check("4.15: new point 7867 is a live flow reading in L/min", i.live and i.unit == "L/min" and i.device_class == "volume_flow_rate", (i.live, i.unit, i.device_class))
check("4.15: 7867 reads the same flow as the existing BF1 sensor (point 58) within 1 L/min",
      abs(napi.scaled_value(7867, new[7867]) - napi.scaled_value(58, new[58])) < 1,
      (napi.scaled_value(7867, new[7867]), napi.scaled_value(58, new[58])))

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
