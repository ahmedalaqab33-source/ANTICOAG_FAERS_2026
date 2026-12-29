"""Recovered from final_clinical_regulatory_validation.py. No project I/O at import."""
import csv
import hashlib
import io
from pathlib import PurePosixPath

QC = []

def check(name, condition, detail=""):
    passed = bool(condition)

    QC.append({
        "check": name,
        "status": "PASS" if passed else "FAIL",
        "detail": str(detail)
    })

    print(
        f"{'PASS' if passed else 'FAIL'} | {name}",
        flush=True
    )

    if not passed:
        raise RuntimeError(f"{name}: {detail}")


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def integer(value):
    number = float(value)

    if not number.is_integer():
        raise ValueError(value)

    return int(number)


def csv_bytes(data):
    return list(csv.DictReader(
        io.StringIO(data.decode("utf-8-sig"))
    ))


def exact_member(archive, basename):
    names = [
        name for name in archive.namelist()
        if PurePosixPath(name).name == basename
    ]

    check(
        "Unique source member: " + basename,
        len(names) == 1,
        len(names)
    )

    return names[0]


def read_member(archive, basename):
    return archive.read(
        exact_member(archive, basename)
    )


def verify_archive(archive, expected_files):
    check(
        "Archive CRC",
        archive.testzip() is None
    )

    names = archive.namelist()

    check(
        "Unique archive paths",
        len(names) == len(set(names))
    )

    manifest = csv_bytes(
        archive.read("FINAL_SHA256_MANIFEST.csv")
    )

    check(
        "Expected manifest size",
        len(manifest) == expected_files
    )

    manifest_names = [
        row["relative_path"]
        for row in manifest
    ]

    check(
        "Unique manifest paths",
        len(manifest_names) == len(set(manifest_names))
    )

    check(
        "Complete archive coverage",
        set(names) == set(manifest_names) |
        {"FINAL_SHA256_MANIFEST.csv"}
    )

    for row in manifest:
        raw = archive.read(row["relative_path"])

        check(
            "Fingerprint: " + row["relative_path"],
            sha_bytes(raw) == row["sha256"]
            and len(raw) == integer(row["size_bytes"])
        )

    return manifest
