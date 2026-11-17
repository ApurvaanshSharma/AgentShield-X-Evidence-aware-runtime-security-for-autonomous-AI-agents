"""Scan only public source and validated runtime images; never expose match text."""

import argparse
import hashlib
import json
import os
import subprocess
from datetime import UTC, datetime
from uuid import uuid4

from deploy import Deployment
from deployment_sources import fingerprint, public_files, safe_path


def sanitized(report):
    """Secret match/code snippets stay in the private scanner output, never here."""
    findings = []
    for result in report.get("Results", []):
        target = result.get("Target", "")
        for row in result.get("Vulnerabilities", []):
            findings.append(
                {
                    "kind": "vulnerability",
                    "target": target,
                    "id": row.get("VulnerabilityID"),
                    "severity": row.get("Severity"),
                    "package": row.get("PkgName"),
                    "installed": row.get("InstalledVersion"),
                    "fixed": row.get("FixedVersion", ""),
                }
            )
        for row in result.get("Secrets", []):
            findings.append(
                {
                    "kind": "secret",
                    "target": target,
                    "id": row.get("RuleID"),
                    "severity": row.get("Severity"),
                    "line": row.get("StartLine"),
                }
            )
        for row in result.get("Misconfigurations", []):
            if row.get("Status") == "FAIL":
                findings.append(
                    {
                        "kind": "configuration",
                        "target": target,
                        "id": row.get("ID"),
                        "severity": row.get("Severity"),
                        "title": row.get("Title"),
                    }
                )
    return findings


def read_report(path, exit_code):
    report = json.loads(path.read_text(encoding="utf-8"))
    if report.get("SchemaVersion") != 2 or not isinstance(report.get("Results"), list):
        raise ValueError("Incomplete or unsupported scanner report.")
    findings = sanitized(report)
    if exit_code and not findings:
        raise RuntimeError("Scanner failed without a complete findings result.")
    return report, findings


