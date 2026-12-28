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
            names = re.findall(r"\\{([^}]+)\\}", path)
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
                    self.assertTrue(all(re.fullmatch(r"\\d{3}", str(code)) for code in responses))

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
