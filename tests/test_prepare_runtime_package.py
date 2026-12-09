"""Desktop Owlet runtime preparation and acquisition tests."""

from __future__ import annotations

import hashlib
import io
import json
import stat
import subprocess
import sys
import zipfile
from pathlib import Path
from unittest.mock import patch

import pytest

from custom_components.owlet_cam.runtime.apk import (
    REQUIRED_LIBRARIES,
    RUNTIME_PACK_MANIFEST,
    OwletArchiveError,
    extract_owlet_application,
)
from scripts.build_preparer_zipapp import build_zipapp
from scripts.prepare_runtime_package import (
    APKPURE_TRUSTED_DREAM_LIBRARY_SETS,
    PreparationError,
    acquire_with_adb,
    acquire_with_apkeep,
    acquire_with_apkpure,
    main,
    prepare_runtime_package,
)

_FIXTURE_KEY = b"AQ" + b"desktop-preparer-fixture-key-0123456789"


def _source_application(abi: str = "arm64-v8a") -> bytes:
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w") as archive:
        archive.writestr(
            "manifest.json",
            json.dumps(
                {
                    "package_name": "com.owletcare.sleep",
                    "version_name": "3.40.0",
                }
            ),
        )
        for name in REQUIRED_LIBRARIES:
            archive.writestr(f"lib/{abi}/{name}", f"fixture:{name}".encode())
        archive.writestr("classes.dex", b"prefix\0" + _FIXTURE_KEY + b"\0suffix")
    return result.getvalue()


def _write_source(path: Path, abi: str = "arm64-v8a") -> Path:
    path.write_bytes(_source_application(abi))
    path.chmod(0o600)
    return path


def test_prepares_deterministic_minimum_runtime_package(tmp_path: Path) -> None:
    source = _write_source(tmp_path / "dream.apk")
    first = tmp_path / "first.owletcam"
    second = tmp_path / "second.owletcam"

    report = prepare_runtime_package(source, first)
    prepare_runtime_package(source, second)

    assert first.read_bytes() == second.read_bytes()
    assert stat.S_IMODE(first.stat().st_mode) == 0o600
    assert report["sdk_key_found"] is True
    with zipfile.ZipFile(first) as archive:
        names = set(archive.namelist())
        assert names == {
            RUNTIME_PACK_MANIFEST,
            "private/sdk-key",
            *(f"lib/arm64-v8a/{name}" for name in REQUIRED_LIBRARIES),
        }
        serialized = b"".join(archive.read(name) for name in names)
        assert b"password" not in serialized
        assert b"firebase" not in serialized

    extracted = extract_owlet_application(first, tmp_path / "round-trip")
    assert extracted.package_name == "com.owletcare.sleep"
    assert extracted.app_version == "3.40.0"
    assert extracted.sdk_key == _FIXTURE_KEY


