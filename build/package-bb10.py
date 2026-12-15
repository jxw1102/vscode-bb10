#!/usr/bin/env python3
"""Package a staged ARMv7 BlackBerry 10 application."""

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile


def arm_executable(path):
    with path.open("rb") as binary:
        header = binary.read(20)
    return (
        len(header) == 20
        and header[:6] == b"\x7fELF\x01\x01"
        and int.from_bytes(header[16:18], "little") in (2, 3)
        and int.from_bytes(header[18:20], "little") == 40
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--entry", default="launcher")
    parser.add_argument("--id", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--author", required=True)
    parser.add_argument("--description")
    parser.add_argument("--manifest-description", help="Short BB10 Application-Description (255 characters max)")
    parser.add_argument("--permission", action="append", default=[])
    parser.add_argument("--orientation", choices=("auto", "portrait", "landscape"), default="auto")
    parser.add_argument("--build-id", type=int, default=1)
    args = parser.parse_args()
    if args.manifest_description is not None and (
        not args.description or not 1 <= len(args.manifest_description) <= 255
    ):
        parser.error("A manifest summary requires a full description and 1 to 255 summary characters")
    stage = args.stage.resolve()
    output = args.output.resolve()
    entry = stage / args.entry
    if entry.parent != stage or not entry.is_file() or not arm_executable(entry):
        parser.error("The entry must be an ARMv7 ELF executable at the top of the staging directory.")
    if not os.access(entry, os.X_OK):
        parser.error("The entry must have executable permissions.")
    if output.suffix != ".bar" or output.is_relative_to(stage):
        parser.error("Choose a .bar output path outside the staging directory.")

    descriptor = ET.Element("qnx", xmlns="http://www.qnx.com/schemas/application/1.0")
    for tag, value in (
        ("id", args.id),
        ("name", args.name),
        ("author", args.author),
        ("versionNumber", args.version),
        ("buildId", str(args.build_id)),
        ("platformVersion", "10.3.1.0"),
    ):
        ET.SubElement(descriptor, tag).text = value

    if args.description:
        ET.SubElement(descriptor, "description").text = args.description

    window = ET.SubElement(descriptor, "initialWindow")
    ET.SubElement(window, "systemChrome").text = "none"
    ET.SubElement(window, "autoOrients").text = "true" if args.orientation == "auto" else "false"
    if args.orientation != "auto":
        ET.SubElement(window, "aspectRatio").text = args.orientation
    ET.SubElement(descriptor, "permission", system="true").text = "run_native"
    for permission in args.permission:
        ET.SubElement(descriptor, "permission").text = permission

    if (stage / "icon.png").is_file():
        icon = ET.SubElement(descriptor, "icon")
        ET.SubElement(icon, "image").text = "icon.png"

    splashes = sorted(stage.glob("splash-*x*.png"))
    if splashes:
        screens = ET.SubElement(descriptor, "splashScreens")
        for splash in splashes:
            ET.SubElement(screens, "image").text = splash.name

    protocol_file = stage / "runtime" / "protocol-scheme"
    target_file = stage / "runtime" / "protocol-target"
    target_id = f"{args.id}.uri"
    if target_file.is_file() and (
        not protocol_file.is_file() or target_file.read_text(encoding="ascii") != target_id
    ):
        parser.error(f"The staged invocation target must match {target_id}.")
    if protocol_file.is_file():
        scheme = protocol_file.read_text(encoding="ascii")
        if not re.fullmatch(r"[a-z][a-z0-9+.-]{0,62}", scheme):
            parser.error("Invalid application URI scheme in runtime/protocol-scheme.")
        target = ET.SubElement(descriptor, "invoke-target", id=target_id)
        ET.SubElement(target, "type").text = "application"
        invoke_filter = ET.SubElement(target, "filter")
        for action in ("bb.action.OPEN", "bb.action.VIEW"):
            ET.SubElement(invoke_filter, "action").text = action
        ET.SubElement(invoke_filter, "mime-type").text = "*"
        ET.SubElement(invoke_filter, "property", var="uris", value=f"{scheme}:")

    for asset in sorted(stage.iterdir()):
        tag = ET.SubElement(descriptor, "asset", path=f"/stage/{asset.name}")
        if asset == entry:
            tag.set("entry", "true")
            tag.set("type", "Qnx/Elf")
        tag.text = asset.name

    output.parent.mkdir(parents=True, exist_ok=True)
    image = os.environ.get("BB10_NDK_IMAGE", "delaya73/bbndk:latest")
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        job = Path(temp)
        ET.ElementTree(descriptor).write(job / "bar-descriptor.xml", encoding="utf-8", xml_declaration=True)
        package_xml = "bar-descriptor.xml"
        if args.manifest_description:
            # The SDK derives Application-Description from its input XML. Keep
            # the full descriptor as a normal asset covered by the BAR manifest.
            package_xml = "manifest-descriptor.xml"
            descriptor.find("description").text = args.manifest_description
            ET.SubElement(descriptor, "asset", path="/job/bar-descriptor.xml").text = "bar-descriptor.xml"
            ET.ElementTree(descriptor).write(job / package_xml, encoding="utf-8", xml_declaration=True)
        subprocess.run(
            [
                "docker", "run", "--rm", "--platform", "linux/amd64",
                "-v", f"{stage}:/stage:ro", "-v", f"{job}:/job",
                image, "bash", "-ec",
                'source /home/admin/bin/bbndk/bbndk-env_10_3_1_995.sh >/dev/null; '
                f'blackberry-nativepackager -package /job/application.bar -devMode /job/{package_xml}',
            ],
            check=True,
        )
        with zipfile.ZipFile(job / "application.bar") as package:
            manifest = package.read("META-INF/MANIFEST.MF").decode("utf-8")
            if f"Entry-Point-Orientation: {args.orientation}" not in manifest.splitlines():
                raise RuntimeError(f"The packager did not declare {args.orientation} orientation.")
            if "Package-Architecture: armle-v7" not in manifest.splitlines():
                raise RuntimeError("The packager did not declare an ARMv7 application.")
            if args.manifest_description:
                if f"Application-Description: {args.manifest_description}" not in manifest.splitlines():
                    raise RuntimeError("Incorrect BB10 manifest summary")
                if package.read("native/bar-descriptor.xml") != (job / "bar-descriptor.xml").read_bytes():
                    raise RuntimeError("The full BAR descriptor differs from the original")
            for asset in stage.rglob("*"):
                if asset.is_file():
                    archive_path = f"native/{asset.relative_to(stage).as_posix()}"
                    if package.getinfo(archive_path).file_size != asset.stat().st_size:
                        raise RuntimeError(f"The BAR entry differs in size from {asset}.")
        shutil.move(job / "application.bar", output)

    print(output)


if __name__ == "__main__":
    main()
