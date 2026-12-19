"""Pinned public indicative boundaries; never household or invented coordinates."""
import hashlib
import json
from importlib.resources import files

SOURCE = "https://github.com/faeldon/philippines-json-maps/tree/c723de5be61a2445cb1494d4f8c00ec211a30601"
ATTRIBUTION = "NAMRIA and PSA through OCHA COD-AB (CC BY 3.0 IGO); converted by faeldon/philippines-json-maps (MIT). Indicative boundaries, not a legal survey."
SHA256 = "4deb3dc5c5c613f5dbaf747fab314a6d20c18610db205b8a8caf0a0cc6ad510c"


def buyer_boundaries(areas):
    payload = files(__package__).joinpath("panabo.geojson").read_bytes()
    if hashlib.sha256(payload).hexdigest() != SHA256:
        raise ValueError("Pinned public boundary checksum mismatch")
    source = json.loads(payload)
    lookup = {str(a.get("psgc_code")): a["area_id"] for a in areas if a.get("psgc_code")}
    features = []
    for feature in source["features"]:
        p = feature["properties"]
        code = str(p["adm4_psgc"]).zfill(10)
        features.append(dict(type="Feature", properties=dict(psgc_code=code, barangay=p["adm4_en"],
            area_id=lookup.get(code)), geometry=feature["geometry"]))
    return dict(type="FeatureCollection", source_url=SOURCE, source_sha256=SHA256,
        attribution=ATTRIBUTION, crs_name="EPSG:4326", features=features)
