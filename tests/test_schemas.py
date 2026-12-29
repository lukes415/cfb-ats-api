from schemas import Line, Weather


def test_line_and_weather_start_times_default_to_none():
    # These used to default to datetime.now() evaluated once at import, so
    # every model built without a date shared the server's start time.
    assert Line().start_date is None
    assert Weather().start_time is None