class Scanner:
    def __init__(self, deployment):
        self.deployment = deployment
        self.root = deployment.root
        pins = json.loads((self.root / "infra/deployment/images.json").read_text())
        self.pins, self.image = pins, pins["trivy"]
        if "@sha256:" not in self.image:
            raise ValueError("A digest-pinned scanner is required.")
        self.base = self.root / ".local-data/security-v1"
        self.cache = self.base / "cache"
        self.run = self.base / "runs" / uuid4().hex
        self.archives = self.base / "images"
        for directory in (self.cache, self.run, self.archives):
            safe_path(self.root, directory.relative_to(self.root))
            directory.mkdir(parents=True, mode=0o700, exist_ok=True)
        scratch = self.run / "scratch"
        scratch.mkdir(mode=0o700)
        self.user = f"{os.getuid()}:{os.getgid()}" if os.name == "posix" else "0:0"
        self.common = [
            "docker",
            "run",
            "--rm",
            "--read-only",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--memory",
            "1g",
            "--cpus",
            "2",
            "--user",
            self.user,
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=128m",
            "--mount",
            f"type=bind,source={self.cache},target=/cache",
            "--mount",
            f"type=bind,source={scratch},target=/scratch",
            "--env",
            "TMPDIR=/scratch",
        ]

    def command(self, args, *, name, mounts=(), offline=True):
        command = list(self.common)
        if offline:
            command.extend(["--network", "none"])
        for mount in mounts:
            command.extend(["--mount", mount])
        command.extend([self.image, "--cache-dir", "/cache", *args])
        result = subprocess.run(
            command, cwd=self.root, capture_output=True, timeout=1200, check=False
        )
        # Even diagnostics are retained privately. Generic stdout might contain
        # untrusted source/secret matches, so never forward it to the console.
        (self.run / (name + ".log")).write_bytes(result.stdout + result.stderr)
        if result.returncode not in {0, 1}:
            raise RuntimeError(
                "Scanner execution failed; retain the private diagnostic log."
            )
        return result.returncode

    def prepare(self, *, java):
        for name, flag in (
            ("vulnerability-db", "--download-db-only"),
            ("java-db", "--download-java-db-only"),
        ):
            if name == "java-db" and not java:
                continue
            code = self.command(
                ["image", flag, "--no-progress"], name=name, offline=False
            )
            if code:
                raise RuntimeError("A security database could not be refreshed.")

    def source(self):
        files = public_files(self.root)
        signature, hashes = fingerprint(files)
        directory = self.run / "source"
        directory.mkdir(mode=0o700)
        for relative, data in files.items():
            path = directory / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        exit_code = self.command(
            [
                "fs",
                "--scanners",
                "vuln,secret,misconfig",
                "--severity",
                "HIGH,CRITICAL",
                "--exit-code",
                "1",
                "--format",
                "json",
                "--output",
                "/out/source.json",
                "--skip-db-update",
                "--skip-java-db-update",
                "--skip-check-update",
                "--offline-scan",
                "--no-progress",
                "/source",
            ],
            name="source",
            mounts=[
                f"type=bind,source={directory},target=/source,readonly",
                f"type=bind,source={self.run},target=/out",
            ],
        )
        path = self.run / "source.json"
        if not path.is_file():
            raise RuntimeError("Scanner did not produce a complete source report.")
        report, findings = read_report(path, exit_code)
        kinds = {row.get("Type") for row in report["Results"]}
        if not {"pip", "npm"} <= kinds:
            raise RuntimeError(
                "Both Python and npm dependency targets must be scanned."
            )
        return {
            "source_sha256": signature,
            "source_files": len(files),
            "files": hashes,
            "findings": findings,
        }

    def image_scan(self, name, reference):
        identity = self.deployment.execute(
            ["docker", "image", "inspect", "--format", "{{.Id}}", reference],
            display=False,
        ).stdout.strip()
        if not identity.startswith("sha256:") or len(identity) != 71:
            raise ValueError("Unexpected local image identity.")
        archive = self.archives / (identity[7:] + ".tar")
        receipt = archive.with_suffix(".json")
        if archive.exists():
            if not receipt.exists():
                raise ValueError(
                    "Unbound cached image archive; inspect without overwriting."
                )
            saved = json.loads(receipt.read_text())
            with archive.open("rb") as stream:
                checksum = hashlib.file_digest(stream, "sha256").hexdigest()
            if saved != {
                "image_id": identity,
                "sha256": checksum,
            }:
                raise ValueError("Cached image archive changed.")
        else:
            self.deployment.execute(
                ["docker", "image", "save", "--output", str(archive), reference],
                display=False,
            )
            with archive.open("rb") as stream:
                checksum = hashlib.file_digest(stream, "sha256").hexdigest()
            receipt.write_text(
                json.dumps({"image_id": identity, "sha256": checksum}) + "\n"
            )
        exit_code = self.command(
            [
                "image",
                "--input",
                "/input/image.tar",
                "--scanners",
                "vuln,secret",
                "--severity",
                "HIGH,CRITICAL",
                "--exit-code",
                "1",
                "--format",
                "json",
                "--output",
                "/out/" + name + ".json",
                "--skip-db-update",
                "--skip-java-db-update",
                "--offline-scan",
                "--no-progress",
            ],
            name=name,
            mounts=[
                f"type=bind,source={archive},target=/input/image.tar,readonly",
                f"type=bind,source={self.run},target=/out",
            ],
        )
        path = self.run / (name + ".json")
        if not path.is_file():
            raise RuntimeError("Scanner did not produce a complete image report.")
        _, findings = read_report(path, exit_code)
        return {
            "reference": reference,
            "image_id": identity,
            "archive_sha256": json.loads(receipt.read_text())["sha256"],
            "findings": findings,
        }

    def scan(self, *, source_only=False):
        self.prepare(java=not source_only)
        record = {
            "version": "deployment-security-v1",
            "checked_at": datetime.now(UTC).isoformat(),
            "scanner": self.image,
            "severity_gate": ["HIGH", "CRITICAL"],
            "ignore_unfixed": False,
            "ignores": [],
            "scope": "Current Git-included public files, not Git history; "
            "active local values checked before copying. Image analysis is "
            "offline, with local archives and no Docker socket mount.",
            "source": self.source(),
            "images": {},
        }
        if not source_only:
            binding = json.loads(
                (self.deployment.directory / "build-record.json").read_text()
            )
            for name in ("api", "frontend", "postgres"):
                reference = self.deployment.project + "-" + name + ":phase19"
                expected = binding["images"][reference]
                measured = self.image_scan(name, reference)
                if measured["image_id"] != expected:
                    raise ValueError(
                        "A runtime image differs from the validated build."
                    )
                record["images"][name] = measured
            for name in ("opa", "neo4j", "nginx"):
                record["images"][name] = self.image_scan(name, self.pins[name])
        databases = {}
        for name in ("db", "java-db"):
            metadata = self.cache / name / "metadata.json"
            if metadata.exists():
                databases[name] = json.loads(metadata.read_text())
        record["databases"] = databases
        findings = record["source"]["findings"] + [
            f for image in record["images"].values() for f in image["findings"]
        ]
        record["status"] = "PASS" if not findings else "FAIL_FINDINGS"
        (self.run / "sanitized.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8"
        )
        latest = self.base / ("latest-ci.json" if self.deployment.ci else "latest.json")
        latest.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        print(
            json.dumps(
                {
                    "status": record["status"],
                    "source_files": record["source"]["source_files"],
                    "runtime_images": len(record["images"]),
                    "blocking_findings": len(findings),
                    "private_record": str(latest),
                }
            )
        )
        return not findings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ci", action="store_true")
    parser.add_argument("--source-only", action="store_true")
    arguments = parser.parse_args()
    deployment = Deployment(ci=arguments.ci)
    deployment.guard()
    scanner = Scanner(deployment)
    return 0 if scanner.scan(source_only=arguments.source_only) else 1


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        raise SystemExit(
            "Security scan failed; retain private diagnostics. "
            "No finding was treated as a pass."
        ) from None
    raise SystemExit(code)
