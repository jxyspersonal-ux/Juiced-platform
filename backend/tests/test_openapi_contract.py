"""Contract checks between the legacy HTTP handler and its OpenAPI document.

The handler is intentionally hand-written (not a framework router), so the
inventory is extracted from its path guards rather than from a second list of
route names. Static assets and HTML pages are deliberately outside OpenAPI.
"""
import ast
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
APP_PATH = ROOT / "app.py"
OPENAPI_PATH = ROOT / "openapi.yaml"
HTTP_METHODS = {"get", "post", "put", "patch", "delete", "options", "head"}

PARAMETER_NAMES = {
    "/api/v1/machines/": "machine_code",
    "/api/v1/admin/customers/": "customer_ref",
    "/api/v1/rentals/": "rental_id",
}


def _flatten_boolean(node):
    if isinstance(node, ast.BoolOp):
        values = []
        for child in node.values:
            values.extend(_flatten_boolean(child))
        return values
    return [node]


def _path_predicates(node):
    """Return literal path comparisons used by one handler guard."""
    exact = []
    prefixes = []
    suffixes = []
    for term in _flatten_boolean(node):
        if not isinstance(term, ast.Compare) or not isinstance(term.left, ast.Name) or term.left.id != "path":
            continue
        if len(term.ops) != 1 or len(term.comparators) != 1:
            continue
        value = term.comparators[0]
        if not isinstance(value, ast.Constant) or not isinstance(value.value, str):
            continue
        if isinstance(term.ops[0], ast.Eq):
            exact.append(value.value)
    for call in (n for n in ast.walk(node) if isinstance(n, ast.Call)):
        func = call.func
        if not isinstance(func, ast.Attribute) or not isinstance(func.value, ast.Name) or func.value.id != "path":
            continue
        if func.attr not in {"startswith", "endswith"} or not call.args:
            continue
        value = call.args[0]
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            (prefixes if func.attr == "startswith" else suffixes).append(value.value)
    return exact, prefixes, suffixes


def _contains_handler_response(statements):
    """Find a direct response in a route body without absorbing nested routes."""
    for statement in statements:
        if isinstance(statement, (ast.Return, ast.Raise)):
            return True
        if isinstance(statement, ast.If):
            # A nested path guard is a separate route, not part of its parent.
            exact, prefixes, suffixes = _path_predicates(statement.test)
            if exact or prefixes or suffixes:
                continue
        for field in ("body", "orelse", "finalbody"):
            nested = getattr(statement, field, None)
            if isinstance(nested, list) and _contains_handler_response(nested):
                return True
        if isinstance(statement, ast.Try):
            for handler in statement.handlers:
                if _contains_handler_response(handler.body):
                    return True
    return False


def _parameter_name(prefix):
    for known_prefix, name in PARAMETER_NAMES.items():
        if prefix.startswith(known_prefix):
            return name
    return "id"


def implemented_operations():
    source = APP_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(APP_PATH))
    operations = set()
    for node in tree.body:
        if not isinstance(node, ast.ClassDef) or node.name != "Handler":
            continue
        for method in node.body:
            if not isinstance(method, ast.FunctionDef) or method.name not in {"do_GET", "do_POST"}:
                continue
            http_method = "get" if method.name == "do_GET" else "post"
            for guard in (n for n in ast.walk(method) if isinstance(n, ast.If)):
                exact, prefixes, suffixes = _path_predicates(guard.test)
                if not (exact or prefixes or suffixes) or not _contains_handler_response(guard.body):
                    continue
                for path in exact:
                    if path == "/health" or path.startswith("/api/"):
                        operations.add((path, http_method))
                for prefix in prefixes:
                    if not prefix.startswith("/api/"):
                        continue
                    suffix = next((s for s in suffixes if s), "")
                    name = _parameter_name(prefix)
                    if suffix:
                        path = prefix.rstrip("/") + "/{" + name + "}" + suffix
                    else:
                        path = prefix.rstrip("/") + "/{" + name + "}"
                    operations.add((path, http_method))
    return operations


def documented_operations(document):
    result = set()
    for path, path_item in document.get("paths", {}).items():
        for method in path_item:
            if method.lower() in HTTP_METHODS:
                result.add((path, method.lower()))
    return result


class OpenAPIContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = yaml.safe_load(OPENAPI_PATH.read_text(encoding="utf-8"))
        cls.paths = cls.document.get("paths", {})
        cls.operations = documented_operations(cls.document)

    def test_every_implemented_api_route_is_documented_and_no_operation_is_stale(self):
        implemented = implemented_operations()
        missing = sorted(implemented - self.operations)
        stale = sorted(self.operations - implemented)
        self.assertEqual(
            missing,
            [],
            "Implemented HTTP operations missing from backend/openapi.yaml: "
            + ", ".join(f"{method.upper()} {path}" for path, method in missing),
        )
        self.assertEqual(
            stale,
            [],
            "OpenAPI operations without a matching Handler route: "
            + ", ".join(f"{method.upper()} {path}" for path, method in stale),
        )

    def test_admin_operations_require_the_admin_bearer_scheme(self):
        for path, path_item in self.paths.items():
            if not path.startswith("/api/v1/admin/"):
                continue
            for method, operation in path_item.items():
                if method.lower() not in HTTP_METHODS:
                    continue
                with self.subTest(method=method.upper(), path=path):
                    self.assertEqual(operation.get("security"), [{"AdminBearer": []}])
        self.assertIn("AdminBearer", self.document.get("components", {}).get("securitySchemes", {}))

    def test_public_api_operations_do_not_inherit_admin_authentication(self):
        for path, path_item in self.paths.items():
            if path.startswith("/api/v1/admin/"):
                continue
            for method, operation in path_item.items():
                if method.lower() not in HTTP_METHODS:
                    continue
                with self.subTest(method=method.upper(), path=path):
                    self.assertFalse(operation.get("security"), "Public kiosk/customer operation must remain public")

    def test_every_path_parameter_is_declared_and_required(self):
        for path, path_item in self.paths.items():
            names = re.findall(r"\{([^}]+)\}", path)
            for method, operation in path_item.items():
                if method.lower() not in HTTP_METHODS:
                    continue
                parameters = list(path_item.get("parameters", [])) + list(operation.get("parameters", []))
                declared = {
                    item.get("name"): item
                    for item in parameters
                    if item.get("in") == "path"
                }
                for name in names:
                    with self.subTest(method=method.upper(), path=path, parameter=name):
                        self.assertIn(name, declared)
                        self.assertTrue(declared[name].get("required"))

    def test_operations_have_documented_three_digit_responses(self):
        for path, path_item in self.paths.items():
            for method, operation in path_item.items():
                if method.lower() not in HTTP_METHODS:
                    continue
                responses = operation.get("responses", {})
                with self.subTest(method=method.upper(), path=path):
                    self.assertTrue(responses, "Operation must document its response statuses")
                    self.assertTrue(all(re.fullmatch(r"\d{3}", str(code)) for code in responses))

    def test_request_bodies_match_required_fields_and_header_contracts(self):
        quote_operation = self.paths["/api/v1/rentals/quote"]["post"]
        quote_body = quote_operation["requestBody"]
        self.assertTrue(quote_body["required"])
        quote_schema = quote_body["content"]["application/json"]["schema"]
        self.assertEqual(quote_schema["$ref"], "#/components/schemas/QuoteRequest")
        quote_component = self.document["components"]["schemas"]["QuoteRequest"]
        self.assertEqual(set(quote_component["required"]), {"machine_id", "duration_minutes"})
        self.assertEqual(quote_component["properties"]["duration_minutes"]["minimum"], 1)
        self.assertEqual(quote_component["properties"]["duration_minutes"]["maximum"], 10080)

        rental_operation = self.paths["/api/v1/rentals"]["post"]
        rental_body = rental_operation["requestBody"]
        self.assertTrue(rental_body["required"])
        rental_schema = rental_body["content"]["application/json"]["schema"]
        self.assertEqual(rental_schema["$ref"], "#/components/schemas/RentalCreate")
        rental_component = self.document["components"]["schemas"]["RentalCreate"]
        self.assertEqual(set(rental_component["required"]), {"quote_id", "customer_ref"})
        self.assertGreaterEqual(rental_component["properties"]["customer_ref"]["minLength"], 1)

        webhook = self.paths["/api/v1/payments/webhooks/dev"]["post"]
        signature = next(p for p in webhook["parameters"] if p.get("name") == "X-JUICED-Signature")
        self.assertEqual(signature["in"], "header")
        self.assertTrue(signature["required"])
        self.assertTrue(webhook["requestBody"]["required"])
        self.assertEqual(
            webhook["requestBody"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/DevPaymentEvent",
        )
        event = self.document["components"]["schemas"]["DevPaymentEvent"]
        self.assertEqual(
            set(event["required"]),
            {"event_type", "rental_id", "payment_ref", "event_ref", "amount_minor", "currency"},
        )

    def test_representative_response_schemas_cover_customer_kiosk_admin_and_errors(self):
        def response_schema(path, method, status):
            return (
                self.paths[path][method]["responses"][status]["content"]
                ["application/json"]["schema"]
            )

        expected_refs = [
            ("/api/v1/machines/{machine_code}/pricing", "get", "200", "MachinePricing"),
            ("/api/v1/rentals/quote", "post", "201", "Quote"),
            ("/api/v1/rentals", "post", "201", "Rental"),
            ("/api/v1/rentals/{rental_id}/payment-intent", "post", "501", "PaymentPlaceholder"),
            ("/api/v1/kiosk/ads", "get", "200", "KioskAds"),
            ("/api/v1/admin/overview", "get", "200", "AdminOverview"),
            ("/api/v1/admin/banks", "get", "200", "InventoryList"),
            ("/api/v1/rentals/quote", "post", "400", "Error"),
            ("/api/v1/rentals", "post", "409", "Error"),
            ("/api/v1/admin/overview", "get", "401", "Error"),
        ]
        for path, method, status, schema_name in expected_refs:
            with self.subTest(path=path, method=method, status=status):
                self.assertEqual(
                    response_schema(path, method, status)["$ref"],
                    f"#/components/schemas/{schema_name}",
                )

        schemas = self.document["components"]["schemas"]
        self.assertEqual(
            set(schemas["Quote"]["required"]),
            {"quote_id", "machine_id", "amount_minor", "currency", "duration_minutes", "expires_at"},
        )
        self.assertEqual(
            set(schemas["Rental"]["required"]),
            {"rental_id", "status", "amount_minor", "currency", "machine_id", "duration_minutes", "created_at"},
        )
        self.assertEqual(schemas["PaymentPlaceholder"]["required"], ["error", "rental_id", "required_next"])
        self.assertEqual(schemas["KioskAds"]["required"], ["items", "count"])
        self.assertEqual(schemas["AdminOverview"]["properties"]["hardware_enabled"]["const"], False)
        self.assertEqual(schemas["InventoryList"]["properties"]["hardware_control_enabled"]["const"], False)

    def test_admin_create_and_update_requests_match_handler_contracts(self):
        expected = {
            "/api/v1/admin/locations": ("LocationCreateRequest", {"name"}, {"name": 120, "timezone": 80}),
            "/api/v1/admin/machines/register": ("MachineRegisterRequest", {"public_code", "display_name"}, {"public_code": 40, "display_name": 120}),
            "/api/v1/admin/pricing": ("PricingUpsertRequest", {"machine_code", "duration_minutes", "amount_minor"}, {}),
        }
        schemas = self.document["components"]["schemas"]
        for path, (schema_name, required, max_lengths) in expected.items():
            with self.subTest(path=path):
                operation = self.paths[path]["post"]
                self.assertTrue(operation["requestBody"]["required"])
                schema_ref = operation["requestBody"]["content"]["application/json"]["schema"]["$ref"]
                self.assertEqual(schema_ref, f"#/components/schemas/{schema_name}")
                schema = schemas[schema_name]
                self.assertEqual(set(schema["required"]), required)
                for field, maximum in max_lengths.items():
                    self.assertEqual(schema["properties"][field]["maxLength"], maximum)

        location = self.paths["/api/v1/admin/locations"]["post"]
        self.assertEqual(location["responses"]["201"]["content"]["application/json"]["schema"]["$ref"], "#/components/schemas/LocationCreated")
        self.assertIn("400", location["responses"])
        self.assertIn("409", location["responses"])

        machine = self.paths["/api/v1/admin/machines/register"]["post"]
        self.assertEqual(machine["responses"]["201"]["content"]["application/json"]["schema"]["$ref"], "#/components/schemas/MachineRegistered")
        self.assertTrue({"400", "404", "409"}.issubset(machine["responses"]))

        pricing = self.paths["/api/v1/admin/pricing"]["post"]
        self.assertEqual(pricing["responses"]["200"]["content"]["application/json"]["schema"]["$ref"], "#/components/schemas/PricingRule")
        self.assertTrue({"400", "404"}.issubset(pricing["responses"]))

    def test_customer_campaign_and_inventory_admin_contracts_match_handler(self):
        schemas = self.document["components"]["schemas"]

        customer = self.paths["/api/v1/admin/customers"]["post"]
        self.assertTrue(customer["requestBody"]["required"])
        self.assertEqual(
            customer["requestBody"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/CustomerCreateRequest",
        )
        customer_request = schemas["CustomerCreateRequest"]
        self.assertEqual(set(customer_request["required"]), {"customer_ref"})
        self.assertEqual(customer_request["properties"]["customer_ref"]["maxLength"], 120)
        self.assertEqual(customer_request["properties"]["display_name"]["maxLength"], 120)
        self.assertEqual(customer_request["properties"]["email"]["maxLength"], 254)
        self.assertEqual(customer_request["properties"]["phone"]["maxLength"], 40)
        self.assertEqual(
            customer["responses"]["201"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/CustomerCreated",
        )
        self.assertTrue({"400", "409"}.issubset(customer["responses"]))
        self.assertEqual(
            set(schemas["CustomerCreated"]["required"]),
            {"customer_id", "customer_ref", "status", "created_at"},
        )

        campaign = self.paths["/api/v1/admin/campaigns"]["post"]
        self.assertTrue(campaign["requestBody"]["required"])
        self.assertEqual(
            campaign["requestBody"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/CampaignCreateRequest",
        )
        campaign_request = schemas["CampaignCreateRequest"]
        self.assertEqual(set(campaign_request["required"]), {"name"})
        self.assertEqual(campaign_request["properties"]["name"]["maxLength"], 120)
        self.assertEqual(
            campaign_request["properties"]["creative_type"]["enum"],
            ["image", "video", "file", "html"],
        )
        self.assertEqual(campaign_request["properties"]["duration_seconds"]["minimum"], 1)
        self.assertEqual(campaign_request["properties"]["duration_seconds"]["maximum"], 3600)
        self.assertEqual(campaign_request["properties"]["machine_codes"]["maxItems"], 500)
        self.assertEqual(
            campaign["responses"]["201"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/CampaignCreated",
        )
        self.assertTrue({"400", "404"}.issubset(campaign["responses"]))
        self.assertEqual(
            set(schemas["CampaignCreated"]["required"]),
            {"campaign_id", "name", "status", "duration_seconds", "machine_count"},
        )

        inventory = self.paths["/api/v1/admin/inventory/status"]["post"]
        self.assertTrue(inventory["requestBody"]["required"])
        self.assertEqual(
            inventory["requestBody"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/InventoryStatusRequest",
        )
        inventory_request = schemas["InventoryStatusRequest"]
        self.assertEqual(set(inventory_request["required"]), {"serial_number", "status"})
        self.assertEqual(
            inventory_request["properties"]["status"]["enum"],
            ["available", "rented", "maintenance", "retired", "missing"],
        )
        self.assertEqual(
            inventory["responses"]["200"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/InventoryStatusResult",
        )
        self.assertTrue({"400", "404"}.issubset(inventory["responses"]))
        self.assertIs(
            schemas["InventoryStatusResult"]["properties"]["hardware_control_enabled"]["const"],
            False,
        )

    def test_location_update_and_machine_assignment_contracts_match_handler(self):
        schemas = self.document["components"]["schemas"]

        location = self.paths["/api/v1/admin/locations/{id}/update"]["post"]
        self.assertTrue(location["requestBody"]["required"])
        self.assertEqual(
            location["requestBody"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/LocationUpdateRequest",
        )
        location_request = schemas["LocationUpdateRequest"]
        self.assertEqual(set(location_request["required"]), {"name"})
        self.assertEqual(location_request["properties"]["name"]["maxLength"], 120)
        self.assertEqual(location_request["properties"]["timezone"]["maxLength"], 80)
        self.assertEqual(location_request["properties"]["status"]["enum"], ["active", "inactive"])
        self.assertEqual(
            location["responses"]["200"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/LocationUpdated",
        )
        self.assertTrue({"400", "404", "409"}.issubset(location["responses"]))
        self.assertEqual(
            set(schemas["LocationUpdated"]["required"]),
            {"location_id", "name", "timezone", "status"},
        )

        machine = self.paths["/api/v1/admin/machines/{id}/assign"]["post"]
        self.assertFalse(machine["requestBody"]["required"])
        self.assertEqual(
            machine["requestBody"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/MachineAssignRequest",
        )
        self.assertEqual(
            schemas["MachineAssignRequest"]["properties"]["location_id"]["type"],
            ["string", "null"],
        )
        self.assertEqual(
            machine["responses"]["200"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/MachineAssigned",
        )
        self.assertIn("404", machine["responses"])
        self.assertEqual(
            set(schemas["MachineAssigned"]["required"]),
            {"machine_id", "location_id"},
        )

    def test_bank_assignment_contract_matches_inventory_handler(self):
        operation = self.paths["/api/v1/admin/banks/assign"]["post"]
        self.assertTrue(operation["requestBody"]["required"])
        self.assertEqual(
            operation["requestBody"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/BankAssignRequest",
        )
        schemas = self.document["components"]["schemas"]
        request = schemas["BankAssignRequest"]
        self.assertEqual(set(request["required"]), {"serial_number"})
        self.assertEqual(request["properties"]["slot_number"]["type"], ["integer", "null"])
        self.assertEqual(request["properties"]["slot_number"]["minimum"], 1)
        self.assertEqual(
            operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/BankAssigned",
        )
        self.assertTrue({"400", "404", "409"}.issubset(operation["responses"]))
        result = schemas["BankAssigned"]
        self.assertEqual(
            set(result["required"]),
            {"serial_number", "machine_code", "slot_number", "hardware_control_enabled"},
        )
        self.assertIs(result["properties"]["hardware_control_enabled"]["const"], False)

    def test_campaign_status_and_ad_event_contracts_match_handler(self):
        schemas = self.document["components"]["schemas"]

        status = self.paths["/api/v1/admin/campaigns/{id}/status"]["post"]
        self.assertTrue(status["requestBody"]["required"])
        self.assertEqual(
            status["requestBody"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/CampaignStatusUpdateRequest",
        )
        self.assertEqual(
            schemas["CampaignStatusUpdateRequest"]["required"],
            ["status"],
        )
        allowed_statuses = ["draft", "scheduled", "active", "paused", "completed"]
        self.assertEqual(
            schemas["CampaignStatusUpdateRequest"]["properties"]["status"]["enum"],
            allowed_statuses,
        )
        self.assertEqual(
            status["responses"]["200"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/CampaignStatusUpdated",
        )
        self.assertTrue({"400", "404"}.issubset(status["responses"]))

        event = self.paths["/api/v1/admin/ad-events"]["post"]
        self.assertTrue(event["requestBody"]["required"])
        self.assertEqual(
            event["requestBody"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/AdEventCreateRequest",
        )
        event_request = schemas["AdEventCreateRequest"]
        self.assertEqual(
            set(event_request["required"]),
            {"campaign_id", "machine_code", "event_type"},
        )
        self.assertEqual(
            event_request["properties"]["event_type"]["enum"],
            ["impression", "click"],
        )
        self.assertEqual(event_request["properties"]["session_ref"]["maxLength"], 120)
        self.assertEqual(
            event["responses"]["201"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/AdEventCreated",
        )
        self.assertTrue({"400", "403", "404", "409"}.issubset(event["responses"]))

    def test_customer_rental_contract_preserves_idempotency_and_placeholders(self):
        rental_create = self.paths["/api/v1/rentals"]["post"]
        headers = {p["name"]: p for p in rental_create.get("parameters", []) if p.get("in") == "header"}
        self.assertTrue(headers["Idempotency-Key"]["required"])
        self.assertIn("200", rental_create["responses"])
        self.assertIn("201", rental_create["responses"])
        self.assertIn("409", rental_create["responses"])

        payment_placeholder = self.paths["/api/v1/rentals/{rental_id}/payment-intent"]["post"]
        return_placeholder = self.paths["/api/v1/rentals/{rental_id}/return"]["post"]
        self.assertIn("501", payment_placeholder["responses"])
        self.assertIn("409", return_placeholder["responses"])


if __name__ == "__main__":
    unittest.main()
