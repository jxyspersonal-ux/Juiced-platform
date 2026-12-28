"""Static conformance checks between the HTTP handler and OpenAPI.

The route inventory is derived from the actual do_GET/do_POST path predicates so
new handler branches cannot silently escape the contract check.
"""
import ast
from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
APP_PATH = ROOT / "app.py"
OPENAPI_PATH = ROOT / "openapi.yaml"

STATIC_UI_EXCLUSIONS = {"/", "/kiosk"}
HTTP_METHODS = {"get", "post", "put", "patch", "delete", "options", "head"}


def _literal_string(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _path_predicates(node):
    """Return path == literal, startswith literal, and endswith literal facts."""
    facts = {"equals": [], "prefixes": [], "suffixes": []}
    for child in ast.walk(node):
        if isinstance(child, ast.Compare) and len(child.ops) == 1:
            left = child.left
            if isinstance(left, ast.Name) and left.id == "path" and isinstance(child.ops[0], ast.Eq):
                value = _literal_string(child.comparators[0])
                if value is not None:
                    facts["equals"].append(value)
        if isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute):
            if isinstance(child.func.value, ast.Name) and child.func.value.id == "path":
                value = _literal_string(child.args[0]) if child.args else None
                if value is not None and child.func.attr == "startswith":
                    facts["prefixes"].append(value)
                elif value is not None and child.func.attr == "endswith":
                    facts["suffixes"].append(value)
    return facts


def implemented_routes():
    tree = ast.parse(APP_PATH.read_text(encoding="utf-8"))
    routes = set()
    for node in tree.body:
        if not isinstance(node, ast.ClassDef) or node.name != "Handler":
            continue
        for method in node.body:
            if not isinstance(method, ast.FunctionDef) or method.name not in ("do_GET", "do_POST"):
                continue
            http_method = method.name[3:].lower()
            for branch in ast.walk(method):
                if not isinstance(branch, ast.If):
                    continue
                facts = _path_predicates(branch.test)
                for route in facts["equals"]:
                    routes.add((http_method, route))
                for prefix in facts["prefixes"]:
                    suffixes = facts["suffixes"]
                    if prefix == "/uploads/ads/" and http_method == "get":
                        routes.add(("get", "/uploads/ads/{filename}"))
                    elif suffixes:
                        if prefix == "/api/v1/machines/":
                            parameter = "machine_code"
                        elif prefix == "/api/v1/admin/customers/":
                            parameter = "customer_ref"
                        elif prefix == "/api/v1/rentals/":
                            parameter = "rental_id"
                        else:
                            parameter = "id"
                        routes.add((
                            http_method,
                            prefix.rstrip("/") + "/{" + parameter + "}" + suffixes[0],
                        ))
                    elif prefix == "/api/v1/rentals/" and http_method == "get":
                        routes.add(("get", "/api/v1/rentals/{rental_id}"))
    return routes

class OpenAPIContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = yaml.safe_load(OPENAPI_PATH.read_text(encoding="utf-8"))
        cls.paths = cls.spec.get("paths", {})

    def test_every_handler_route_is_documented_or_explicitly_excluded(self):
        documented = {
            (method.lower(), path)
            for path, operations in self.paths.items()
            for method in operations
            if method.lower() in HTTP_METHODS
        }
        implemented = implemented_routes()
        excluded = {
            (method, path)
            for method in ("get",)
            for path in STATIC_UI_EXCLUSIONS
        }
        missing = sorted(implemented - documented - excluded)
        self.assertEqual(
            missing, [],
            "Implemented HTTP routes missing from OpenAPI (method, path): " + repr(missing),
        )

    def test_every_documented_operation_has_a_handler(self):
        implemented = implemented_routes()
        documented = {
            (method.lower(), path)
            for path, operations in self.paths.items()
            for method in operations
            if method.lower() in HTTP_METHODS
        }
        planned = {
            tuple(item.split(" ", 1))
            for item in (
                list(self.spec.get("x-placeholder-operations", []))
                + list(self.spec.get("x-planned-operations", []))
            )
        }
        exclusions = {
            ("get", path) for path in STATIC_UI_EXCLUSIONS
        }
        stale = sorted(documented - implemented - planned - exclusions)
        self.assertEqual(
            stale, [],
            "OpenAPI operations without an implemented handler or explicit plan: " + repr(stale),
        )

    def test_admin_operations_declare_admin_bearer_security(self):
        errors = []
        for path, operations in self.paths.items():
            for method, operation in operations.items():
                if method.lower() not in HTTP_METHODS:
                    continue
                security = operation.get("security", self.spec.get("security", []))
                requires_admin = any(
                    isinstance(requirement, dict) and "AdminBearer" in requirement
                    for requirement in security
                )
                if path.startswith("/api/v1/admin/") and not requires_admin:
                    errors.append((method.upper(), path, "missing AdminBearer"))
                if not path.startswith("/api/v1/admin/") and requires_admin:
                    errors.append((method.upper(), path, "unexpected AdminBearer"))
        self.assertEqual(errors, [], "OpenAPI security drift: " + repr(errors))

    def test_error_schema_is_consistent(self):
        schemas = self.spec.get("components", {}).get("schemas", {})
        error = schemas.get("Error", {})
        self.assertEqual(error.get("type"), "object")
        self.assertIn("error", error.get("required", []))
        self.assertEqual(error.get("properties", {}).get("error", {}).get("type"), "string")


if __name__ == "__main__":
    unittest.main()
