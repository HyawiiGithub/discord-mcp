class FakeResp:
    def __init__(self, status, body=None, text=""):
        self.status_code = status
        self._body = body
        self.text = text

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body


def test_explain_codes():
    import server

    assert "401" in server._explain(FakeResp(401), "x")
    assert "403" in server._explain(FakeResp(403), "x")
    assert "404" in server._explain(FakeResp(404), "x")
    msg = server._explain(FakeResp(429, {"message": "rate limited"}), "x")
    assert "429" in msg
