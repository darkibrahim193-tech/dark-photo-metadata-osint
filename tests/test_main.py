"""Tests for DARK PHOTO METADATA OSINT v4.0.4.

All network is mocked — no live calls. Sample photos are generated
in-memory with Pillow, so the tests never touch a real person's photo.
"""
import io
import json
import os
import sys

import pytest
from PIL import Image
from PIL.ExifTags import IFD

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import main as tool


# ------------------------------------------------------------ helpers
def make_image(path, with_exif=True, gps=True):
    img = Image.new("RGB", (64, 48), "navy")
    if not with_exif:
        img.save(path, format="JPEG")
        return path
    exif = Image.Exif()
    exif[271] = "Canon"
    exif[272] = "Canon EOS 5D Mark IV"
    exif[305] = "Adobe Lightroom 7.0"
    exif[306] = "2026:11:15 14:32:10"
    exif[36867] = "2026:11:15 14:30:00"
    exif[34855] = 400
    exif[33434] = 0.004
    exif[33437] = 2.8
    exif[37386] = 50.0
    exif[42036] = "EF 50mm f/1.8 STM"
    if gps:
        exif[IFD.GPSInfo] = {
            1: "N", 2: (37.0, 46.0, 30.0),
            3: "E", 4: (122.0, 25.0, 10.0),
            5: 0, 6: 15.0,
            29: "2026:11:15",
        }
    img.save(path, format="JPEG", exif=exif)
    return path


@pytest.fixture
def photo_with_exif(tmp_path):
    return make_image(str(tmp_path / "with.jpg"), with_exif=True, gps=True)


@pytest.fixture
def photo_no_gps(tmp_path):
    return make_image(str(tmp_path / "nogps.jpg"), with_exif=True, gps=False)


@pytest.fixture
def photo_clean(tmp_path):
    return make_image(str(tmp_path / "clean.jpg"), with_exif=False)


# ------------------------------------------------------------ GPS math
def test_dms_north_east():
    assert tool.dms_to_decimal((37.0, 46.0, 30.0), "N") == 37.775
    assert tool.dms_to_decimal((122.0, 25.0, 10.0), "E") == 122.419444


def test_dms_south_west_negative():
    assert tool.dms_to_decimal((37.0, 46.0, 30.0), "S") == -37.775
    assert tool.dms_to_decimal((122.0, 25.0, 10.0), "W") == -122.419444


def test_dms_zero():
    assert tool.dms_to_decimal((0, 0, 0), "N") == 0.0


def test_dms_invalid():
    assert tool.dms_to_decimal(None, "N") is None
    assert tool.dms_to_decimal((37.0, 46.0), "N") is None
    assert tool.dms_to_decimal(("x", 0, 0), "N") is None
    assert tool.dms_to_decimal((37.0, 46.0, 30.0), None) == 37.775


def test_to_float():
    assert tool._to_float(5) == 5.0
    assert tool._to_float("3.5") == 3.5
    assert tool._to_float("nope") is None
    assert tool._to_float(None) is None


# ------------------------------------------------------------ grades
@pytest.mark.parametrize("score,grade", [
    (0, "A+"), (5, "A+"), (10, "A"), (19, "A"), (20, "B"),
    (39, "B"), (40, "C"), (59, "C"), (60, "D"), (74, "D"),
    (75, "E"), (89, "E"), (90, "F"), (100, "F"),
])
def test_grades(score, grade):
    assert tool.grade_for(score) == grade


def test_verdicts():
    assert "SAFE" in tool.verdict_for(0)
    assert "LOW RISK" in tool.verdict_for(15)
    assert "AT RISK" in tool.verdict_for(50)
    assert "HIGH RISK" in tool.verdict_for(90)


# ------------------------------------------------------------ extraction
def test_extract_with_exif(photo_with_exif):
    meta = tool.extract_metadata(photo_with_exif)
    assert meta["exif"]["Camera Make"] == "Canon"
    assert meta["exif"]["Camera Model"] == "Canon EOS 5D Mark IV"
    assert meta["exif"]["Software"] == "Adobe Lightroom 7.0"
    assert meta["exif"]["Date & Time Original"] == "2026:11:15 14:30:00"
    assert meta["exif"]["ISO Speed"] == 400
    assert meta["exif"]["Lens Model"] == "EF 50mm f/1.8 STM"
    assert meta["latitude"] == 37.775
    assert meta["longitude"] == 122.419444
    assert meta["altitude"] == 15.0
    assert meta["file"]["format"] == "JPEG"
    assert meta["file"]["width"] == 64
    assert meta["file"]["height"] == 48
    assert meta["file"]["size_bytes"] > 0


def test_extract_no_gps(photo_no_gps):
    meta = tool.extract_metadata(photo_no_gps)
    assert meta["latitude"] is None
    assert meta["longitude"] is None
    assert meta["exif"]["Camera Make"] == "Canon"


def test_extract_clean_photo(photo_clean):
    meta = tool.extract_metadata(photo_clean)
    assert meta["exif"] == {}
    assert meta["latitude"] is None
    assert meta["gps"] == {}
    assert meta["file"]["format"] == "JPEG"


