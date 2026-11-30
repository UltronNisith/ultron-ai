"""Unit tests for environment-based runtime configuration."""

import unittest

from runtime_config import (
    DEFAULT_API_WAIT_SECONDS,
    DEFAULT_REQUEST_TIMEOUT_SECONDS,
    MAX_API_WAIT_SECONDS,
    MAX_REQUEST_TIMEOUT_SECONDS,
    PROJECT_ROOT,
    ConfigurationError,
    RuntimeConfig,
    load_runtime_config,
)


class RuntimeConfigTests(unittest.TestCase):
    def test_host_defaults_are_anchored_to_project_root(self) -> None:
        config = load_runtime_config({})

        self.assertEqual(config.ollama_base_url, "http://localhost:11434")
        self.assertEqual(config.docs_dir, PROJECT_ROOT / "docs_to_chat")
        self.assertEqual(config.outputs_dir, PROJECT_ROOT / "outputs")
        self.assertEqual(config.index_path, PROJECT_ROOT / "index.json")
        self.assertEqual(config.modelfile, PROJECT_ROOT / "Modelfile")
        self.assertEqual(config.api_wait_seconds, DEFAULT_API_WAIT_SECONDS)
        self.assertEqual(config.request_timeout_seconds, DEFAULT_REQUEST_TIMEOUT_SECONDS)

    def test_environment_overrides_are_resolved_and_url_is_normalized(self) -> None:
        docs_dir = PROJECT_ROOT / "configured-docs"
        outputs_dir = PROJECT_ROOT / "configured-outputs"
        index_path = PROJECT_ROOT / "configured-index.json"
        modelfile = PROJECT_ROOT / "ConfiguredModelfile"
        config = RuntimeConfig.from_env(
            {
                "OLLAMA_BASE_URL": "http://ollama:11434///",
                "LOAI_DOCS_DIR": str(docs_dir),
                "LOAI_OUTPUTS_DIR": str(outputs_dir),
                "LOAI_INDEX_PATH": str(index_path),
                "LOAI_MODELFILE": str(modelfile),
                "LOAI_API_WAIT_SECONDS": "45.5",
                "LOAI_REQUEST_TIMEOUT_SECONDS": "90",
            }
        )

        self.assertEqual(config.ollama_base_url, "http://ollama:11434")
        self.assertEqual(config.docs_dir, docs_dir)
        self.assertEqual(config.outputs_dir, outputs_dir)
        self.assertEqual(config.index_path, index_path)
        self.assertEqual(config.modelfile, modelfile)
        self.assertEqual(config.api_wait_seconds, 45.5)
        self.assertEqual(config.request_timeout_seconds, 90.0)

    def test_empty_override_is_rejected_for_every_setting(self) -> None:
        names = (
            "OLLAMA_BASE_URL",
            "LOAI_DOCS_DIR",
            "LOAI_OUTPUTS_DIR",
            "LOAI_INDEX_PATH",
            "LOAI_MODELFILE",
            "LOAI_API_WAIT_SECONDS",
            "LOAI_REQUEST_TIMEOUT_SECONDS",
        )

        for name in names:
            with self.subTest(name=name), self.assertRaisesRegex(
                ConfigurationError, name
            ):
                load_runtime_config({name: "   "})

    def test_invalid_url_and_relative_path_overrides_are_rejected(self) -> None:
        invalid_environments = (
            {"OLLAMA_BASE_URL": "localhost:11434"},
            {"OLLAMA_BASE_URL": "http://localhost:invalid"},
            {"OLLAMA_BASE_URL": "http://localhost:11434?query=yes"},
            {"LOAI_DOCS_DIR": "relative/docs"},
            {"LOAI_OUTPUTS_DIR": "relative/outputs"},
            {"LOAI_INDEX_PATH": "index.json"},
            {"LOAI_MODELFILE": "Modelfile"},
        )

        for environment in invalid_environments:
            with self.subTest(environment=environment), self.assertRaises(
                ConfigurationError
            ):
                load_runtime_config(environment)

    def test_timeout_overrides_must_be_finite_positive_and_bounded(self) -> None:
        cases = (
            ("LOAI_API_WAIT_SECONDS", "0"),
            ("LOAI_API_WAIT_SECONDS", "nan"),
            ("LOAI_API_WAIT_SECONDS", str(MAX_API_WAIT_SECONDS + 1)),
            ("LOAI_REQUEST_TIMEOUT_SECONDS", "-1"),
            ("LOAI_REQUEST_TIMEOUT_SECONDS", "inf"),
            (
                "LOAI_REQUEST_TIMEOUT_SECONDS",
                str(MAX_REQUEST_TIMEOUT_SECONDS + 1),
            ),
        )

        for name, value in cases:
            with self.subTest(name=name, value=value), self.assertRaisesRegex(
                ConfigurationError, name
            ):
                load_runtime_config({name: value})

    def test_configuration_is_resolved_for_each_load(self) -> None:
        first = load_runtime_config({"OLLAMA_BASE_URL": "http://first:11434/"})
        second = load_runtime_config({"OLLAMA_BASE_URL": "http://second:11434"})

        self.assertEqual(first.ollama_base_url, "http://first:11434")
        self.assertEqual(second.ollama_base_url, "http://second:11434")


if __name__ == "__main__":
    unittest.main()
