[日本語](README.md) | [English](README.en.md)

# FabToolset-Porter

A local porting utility that brings the official `FabToolset` module and Fab plugin (v0.0.23) from Unreal Engine 5.9 into Unreal Engine 5.8 projects as a project-level plugin (`<Project>/Plugins/Fab`), enabling Fab and Quixel Megascans search, library browsing, and automated installation through UE 5.8's native Unreal MCP (`ModelContextProtocol` + `ToolsetRegistry`).

## Why This Tool Exists

Unreal Engine 5.8 ships with `ModelContextProtocol`, `ToolsetRegistry`, and `AllToolsets`, but its bundled `Fab` plugin (v0.0.17) does not include `FabToolset`. `FabToolset` was introduced in UE 5.9 (`Fab` v0.0.23). This utility automates backporting the plugin locally into a UE 5.8 C++ project without modifying any engine installation files.

## Exposed MCP Tools

Once ported and built, `FabToolset.FabToolset` registers the following 6 tools in `ToolsetRegistry`:

- `SearchFabListings`: Search the Fab marketplace catalog
- `SearchFabSellers`: Resolve seller names to `sellerId` values
- `GetFabListingDetails`: Retrieve listing details, licenses, pricing, and tags
- `SearchFabMyLibrary`: Search or list items in the signed-in user's Fab library
- `InstallFabListing`: Download and install owned or free assets/plugins into the running editor
- `FabSignIn`: Open the system browser for Epic account sign-in

## EULA-Safe PortKit Design

This repository contains zero Epic Games source code, binaries, or content assets.

It reads from your locally installed UE 5.8 and UE 5.9 directories, copies the plugin into your project's `Plugins/Fab` directory, applies minimal UE 5.8 compatibility patches, and optionally builds and runs headless verification.

## Requirements

- Windows (64-bit)
- Python 3.10 or newer (standard library only)
- Both Unreal Engine 5.8 and Unreal Engine 5.9 installed locally
- Target UE 5.8 project configured as a C++ project (required to compile project plugins)
- `ModelContextProtocol` and `AllToolsets` (or `ToolsetRegistry`) enabled in `.uproject`

## Usage

### 1. Dry Run (No Files Written)

```powershell
python porter.py port --project "D:\Path\To\YourProject\YourProject.uproject" --dry-run
```

### 2. Port Only

```powershell
python porter.py port --project "D:\Path\To\YourProject\YourProject.uproject"
```

### 3. Port, Build, and Run Headless Verification

```powershell
python porter.py port --project "D:\Path\To\YourProject\YourProject.uproject" --build --verify
```

Using the PowerShell wrapper:

```powershell
.\port.ps1 port --project "D:\Path\To\YourProject\YourProject.uproject" --build --verify
```

### Options

- `--ue58`: Path to UE 5.8 installation (default: `C:\Program Files\Epic Games\UE_5.8`)
- `--ue59`: Path to UE 5.9 installation (default: `C:\Program Files\Epic Games\UE_5.9`)
- `--force`: Overwrite existing `<Project>/Plugins/Fab`
- `--backup-dir`: Directory to move existing `<Project>/Plugins/Fab` into before porting
- `--build`: Run `Build.bat <Target> Win64 Development` after porting
- `--target`: Build target name (defaults to `<ProjectName>Editor`)
- `--verify`: Run headless verification via `UnrealEditor-Cmd.exe`
- `--verify-out`: Path for the verification JSON report (default: `<Project>/Saved/Logs/verify_fab_toolset.json`)

## Compatibility Patches Applied

1. `Fab.uplugin`: Updates `EngineVersion` to match the UE 5.8 installation.
2. `InterchangeMegascansPipeline.cpp`: Uses the UE 5.8 version for `InterchangeImport` API compatibility.
3. `FabToolset.Build.cs`: Removes the UE 5.9 `AsyncFunctionResult` dependency.
4. `FabToolset.h` / `FabToolset.cpp` / `FabToolsetJsonTest.cpp`: Maps `UAsyncFunctionResultString` to UE 5.8 `UToolCallAsyncResultString` (`ToolsetRegistry/ToolCallAsyncResultString.h`) and adds a local `MakeErrorResult` helper.
5. `FabToolsetModule.cpp`: Defers `UToolsetRegistry::RegisterToolsetClass` until `FCoreDelegates::GetOnPostEngineInit()` when `UToolsetRegistrySubsystem` is not yet initialized at `PostDefault` startup.
6. `FabModule.cpp`: Adds an `OnModulesChanged` fallback if `ToolsetRegistry` loads after `Fab`.

## Using in UE 5.8 Editor

1. Open your UE 5.8 project. UE automatically prioritizes `<Project>/Plugins/Fab` (v0.0.23) over the engine's built-in Fab plugin.
2. Connect your MCP client (Claude Code, Cursor, etc.) to UE's MCP server (default port `8000`). `FabToolset.FabToolset` and its 6 tools will appear via `list_toolsets`.
3. Call `FabSignIn` first if not signed in, complete authentication in your browser, and then use `SearchFabMyLibrary` or `InstallFabListing`.

## Revert (Uninstall)

```powershell
python porter.py revert --project "D:\Path\To\YourProject\YourProject.uproject"
```

Pass `--backup-dir` to move `<Project>/Plugins/Fab` instead of deleting it.

## Tests

```powershell
python -m unittest discover -s tests -v
```

## License and Disclaimer

- The scripts and documentation in this repository are licensed under the MIT License ([LICENSE](LICENSE)).
- Unreal Engine, Fab, and Quixel Megascans are trademarks or registered trademarks of Epic Games, Inc. This project is an independent compatibility utility and is not affiliated with Epic Games, Inc. Use in compliance with the Unreal Engine EULA.
