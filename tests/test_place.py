"""Rules for reading a State from a printed address (deviation D12)."""
import os
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "src"))
import l1_fallback as fb  # noqa: E402

M = fb.Matcher(os.path.join(REPO, "data", "state_units.csv"), os.path.join(REPO, "data", "city_units.csv"))


@pytest.mark.parametrize("address,units", [
    ("Lovely Professional University, Jalandhar-Delhi G.T. Road, Jalandhar, Punjab India", ["Punjab"]),
    ("Department of Microbiology, Punjab University, Chandigarh, India", ["Chandigarh"]),
    ("University Centre for Research, Chandigarh University, Mohali, Punjab, India", ["Punjab"]),
    ("Berhampur University, Bhanja Bihar, Berhampur, Odisha, 760007, India. first.author@example.com", ["Odisha"]),
    ("CMC, Vellore, Tamil Nadu, Department of Microbiology (AK), AIIMS, New Delhi, India", ["Tamil Nadu", "Delhi"]),
    ("NCL, Pune, 411008, Maharashtra, India; AcSIR, Ghaziabad, 201002, India", ["Maharashtra", "Uttar Pradesh"]),
    ("Khwaja Fareed University, Rahim Yar Khan, Punjab, Pakistan", []),
    ("Institute of Child Health, NOIDA, India", ["Uttar Pradesh"]),
    ("College of Veterinary Science, Tirupathi, Andhra pradesh, India", ["Andhra Pradesh"]),
    ("Salem Hospital, Salem, Massachusetts, USA", []),
    ("College of Arts, India. anand@example.org", []),
])
def test_place(address, units):
    assert M.place(address) == units


def authorship(address, *inst):
    return {"institutions": [{"id": i, "country_code": "IN", "lineage": lin} for i, lin in inst],
            "affiliations": [{"raw_affiliation_string": address, "institution_ids": [i for i, _ in inst]}]}


REGION = {"ICAR": "Delhi", "IVRI": "Uttar Pradesh"}.get
IVRI = [("ICAR", ["ICAR"]), ("IVRI", ["IVRI", "ICAR"])]


def test_station_uses_printed_city():
    a = authorship("Eastern Regional Station, ICAR-Indian Veterinary Research Institute, Kolkata 700 037", *IVRI)
    assert fb.locate_authorship(a, M, REGION) == [("West Bengal", "printed")]


def test_parent_dropped_when_no_place_is_printed():
    a = authorship("ICAR-Indian Veterinary Research Institute", *IVRI)
    assert fb.locate_authorship(a, M, REGION) == [("Uttar Pradesh", "institution")]


def test_old_andhra_address():
    a = authorship("College of Veterinary Science, Rajendranagar, Hyderabad, Andhra Pradesh, India")
    assert fb.locate_authorship(a, M, REGION, "2010") == [("Telangana", "printed")]
    assert fb.locate_authorship(a, M, REGION, "2020") == [("Andhra Pradesh", "printed")]
