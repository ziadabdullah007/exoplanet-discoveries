
import csv
import json
import xml.etree.ElementTree as ET

from pathlib import Path
from datetime import datetime, timezone


# ============================================================
# 1. PROJECT CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INVENTORY_FILE = (
    PROJECT_ROOT / "data" / "interim" / "xml_inventory.json"
)

RAW_DIR = (
    PROJECT_ROOT / "data" / "raw" / "xml" / "snapshots"
)

OUTPUT_FILE = (
    PROJECT_ROOT / "data" / "interim" / "xml_planets.csv"
)

ERROR_LOG = (
    PROJECT_ROOT / "logs" / "xml_parse_errors.csv"
)


# ============================================================
# 2. OUTPUT SCHEMA
# ============================================================

FIELDS = [
    # Shared project schema
    "planet_name",
    "normalized_planet_name",
    "host_star",
    "discovery_year",
    "discovery_method",
    "mass_jupiter",
    "radius_jupiter",
    "orbital_period_days",
    "distance_ly",
    "source",

    # Source lineage
    "source_record_id",
    "source_file_or_url",
    "retrieved_at_utc",

    # System information
    "system_name",
    "right_ascension",
    "declination",
    "system_distance_pc",
    "constellation",

    # Host star information
    "host_object_type",
    "host_star_aliases",
    "host_star_mass_solar",
    "host_star_radius_solar",
    "host_star_temperature_k",
    "host_star_metallicity",
    "host_star_spectral_type",
    "host_star_age_gyr",
    "host_star_mag_v",

    # Planet information
    "planet_aliases",
    "planet_list",
    "planet_temperature_k",
    "semimajor_axis_au",
    "eccentricity",
    "inclination_deg",
    "periastron_deg",
    "periastron_time_bjd",
    "longitude_deg",
    "ascending_node_deg",
    "discovery_last_update",
    "is_transiting",
    "description",

    # Measurement metadata
    "mass_error_minus",
    "mass_error_plus",
    "mass_type",
    "mass_upper_limit",
    "mass_unit",

    "radius_error_minus",
    "radius_error_plus",
    "radius_upper_limit",
    "radius_unit",

    "period_error_minus",
    "period_error_plus",

    
]


# ============================================================
# 3. BASIC XML HELPERS
# ============================================================

def direct_text(element, tag):

    child = element.find(tag)

    if child is None:
        return None

    value = child.text

    if value is None:
        return None

    value = value.strip()

    return value if value else None


def direct_names(element):

    return [
        child.text.strip()
        for child in element.findall("name")
        if child.text and child.text.strip()
    ]


def to_number(value):

    if value is None:
        return None

    try:
        return float(value.strip())
    except (ValueError, AttributeError):
        return None


def to_integer(value):

    number = to_number(value)

    if number is None or not number.is_integer():
        return None

    return int(number)


def measurement(element, tag):

    node = element.find(tag)

    if node is None:
        return {
            "value": None,
            "error_minus": None,
            "error_plus": None,
            "upper_limit": None,
            "unit": None,
            "type": None
        }

    return {
        "value": to_number(node.text),
        "error_minus": to_number(
            node.attrib.get("errorminus")
        ),
        "error_plus": to_number(
            node.attrib.get("errorplus")
        ),
        "upper_limit": to_number(
            node.attrib.get("upperlimit")
        ),
        "unit": node.attrib.get("unit"),
        "type": node.attrib.get("type")
    }


# ============================================================
# 4. INVENTORY AND SNAPSHOT
# ============================================================

