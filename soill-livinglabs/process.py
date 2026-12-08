# fetches data from data.europa.eu based on inspire theme 'theme/so'

import requests
import time
from urllib.parse import urlparse
from dotenv import load_dotenv
import sys,time,hashlib,os,json
sys.path.append('utils')
from database import insQry, dbInit, hasSource
from utils import doi_from_url, pid_type, to_schema_org
# Load environment variables from .env file
load_dotenv()

label = 'SOILL-LL'

hasSource(label,'','','SPARQL')

session = requests.Session()

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

API_URL = ""

# PostgreSQL connection string.
# Example:
# postgresql://username:password@localhost:5432/soil2030
# "properties": {
#                 "title": "SOILCRATES-Ireland",
#                 "description": "LL is situated on mineral soils in 3 counties: Clare, Limerick, and Tipperary in the South-West of of Ireland. Across all three counties are significant areas of Fine loamy soils, podzols and clays. Land usage across the region leans heavily towards grasslands for specialist beef and dairying farms, with smaller numbers of tillage and mix crop farms.  Most of the farms across the three counties are conventional in nature, but organic farming has seen an increase across Ireland. A specific challenge is to increase and support soil drainage, decrease use of fertilizers and support biodiversity, via reduced disturbance, improved soil structure, high quality inputs, crop diversity and permanent cover. Increasing soil organic matter levels will support soil biodiversity, soil structure and soil water holding capacity.\nStakeholders: Talamh Beo, Concannon Biofarm, Padraic O'Reilly, Beal Organic farm, Arigna fuels,  Hemp Partnership Ltd., Caimin Jacob Media. TCC, CCC, DAFM",
#                 "type": 65,
#                 "category": "Mission Soil Living Lab",
#                 "financingProject": 3,
#                 "titleProject": "Soilcrates",
#                 "numberOfSites": 15,
#                 "landUse": "Agriculture",
#                 "biogeographical": "Atlantic",
#                 "id": "39",
#                 "link": "livinglab-39",
#                 "TypesSoil": [
#                     "Agriculture"
#                 ],
#                 "color": "#198156",
#                 "country": "Ireland",
#                 "region": [
#                     "Southern"
#                 ]
#             }

DATABASE_URL = os.environ["DATABASE_URL"]

# ---------------------------------------------------------------------------
# Fetch GeoJSON
# ---------------------------------------------------------------------------

def fetch_locations() -> dict[str, Any]:
    response = requests.get(
        API_URL,
        timeout=15,
        headers={
            "Accept": "application/json",
            "User-Agent": "soilwise-livinglab-importer/1.0",
        },
    )

    response.raise_for_status()

    data = response.json()

    if data.get("type") != "FeatureCollection":
        raise ValueError(
            f"Expected GeoJSON FeatureCollection, got: {data.get('type')}"
        )

    return data


def import_locations(geojson: dict[str, Any]) -> int:
    features = geojson.get("features", [])

    inserted = 0

    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:

            for feature in features:
                properties = feature.get("properties") or {}
                geometry = feature.get("geometry")

                location_id = properties.get("id")

                # process  

                row = {
                    "mcf": {"version":"1.0"},
                    "metadata":{
                        "identifier": location_id
                    },
                    "identification":{},
                    "distribution":{}
                    "location_id": str(location_id),
                    "title": properties.get("title"),
                    "country": properties.get("country"),
                    "category": properties.get("category"),
                    "location_type": properties.get("type"),
                    "financing_project": properties.get("financingProject"),
                    "title_project": properties.get("titleProject"),
                    "geometry": Jsonb(geometry) if geometry else None,
                    "feature": Jsonb(feature),
                }

                cur.execute(UPSERT_SQL, row)
                inserted += 1

    return inserted


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print(f"Fetching locations from {API_URL}...")

    geojson = fetch_locations()

    print(
        f"Received {len(geojson.get('features', []))} GeoJSON features."
    )

    count = import_locations(geojson)

    print(f"Imported/updated {count} locations.")


if __name__ == "__main__":
    main()