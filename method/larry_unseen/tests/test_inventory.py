import inventory as inv

ROWS = [
    ["timestamp", "original", "mimetype", "statuscode", "digest", "length"],
    ["20170105000000", "http://www.ireallytrade.com/resources/images/forecastimages/Natural-2017.png", "image/png", "200", "AAA", "50000"],
    ["20180105000000", "http://www.ireallytrade.com/resources/images/forecastimages/Natural-2017.png", "image/png", "200", "AAA", "50000"],
    ["20240105000000", "http://ireallytrade.com/resources/images/forecastimages/Natural-2024.png", "image/png", "200", "BBB", "50000"],
    ["20200105000000", "http://ireallytrade.com/resources/images/forecastimages/2020cover165x214ps.jpg", "image/jpeg", "200", "CCC", "9000"],
    ["20260105000000", "http://ireallytrade.com/resources/images/forecastimages/Natural-2026.png", "image/png", "200", "DDD", "50000"],
    ["20190105000000", "http://ireallytrade.com/resources/images/forecastimages/Chart-12-2019.png", "image/png", "200", "EEE", "50000"],
    ["20190105000000", "http://ireallytrade.com/resources/images/forecastimages/Natural-2019.png", "text/html", "404", "FFF", "500"],
]


def test_parse_dedupes_by_filename_keeps_earliest():
    items = inv.parse(ROWS)
    names = [i["name"] for i in items]
    assert names.count("Natural-2017.png") == 1
    first = next(i for i in items if i["name"] == "Natural-2017.png")
    assert first["timestamp"] == "20170105000000"


def test_rules():
    items = {i["name"]: i for i in inv.classify(inv.parse(ROWS), seen_hashes=set())}
    assert items["Natural-2017.png"]["use"] is True
    assert items["Natural-2017.png"]["market"] == "DJIA"
    assert items["Natural-2024.png"]["reason"] == "2023년 이후"
    assert items["2020cover165x214ps.jpg"]["reason"] == "표지"
    assert items["Natural-2026.png"]["reason"] == "이미 본 파일"
    assert items["Chart-12-2019.png"]["use"] is False
    assert items["Chart-12-2019.png"]["reason"] == "시장 미상"
    assert "Natural-2019.png" not in items  # 404 는 목록에서 빠진다


def test_wayback_raw_url():
    url = inv.raw_url({"timestamp": "20170105000000",
                       "original": "http://www.ireallytrade.com/x/Natural-2017.png"})
    assert url == "https://web.archive.org/web/20170105000000id_/http://www.ireallytrade.com/x/Natural-2017.png"
