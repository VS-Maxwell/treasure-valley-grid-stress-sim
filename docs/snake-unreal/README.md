# Snake River basin and Weiser ecosystem

[Open the 3D Weiser corridor](preview/ecosystem/index.html) · [Download the native Unreal project](downloads/Snake_River_Ecosystem_Unreal_Project.zip) · [Explore the basin overview](preview/index.html)

Open `SnakeRiver/Basin.uproject` in Unreal 5.8.2. The opening level is the Weiser confluence, with a 3 km imagery-textured terrain, optional canopy and mapped water, two cameras, lighting and a player start. The full basin geography and its 23-second Sequencer tour are separate assets in the same project. [Native Weiser actor and material inventory](world/weiser-verified.json) · [Original classroom runtime actor inventory](../../receipts/snake-unreal-entry-actors-20261211.json)

The [source-backed reach routing exercise](../../tools/hydraulics/README.md) uses seven daily discharge values from the USGS Weiser gauge. Its downstream output is illustrative. The scene draws an independently mapped water surface and does not infer depth from discharge.

## Sequencer operator exercise

Use Palimpsest to assemble a short cinematic from an existing Unreal Level Sequence. The exercise teaches a local AI to inspect the scene, propose a timed edit, and produce a version a reviewer can replay. It supplies operator instructions and a practice request. Model fine-tuning is a separate task.

## First edit

1. In the open editor, open the Python console and import the helper from the checkout. Replace the example checkout path with the path on Pal.

   ```python
   import sys
   from pathlib import Path
   checkout = Path("/actual/path/to/treasure-valley-grid-stress-sim")
   sys.path.insert(0, str(checkout / "tools" / "unreal"))
   import snake_editor
   print(snake_editor.inventory())
   ```

   Inspect the inventory. Record the open world and choose a camera from its loaded actors. Inspect the Content Browser for a child Level Sequence with a valid camera cut. Record its package path, display rate and duration. Actor paths and sequence asset paths identify different objects.
2. Give the AI this brief: “Build a master containing the first 48 display frames of this corridor shot. Use the supplied child asset path. Return the shot request and duration in seconds at the master's display rate.” Substitute that actual asset path in [shot-request.json](shot-request.json). Frame 0 is included and frame 48 is excluded. At 24 fps this lasts two seconds. Check that the child covers the requested duration.
3. The following editor-Python example assumes the module is already imported as `snake_editor` and the path in `shot` has been filled from the Content Browser. Choose an unused destination under the project's writable sequence content folder.

```python
import json
shot = json.loads((checkout / "docs/snake-unreal/shot-request.json").read_text())
destination = "/Game/Sequences/SnakeCorridorPractice_v001"
snake_editor.draft_shots(None, destination, [shot], apply=False)
```

4. Review the planned path, display-frame range and referenced child. Execute the same call with `apply=True`. Open the new master, play through its camera cut and scrub to frames 0, 24 and 47. Reopen the asset and confirm the track, child binding and end frame persist.
5. For an edit, use the first master's asset path as the source and a fresh `v002` destination. Ask the AI to shorten the shot to 36 frames. Supply the **complete desired shot list** for the duplicate because the adapter replaces its shot track. Compare the two versions and keep the source available for rollback. Record the model identity, edit request, dry-run result, actual frame ranges and any unresolved bindings.

One local-model request can describe the edit. Scripted inspection, frame arithmetic and replay use no inference calls. Use a second visual review request only when a reviewer needs help interpreting a few selected frames. Track model calls, elapsed time, GPU memory and render time separately to find the actual cost on Pal.

## Build the basin in layers

| Layer | Check before adding detail |
| --- | --- |
| Basin extent and terrain | Compare the watershed boundary against the terrain footprint. The v4 Snake Plain receipt covers 119°W–111°W and 42°N–46°N. Mark uncovered areas explicitly. Preserve original elevation units and the NAD83/NAVD88 references during conversion. |
| River corridor and collision | Inspect independent terrain control points, channel alignment, tile seams and shoreline height. Trace downward at known dry control points and check collision against the rendered ground. Record source resolution, units and measured errors. |
| Imagery and 3D detail | Start with one public corridor. Check registration and vegetation or structure placement against an independent view. Verify attribution whenever Esri imagery appears. The existing live Esri gateway has fixed regional bounds. |
| Physics fields | Preserve source time, units, masks and the distinction between observed and modeled values. Compare an independent point and, for a conserved field, an integrated total against the solver output. Where data are missing, show missing coverage. |
| Cinematic replay | Test cuts, first and last visible frame, bindings after reopening, and camera clearance along the path. Keep science time in the scene package so shortening a shot cannot change a model result. |

Use the existing eight-track synthetic Earthflow package for a renderer-adapter exercise when available. At cell (0,0,1) and simulation time 60 s, its expected reading is 3 µL. Its whole pulse closes at 4 + 47 = 36 + 3 + 12 µL. Record the exact fixture digest when claiming a pass. Snake River discharge, temperature or other field results require their own independent checks.

## Capture and measure

Capture the same named camera with `snake_editor.capture(camera_path, output_dir)` before and after changing a layer, using separate output directories. Copy the camera actor’s full inventory path into the call. A queued receipt becomes `written` after the image arrives or `failed` if capture fails. Keep simulation time, camera transform, exposure, loaded tiles and quality settings fixed. Wait for the capture receipt and open both images. Report one observable difference, such as a shoreline offset or a visible tile seam. For a sequence edit, also compare playback at the named frames through the actual master camera cut. A still from a selected camera alone cannot verify the cut.

Use the 1280×720 stills for quick review. Benchmark the fixed replay separately at 1080p, recording cold and warm timing, peak VRAM and GPU temperature under Pal's existing safe OC profile. Keep at least 16 GiB of system RAM and the greater of 25% or 4 GiB of VRAM free. Pause if telemetry disappears, reserve is crossed, or Celena needs the workstation. Keep telemetry and image receipts with the run. Record unexecuted checks as such.

## Project references

- [3DEP Snake Plain receipt](../../receipts/usgs-3dep-snake-plain-20260914.json)
- [Esri gateway and attribution](../ESRI_GATEWAY.md)
- [Workstation and project rules](../../AGENTS.md)
- [Earthflow fixture and AI operator runbook](https://github.com/VS-Maxwell/chatqele-ecosystem-imagery/blob/codex/lemhi-kimi-gameshell-runbook/docs/runbooks/KIMI_LEMHI_GAMESHELL.md)
