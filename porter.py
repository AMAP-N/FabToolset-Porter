import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_UE58 = Path(r"C:\Program Files\Epic Games\UE_5.8")
DEFAULT_UE59 = Path(r"C:\Program Files\Epic Games\UE_5.9")


def read_text_with_eol(path: Path):
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    eol = "\r\n" if "\r\n" in text else "\n"
    return text.replace("\r\n", "\n"), eol


def write_text_with_eol(path: Path, text: str, eol: str):
    out = text.replace("\r\n", "\n")
    if eol == "\r\n":
        out = out.replace("\n", "\r\n")
    path.write_bytes(out.encode("utf-8"))


def replace_exact(text: str, target: str, replacement: str, label: str, expected_count: int = 1) -> str:
    count = text.count(target)
    if expected_count >= 0 and count != expected_count:
        raise RuntimeError(f"Patch mismatch in {label}: expected {expected_count} occurrence(s), found {count}")
    if expected_count < 0 and count == 0:
        raise RuntimeError(f"Patch mismatch in {label}: target not found")
    return text.replace(target, replacement)


def patch_uplugin(text: str, target_engine_version: str) -> str:
    updated, count = re.subn(
        r'("EngineVersion"\s*:\s*")[^"]+(")',
        rf'\g<1>{target_engine_version}\g<2>',
        text,
        count=1,
    )
    if count != 1:
        raise RuntimeError("Patch mismatch in Fab.uplugin: EngineVersion field not found")
    return updated


def patch_fab_module(text: str) -> str:
    text = replace_exact(
        text,
        '\t\tif (FModuleManager::Get().IsModuleLoaded(TEXT("ToolsetRegistry")))\n'
        '\t\t{\n'
        '\t\t\tFModuleManager::Get().LoadModule(TEXT("FabToolset"));\n'
        '\t\t}',
        '\t\tif (FModuleManager::Get().IsModuleLoaded(TEXT("ToolsetRegistry")))\n'
        '\t\t{\n'
        '\t\t\tFModuleManager::Get().LoadModule(TEXT("FabToolset"));\n'
        '\t\t}\n'
        '\t\telse\n'
        '\t\t{\n'
        '\t\t\tModulesChangedHandle = FModuleManager::Get().OnModulesChanged().AddLambda([this](FName ModuleName, EModuleChangeReason ChangeReason)\n'
        '\t\t\t{\n'
        '\t\t\t\tif (ChangeReason == EModuleChangeReason::ModuleLoaded && ModuleName == TEXT("ToolsetRegistry"))\n'
        '\t\t\t\t{\n'
        '\t\t\t\t\tFModuleManager::Get().LoadModule(TEXT("FabToolset"));\n'
        '\t\t\t\t}\n'
        '\t\t\t});\n'
        '\t\t}',
        "FabModule.cpp (StartupModule)",
        1,
    )
    text = replace_exact(
        text,
        '\tvirtual void ShutdownModule() override\n\t{',
        '\tvirtual void ShutdownModule() override\n'
        '\t{\n'
        '\t\tif (ModulesChangedHandle.IsValid())\n'
        '\t\t{\n'
        '\t\t\tFModuleManager::Get().OnModulesChanged().Remove(ModulesChangedHandle);\n'
        '\t\t\tModulesChangedHandle.Reset();\n'
        '\t\t}',
        "FabModule.cpp (ShutdownModule)",
        1,
    )
    text = replace_exact(
        text,
        '\t\tFAB_LOGF_ERROR("Refusing the download for %ls: it is on the internal build share, which only the Gamedev environment serves.", *AssetMetadata.AssetId);\n'
        '\t\treturn true;\n'
        '\t}\n'
        '};',
        '\t\tFAB_LOGF_ERROR("Refusing the download for %ls: it is on the internal build share, which only the Gamedev environment serves.", *AssetMetadata.AssetId);\n'
        '\t\treturn true;\n'
        '\t}\n'
        '\n'
        '\tFDelegateHandle ModulesChangedHandle;\n'
        '};',
        "FabModule.cpp (ModulesChangedHandle)",
        1,
    )
    return text


def patch_fab_toolset_build_cs(text: str) -> str:
    return replace_exact(
        text,
        '\t\t\t\t"AsyncFunctionResult",\n',
        "",
        "FabToolset.Build.cs",
        1,
    )


