import importlib.util
import sys
import contextlib
import shutil
from collections import UserDict
from uuid import uuid4
import unittest
import zipfile
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "deployment" / "foundry" / "publish_order_resolution_hosted.py"
SPEC = importlib.util.spec_from_file_location("publish_order_resolution_hosted", SCRIPT)
publisher = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
sys.modules[SPEC.name] = publisher
SPEC.loader.exec_module(publisher)
PROJECT_ID = (
    "/subscriptions/sub/resourceGroups/rg/providers/"
    "Microsoft.CognitiveServices/accounts/account/projects/project"
)
IMAGE = "registry.example.test/order-resolution@sha256:" + "a" * 64
OTHER_IMAGE = "registry.example.test/order-resolution@sha256:" + "b" * 64


@contextlib.contextmanager
def fixture_directory():
    root = Path.cwd() / (".publisher-test-" + uuid4().hex)
    root.mkdir()
    try:
        yield str(root)
    finally:
        shutil.rmtree(root)


def runtime_environment(**changes):
    value = {
        "FOUNDRY_PROJECT_ENDPOINT": "https://project.example.test",
        "AZURE_AI_MODEL_DEPLOYMENT_NAME": "configured-model",
        "APPLICATIONINSIGHTS_CONNECTION_STRING": (
            "InstrumentationKey=00000000-0000-0000-0000-000000000000;"
            "IngestionEndpoint=https://monitor.example.test/"
        ),
        "SOURCE_REVISION": "a" * 40,
        "DEPLOYMENT_REVISION": "a" * 40,
        "ORDER_RESOLUTION_API_ENDPOINT": (
            "https://api.example.test/api/internal/hosted/v1"
        ),
        "ORDER_RESOLUTION_API_SCOPE": "api://order-resolution-api/.default",
        "ORDER_RESOLUTION_API_TIMEOUT_SECONDS": "30",
    }
    value.update(changes)
    return value


def hosted_definition():
    return SimpleNamespace(
        environment_variables=publisher.hosted_runtime_environment(
            runtime_environment()
        )
    )


class FakeAgents:
    def __init__(self):
        self.calls = []
        self.versions = []
        self.fail = False
        self.get_calls = []

    def create_version_from_code(self, **kwargs):
        self.calls.append(kwargs)
        if self.fail:
            raise TimeoutError("ack lost")
        return SimpleNamespace(version="7")

    def list_versions(self, agent_name):
        return self.versions

    def get_version(self, *, agent_name, agent_version):
        self.get_calls.append((agent_name, agent_version))
        return SimpleNamespace(
            version=agent_version,
            metadata=next(
                (v["metadata"] for v in self.versions if v["version"] == agent_version),
                {},
            ),
            id="agent-version-resource",
            agent_guid="agent-guid",
            status="active",
            instance_identity=SimpleNamespace(
                principal_id="identity-principal",
                client_id="identity-client",
            ),
        )


class ImageAgents(FakeAgents):
    def __init__(self):
        super().__init__()
        self.route = {
            "agent_endpoint": {
                "version_selector": {
                    "version_selection_rules": [
                        {
                            "type": "FixedRatio",
                            "agent_version": "9",
                            "traffic_percentage": 100,
                        }
                    ]
                }
            }
        }
        self.observed_image = IMAGE

    def get(self, *, agent_name):
        return self.route

    def create_version(self, **kwargs):
        self.calls.append(kwargs)
        if self.fail:
            raise TimeoutError("ack lost")
        return SimpleNamespace(version="10")

    def get_version(self, *, agent_name, agent_version):
        details = super().get_version(
            agent_name=agent_name,
            agent_version=agent_version,
        )
        details.version = agent_version
        details.definition = {"container_configuration": {"image": self.observed_image}}
        return details


