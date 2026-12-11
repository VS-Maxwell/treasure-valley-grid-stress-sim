"""Build or independently reload the imagery-draped Weiser corridor in UE 5.8."""
import hashlib
import json
import os
from pathlib import Path
import struct
import unreal as ue

ROOT = "/Game/Ecosystems/Weiser"
MAP = ROOT + "/WeiserEcosystem"
BUILD = Path(os.environ["SNAKE_ECOSYSTEM_BUILD"])
assets = ue.EditorAssetLibrary
levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
terrain_label = "Weiser corridor | NAIP imagery on 3DEP relief"


def check_source():
    data = (BUILD / "weiser.glb").read_bytes()
    magic, version, total, size, kind = struct.unpack_from("<4sIII4s", data)
    if (magic,version,total,kind) != (b"glTF",2,len(data),b"JSON"):
        raise ValueError("Malformed source GLB")
    doc = json.loads(data[20:20+size])
    offset = 28 + size
    if data[24+size:offset] != b"BIN\x00":
        raise ValueError("Missing GLB binary data")
    primitive = doc["meshes"][0]["primitives"][0]
    texture = doc["materials"][primitive["material"]]["pbrMetallicRoughness"]["baseColorTexture"]
    if "TEXCOORD_0" not in primitive["attributes"] or texture.get("texCoord",0) != 0:
        raise ValueError("Expected terrain UV0 and diffuse texture")
    source_image = doc["images"][doc["textures"][texture["index"]]["source"]]
    if source_image["mimeType"] != "image/jpeg":
        raise ValueError("Expected an embedded NAIP JPEG")
    view = doc["bufferViews"][source_image["bufferView"]]
    start = offset + view.get("byteOffset",0)
    photo = data[start:start+view["byteLength"]]
    if not photo.startswith(b"\xff\xd8") or photo.rfind(b"\xff\xd9") < 2:
        raise ValueError("Incomplete source imagery")
    return {"glb_sha256":hashlib.sha256(data).hexdigest(),
            "embedded_naip_sha256":hashlib.sha256(photo).hexdigest(),
            "source_vertices":doc["accessors"][primitive["attributes"]["POSITION"]]["count"],
            "source_triangles":doc["accessors"][primitive["indices"]]["count"]//3}


def loaded_assets(cls,folder=ROOT+"/Source"):
    return [a for path in assets.list_assets(folder,recursive=True)
            if isinstance((a := assets.load_asset(path)), cls)]


def spawn(kind,label,location=(0,0,0),rotation=None):
    actor = actors.spawn_actor_from_class(kind,ue.Vector(*location),rotation or ue.Rotator())
    actor.set_actor_label(label)
    return actor


def add_camera(label,eye,aim,fov):
    pose = ue.MathLibrary.find_look_at_rotation(ue.Vector(*eye),ue.Vector(*aim))
    camera = spawn(ue.CameraActor,label,eye,pose)
    camera.camera_component.set_field_of_view(fov)
    return camera


def build():
    check_source()
    if assets.does_asset_exist(MAP):
        raise RuntimeError("Use a fresh staging project to preserve the existing map")
    task = ue.AssetImportTask()
    for name,value in {"filename":str(BUILD/"weiser.glb"),"destination_path":ROOT+"/Source",
                       "automated":True,"replace_existing":False,"save":True}.items():
        task.set_editor_property(name,value)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    meshes,photos = loaded_assets(ue.StaticMesh),loaded_assets(ue.Texture2D)
    if len(meshes) != 1 or len(photos) != 1:
        raise RuntimeError(f"Expected one terrain mesh and one photo, got {meshes}, {photos}")
    mesh,photo = meshes[0],photos[0]
    # Explicit base-color wiring makes the source image auditable after reopening.
    material = ue.AssetToolsHelpers.get_asset_tools().create_asset(
        "M_Weiser_NAIP",ROOT,ue.Material,ue.MaterialFactoryNew())
    node = ue.MaterialEditingLibrary.create_material_expression(material,ue.MaterialExpressionTextureSample)
    node.set_editor_property("texture",photo)
    if not ue.MaterialEditingLibrary.connect_material_property(node,"RGB",ue.MaterialProperty.MP_BASE_COLOR):
        raise RuntimeError("Failed to connect the NAIP texture")
    ue.MaterialEditingLibrary.recompile_material(material)
    if not assets.save_loaded_asset(material,False):
        raise RuntimeError("Failed to save native imagery material")
    if not levels.new_level(MAP):
        raise RuntimeError("Failed to create corridor map")
    terrain = spawn(ue.StaticMeshActor,terrain_label)
    terrain.static_mesh_component.set_static_mesh(mesh)
    terrain.static_mesh_component.set_material(0,material)
    box = mesh.get_bounding_box()
    # All coordinates are native Unreal centimetres at true local ground scale.
    cx,cy = (box.min.x+box.max.x)/2,(box.min.y+box.max.y)/2
    span = min(box.max.x-box.min.x,box.max.y-box.min.y)
    surface = box.max.z
    aerial = add_camera("Weiser aerial",
                        (cx-.09*span,cy-.47*span,surface+.31*span),
                        (cx+.08*span,cy+.05*span,surface-.015*span),62.)
    add_camera("Weiser low oblique",
               (cx-.16*span,cy-.31*span,surface+.037*span),
               (cx+.06*span,cy+.12*span,surface-.009*span),56.)
    aerial.set_editor_property("auto_activate_for_player",ue.AutoReceiveInput.PLAYER0)
    sunlight = spawn(ue.DirectionalLight,"Weiser afternoon sunlight",(0,0,surface+20000),
                     ue.Rotator(pitch=-43,yaw=-42,roll=0))
    sunlight.light_component.set_mobility(ue.ComponentMobility.MOVABLE)
    sunlight.light_component.set_intensity(32000.)
    sunlight.light_component.set_editor_property("atmosphere_sun_light",True)
    spawn(ue.SkyAtmosphere,"Weiser sky atmosphere")
    sky = spawn(ue.SkyLight,"Weiser sky fill",(0,0,surface+4000))
    sky.light_component.set_mobility(ue.ComponentMobility.MOVABLE)
    sky.light_component.set_intensity(.7)
    spawn(ue.PlayerStart,"Weiser aerial player start",
          (aerial.get_actor_location().x,aerial.get_actor_location().y,aerial.get_actor_location().z),
          aerial.get_actor_rotation())
    ue.get_editor_subsystem(ue.UnrealEditorSubsystem).set_level_viewport_camera_info(
        aerial.get_actor_location(),aerial.get_actor_rotation())
    if not levels.save_current_level():
        raise RuntimeError("Failed to save corridor map")
    print("WEISER_MAP_BUILT",MAP)


def verify():
    result = check_source()
    if not levels.load_level(MAP):
        raise RuntimeError("Cannot reopen Weiser map")
    level = levels.get_current_level()
    members = {a.get_actor_label():a for a in actors.get_all_level_actors() if a.get_level()==level}
    terrain = members[terrain_label]
    component = terrain.static_mesh_component
    mesh,material = component.static_mesh,component.get_material(0)
    expression = ue.MaterialEditingLibrary.get_material_property_input_node(material,ue.MaterialProperty.MP_BASE_COLOR)
    expected = loaded_assets(ue.Texture2D)
    if (len(expected)!=1 or not isinstance(expression,ue.MaterialExpressionTextureSample)
            or expression.get_editor_property("texture") != expected[0]):
        raise RuntimeError("Reloaded material does not reference native imagery")
    photo = expected[0]
    srgb = photo.get_editor_property("srgb")
    if not srgb:
        raise RuntimeError("NAIP RGB is not being sampled as sRGB")
    camera = members["Weiser aerial"]
    if camera.get_auto_activate_player_index()!=0:
        raise RuntimeError("The aerial camera did not activate for the player")
    bounds = mesh.get_bounding_box()
    spans = [getattr(bounds.max,axis)-getattr(bounds.min,axis) for axis in ("x","y","z")]
    if not all(285000 <= n <= 315000 for n in spans[:2]) or spans[2] <= 0:
        raise RuntimeError("Unexpected native terrain dimensions "+str(spans))
    result.update(map=level.get_path_name(),actors={k:v.get_class().get_name() for k,v in members.items()},
                  mesh=mesh.get_path_name(),mesh_extent_cm=spans,material=material.get_path_name(),
                  texture=photo.get_path_name(),srgb=srgb,texture_size=[photo.blueprint_get_size_x(),photo.blueprint_get_size_y()],
                  cameras={})
    for label in ("Weiser aerial","Weiser low oblique"):
        item = members[label]
        position,rot = item.get_actor_location(),item.get_actor_rotation()
        result["cameras"][label] = {"position_cm":[position.x,position.y,position.z],
                                    "rotation_pitch_yaw_roll":[rot.pitch,rot.yaw,rot.roll],
                                    "field_of_view":item.camera_component.field_of_view}
    (BUILD/"weiser-verified.json").write_text(json.dumps(result,indent=2)+"\n")
    print("WEISER_MAP_VERIFIED",json.dumps(result))


if os.environ.get("SNAKE_ECOSYSTEM_ACTION","verify") == "build":
    build()
else:
    verify()
