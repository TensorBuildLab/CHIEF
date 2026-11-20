"""Prepare extra EmuBAS buildings for CHIEF (outside external/Virtual-BAS) with `vbas prepare` machinery.

    python prepare_buildings.py            # -> chief/emubas/buildings/{medium_office,secondary_school,large_office_tampa}

* medium_office      DOE RefBldgMediumOfficeNew2004 (packaged VAV with DX coils + gas heat, Chicago)
* secondary_school   DOE RefBldgSecondarySchoolNew2004 (VAV reheat, chillers/boiler, Chicago)
* large_office_tampa DOE large office re-sized for Tampa FL (hot-humid): design days and location swapped from the
                     Tampa .ddy before preparation, Tampa TMY3 weather.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402,F401  (sets ENERGYPLUS_DIR)
from virtualbas import eplus  # noqa: E402
from virtualbas.model.prepare import PrepareOptions, prepare_model  # noqa: E402

OUT = Path(__file__).resolve().parent / "buildings"
EP = eplus.energyplus_dir()
CHICAGO = EP / "WeatherData" / "USA_IL_Chicago-OHare.Intl.AP.725300_TMY3.epw"


def _objects(text: str, cls: str) -> list[str]:
    """Return IDF objects of class ``cls`` (text from class name to ';')."""
    pat = re.compile(r"^\s*" + re.escape(cls) + r"\s*,.*?;", re.S | re.M | re.I)
    return [m.group(0) for m in pat.finditer(_strip_comments(text))]


def _strip_comments(text: str) -> str:
    return "\n".join(line.split("!")[0] for line in text.splitlines())


def swap_climate(idf: Path, ddy: Path, out: Path, keep=("Ann Htg 99.6% Condns DB", "Ann Clg .4% Condns WB=>MDB")) -> Path:
    src = _strip_comments(idf.read_text(errors="ignore"))
    for cls in ("SizingPeriod:DesignDay", "Site:Location"):
        for o in _objects(src, cls):
            src = src.replace(o, "")
    d = ddy.read_text(errors="ignore")
    add = _objects(d, "Site:Location")[:1]
    for o in _objects(d, "SizingPeriod:DesignDay"):
        if any(k in o for k in keep):
            add.append(o)
    assert len(add) >= 3, f"design days not found in {ddy}"
    out.write_text(src + "\n\n" + "\n\n".join(add) + "\n")
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = {
        "medium_office": (EP / "ExampleFiles" / "RefBldgMediumOfficeNew2004_Chicago.idf", CHICAGO),
        "secondary_school": (EP / "ExampleFiles" / "RefBldgSecondarySchoolNew2004_Chicago.idf", CHICAGO),
    }
    tampa_epw = EP / "WeatherData" / "USA_FL_Tampa.Intl.AP.722110_TMY3.epw"
    src_dir = OUT / "_src"
    src_dir.mkdir(exist_ok=True)
    tampa_idf = swap_climate(common.BUILDING / "source" / "RefBldgLargeOfficeNew2004_Chicago.idf",
                             EP / "WeatherData" / "USA_FL_Tampa.Intl.AP.722110_TMY3.ddy",
                             src_dir / "RefBldgLargeOfficeNew2004_Tampa.idf")
    jobs["large_office_tampa"] = (tampa_idf, tampa_epw)
    for name, (idf, epw) in jobs.items():
        if (OUT / name / "manifest.json").exists():
            print("exists:", name)
            continue
        _, man = prepare_model(idf, epw, OUT / name, PrepareOptions(timesteps_per_hour=12))
        (OUT / name / "building.yaml").write_text(f"name: {name}\ncontrol:\n  profile: baseline\n")
        t = man.topo
        print(f"{name}: zones={len(t.zones)} terminals={len(t.terminals)} air_loops={len(t.air_loops)} "
              f"plant_loops={len(t.plant_loops)}")


if __name__ == "__main__":
    main()
