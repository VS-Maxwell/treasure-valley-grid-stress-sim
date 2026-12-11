"""Test whether vertical collision rays hit the saved terrain inside and miss outside."""
import json
import os
from pathlib import Path
import unreal as ue

work = Path(os.environ["SNAKE_BASIN_BUILD"])
levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
if not levels.load_level("/Game/SnakeBasin/SnakeRiverBasin"):
    raise RuntimeError("Cannot load basin world")
actors = ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()
terrain = next(a for a in actors if a.get_actor_label().startswith("Snake River Basin |"))
world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
checks = []
for x,y in [(0,0),(6000,-5000),(-12000,8000),(12000,9000),
                   (-21000,-6000),(21000,7000),(75000,75000)]:
    start,end = ue.Vector(x,y,10000),ue.Vector(x,y,-1000)
    hit = ue.SystemLibrary.line_trace_single(
        world,start,end,ue.TraceTypeQuery.TRACE_TYPE_QUERY1,True,[],
        ue.DrawDebugTrace.NONE,True)
    entry = {"unreal_xy_cm":[x,y],"terrain_hit":False}
    if hit:
        values = hit.to_tuple()
        if values[9] == terrain:
            entry.update(terrain_hit=True,height_cm=values[5].z)
    checks.append(entry)
result = {"status":"passed","trace":"complex Visibility channel vertical ray; static map collision",
          "checks":checks, "terrain_hits":sum(r["terrain_hit"] for r in checks)}
if checks[-1]["terrain_hit"] or result["terrain_hits"] < 2:
    raise RuntimeError("Ground trace validation failed: " + json.dumps(checks))
(work/"ground-check.json").write_text(json.dumps(result,indent=2)+"\n")
print("SNAKE_GROUND_CHECK "+json.dumps(result))
