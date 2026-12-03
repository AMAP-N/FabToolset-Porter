import json
import os
import unreal

OUTPUT_PATH = os.environ.get("FABTOOLSET_VERIFY_OUT", os.path.abspath("verify_fab_toolset.json"))
EXPECTED_TOOLS = [
    "SearchFabListings",
    "SearchFabSellers",
    "GetFabListingDetails",
    "SearchFabMyLibrary",
    "InstallFabListing",
    "FabSignIn",
]


def run():
    result = {
        "toolset_registry_available": False,
        "fab_toolset_registered": False,
        "fab_toolset_name": None,
        "tool_names": [],
        "missing_tools": list(EXPECTED_TOOLS),
        "validation_test": {},
        "ok": False,
    }

    available = bool(unreal.ToolsetRegistry.is_available())
    result["toolset_registry_available"] = available
    if not available:
        os.makedirs(os.path.dirname(OUTPUT_PATH) or ".", exist_ok=True)
        with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        return

    raw_schemas = unreal.ToolsetRegistry.get_all_toolset_json_schemas()
    parsed = json.loads(raw_schemas)
    if isinstance(parsed, dict) and "toolsets" in parsed:
        toolsets = parsed["toolsets"]
    elif isinstance(parsed, list):
        toolsets = parsed
    else:
        toolsets = []

    fab_toolset = None
    for ts in toolsets:
        if not isinstance(ts, dict):
            continue
        name = ts.get("name", "")
        if "FabToolset" in name:
            fab_toolset = ts
            break

    if fab_toolset is not None:
        ts_name = fab_toolset.get("name", "")
        result["fab_toolset_registered"] = bool(unreal.ToolsetRegistry.is_toolset_registered(ts_name))
        result["fab_toolset_name"] = ts_name
        tools = fab_toolset.get("tools", [])
        tool_names = []
        for t in tools:
            if isinstance(t, dict) and "name" in t:
                tool_names.append(t["name"])
        result["tool_names"] = tool_names
        short_names = [n.split(".")[-1] for n in tool_names]
        result["missing_tools"] = [e for e in EXPECTED_TOOLS if e not in short_names]

        exec_res = unreal.ToolsetRegistry.execute_tool(ts_name, "GetFabListingDetails", json.dumps({"ListingId": ""}))
        if exec_res is not None:
            is_complete = bool(exec_res.get_editor_property("bIsComplete"))
            err_msg = str(exec_res.get_editor_property("Error"))
            val_json = str(exec_res.get_value_as_json_string())
            result["validation_test"] = {
                "is_complete": is_complete,
                "error": err_msg,
                "value_json": val_json,
            }

    result["ok"] = (
        result["toolset_registry_available"]
        and result["fab_toolset_registered"]
        and len(result["missing_tools"]) == 0
        and result["validation_test"].get("is_complete") is True
        and "listingId is required" in result["validation_test"].get("error", "")
    )

    os.makedirs(os.path.dirname(OUTPUT_PATH) or ".", exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)


run()
