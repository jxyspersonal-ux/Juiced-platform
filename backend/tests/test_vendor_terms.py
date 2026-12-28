from app.vendor_callbacks import parse_vendor_message
from app.vendor_terms import VendorTermsClient

def test_parses_terms_device_key_value_message():
    payload=parse_vendor_message(b"ACT:rent_confirm;DIDINFO:DID-42;ORDERID:123;STATUS:1;SLOT:2;\r\n","text/plain")
    assert payload["ACT"] == "rent_confirm"
    assert payload["DIDINFO"] == "DID-42"
    assert payload["ORDERID"] == "123"
    assert payload["STATUS"] == "1"

def test_vendor_dispatch_fails_closed_by_default(monkeypatch):
    monkeypatch.delenv("JUICED_VENDOR_ENABLED",raising=False)
    monkeypatch.delenv("JUICED_VENDOR_REQUEST_FORMAT_VERIFIED",raising=False)
    client=VendorTermsClient()
    result=client.dispatch("popup_confirm_with_cable","DID-42",{"cable":3,"orderid":123})
    assert result.accepted is False
    assert "Verify account HTTPS endpoint" in result.message

def test_vendor_dispatch_uses_documented_post_interface_when_explicitly_enabled(monkeypatch):
    monkeypatch.setenv("JUICED_VENDOR_BASE_URL","https://terms.example.test")
    monkeypatch.setenv("JUICED_VENDOR_APP_ID","app-test")
    monkeypatch.setenv("JUICED_VENDOR_SECRET_KEY","secret-test")
    monkeypatch.setenv("JUICED_VENDOR_ENABLED","true")
    monkeypatch.setenv("JUICED_VENDOR_REQUEST_FORMAT_VERIFIED","true")
    monkeypatch.setenv("JUICED_VENDOR_CALLBACK_AUTH_VERIFIED","true")
    captured={}
    class Response:
        def raise_for_status(self): pass
        def json(self): return {"code":0,"msg":"successful operation"}
    def fake_post(url,**kwargs):
        captured["url"]=url
        captured.update(kwargs)
        return Response()
    monkeypatch.setattr("app.vendor_terms.requests.post",fake_post)
    result=VendorTermsClient().dispatch("popup_confirm_with_cable","DID-42",{"cable":3,"orderid":123})
    assert result.accepted is True
    assert captured["url"] == "https://terms.example.test/index.php"
    assert captured["params"] == {"mod":"controllers","act":"mini_api_v2","opt":"popup_confirm_with_cable"}
    assert captured["data"]["did"] == "DID-42"
    assert captured["data"]["cable"] == 3
    assert captured["data"]["orderid"] == 123
    assert captured["verify"] is True

def test_vendor_dispatch_rejects_invalid_rental_parameters_before_network(monkeypatch):
    monkeypatch.setenv("JUICED_VENDOR_BASE_URL", "https://terms.example.test")
    monkeypatch.setenv("JUICED_VENDOR_APP_ID", "app-test")
    monkeypatch.setenv("JUICED_VENDOR_SECRET_KEY", "secret-test")
    monkeypatch.setenv("JUICED_VENDOR_ENABLED", "true")
    monkeypatch.setenv("JUICED_VENDOR_REQUEST_FORMAT_VERIFIED", "true")
    monkeypatch.setenv("JUICED_VENDOR_CALLBACK_AUTH_VERIFIED", "true")

    def unexpected_post(*args, **kwargs):
        raise AssertionError("Invalid command must not reach the network")

    monkeypatch.setattr("app.vendor_terms.requests.post", unexpected_post)
    client = VendorTermsClient()

    invalid = [
        ("popup_confirm_with_cable", "DID-42", {"cable": 4, "orderid": 123}),
        ("popup_confirm_with_cable", "DID-42", {"cable": 3, "orderid": 0}),
        ("popup_confirm_with_cable", "DID-42", {"cable": True, "orderid": 123}),
        ("popup_confirm_with_cable", "DID-42", {"cable": 3, "orderid": 123, "slot": 2}),
        ("query_confirm", "DID-42", {"slot": 0}),
        ("query_confirm", "DID-42", {"slot": 2, "orderid": 123}),
        ("sync_battery", "DID-42", {"slot": 2}),
        ("sync_battery", "", {}),
    ]

    for operation, did, params in invalid:
        result = client.dispatch(operation, did, params)
        assert result.accepted is False

