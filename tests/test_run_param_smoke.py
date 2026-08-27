from __future__ import annotations

import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from biocal_agent.run_param_smoke import (
    PARAMETERS,
    REACTION_FORCE_OUTPUT,
    build_parameter_run_xml,
    parse_scalar_output,
    resolve_model,
    validate_numeric_inputs,
)


class ParameterSmokeTests(unittest.TestCase):
    def test_parameter_xml_contains_inputs_and_requested_force(self) -> None:
        xml_text = build_parameter_run_xml(2.5, 0.45)
        root = ET.fromstring(xml_text)
        observed = {
            node.attrib["name"]: float(node.text or "nan")
            for node in root.findall("./Parameters/param")
        }
        self.assertEqual(observed[PARAMETERS["young_modulus"]], 2.5)
        self.assertEqual(observed[PARAMETERS["poisson_ratio"]], 0.45)
        output = root.find("./Output/param")
        self.assertIsNotNone(output)
        self.assertEqual(output.attrib["name"], REACTION_FORCE_OUTPUT)

    def test_scalar_parser_accepts_one_finite_value(self) -> None:
        self.assertEqual(parse_scalar_output("\n -1.25e-3 \n"), -1.25e-3)

    def test_scalar_parser_rejects_wrong_arity(self) -> None:
        with self.assertRaises(ValueError):
            parse_scalar_output("1 2")

    def test_numeric_validation_rejects_incompressible_endpoint(self) -> None:
        with self.assertRaises(ValueError):
            validate_numeric_inputs(1.0, 0.5, 60.0, 1)

    def test_vendored_low_mesh_resolves(self) -> None:
        self.assertTrue(resolve_model("low", None).is_file())

    def test_custom_model_resolves(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            model = Path(directory) / "custom.feb"
            model.write_text("<febio_spec/>", encoding="utf-8")
            self.assertEqual(resolve_model("low", model), model.resolve())


if __name__ == "__main__":
    unittest.main()