def patch_fab_toolset_h(text: str) -> str:
    text = replace_exact(
        text,
        '#include "AsyncFunctionResult/AsyncFunctionResultString.h"',
        '#include "ToolsetRegistry/ToolCallAsyncResultString.h"',
        "FabToolset.h (include)",
        1,
    )
    text = replace_exact(
        text,
        "UAsyncFunctionResultString*",
        "UToolCallAsyncResultString*",
        "FabToolset.h (return types)",
        6,
    )
    return text


def patch_fab_toolset_cpp(text: str) -> str:
    text = replace_exact(
        text,
        '#include "AsyncFunctionResult/AsyncFunctionResultUtils.h"\n',
        "",
        "FabToolset.cpp (include)",
        1,
    )
    text = replace_exact(
        text,
        "\tusing namespace UE::AsyncFunctionResult;\n",
        "",
        "FabToolset.cpp (using namespace)",
        -1,
    )
    text = replace_exact(
        text,
        "\tint32 ResolveListingCount(int32 Count)\n"
        "\t{\n"
        "\t\treturn Count > 0 ? FMath::Min(Count, ListingMaxResultCount) : ListingDefaultResultCount;\n"
        "\t}\n"
        "}",
        "\tint32 ResolveListingCount(int32 Count)\n"
        "\t{\n"
        "\t\treturn Count > 0 ? FMath::Min(Count, ListingMaxResultCount) : ListingDefaultResultCount;\n"
        "\t}\n"
        "\n"
        "\tUToolCallAsyncResultString* MakeErrorResult(const FString& ErrorMessage)\n"
        "\t{\n"
        "\t\tUToolCallAsyncResultString* Result = NewObject<UToolCallAsyncResultString>();\n"
        "\t\tResult->SetError(ErrorMessage);\n"
        "\t\treturn Result;\n"
        "\t}\n"
        "}",
        "FabToolset.cpp (MakeErrorResult)",
        1,
    )
    text = replace_exact(
        text,
        "MakeErrorResult<UAsyncFunctionResultString>(",
        "MakeErrorResult(",
        "FabToolset.cpp (MakeErrorResult calls)",
        -1,
    )
    text = replace_exact(
        text,
        "UAsyncFunctionResultString",
        "UToolCallAsyncResultString",
        "FabToolset.cpp (result type)",
        -1,
    )
    return text


def patch_fab_toolset_module_cpp(text: str) -> str:
    text = replace_exact(
        text,
        '#include "Modules/ModuleManager.h"',
        '#include "Misc/CoreDelegates.h"\n#include "Modules/ModuleManager.h"',
        "FabToolsetModule.cpp (include)",
        1,
    )
    text = replace_exact(
        text,
        "\tvirtual void StartupModule() override\n"
        "\t{\n"
        "\t\tFFabCatalogClient::Startup();\n"
        "\t\tUToolsetRegistry::RegisterToolsetClass(UFabToolset::StaticClass());\n"
        "\t}",
        "\tvirtual void StartupModule() override\n"
        "\t{\n"
        "\t\tFFabCatalogClient::Startup();\n"
        "\t\tif (UToolsetRegistry::IsAvailable())\n"
        "\t\t{\n"
        "\t\t\tUToolsetRegistry::RegisterToolsetClass(UFabToolset::StaticClass());\n"
        "\t\t}\n"
        "\t\telse\n"
        "\t\t{\n"
        "\t\t\tPostEngineInitHandle = FCoreDelegates::GetOnPostEngineInit().AddRaw(this, &FFabToolsetModule::OnPostEngineInit);\n"
        "\t\t}\n"
        "\t}",
        "FabToolsetModule.cpp (StartupModule)",
        1,
    )
    text = replace_exact(
        text,
        "\tvirtual void ShutdownModule() override\n"
        "\t{\n"
        "\t\tUToolsetRegistry::UnregisterToolsetClass(UFabToolset::StaticClass());",
        "\tvirtual void ShutdownModule() override\n"
        "\t{\n"
        "\t\tif (PostEngineInitHandle.IsValid())\n"
        "\t\t{\n"
        "\t\t\tFCoreDelegates::GetOnPostEngineInit().Remove(PostEngineInitHandle);\n"
        "\t\t\tPostEngineInitHandle.Reset();\n"
        "\t\t}\n"
        "\t\tUToolsetRegistry::UnregisterToolsetClass(UFabToolset::StaticClass());",
        "FabToolsetModule.cpp (ShutdownModule)",
        1,
    )
    text = replace_exact(
        text,
        "\tvirtual bool SupportsDynamicReloading() override\n"
        "\t{\n"
        "\t\treturn false;\n"
        "\t}\n"
        "};",
        "\tvirtual bool SupportsDynamicReloading() override\n"
        "\t{\n"
        "\t\treturn false;\n"
        "\t}\n"
        "\n"
        "private:\n"
        "\tvoid OnPostEngineInit()\n"
        "\t{\n"
        "\t\tif (PostEngineInitHandle.IsValid())\n"
        "\t\t{\n"
        "\t\t\tFCoreDelegates::GetOnPostEngineInit().Remove(PostEngineInitHandle);\n"
        "\t\t\tPostEngineInitHandle.Reset();\n"
        "\t\t}\n"
        "\t\tif (UToolsetRegistry::IsAvailable())\n"
        "\t\t{\n"
        "\t\t\tUToolsetRegistry::RegisterToolsetClass(UFabToolset::StaticClass());\n"
        "\t\t}\n"
        "\t}\n"
        "\n"
        "\tFDelegateHandle PostEngineInitHandle;\n"
        "};",
        "FabToolsetModule.cpp (OnPostEngineInit)",
        1,
    )
    return text