class PublisherTests(unittest.TestCase):
    def generated_tree(self, root):
        (root / "hosted-agent" / "src" / "order_resolution_hosted").mkdir(parents=True)
        (root / "backend" / "app").mkdir(parents=True)
        (root / "hosted-agent" / "main.py").write_text(
            "print('host')\n", encoding="utf-8"
        )
        (root / "hosted-agent" / "requirements.txt").write_text(
            "x==1\n", encoding="utf-8"
        )
        (
            root / "hosted-agent" / "src" / "order_resolution_hosted" / "__init__.py"
        ).write_text("", encoding="utf-8")
        (root / "backend" / "app" / "__init__.py").write_text("", encoding="utf-8")
        (root / "hosted-agent" / "Dockerfile").write_text(
            "FROM python:3.13-slim\n", encoding="utf-8"
        )
        (root / "hosted-agent" / ".dockerignore").write_text(
            "**/.env\n", encoding="utf-8"
        )

    def image_publish_arguments(self, root, agents):
        return {
            "agents": agents,
            "project_endpoint": "https://project.example.test",
            "project_id": PROJECT_ID,
            "agent_name": "order-resolution",
            "archive": root / "agent.zip",
            "operation_id": "image-publish",
            "runtime_environment": runtime_environment(),
            "image_reference": IMAGE,
            "expected_route_version": "9",
        }

    def test_archive_and_manifest_are_source_responses_contract(self):
        with fixture_directory() as temporary:
            root = Path(temporary)
            self.generated_tree(root)
            archive = root / "agent.zip"
            second = root / "agent-second.zip"
            digest = publisher.build_source_archive(root, archive)
            self.assertEqual(
                digest,
                publisher.build_source_archive(root, second),
            )
            self.assertEqual(archive.read_bytes(), second.read_bytes())
            self.assertEqual(len(digest), 64)
            with zipfile.ZipFile(archive) as value:
                self.assertEqual(
                    sorted(value.namelist()),
                    [
                        "app/__init__.py",
                        "main.py",
                        "order_resolution_hosted/__init__.py",
                        "requirements.txt",
                    ],
                )
            contract = publisher.build_azd_service_contract()
            self.assertEqual(
                contract["protocols"],
                [{"protocol": "responses", "version": "2.0.0"}],
            )
            self.assertEqual(contract["codeConfiguration"]["runtime"], "python_3_13")

    def test_container_context_uses_only_packaged_source_and_rejects_traversal(self):
        with fixture_directory() as temporary:
            root = Path(temporary)
            project = root / "project"
            self.generated_tree(project)
            (project / "backend" / "app" / ".env").write_text(
                "private", encoding="utf-8"
            )
            (project / "hosted-agent" / "not-packaged.txt").write_text(
                "private", encoding="utf-8"
            )
            archive = root / "agent.zip"
            publisher.build_source_archive(project, archive)
            context = root / "context"
            publisher.build_container_context(project, archive, context)
            with zipfile.ZipFile(archive) as source:
                packaged = set(source.namelist())
                for name in packaged:
                    self.assertEqual((context / name).read_bytes(), source.read(name))
            self.assertEqual(
                {
                    p.relative_to(context).as_posix()
                    for p in context.rglob("*")
                    if p.is_file()
                },
                packaged | {"Dockerfile", ".dockerignore"},
            )
            self.assertFalse((context / "app" / ".env").exists())
            with self.assertRaises(ValueError):
                publisher.build_container_context(project, archive, context)
            with self.assertRaises(ValueError):
                publisher.build_container_context(project, archive, project / "context")
            with zipfile.ZipFile(archive, "a") as source:
                source.writestr("../escaped.txt", "no")
            with self.assertRaises(ValueError):
                publisher.build_container_context(project, archive, root / "invalid")
            self.assertFalse((root / "escaped.txt").exists())
            self.assertFalse((root / "invalid").exists())

    def source_arguments(self, root, agents):
        return {
            "agents": agents,
            "project_endpoint": "https://project.example.test",
            "project_id": PROJECT_ID,
            "agent_name": "order-resolution",
            "archive": root / "agent.zip",
            "operation_id": "source-publish",
            "runtime_environment": runtime_environment(),
        }

    def test_image_publication_and_identity_preserve_route_and_image(self):
        with fixture_directory() as temporary:
            root = Path(temporary)
            self.generated_tree(root)
            publisher.build_source_archive(root, root / "agent.zip")
            agents = ImageAgents()
            arguments = self.image_publish_arguments(root, agents)
            with patch.object(
                publisher, "build_definition", return_value=hosted_definition()
            ):
                created = publisher.publish_once(**arguments)
            resolved = publisher.resolve_publish_identity(
                agents=agents,
                agent_name="order-resolution",
                record=created,
                timeout_seconds=0,
                require_active=True,
            )
            self.assertEqual(created.agent_version, "10")
            self.assertEqual(resolved.observed_image_reference, IMAGE)
            self.assertEqual(resolved.provisioning_status, "active")
            self.assertEqual(agents.calls[0]["retry_total"], 0)
            self.assertNotIn("code", agents.calls[0])
            self.assertEqual(agents.calls[0]["metadata"]["image_reference"], IMAGE)
            agents.observed_image = OTHER_IMAGE
            with self.assertRaisesRegex(ValueError, "image"):
                publisher.resolve_publish_identity(
                    agents=agents,
                    agent_name="order-resolution",
                    record=created,
                    timeout_seconds=0,
                )

    def test_sdk_mapping_models_use_python_attributes(self):
        class SdkLikeModel(UserDict):
            def __init__(self, **attributes):
                super().__init__()
                self.__dict__.update(attributes)

        route = SdkLikeModel(
            agent_endpoint=SdkLikeModel(
                version_selector=SdkLikeModel(
                    version_selection_rules=[
                        SdkLikeModel(
                            type="FixedRatio",
                            agent_version="9",
                            traffic_percentage=100,
                        )
                    ]
                )
            )
        )
        agents = ImageAgents()
        agents.route = route
        publisher._require_fixed_route(agents, "agent", "9")
        version = SdkLikeModel(
            version="10",
            definition=SdkLikeModel(container_configuration=SdkLikeModel(image=IMAGE)),
        )
        self.assertEqual(
            publisher._require_configured_image(version, "10", IMAGE), IMAGE
        )

    def test_invalid_images_and_routes_fail_before_create(self):
        invalid_images = (
            "registry.example.test/order-resolution:latest",
            "registry.example.test/order-resolution@sha256:" + "A" * 64,
            "registry.example.test:99999/order-resolution@sha256:" + "a" * 64,
            "order-resolution@sha256:" + "a" * 64,
        )
        with fixture_directory() as temporary:
            root = Path(temporary)
            self.generated_tree(root)
            publisher.build_source_archive(root, root / "agent.zip")
            agents = ImageAgents()
            arguments = self.image_publish_arguments(root, agents)
            for image in invalid_images:
                with self.subTest(image=image), self.assertRaises(ValueError):
                    publisher.publish_once(**(arguments | {"image_reference": image}))
            for version in (None, "", "@latest", "0"):
                with self.subTest(version=version), self.assertRaises(ValueError):
                    publisher.publish_once(
                        **(arguments | {"expected_route_version": version})
                    )
            for route in (
                None,
                {},
                {
                    "agent_endpoint": {
                        "version_selector": {"version_selection_rules": []}
                    }
                },
            ):
                agents.route = route
                with self.subTest(route=route), self.assertRaises(ValueError):
                    publisher.publish_once(**arguments)
            self.assertEqual(agents.calls, [])

    def test_source_publish_disables_retry_and_resolves_identity(self):
        with fixture_directory() as temporary:
            root = Path(temporary)
            self.generated_tree(root)
            publisher.build_source_archive(root, root / "agent.zip")
            agents = FakeAgents()
            with patch.object(
                publisher, "build_definition", return_value=hosted_definition()
            ):
                created = publisher.publish_once(**self.source_arguments(root, agents))
            resolved = publisher.resolve_publish_identity(
                agents=agents,
                agent_name="order-resolution",
                record=created,
                timeout_seconds=0,
            )
            self.assertEqual(agents.calls[0]["retry_total"], 0)
            self.assertEqual(resolved.agent_version, "7")
            self.assertEqual(resolved.identity_principal_id, "identity-principal")
            self.assertEqual(agents.get_calls, [("order-resolution", "7")])

    def test_ambiguous_create_queries_versions_and_never_retries(self):
        for image in (False, True):
            for outcome in ("timeout", "missing_version"):
                with (
                    self.subTest(image=image, outcome=outcome),
                    fixture_directory() as temporary,
                ):
                    root = Path(temporary)
                    self.generated_tree(root)
                    publisher.build_source_archive(root, root / "agent.zip")
                    agents = ImageAgents() if image else FakeAgents()
                    arguments = (
                        self.image_publish_arguments(root, agents)
                        if image
                        else self.source_arguments(root, agents)
                    )

                    def create(**kwargs):
                        agents.calls.append(kwargs)
                        if outcome == "timeout":
                            raise TimeoutError("ack lost")
                        return SimpleNamespace(version=None)

                    method = "create_version" if image else "create_version_from_code"
                    with (
                        patch.object(
                            publisher,
                            "build_definition",
                            return_value=hosted_definition(),
                        ),
                        patch.object(agents, method, side_effect=create),
                        patch.object(
                            agents, "list_versions", wraps=agents.list_versions
                        ) as listing,
                    ):
                        with self.assertRaisesRegex(
                            publisher.AmbiguousPublish, "do not retry"
                        ):
                            publisher.publish_once(**arguments)
                        self.assertEqual(listing.call_count, 2)
                    self.assertEqual(len(agents.calls), 1)
                    with self.assertRaisesRegex(
                        publisher.AmbiguousPublish, "No matching version"
                    ):
                        publisher.publish_once(**(arguments | {"reconcile_only": True}))
                    self.assertEqual(len(agents.calls), 1)

    def test_ambiguous_create_resolves_unique_version_and_health(self):
        for image in (False, True):
            with self.subTest(image=image), fixture_directory() as temporary:
                root = Path(temporary)
                self.generated_tree(root)
                publisher.build_source_archive(root, root / "agent.zip")
                agents = ImageAgents() if image else FakeAgents()
                arguments = (
                    self.image_publish_arguments(root, agents)
                    if image
                    else self.source_arguments(root, agents)
                )

                def create(**kwargs):
                    agents.calls.append(kwargs)
                    agents.versions.append(
                        {"version": "10", "metadata": kwargs["metadata"]}
                    )
                    raise TimeoutError("ack lost")

                method = "create_version" if image else "create_version_from_code"
                with (
                    patch.object(
                        publisher, "build_definition", return_value=hosted_definition()
                    ),
                    patch.object(agents, method, side_effect=create),
                ):
                    record = publisher.publish_once(**arguments)
                    self.assertEqual(record.agent_version, "10")
                    self.assertEqual(record.provisioning_status, "active")
                    self.assertEqual(
                        publisher.publish_once(
                            **(arguments | {"reconcile_only": True})
                        ).agent_version,
                        "10",
                    )
                    with self.assertRaisesRegex(
                        publisher.AmbiguousPublish, "already exists"
                    ):
                        publisher.publish_once(**arguments)
                self.assertEqual(len(agents.calls), 1)
                self.assertTrue(agents.get_calls)

    def test_reconciliation_rejects_mismatches_and_duplicates(self):
        with fixture_directory() as temporary:
            root = Path(temporary)
            self.generated_tree(root)
            publisher.build_source_archive(root, root / "agent.zip")
            agents = ImageAgents()
            arguments = self.image_publish_arguments(root, agents)
            with patch.object(
                publisher, "build_definition", return_value=hosted_definition()
            ):
                publisher.publish_once(**arguments)
            metadata = agents.calls[0]["metadata"]
            agents.versions = [{"version": "10", "metadata": metadata}]
            for versions in (
                [
                    {"version": "10", "metadata": metadata},
                    {"version": "11", "metadata": metadata},
                ],
                [
                    {
                        "version": "10",
                        "metadata": metadata | {"publication_digest": "wrong"},
                    }
                ],
                [{"version": None, "metadata": metadata}],
            ):
                agents.versions = versions
                with (
                    self.subTest(versions=versions),
                    self.assertRaises(publisher.AmbiguousPublish),
                ):
                    publisher.publish_once(**(arguments | {"reconcile_only": True}))
            agents.versions = [{"version": "10", "metadata": metadata}]
            agents.observed_image = OTHER_IMAGE
            with self.assertRaisesRegex(ValueError, "image"):
                publisher.publish_once(**(arguments | {"reconcile_only": True}))
            agents.observed_image = IMAGE
            with patch.object(
                agents,
                "get_version",
                return_value=SimpleNamespace(version="11", metadata=metadata),
            ):
                with self.assertRaisesRegex(publisher.AmbiguousPublish, "version"):
                    publisher.publish_once(**(arguments | {"reconcile_only": True}))
            with patch.object(
                agents,
                "get_version",
                return_value=SimpleNamespace(version="10", metadata={}),
            ):
                with self.assertRaisesRegex(publisher.AmbiguousPublish, "metadata"):
                    publisher.publish_once(**(arguments | {"reconcile_only": True}))
            self.assertEqual(len(agents.calls), 1)

    def test_route_changes_and_unavailable_reads_stop_without_recreate(self):
        with fixture_directory() as temporary:
            root = Path(temporary)
            self.generated_tree(root)
            publisher.build_source_archive(root, root / "agent.zip")
            agents = ImageAgents()
            arguments = self.image_publish_arguments(root, agents)

            def create(**kwargs):
                agents.calls.append(kwargs)
                agents.route = {}
                return SimpleNamespace(version="10")

            with (
                patch.object(
                    publisher, "build_definition", return_value=hosted_definition()
                ),
                patch.object(agents, "create_version", side_effect=create),
            ):
                with self.assertRaisesRegex(publisher.AmbiguousPublish, "version 10"):
                    publisher.publish_once(**arguments)
            with self.assertRaisesRegex(ValueError, "route"):
                publisher.publish_once(**(arguments | {"reconcile_only": True}))
            agents.route = ImageAgents().route
            with patch.object(
                agents, "list_versions", side_effect=TimeoutError("unavailable")
            ):
                with self.assertRaises(TimeoutError):
                    publisher.publish_once(**arguments)
            self.assertEqual(len(agents.calls), 1)

    def test_route_change_during_preflight_prevents_create(self):
        with fixture_directory() as temporary:
            root = Path(temporary)
            self.generated_tree(root)
            publisher.build_source_archive(root, root / "agent.zip")
            agents = ImageAgents()

            def change_route(*, agent_name):
                agents.route = {}
                return []

            with (
                patch.object(
                    publisher, "build_definition", return_value=hosted_definition()
                ),
                patch.object(agents, "list_versions", side_effect=change_route),
                self.assertRaisesRegex(ValueError, "route"),
            ):
                publisher.publish_once(**self.image_publish_arguments(root, agents))
            self.assertEqual(agents.calls, [])

    def test_operation_id_must_be_privacy_safe_and_read_errors_fail_closed(self):
        with fixture_directory() as temporary:
            root = Path(temporary)
            self.generated_tree(root)
            publisher.build_source_archive(root, root / "agent.zip")
            agents = FakeAgents()
            arguments = self.source_arguments(root, agents)
            for operation_id in ("", "user@example.test", "x" * 129):
                with (
                    self.subTest(operation_id=operation_id),
                    self.assertRaises(ValueError),
                ):
                    publisher.publish_once(
                        **(arguments | {"operation_id": operation_id})
                    )
            with (
                patch.object(agents, "list_versions", side_effect=TimeoutError),
                self.assertRaises(TimeoutError),
            ):
                publisher.publish_once(**arguments)
            self.assertEqual(agents.calls, [])

    def test_identity_readiness_timeout_and_failure_do_not_create(self):
        agents = FakeAgents()
        record = publisher.PublishRecord(
            "op", "digest", "archive", "acknowledged", agent_version="7"
        )
        creating = SimpleNamespace(
            version="7",
            id="id",
            agent_guid="guid",
            status="creating",
            instance_identity=SimpleNamespace(principal_id="p", client_id="c"),
        )
        with patch.object(agents, "get_version", return_value=creating):
            self.assertEqual(
                publisher.resolve_publish_identity(
                    agents=agents, agent_name="a", record=record, timeout_seconds=0
                ).provisioning_status,
                "creating",
            )
            with self.assertRaisesRegex(TimeoutError, "version 7"):
                publisher.resolve_publish_identity(
                    agents=agents,
                    agent_name="a",
                    record=record,
                    timeout_seconds=0,
                    require_active=True,
                )
            creating.status = "failed"
            with self.assertRaisesRegex(RuntimeError, "failed"):
                publisher.resolve_publish_identity(
                    agents=agents,
                    agent_name="a",
                    record=record,
                    timeout_seconds=0,
                    require_active=True,
                )
        self.assertEqual(agents.calls, [])

    def test_runtime_environment_is_explicit_passwordless_and_target_bound(self):
        environment = publisher.hosted_runtime_environment(
            runtime_environment(
                DATABASE_URL="postgresql://must-not-publish",
                DATABASE_AUTH_MODE="managed-identity",
                DATABASE_TLS_MODE="verify-full",
                PGSSLROOTCERT="/must/not/publish.pem",
                AGENTSERVER_FLUSH_MODE="background",
                APPLICATIONINSIGHTS_AUTH_MODE="connection-string",
                ENABLE_SENSITIVE_DATA="true",
                ENABLE_MESSAGE_EVENTS="true",
                OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT="true",
            )
        )
        self.assertEqual(
            set(environment),
            set(publisher.REQUIRED_RUNTIME_ENVIRONMENT)
            | set(publisher.PRIVACY_RUNTIME_ENVIRONMENT)
            | set(publisher.OBSERVABILITY_RUNTIME_ENVIRONMENT)
            | {"PYTHONNOUSERSITE"},
        )
        self.assertEqual(
            {name: environment[name] for name in publisher.PRIVACY_RUNTIME_ENVIRONMENT},
            publisher.PRIVACY_RUNTIME_ENVIRONMENT,
        )
        self.assertEqual(
            {
                name: environment[name]
                for name in publisher.OBSERVABILITY_RUNTIME_ENVIRONMENT
            },
            {
                "AGENTSERVER_FLUSH_MODE": "async",
                "APPLICATIONINSIGHTS_AUTH_MODE": "entra",
            },
        )
        self.assertFalse(
            {
                "DATABASE_URL",
                "DATABASE_AUTH_MODE",
                "DATABASE_TLS_MODE",
                "PGSSLROOTCERT",
            }
            & set(environment)
        )
        self.assertEqual(
            environment["ORDER_RESOLUTION_API_SCOPE"],
            "api://order-resolution-api/.default",
        )
        for invalid in (
            runtime_environment(
                ORDER_RESOLUTION_API_ENDPOINT="http://api.example.test"
            ),
            runtime_environment(
                ORDER_RESOLUTION_API_ENDPOINT="https://api.example.test"
            ),
            runtime_environment(
                ORDER_RESOLUTION_API_ENDPOINT=(
                    "https://api.example.test/api/internal/hosted/v1/cases"
                )
            ),
            runtime_environment(
                ORDER_RESOLUTION_API_ENDPOINT=(
                    "https://api.example.test/api/internal/hosted/v1?query=value"
                )
            ),
            runtime_environment(ORDER_RESOLUTION_API_SCOPE="https://api.example.test"),
            runtime_environment(ORDER_RESOLUTION_API_TIMEOUT_SECONDS="0"),
            runtime_environment(ORDER_RESOLUTION_API_TIMEOUT_SECONDS="not-a-number"),
            runtime_environment(SOURCE_REVISION="not safe"),
            runtime_environment(DEPLOYMENT_REVISION="x" * 129),
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    publisher.hosted_runtime_environment(invalid)
        trailing_slash = publisher.hosted_runtime_environment(
            runtime_environment(
                ORDER_RESOLUTION_API_ENDPOINT=(
                    "https://api.example.test/api/internal/hosted/v1/"
                )
            )
        )
        self.assertTrue(trailing_slash["ORDER_RESOLUTION_API_ENDPOINT"].endswith("/"))
        with self.assertRaisesRegex(ValueError, "must match"):
            publisher.publication_identity(
                project_endpoint="https://other.example.test",
                project_id=PROJECT_ID,
                agent_name="order-resolution",
                archive_sha256="a" * 64,
                runtime_environment=runtime_environment(),
            )

    def test_image_definition_omits_platform_reserved_environment(self):
        environment = publisher.image_runtime_environment(runtime_environment())
        self.assertEqual(
            environment["AZURE_AI_MODEL_DEPLOYMENT_NAME"],
            "configured-model",
        )
        self.assertFalse(
            publisher.PLATFORM_RESERVED_IMAGE_ENVIRONMENT & set(environment)
        )

    def test_hosted_tool_opt_in_is_explicit_and_bound_to_publication(self):
        base = runtime_environment()
        enabled = runtime_environment(ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED="true")
        for value in (
            base,
            runtime_environment(ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED="false"),
        ):
            self.assertNotIn(
                "ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED",
                publisher.hosted_runtime_environment(value),
            )
        self.assertEqual(
            publisher.image_runtime_environment(enabled)[
                "ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED"
            ],
            "true",
        )
        for invalid in ("yes", "TRUE", ""):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                publisher.hosted_runtime_environment(
                    runtime_environment(ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED=invalid)
                )
        models = ModuleType("azure.ai.projects.models")
        for name in (
            "CodeConfiguration",
            "ContainerConfiguration",
            "HostedAgentDefinition",
            "ProtocolVersionRecord",
        ):
            setattr(models, name, SimpleNamespace)
        with patch.dict(sys.modules, {"azure.ai.projects.models": models}):
            definition = publisher.build_definition(enabled, image_reference=IMAGE)
        self.assertEqual(
            definition.environment_variables["ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED"],
            "true",
        )
        arguments = {
            "project_endpoint": "https://project.example.test",
            "project_id": PROJECT_ID,
            "agent_name": "order-resolution",
            "archive_sha256": "a" * 64,
        }
        ordinary = publisher.publication_identity(**arguments, runtime_environment=base)
        approved = publisher.publication_identity(
            **arguments, runtime_environment=enabled
        )
        self.assertNotEqual(
            publisher.publication_digest(ordinary),
            publisher.publication_digest(approved),
        )
        self.assertEqual(
            approved["hosted_definition"]["environment"][
                "ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED"
            ],
            "true",
        )

    def test_delegated_review_publication_binds_only_the_selected_toolbox(self):
        endpoint = "https://project.example.test/toolboxes/review/versions/2/mcp?api-version=v1"
        flags = {
            "ORDER_RESOLUTION_NATIVE_RESUME_REVIEW_ENABLED": "true",
            "ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED": "true",
            "TOOLBOX_ENDPOINT": endpoint,
            "TOOLBOX_BUSINESS_SERVER_LABEL": "review-business",
        }
        args = {
            "project_endpoint": "https://project.example.test",
            "project_id": PROJECT_ID,
            "agent_name": "order-resolution",
            "archive_sha256": "a" * 64,
            "image_reference": IMAGE,
            "expected_route_version": "23",
        }
        enabled = runtime_environment(**flags)
        disabled = {**enabled, "ORDER_RESOLUTION_NATIVE_RESUME_REVIEW_ENABLED": "false"}
        image_env = publisher.image_runtime_environment(enabled)
        self.assertEqual({key: image_env[key] for key in flags}, flags)
        self.assertNotIn(
            "TOOLBOX_ENDPOINT", publisher.image_runtime_environment(disabled)
        )
        self.assertNotEqual(
            publisher.publication_digest(
                publisher.publication_identity(**args, runtime_environment=enabled)
            ),
            publisher.publication_digest(
                publisher.publication_identity(**args, runtime_environment=disabled)
            ),
        )
        for changes in (
            {"ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED": "false"},
            {"TOOLBOX_ENDPOINT": ""},
            {"TOOLBOX_ENDPOINT": endpoint.replace("project.example", "other.example")},
            {"TOOLBOX_ENDPOINT": endpoint + "&token=synthetic-secret"},
            {"TOOLBOX_ENDPOINT": endpoint.replace("/review/", "/../")},
            {"TOOLBOX_ENDPOINT": endpoint.replace("/versions/2", "")},
            {"TOOLBOX_ENDPOINT": endpoint.replace("/versions/2", "/versions/latest")},
            {"TOOLBOX_ENDPOINT": endpoint.replace("/versions/2", "/versions/default")},
            {"TOOLBOX_BUSINESS_SERVER_LABEL": "review/business"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                publisher.image_runtime_environment({**enabled, **changes})

    def test_poc_self_decision_requires_explicit_scope_and_changes_publication_identity(
        self,
    ):
        base = runtime_environment()
        self.assertNotIn(
            "ORDER_RESOLUTION_POC_SELF_DECISION",
            publisher.hosted_runtime_environment(base),
        )
        for changes in (
            {"ORDER_RESOLUTION_POC_SELF_DECISION": "true"},
            {
                "ORDER_RESOLUTION_POC_SELF_DECISION": "true",
                "ORDER_RESOLUTION_POC_SCOPE": "production",
            },
            {
                "ORDER_RESOLUTION_POC_SELF_DECISION": "yes",
                "ORDER_RESOLUTION_POC_SCOPE": "isolated-development",
            },
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                publisher.hosted_runtime_environment(runtime_environment(**changes))
        poc = runtime_environment(
            ORDER_RESOLUTION_POC_SELF_DECISION="true",
            ORDER_RESOLUTION_POC_SCOPE="isolated-development",
        )
        environment = publisher.image_runtime_environment(poc)
        self.assertEqual(environment["ORDER_RESOLUTION_POC_SELF_DECISION"], "true")
        self.assertEqual(
            environment["ORDER_RESOLUTION_POC_SCOPE"], "isolated-development"
        )
        models = ModuleType("azure.ai.projects.models")
        for name in (
            "CodeConfiguration",
            "ContainerConfiguration",
            "HostedAgentDefinition",
            "ProtocolVersionRecord",
        ):
            setattr(models, name, SimpleNamespace)
        with patch.dict(sys.modules, {"azure.ai.projects.models": models}):
            definition = publisher.build_definition(poc, image_reference=IMAGE)
        self.assertEqual(definition.container_configuration.image, IMAGE)
        self.assertEqual(
            definition.environment_variables["ORDER_RESOLUTION_POC_SELF_DECISION"],
            "true",
        )
        self.assertEqual(
            definition.environment_variables["ORDER_RESOLUTION_POC_SCOPE"],
            "isolated-development",
        )
        arguments = {
            "project_endpoint": "https://project.example.test",
            "project_id": PROJECT_ID,
            "agent_name": "order-resolution",
            "archive_sha256": "a" * 64,
        }
        ordinary = publisher.publication_identity(**arguments, runtime_environment=base)
        approved = publisher.publication_identity(**arguments, runtime_environment=poc)
        self.assertNotEqual(
            publisher.publication_digest(ordinary),
            publisher.publication_digest(approved),
        )
        self.assertEqual(
            approved["hosted_definition"]["environment"][
                "ORDER_RESOLUTION_POC_SELF_DECISION"
            ],
            "true",
        )


if __name__ == "__main__":
    unittest.main()