@pytest.mark.parametrize("abi_args", [[], ["--abi", "x86_64"]])
def test_standalone_zipapp_prepares_package_without_home_assistant(
    tmp_path: Path,
    abi_args: list[str],
) -> None:
    abi = abi_args[-1] if abi_args else "arm64-v8a"
    source = _write_source(tmp_path / "dream.apk", abi)
    first_tool = tmp_path / "prepare-first.pyz"
    second_tool = tmp_path / "prepare-second.pyz"
    output = tmp_path / "runtime.owletcam"
    build_zipapp(first_tool)
    build_zipapp(second_tool)

    completed = subprocess.run(  # noqa: S603
        [
            sys.executable,
            str(first_tool),
            "archive",
            str(source),
            str(output),
            *abi_args,
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    assert first_tool.read_bytes() == second_tool.read_bytes()
    assert output.is_file()
    report = json.loads(completed.stdout)
    assert report["sdk_key_found"] is True
    assert report["abi"] == abi
    extracted = extract_owlet_application(
        output, tmp_path / "extracted", target_abi=abi
    )
    assert {library.path.parent.name for library in extracted.libraries.values()} == {
        abi
    }
    assert _FIXTURE_KEY.decode() not in completed.stdout
    assert completed.stderr == ""


def test_arm64_runtime_package_requests_x86_64_replacement(tmp_path: Path) -> None:
    source = _write_source(tmp_path / "dream.apk")
    output = tmp_path / "runtime.owletcam"
    prepare_runtime_package(source, output)

    with pytest.raises(OwletArchiveError) as caught:
        extract_owlet_application(output, tmp_path / "extracted", target_abi="x86_64")

    assert caught.value.code == "missing_x86_64_split"


def test_adb_collects_all_installed_splits_with_fixed_names(tmp_path: Path) -> None:
    calls: list[list[str]] = []

    def fake_run(
        arguments: list[str], *, failure: str
    ) -> subprocess.CompletedProcess[bytes]:
        del failure
        calls.append(arguments)
        if arguments[-1] == "devices":
            return subprocess.CompletedProcess(
                arguments, 0, b"List of devices\nemulator-1\tdevice\n", b""
            )
        if "path" in arguments:
            return subprocess.CompletedProcess(
                arguments,
                0,
                b"package:/data/app/pkg/base.apk\npackage:/data/app/pkg/split_arm64.apk\n",
                b"",
            )
        Path(arguments[-1]).write_bytes(b"fixture-apk")
        return subprocess.CompletedProcess(arguments, 0, b"", b"")

    with patch("scripts.prepare_runtime_package._run_command", side_effect=fake_run):
        archive = acquire_with_adb(
            tmp_path,
            adb="adb",
            package="com.owletcare.sleep",
            serial=None,
        )

    with zipfile.ZipFile(archive) as bundled:
        assert bundled.namelist() == [
            "splits/split-000.apk",
            "splits/split-001.apk",
        ]
    assert all("password" not in argument for call in calls for argument in call)


def test_apkeep_uses_private_config_without_token_on_command_line(
    tmp_path: Path,
) -> None:
    config = tmp_path / "apkeep.ini"
    config.write_text("[google]\naas_token=fixture-super-secret-token\n")
    config.chmod(0o600)
    captured: list[str] = []

    def fake_run(
        arguments: list[str], *, failure: str
    ) -> subprocess.CompletedProcess[bytes]:
        del failure
        captured.extend(arguments)
        output = Path(arguments[-1]) / "dream.apk"
        _write_source(output)
        return subprocess.CompletedProcess(arguments, 0, b"downloaded", b"")

    with patch("scripts.prepare_runtime_package._run_command", side_effect=fake_run):
        source = acquire_with_apkeep(
            tmp_path,
            apkeep="apkeep",
            config=config,
            package="com.owletcare.sleep",
        )

    assert source.name == "dream.apk"
    assert "split_apk=true" in captured
    assert "fixture-super-secret-token" not in " ".join(captured)


def test_apkeep_rejects_public_token_config(tmp_path: Path) -> None:
    config = tmp_path / "apkeep.ini"
    config.write_text("[google]\naas_token=fixture-super-secret-token\n")
    config.chmod(0o644)

    with pytest.raises(PreparationError, match="0600"):
        acquire_with_apkeep(
            tmp_path,
            apkeep="apkeep",
            config=config,
            package="com.owletcare.sleep",
        )


def test_apkpure_requests_credential_free_arm64_bundle(tmp_path: Path) -> None:
    captured: list[str] = []

    def fake_run(
        arguments: list[str], *, failure: str
    ) -> subprocess.CompletedProcess[bytes]:
        del failure
        captured.extend(arguments)
        output = Path(arguments[-1]) / "dream.xapk"
        _write_source(output)
        return subprocess.CompletedProcess(arguments, 0, b"downloaded", b"")

    with patch("scripts.prepare_runtime_package._run_command", side_effect=fake_run):
        source = acquire_with_apkpure(
            tmp_path,
            apkeep="apkeep",
            package="com.owletcare.sleep",
        )

    assert source.name == "dream.xapk"
    assert "apk-pure" in captured
    assert "arch=arm64-v8a" in captured
    assert not {"-e", "-t", "--auth-token", "-i"}.intersection(captured)


def test_apkpure_rejects_legacy_package(tmp_path: Path) -> None:
    with pytest.raises(PreparationError, match="only the Owlet Dream"):
        acquire_with_apkpure(
            tmp_path,
            apkeep="apkeep",
            package="com.owletcare.owletcare",
        )


def test_trusted_library_gate_accepts_matching_set(tmp_path: Path) -> None:
    source = _write_source(tmp_path / "dream.apk")
    output = tmp_path / "runtime.owletcam"
    trusted = frozenset(
        {
            frozenset(
                (name, hashlib.sha256(f"fixture:{name}".encode()).hexdigest())
                for name in REQUIRED_LIBRARIES
            )
        }
    )

    prepare_runtime_package(source, output, trusted_library_sets=trusted)

    assert output.is_file()


def test_apkpure_trusted_library_gate_rejects_unknown_code(tmp_path: Path) -> None:
    source = _write_source(tmp_path / "dream.apk")
    output = tmp_path / "runtime.owletcam"

    with pytest.raises(PreparationError, match="unrecognized native libraries"):
        prepare_runtime_package(
            source,
            output,
            trusted_library_sets=APKPURE_TRUSTED_DREAM_LIBRARY_SETS,
        )

    assert not output.exists()


def test_apkpure_cli_applies_trusted_library_gate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = _write_source(tmp_path / "dream.xapk")
    output = tmp_path / "runtime.owletcam"
    report = {"output": str(output), "sdk_key_found": True}

    with (
        patch.object(sys, "argv", ["owlet-cam-prepare", "apkpure", str(output)]),
        patch(
            "scripts.prepare_runtime_package.acquire_with_apkpure",
            return_value=source,
        ),
        patch(
            "scripts.prepare_runtime_package.prepare_runtime_package",
            return_value=report,
        ) as prepare,
    ):
        assert main() == 0

    assert json.loads(capsys.readouterr().out) == report
    assert prepare.call_args.kwargs["trusted_library_sets"] == (
        APKPURE_TRUSTED_DREAM_LIBRARY_SETS
    )
