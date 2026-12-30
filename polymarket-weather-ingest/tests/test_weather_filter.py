from polymarket_weather_ingest.discovery.weather_filter import WeatherFilter


def test_weather_filter_detects_weather_keyword():
    weather_filter = WeatherFilter()
    event = {"title": "Highest temperature in Central Park on Apr 12?"}
    assert weather_filter.is_weather_event(event) is True


def test_weather_filter_rejects_non_weather_event():
    weather_filter = WeatherFilter()
    event = {"title": "Will candidate X win?"}
    assert weather_filter.is_weather_event(event) is False


def test_weather_filter_rejects_geopolitical_event():
    weather_filter = WeatherFilter()
    event = {"title": "Will Russia capture Sumy by March 31, 2027?"}
    assert weather_filter.is_weather_event(event) is False


def test_weather_filter_rejects_false_positive_events_with_weather_tag():
    weather_filter = WeatherFilter()
    tags = [{"label": "Weather"}, {"label": "Pandemics"}]
    for title in (
        "Which countries will have an Ebola case in 2026?",
        "Hantavirus pandemic in 2026?",
        "Blue Origin New Glenn launch in 2026?",
        "AI data center in space by...?",
    ):
        assert weather_filter.is_weather_event({"title": title, "tags": tags}) is False


def test_weather_filter_accepts_climate_and_city_temperature_events():
    weather_filter = WeatherFilter()
    assert (
        weather_filter.is_weather_event(
            {"title": "Where will 2026 rank among the hottest years on record?"}
        )
        is True
    )
    assert (
        weather_filter.is_weather_event(
            {"title": "Highest temperature in Jinan on May 20?"}
        )
        is True
    )