def patch_fab_toolset_json_test_cpp(text: str) -> str:
    text = replace_exact(
        text,
        '#include "AsyncFunctionResult/AsyncFunctionResultString.h"',
        '#include "ToolsetRegistry/ToolCallAsyncResultString.h"',
        "FabToolsetJsonTest.cpp (include)",
        1,
    )
    text = replace_exact(
        text,
        "UAsyncFunctionResultString",
        "UToolCallAsyncResultString",
        "FabToolsetJsonTest.cpp (result type)",
        -1,
    )
    return text


def detect_ue58_engine_version(ue58_fab_dir: Path) -> str:
    uplugin_path = ue58_fab_dir / "Fab.uplugin"
    if uplugin_path.is_file():
        data = json.loads(uplugin_path.read_text(encoding="utf-8"))
        ver = data.get("EngineVersion")
        if isinstance(ver, str) and ver.strip():
            return ver.strip()
    return "5.8.0"


def validate_inputs(project_path: Path, ue58_dir: Path, ue59_dir: Path):
    if not project_path.is_file() or project_path.suffix.lower() != ".uproject":
        raise FileNotFoundError(f"Invalid .uproject file: {project_path}")

    ue58_fab = ue58_dir / "Engine" / "Plugins" / "Fab"
    ue59_fab = ue59_dir / "Engine" / "Plugins" / "Fab"
    if not (ue58_fab / "Fab.uplugin").is_file():
        raise FileNotFoundError(f"UE 5.8 Fab plugin not found: {ue58_fab}")
    if not (ue59_fab / "Fab.uplugin").is_file():
        raise FileNotFoundError(f"UE 5.9 Fab plugin not found: {ue59_fab}")

    pipeline_58 = ue58_fab / "Source" / "Fab" / "Private" / "Pipelines" / "InterchangeMegascansPipeline.cpp"
    if not pipeline_58.is_file():
        raise FileNotFoundError(f"UE 5.8 InterchangeMegascansPipeline.cpp not found: {pipeline_58}")

    return ue58_fab, ue59_fab, pipeline_58


def build_patch_plan(ue58_fab: Path, ue59_fab: Path):
    target_version = detect_ue58_engine_version(ue58_fab)
    return [
        ("Fab.uplugin", lambda t: patch_uplugin(t, target_version)),
        ("Source/Fab/Private/FabModule.cpp", patch_fab_module),
        ("Source/FabToolset/FabToolset.Build.cs", patch_fab_toolset_build_cs),
        ("Source/FabToolset/Private/FabToolset.h", patch_fab_toolset_h),
        ("Source/FabToolset/Private/FabToolset.cpp", patch_fab_toolset_cpp),
        ("Source/FabToolset/Private/FabToolsetModule.cpp", patch_fab_toolset_module_cpp),
        ("Source/FabToolset/Private/Tests/FabToolsetJsonTest.cpp", patch_fab_toolset_json_test_cpp),
    ]