def load_inventory():

    if not INVENTORY_FILE.exists():
        raise FileNotFoundError(
            f"Inventory not found: {INVENTORY_FILE}"
        )

    with open(
        INVENTORY_FILE,
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


def get_snapshot_directory(inventory):

    timestamp = inventory["retrieved_at_utc"]

    date_object = datetime.fromisoformat(
        timestamp.replace("Z", "+00:00")
    )

    snapshot_name = date_object.strftime(
        "%Y%m%dT%H%M%SZ"
    )

    return RAW_DIR / snapshot_name


# ============================================================
# 5. STAR INFORMATION
# ============================================================

def extract_star(star):

    mass = measurement(star, "mass")
    radius = measurement(star, "radius")

    return {
        "name": direct_text(star, "name"),
        "aliases": direct_names(star),

        "mass": mass["value"],
        "radius": radius["value"],

        "temperature": to_number(
            direct_text(star, "temperature")
        ),

        "metallicity": to_number(
            direct_text(star, "metallicity")
        ),

        "spectral_type": direct_text(
            star, "spectraltype"
        ),

        "age": to_number(
            direct_text(star, "age")
        ),

        "mag_v": to_number(
            direct_text(star, "magV")
        )
    }


# ============================================================
# 6. PLANET EXTRACTION
# ============================================================

def extract_planet(
    planet,
    system_info,
    host_info,
    relative_path,
    planet_index,
    retrieved_at
):

    mass = measurement(planet, "mass")
    radius = measurement(planet, "radius")
    period = measurement(planet, "period")

    aliases = direct_names(planet)

    planet_name = aliases[0] if aliases else None

    source_url = (
        "https://github.com/"
        "OpenExoplanetCatalogue/"
        "open_exoplanet_catalogue/blob/master/"
        + relative_path
    )

    record = {

        # Shared schema
        "planet_name": planet_name,

        # Reserved for Team 2 normalization
        "normalized_planet_name": None,

        "host_star": host_info.get("name"),

        "discovery_year": to_integer(
            direct_text(planet, "discoveryyear")
        ),

        "discovery_method": direct_text(
            planet, "discoverymethod"
        ),

        "mass_jupiter": mass["value"],
        "radius_jupiter": radius["value"],
        "orbital_period_days": period["value"],

        # Not converted: Team 3 owns transformations
        "distance_ly": None,

        "source": "xml",

        # Lineage
        "source_record_id": (
            f"{relative_path}::planet_{planet_index}"
        ),

        "source_file_or_url": source_url,
        "retrieved_at_utc": retrieved_at,

        # System
        "system_name": system_info["name"],
        "right_ascension": system_info["ra"],
        "declination": system_info["dec"],
        "system_distance_pc": system_info["distance_pc"],
        "constellation": system_info["constellation"],

        # Host star
        "host_object_type": host_info.get("type"),
        "host_star_aliases": json.dumps(
            host_info.get("aliases", []),
            ensure_ascii=False
        ),

        "host_star_mass_solar": host_info.get("mass"),
        "host_star_radius_solar": host_info.get("radius"),
        "host_star_temperature_k": host_info.get("temperature"),
        "host_star_metallicity": host_info.get("metallicity"),
        "host_star_spectral_type": host_info.get("spectral_type"),
        "host_star_age_gyr": host_info.get("age"),
        "host_star_mag_v": host_info.get("mag_v"),

        # Planet details
        "planet_aliases": json.dumps(
            aliases,
            ensure_ascii=False
        ),

        "planet_list": direct_text(planet, "list"),

        "planet_temperature_k": to_number(
            direct_text(planet, "temperature")
        ),

        "semimajor_axis_au": to_number(
            direct_text(planet, "semimajoraxis")
        ),

        "eccentricity": to_number(
            direct_text(planet, "eccentricity")
        ),

        "inclination_deg": to_number(
            direct_text(planet, "inclination")
        ),

        "periastron_deg": to_number(
            direct_text(planet, "periastron")
        ),

        "periastron_time_bjd": to_number(
            direct_text(planet, "periastrontime")
        ),

        "longitude_deg": to_number(
            direct_text(planet, "longitude")
        ),

        "ascending_node_deg": to_number(
            direct_text(planet, "ascendingnode")
        ),

        "discovery_last_update": direct_text(
            planet, "lastupdate"
        ),

        "is_transiting": direct_text(
            planet, "istransiting"
        ),

        "description": direct_text(
            planet, "description"
        ),

        # Measurement metadata
        "mass_error_minus": mass["error_minus"],
        "mass_error_plus": mass["error_plus"],
        "mass_type": mass["type"],
        "mass_upper_limit": mass["upper_limit"],
        "mass_unit": mass["unit"] or "Jupiter masses",

        "radius_error_minus": radius["error_minus"],
        "radius_error_plus": radius["error_plus"],
        "radius_upper_limit": radius["upper_limit"],
        "radius_unit": radius["unit"] or "Jupiter radii",

        "period_error_minus": period["error_minus"],
        "period_error_plus": period["error_plus"],

       
    }

    return record


# ============================================================
# 7. RECURSIVE SYSTEM TRAVERSAL
# ============================================================

def extract_system_records(
    root,
    relative_path,
    retrieved_at
):

    system_info = {
        "name": direct_text(root, "name"),
        "ra": direct_text(root, "rightascension"),
        "dec": direct_text(root, "declination"),
        "distance_pc": to_number(
            direct_text(root, "distance")
        ),
        "constellation": direct_text(
            root, "constellation"
        )
    }

    records = []

    planet_index = 0

    def walk(element, host_info):

        nonlocal planet_index

        tag = element.tag.lower()

        current_host = host_info

        if tag == "star":

            current_host = extract_star(element)

            current_host["type"] = "star"

        elif tag == "binary":

            binary_name = direct_text(element, "name")

            current_host = {
                "name": binary_name,
                "aliases": direct_names(element),
                "type": "binary",
                "mass": None,
                "radius": None,
                "temperature": None,
                "metallicity": None,
                "spectral_type": None,
                "age": None,
                "mag_v": None
            }

        if tag == "planet":

            planet_index += 1

            records.append(
                extract_planet(
                    element,
                    system_info,
                    current_host,
                    relative_path,
                    planet_index,
                    retrieved_at
                )
            )

            return

        for child in element:

            walk(child, current_host)

    for child in root:

        walk(child, {
            "name": None,
            "aliases": [],
            "type": "system",
            "mass": None,
            "radius": None,
            "temperature": None,
            "metallicity": None,
            "spectral_type": None,
            "age": None,
            "mag_v": None
        })

    return records


# ============================================================
# 8. PARSE ONE XML FILE
# ============================================================

def parse_file(file_path, relative_path, retrieved_at):

    tree = ET.parse(file_path)

    root = tree.getroot()

    if root.tag.lower() != "system":

        raise ValueError(
            f"Unexpected XML root: {root.tag}"
        )

    return extract_system_records(
        root,
        relative_path,
        retrieved_at
    )


# ============================================================
# 9. MAIN PARSER
# ============================================================

def parse_all_xml():

    print("\n" + "=" * 65)
    print("TEAM 1 - XML PARSER")
    print("=" * 65)

    inventory = load_inventory()

    snapshot_dir = get_snapshot_directory(inventory)

    retrieved_at = inventory["retrieved_at_utc"]

    if not snapshot_dir.exists():

        raise FileNotFoundError(
            f"Snapshot directory not found: {snapshot_dir}"
        )

    all_records = []
    errors = []

    xml_files = sorted(
        snapshot_dir.rglob("*.xml")
    )

    expected_files = inventory["total_xml_files"]

    print(f"\n[INFO] Expected XML files: {expected_files}")
    print(f"[INFO] Found XML files: {len(xml_files)}")

    if len(xml_files) != expected_files:

        raise ValueError(
            "Snapshot file count does not match inventory. "
            "Parser stopped to avoid incomplete output."
        )

    for index, file_path in enumerate(xml_files, start=1):

        relative_path = file_path.relative_to(
            snapshot_dir
        ).as_posix()

        try:

            records = parse_file(
                file_path,
                relative_path,
                retrieved_at
            )

            all_records.extend(records)

        except Exception as error:

            errors.append({
                "file_name": relative_path,
                "error": str(error)
            })

        if index % 100 == 0 or index == len(xml_files):

            print(
                f"[PROGRESS] {index}/{len(xml_files)} "
                f"| Planet records: {len(all_records)} "
                f"| Parse errors: {len(errors)}"
            )

    # Save interim output

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=FIELDS,
            extrasaction="ignore"
        )

        writer.writeheader()

        writer.writerows(all_records)

    # Save parse errors

    ERROR_LOG.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        ERROR_LOG,
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=["file_name", "error"]
        )

        writer.writeheader()

        writer.writerows(errors)

    # Summary

    print("\n" + "=" * 65)
    print("XML PARSING SUMMARY")
    print("=" * 65)

    print(f"XML files processed : {len(xml_files)}")
    print(f"Planet records      : {len(all_records)}")
    print(f"Parse errors        : {len(errors)}")

    print(f"\nCSV output: {OUTPUT_FILE}")
    print(f"Error log: {ERROR_LOG}")

    if errors:

        print(
            "\n[WARNING] Some XML files could not be parsed."
        )

    else:

        print(
            "\n[SUCCESS] ALL XML FILES PARSED."
        )

    print("=" * 65)

    return all_records, errors


# ============================================================
# 10. EXECUTION
# ============================================================

if __name__ == "__main__":

    parse_all_xml()
