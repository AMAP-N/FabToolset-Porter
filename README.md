[日本語](README.md) | [English](README.en.md)

# FabToolset-Porter

Unreal Engine 5.9 に同梱されている公式 `FabToolset` モジュールおよび Fab プラグイン（v0.0.23）を、Unreal Engine 5.8 のプロジェクトプラグイン（`<Project>/Plugins/Fab`）としてローカル移植し、UE 5.8 のネイティブ Unreal MCP（`ModelContextProtocol` + `ToolsetRegistry`）から Fab / Quixel Megascans の検索・マイライブラリ参照・自動インストールを利用できるようにするツールです。

## なぜこのツールが必要か

UE 5.8 には `ModelContextProtocol`、`ToolsetRegistry`、`AllToolsets` が同梱されていますが、UE 5.8 の `Fab` プラグイン（v0.0.17）には AI / MCP 連携用の `FabToolset` が含まれていません。`FabToolset` は UE 5.9 の `Fab` プラグイン（v0.0.23）で追加されたため、UE 5.8 プロジェクトから AI エージェント経由で Fab や Quixel Megascans を検索・導入するにはバックポートが必要です。

## 公開される MCP ツール

移植とビルドが完了すると、`ToolsetRegistry` に `FabToolset.FabToolset` として次の 6 ツールが登録され、UE 5.8 の MCP サーバー経由で呼び出せます。

- `SearchFabListings`: Fab マーケットプレイス全体の検索
- `SearchFabSellers`: 出品者名から `sellerId` を検索
- `GetFabListingDetails`: リスティングの詳細・ライセンス・価格・タグの取得
- `SearchFabMyLibrary`: サインイン済みアカウントのマイライブラリ検索
- `InstallFabListing`: 所有済みまたは無料のアセット・プラグインをプロジェクトへダウンロード・インポート
- `FabSignIn`: システムブラウザを開いて Epic アカウントのサインインを開始

## ライセンス上の設計方針（PortKit 方式）

本リポジトリには Epic Games が著作権を有する Unreal Engine のソースコード、バイナリ、アセットは一切含まれていません。

本ツールは、利用者自身の PC に正規インストール済みの UE 5.8 と UE 5.9 からローカル上で `<Project>/Plugins/Fab` を生成し、UE 5.8 互換パッチを適用します。エンジン本体のファイルは一切変更しません。

## 必要環境

- Windows（64bit）
- Python 3.10 以上（標準ライブラリのみで動作）
- Unreal Engine 5.8 および Unreal Engine 5.9 がローカルにインストール済みであること
- 対象の UE 5.8 プロジェクトが C++ モジュールを持つこと（プラグインのビルドに必要）
- 対象プロジェクトの `.uproject` で `ModelContextProtocol` と `AllToolsets`（または `ToolsetRegistry`）が有効であること

## 使い方

### 1. 事前チェック（書き込みなし）

```powershell
python porter.py port --project "D:\Path\To\YourProject\YourProject.uproject" --dry-run
```

### 2. 移植のみ実行

```powershell
python porter.py port --project "D:\Path\To\YourProject\YourProject.uproject"
```

### 3. 移植・UE 5.8 ビルド・ヘッドレス検証を一括実行

```powershell
python porter.py port --project "D:\Path\To\YourProject\YourProject.uproject" --build --verify
```

PowerShell ラッパーを使う場合:

```powershell
.\port.ps1 port --project "D:\Path\To\YourProject\YourProject.uproject" --build --verify
```

### 主なオプション

- `--ue58`: UE 5.8 インストールルート（既定: `C:\Program Files\Epic Games\UE_5.8`）
- `--ue59`: UE 5.9 インストールルート（既定: `C:\Program Files\Epic Games\UE_5.9`）
- `--force`: 既存の `<Project>/Plugins/Fab` を上書きする
- `--backup-dir`: 既存の `<Project>/Plugins/Fab` がある場合の退避先ディレクトリ
- `--build`: `Build.bat <Target> Win64 Development` でビルドを実行する
- `--target`: ビルドターゲット名（省略時は `<ProjectName>Editor`）
- `--verify`: `UnrealEditor-Cmd.exe` で `FabToolset.FabToolset` 登録と引数バリデーションをヘッドレス検証する
- `--verify-out`: `--verify` の結果 JSON 出力先（既定: `<Project>/Saved/Logs/verify_fab_toolset.json`）

## 適用される UE 5.8 互換変換

1. `Fab.uplugin`: `EngineVersion` を UE 5.8 側に合わせて変更
2. `InterchangeMegascansPipeline.cpp`: UE 5.8 の `InterchangeImport` API 互換のため UE 5.8 版を使用
3. `FabToolset.Build.cs`: UE 5.8 に存在しない `AsyncFunctionResult` 依存を削除
4. `FabToolset.h` / `FabToolset.cpp` / `FabToolsetJsonTest.cpp`: `UAsyncFunctionResultString` を UE 5.8 の `UToolCallAsyncResultString`（`ToolsetRegistry/ToolCallAsyncResultString.h`）へ置換し、`MakeErrorResult` ヘルパーを追加
5. `FabToolsetModule.cpp`: UE 5.8 では `UToolsetRegistry::RegisterToolsetClass` が `GEditor` 初期化後の `UToolsetRegistrySubsystem` を要求するため、`FCoreDelegates::GetOnPostEngineInit()` による遅延登録を追加
6. `FabModule.cpp`: `ToolsetRegistry` が未ロードだった場合の `OnModulesChanged` フォールバックを追加

## UE 5.8 エディタでの利用手順

1. 移植・ビルド後、対象の UE 5.8 プロジェクトを開くと、エンジン標準版よりプロジェクト側の `Plugins/Fab`（v0.0.23）が優先ロードされます。
2. `ModelContextProtocol` サーバー（既定ポート `8000`）に MCP クライアント（Claude Code、Cursor 等）を接続すると、`list_toolsets` 等から `FabToolset.FabToolset` の 6 ツールが参照可能になります。
3. 未サインイン状態で `SearchFabMyLibrary` や `InstallFabListing` を実行する場合は、まず `FabSignIn` を呼び出し、開いたブラウザで Epic アカウントにサインインしてください。

## 元に戻す（アンインストール）

```powershell
python porter.py revert --project "D:\Path\To\YourProject\YourProject.uproject"
```

`--backup-dir` を指定すると、削除ではなく退避先へ移動します。削除後は UE 5.8 エンジン標準の Fab プラグインが使用されます。

## テスト

```powershell
python -m unittest discover -s tests -v
```

## ライセンスと免責

- 本ツール自身のスクリプトおよびドキュメントは MIT License（[LICENSE](LICENSE)）の下で提供されます。
- Unreal Engine、Fab、Quixel Megascans は Epic Games, Inc. の商標または登録商標です。本ツールは非公式の互換移植ユーティリティであり、Epic Games, Inc. とは関係ありません。利用にあたっては Unreal Engine EULA に従ってください。