def check_no_async_function_result(source_dir: Path):
    leftovers = []
    for path in source_dir.rglob("*"):
        if path.is_file():
            content = path.read_text(encoding="utf-8", errors="ignore")
            if "AsyncFunctionResult" in content:
                leftovers.append(str(path.relative_to(source_dir)))
    if leftovers:
        raise RuntimeError(f"Residual AsyncFunctionResult references found: {', '.join(leftovers)}")


def check_uproject_plugins(project_path: Path):
    data = json.loads(project_path.read_text(encoding="utf-8"))
    plugins = {p.get("Name"): bool(p.get("Enabled", False)) for p in data.get("Plugins", []) if isinstance(p, dict)}
    warnings = []
    if not plugins.get("ModelContextProtocol", False):
        warnings.append("ModelContextProtocol is not enabled in .uproject")
    if not plugins.get("AllToolsets", False) and not plugins.get("ToolsetRegistry", False):
        warnings.append("Neither AllToolsets nor ToolsetRegistry is enabled in .uproject")
    return warnings


def copy_plugin_tree(src_fab: Path, dst_fab: Path):
    ignore = shutil.ignore_patterns("Binaries", "Intermediate")
    shutil.copytree(src_fab, dst_fab, ignore=ignore)


def run_build(project_path: Path, ue58_dir: Path, target_name: str):
    build_bat = ue58_dir / "Engine" / "Build" / "BatchFiles" / "Build.bat"
    if not build_bat.is_file():
        raise FileNotFoundError(f"Build.bat not found: {build_bat}")
    cmd = [
        str(build_bat),
        target_name,
        "Win64",
        "Development",
        f"-Project={project_path}",
        "-WaitMutex",
        "-FromMsBuild",
    ]
    proc = subprocess.run(cmd)
    if proc.returncode != 0:
        raise RuntimeError(f"UE build failed with exit code {proc.returncode}")


def run_verify(project_path: Path, ue58_dir: Path, out_json: Path):
    editor_cmd = ue58_dir / "Engine" / "Binaries" / "Win64" / "UnrealEditor-Cmd.exe"
    if not editor_cmd.is_file():
        raise FileNotFoundError(f"UnrealEditor-Cmd.exe not found: {editor_cmd}")
    verify_script = Path(__file__).resolve().parent / "scripts" / "verify_fab_toolset.py"
    if not verify_script.is_file():
        raise FileNotFoundError(f"Verification script not found: {verify_script}")

    env = os.environ.copy()
    env["FABTOOLSET_VERIFY_OUT"] = str(out_json)
    cmd = [
        str(editor_cmd),
        str(project_path),
        "-NullRHI",
        "-NoSplash",
        "-Unattended",
        "-NoSound",
        f"-ExecutePythonScript={verify_script}",
    ]
    proc = subprocess.run(cmd, env=env)
    if proc.returncode != 0:
        raise RuntimeError(f"UnrealEditor-Cmd failed with exit code {proc.returncode}")
    if not out_json.is_file():
        raise RuntimeError(f"Verification output not created: {out_json}")
    data = json.loads(out_json.read_text(encoding="utf-8"))
    if not data.get("ok"):
        raise RuntimeError(f"Verification failed: {json.dumps(data, ensure_ascii=False)}")
    return data