def test_extract_missing_file():
    with pytest.raises(FileNotFoundError):
        tool.extract_metadata("/tmp/does-not-exist-photo.jpg")


def test_extract_unsupported_type(tmp_path):
    bad = tmp_path / "notes.txt"
    bad.write_text("hello")
    with pytest.raises(ValueError):
        tool.extract_metadata(str(bad))


def test_extract_png_no_exif(tmp_path):
    path = str(tmp_path / "pic.png")
    Image.new("RGB", (10, 10), "green").save(path, format="PNG")
    meta = tool.extract_metadata(path)
    assert meta["file"]["format"] == "PNG"
    assert meta["exif"] == {}


def test_maps_link():
    link = tool.maps_link(37.775, 122.419444)
    assert link == "https://maps.google.com/?q=37.775,122.419444"


# ------------------------------------------------------------ geocode (mocked)
class FakeResponse:
    def __init__(self, status=200, payload=None):
        self.status_code = status
        self._payload = payload or {}

    def json(self):
        return self._payload


def test_reverse_geocode_success(monkeypatch):
    def fake_get(url, params=None, headers=None, timeout=None):
        assert "nominatim.openstreetmap.org" in url
        assert params["lat"] == 37.775
        assert params["lon"] == 122.419444
        assert timeout == 10
        return FakeResponse(200, {"display_name": "San Francisco, California"})
    monkeypatch.setattr(tool.requests, "get", fake_get)
    assert tool.reverse_geocode(37.775, 122.419444) == "San Francisco, California"


def test_reverse_geocode_http_error(monkeypatch):
    monkeypatch.setattr(tool.requests, "get",
                        lambda *a, **k: FakeResponse(500, {}))
    assert tool.reverse_geocode(1.0, 2.0) is None


def test_reverse_geocode_network_down(monkeypatch):
    def boom(*a, **k):
        raise ConnectionError("no network")
    monkeypatch.setattr(tool.requests, "get", boom)
    assert tool.reverse_geocode(1.0, 2.0) is None


def test_reverse_geocode_no_name(monkeypatch):
    monkeypatch.setattr(tool.requests, "get",
                        lambda *a, **k: FakeResponse(200, {}))
    assert tool.reverse_geocode(1.0, 2.0) is None


# ------------------------------------------------------------ scoring
def _base_meta(**overrides):
    meta = {
        "exif": {}, "gps": {}, "latitude": None, "longitude": None,
        "altitude": None, "has_thumbnail": False, "has_makernote": False,
        "xmp_present": False, "iptc_present": False,
    }
    meta.update(overrides)
    return meta


def test_score_clean_photo():
    result = tool.analyze(_base_meta())
    assert result["score"] == 0
    assert result["grade"] == "A+"
    assert "SAFE" in result["verdict"]
    assert result["findings"] == []


def test_score_gps_only():
    result = tool.analyze(_base_meta(latitude=1.0, longitude=2.0))
    assert result["score"] == 40
    assert result["grade"] == "C"
    assert any(f["key"] == "gps" for f in result["findings"])


def test_score_full_exif_photo(photo_with_exif):
    meta = tool.extract_metadata(photo_with_exif)
    result = tool.analyze(meta)
    # gps 40 + datetime 15 + device 10 + software 5 = 70
    assert result["score"] == 70
    assert result["grade"] == "D"
    assert "AT RISK" in result["verdict"]


def test_score_capped_at_100():
    meta = _base_meta(
        latitude=1.0, longitude=2.0,
        exif={"Date & Time Original": "2026:01:01 00:00:00",
              "Camera Make": "X", "Camera Model": "Y",
              "Software": "Z", "Body Serial Number": "SN1",
              "Artist": "Someone", "User Comment": "secret"},
        has_thumbnail=True, has_makernote=True, xmp_present=True)
    result = tool.analyze(meta)
    assert result["score"] <= 100
    assert result["score"] == 100  # 40+15+10+5+15+10+10+5+5+5 = 120 -> capped


def test_score_serial_number():
    meta = _base_meta(exif={"Body Serial Number": "SN123"})
    result = tool.analyze(meta)
    assert result["score"] == 15
    assert any(f["key"] == "serial" for f in result["findings"])


def test_score_thumbnail_and_makernote():
    meta = _base_meta(has_thumbnail=True, has_makernote=True)
    result = tool.analyze(meta)
    assert result["score"] == 20


def test_score_xmp():
    meta = _base_meta(xmp_present=True)
    result = tool.analyze(meta)
    assert result["score"] == 5


# ------------------------------------------------------------ reports
def test_build_report(photo_with_exif, monkeypatch):
    monkeypatch.setattr(tool.requests, "get",
                        lambda *a, **k: FakeResponse(200, {"display_name": "Test City"}))
    report = tool.analyze_photo(photo_with_exif, verbose=False)
    assert report["tool"] == tool.TOOL_NAME
    assert report["version"] == "4.0.4"
    assert report["developer"] == "DRAK HEX"
    assert report["latitude"] == 37.775
    assert report["place_name"] == "Test City"
    assert report["maps_link"] == "https://maps.google.com/?q=37.775,122.419444"
    assert report["risk"]["score"] == 70


