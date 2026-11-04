"""Pin installed dependency closures, including active extras and platform markers."""

from importlib.metadata import distribution
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1] / "backend"


def inputs(path: Path) -> list[Requirement]:
    result = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("-r "):
            result.extend(inputs(path.parent / line[3:].strip()))
        elif line and not line.startswith("#"):
            result.append(Requirement(line))
    return result


def closure(requirements: list[Requirement]) -> dict[str, str]:
    pending = list(requirements)
    visited = set()
    versions = {}
    while pending:
        requirement = pending.pop()
        name = canonicalize_name(requirement.name)
        key = (name, frozenset(requirement.extras))
        if key in visited:
            continue
        visited.add(key)
        package = distribution(name)
        if package.version not in requirement.specifier:
            raise ValueError(f"Installed {name} does not satisfy its required version.")
        versions[name] = package.version
        for raw in package.requires or []:
            dependency = Requirement(raw)
            if dependency.marker is None or any(
                dependency.marker.evaluate({"extra": extra})
                for extra in ("", *requirement.extras)
            ):
                pending.append(dependency)
    return versions


if __name__ == "__main__":
    runtime = closure(inputs(ROOT / "requirements.in"))
    development = closure(inputs(ROOT / "requirements-dev.in"))
    header = "# Generated from installed metadata on Windows / Python 3.14.\n"
    for filename, packages, prefix in (
        ("requirements.txt", runtime, ""),
        (
            "requirements-dev.txt",
            {k: v for k, v in development.items() if k not in runtime},
            "-r requirements.txt\n",
        ),
    ):
        (ROOT / filename).write_text(
            header
            + prefix
            + "".join(
                f"{name}=={version}\n" for name, version in sorted(packages.items())
            ),
            encoding="utf-8",
            newline="\n",
        )
    print("Updated runtime and development locks from installed dependency metadata.")