def cmd_port(args):
    project_path = Path(args.project).resolve()
    ue58_dir = Path(args.ue58).resolve()
    ue59_dir = Path(args.ue59).resolve()

    ue58_fab, ue59_fab, pipeline_58 = validate_inputs(project_path, ue58_dir, ue59_dir)
    patches = build_patch_plan(ue58_fab, ue59_fab)

    patched_preview = {}
    for rel_path, fn in patches:
        src_file = ue59_fab / rel_path
        if not src_file.is_file():
            raise FileNotFoundError(f"Expected UE 5.9 Fab file missing: {src_file}")
        text, eol = read_text_with_eol(src_file)
        patched_preview[rel_path] = (fn(text), eol)

    for path in (ue59_fab / "Source").rglob("*"):
        if path.is_file():
            rel = path.relative_to(ue59_fab).as_posix()
            if rel in patched_preview:
                content = patched_preview[rel][0]
            elif rel == "Source/Fab/Private/Pipelines/InterchangeMegascansPipeline.cpp":
                content, _ = read_text_with_eol(pipeline_58)
            else:
                content = path.read_text(encoding="utf-8", errors="ignore")
            if "AsyncFunctionResult" in content:
                raise RuntimeError(f"Dry-run detected remaining AsyncFunctionResult in {rel}")

    warnings = check_uproject_plugins(project_path)
    dst_fab = project_path.parent / "Plugins" / "Fab"

    if args.dry_run:
        print(json.dumps({
            "mode": "dry-run",
            "project": str(project_path),
            "target_dir": str(dst_fab),
            "target_exists": dst_fab.exists(),
            "patched_files": [rel for rel, _ in patches],
            "warnings": warnings,
            "ok": True,
        }, ensure_ascii=False, indent=2))
        return 0

    if dst_fab.exists():
        if args.backup_dir:
            backup_base = Path(args.backup_dir).resolve()
            backup_base.mkdir(parents=True, exist_ok=True)
            backup_dst = backup_base / "Fab_backup"
            if backup_dst.exists():
                shutil.rmtree(backup_dst)
            shutil.move(str(dst_fab), str(backup_dst))
        elif args.force:
            shutil.rmtree(dst_fab)
        else:
            raise FileExistsError(f"Destination already exists: {dst_fab} (pass --force or --backup-dir)")

    dst_fab.parent.mkdir(parents=True, exist_ok=True)
    copy_plugin_tree(ue59_fab, dst_fab)
    shutil.copy2(pipeline_58, dst_fab / "Source" / "Fab" / "Private" / "Pipelines" / "InterchangeMegascansPipeline.cpp")

    for rel_path, (content, eol) in patched_preview.items():
        write_text_with_eol(dst_fab / rel_path, content, eol)

    check_no_async_function_result(dst_fab / "Source")

    target_name = args.target or f"{project_path.stem}Editor"
    if args.build:
        run_build(project_path, ue58_dir, target_name)

    verify_result = None
    if args.verify:
        out_json = Path(args.verify_out).resolve() if args.verify_out else (project_path.parent / "Saved" / "Logs" / "verify_fab_toolset.json")
        verify_result = run_verify(project_path, ue58_dir, out_json)

    print(json.dumps({
        "mode": "port",
        "project": str(project_path),
        "target_dir": str(dst_fab),
        "built": bool(args.build),
        "verified": bool(args.verify),
        "verify_result": verify_result,
        "warnings": warnings,
        "ok": True,
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_revert(args):
    project_path = Path(args.project).resolve()
    if not project_path.is_file() or project_path.suffix.lower() != ".uproject":
        raise FileNotFoundError(f"Invalid .uproject file: {project_path}")

    dst_fab = project_path.parent / "Plugins" / "Fab"
    if not dst_fab.exists():
        print(json.dumps({
            "mode": "revert",
            "project": str(project_path),
            "target_dir": str(dst_fab),
            "removed": False,
            "ok": True,
        }, ensure_ascii=False, indent=2))
        return 0

    if args.backup_dir:
        backup_base = Path(args.backup_dir).resolve()
        backup_base.mkdir(parents=True, exist_ok=True)
        backup_dst = backup_base / "Fab_reverted"
        if backup_dst.exists():
            shutil.rmtree(backup_dst)
        shutil.move(str(dst_fab), str(backup_dst))
    else:
        shutil.rmtree(dst_fab)

    print(json.dumps({
        "mode": "revert",
        "project": str(project_path),
        "target_dir": str(dst_fab),
        "removed": True,
        "ok": True,
    }, ensure_ascii=False, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser(prog="porter.py")
    sub = parser.add_subparsers(dest="command", required=True)

    p_port = sub.add_parser("port")
    p_port.add_argument("--project", required=True)
    p_port.add_argument("--ue58", default=str(DEFAULT_UE58))
    p_port.add_argument("--ue59", default=str(DEFAULT_UE59))
    p_port.add_argument("--force", action="store_true")
    p_port.add_argument("--backup-dir", default="")
    p_port.add_argument("--build", action="store_true")
    p_port.add_argument("--target", default="")
    p_port.add_argument("--verify", action="store_true")
    p_port.add_argument("--verify-out", default="")
    p_port.add_argument("--dry-run", action="store_true")

    p_rev = sub.add_parser("revert")
    p_rev.add_argument("--project", required=True)
    p_rev.add_argument("--backup-dir", default="")

    args = parser.parse_args()
    try:
        if args.command == "port":
            return cmd_port(args)
        if args.command == "revert":
            return cmd_revert(args)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