def test_build_report_no_network(photo_with_exif, monkeypatch):
    def boom(*a, **k):
        raise ConnectionError("offline")
    monkeypatch.setattr(tool.requests, "get", boom)
    report = tool.analyze_photo(photo_with_exif, verbose=False)
    assert report["place_name"] is None
    assert report["latitude"] == 37.775  # coordinates still shown
    assert report["risk"]["score"] == 70


def test_report_txt_contents(photo_clean):
    meta = tool.extract_metadata(photo_clean)
    report = tool.build_report(meta, tool.analyze(meta))
    text = tool.report_txt(report)
    assert "DARK PHOTO METADATA OSINT v4.0.4" in text
    assert "Developer : DRAK HEX" in text
    assert "No EXIF metadata found" in text
    assert "No GPS coordinates" in text
    assert "Score      : 0/100" in text
    assert "Ethical use only" in text


def test_report_json_roundtrip(photo_with_exif):
    meta = tool.extract_metadata(photo_with_exif)
    report = tool.build_report(meta, tool.analyze(meta))
    data = json.loads(tool.report_json(report))
    assert data["version"] == "4.0.4"
    assert data["developer"] == "DRAK HEX"
    assert data["latitude"] == 37.775
    assert data["risk"]["score"] == 70


# ------------------------------------------------------------ strip
def test_strip_removes_exif(photo_with_exif, tmp_path):
    out_path = str(tmp_path / "stripped.jpg")
    result = tool.strip_metadata(photo_with_exif, out_path)
    assert result == out_path
    assert os.path.isfile(out_path)
    meta = tool.extract_metadata(out_path)
    assert meta["exif"] == {}
    assert meta["latitude"] is None
    # original untouched
    assert tool.extract_metadata(photo_with_exif)["exif"]


def test_strip_default_name(photo_clean, tmp_path):
    import shutil
    src = str(tmp_path / "pic.jpg")
    shutil.copy(photo_clean, src)
    result = tool.strip_metadata(src)
    assert result == str(tmp_path / "pic_clean.jpg")
    assert os.path.isfile(result)


def test_strip_missing_file():
    with pytest.raises(FileNotFoundError):
        tool.strip_metadata("/tmp/no-such-photo.jpg")


# ------------------------------------------------------------ CLI
def test_cli_version(capsys):
    assert tool.main(["--version"]) == 0
    assert "4.0.4" in capsys.readouterr().out


def test_cli_json_output(photo_with_exif, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(tool.requests, "get",
                        lambda *a, **k: FakeResponse(200, {"display_name": "X"}))
    out_file = str(tmp_path / "report.json")
    code = tool.main([photo_with_exif, "--json", "--output", out_file,
                      "--no-color"])
    assert code == 0
    data = json.loads(open(out_file, encoding="utf-8").read())
    assert data["risk"]["score"] == 70
    assert data["developer"] == "DRAK HEX"
    # --json also prints the JSON report to stdout
    stdout = capsys.readouterr().out
    assert '"latitude": 37.775' in stdout


def test_cli_txt_output_file(photo_clean, tmp_path):
    out_file = str(tmp_path / "report.txt")
    assert tool.main([photo_clean, "--output", out_file, "--no-color"]) == 0
    text = open(out_file, encoding="utf-8").read()
    assert "Score      : 0/100" in text
    assert "DRAK HEX" in text


def test_cli_strip(photo_with_exif, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert tool.main([photo_with_exif, "--strip", "--no-color"]) == 0
    assert os.path.isfile(str(tmp_path / "with_clean.jpg"))


def test_cli_missing_file():
    assert tool.main(["/tmp/no-such-photo.jpg", "--no-color"]) == 1


def test_cli_no_geocode(photo_with_exif, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("geocode must not be called")
    monkeypatch.setattr(tool.requests, "get", boom)
    report = tool.analyze_photo(photo_with_exif, do_geocode=False, verbose=False)
    assert report["place_name"] is None
    assert report["latitude"] == 37.775


def test_cli_help(capsys):
    with pytest.raises(SystemExit) as exc:
        tool.main(["--help"])
    assert exc.value.code == 0


# ------------------------------------------------------------ banner / identity
def test_banner_credits(capsys):
    tool.show_banner()
    text = capsys.readouterr().out
    assert "DRAK HEX" in text
    assert "Black Hat Hacker" in text
    assert "4.0.4" in text
    assert "DARK PHOTO METADATA OSINT" in text


def test_constants():
    assert tool.VERSION == "4.0.4"
    assert tool.DEVELOPER == "DRAK HEX"
    assert tool.DEVELOPER_TITLE == "Black Hat Hacker"
    assert "DRAK HEX" in tool.ORDERED_BY
    assert tool.DEV_TELEGRAM == "https://t.me/DrakHex"
    assert "61594039323174" in tool.DEV_FACEBOOK
    assert tool.GITHUB.startswith("https://github.com/darkibrahim193-tech/")
